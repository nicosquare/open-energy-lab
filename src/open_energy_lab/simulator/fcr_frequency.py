"""Frequency-driven FCR response, fast battery replay and per-product delivery metrics.

Response rule follows RTE's expected FCR response, linear in (50 Hz - f) with full
activation at 200 mHz (Regles SSY ch. 4, art. 4.G.2; SOGL Annex V, Table 1). The
optional deadband keeps full activation at the full-activation deviation.

Signs follow OEL: activation > 0 is upward (discharge); battery power is
charge-positive, so the requested power is ``baseline_kw - capacity_kw * activation``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .scenario import BatteryComponent

NOMINAL_FREQUENCY_HZ = 50.0
FULL_ACTIVATION_DEVIATION_HZ = 0.2
# SOGL Art. 156(9) default minimum activation period for limited energy reservoirs.
MINIMUM_ACTIVATION_HOURS = 0.25


def fcr_activation(
    frequency_hz: np.ndarray,
    *,
    deadband_hz: float = 0.0,
    full_activation_hz: float = FULL_ACTIVATION_DEVIATION_HZ,
    nominal_hz: float = NOMINAL_FREQUENCY_HZ,
) -> np.ndarray:
    """Map frequency to activation in [-1, 1]; positive under-frequency means discharge."""

    if not 0.0 <= deadband_hz < full_activation_hz:
        raise ValueError("deadband_hz must be in [0, full_activation_hz)")
    deviation = nominal_hz - np.asarray(frequency_hz, dtype=float)
    if not np.all(np.isfinite(deviation)):
        raise ValueError("frequency must be finite")
    scaled = (np.abs(deviation) - deadband_hz) / (full_activation_hz - deadband_hz)
    return np.sign(deviation) * np.clip(scaled, 0.0, 1.0)


@dataclass(frozen=True, slots=True)
class FCRReplay:
    """Per-step arrays of one replay; ``stored_energy_kwh`` has one more entry than steps."""

    dt_s: float
    capacity_kw: np.ndarray
    requested_kw: np.ndarray
    delivered_kw: np.ndarray
    stored_energy_kwh: np.ndarray
    battery: BatteryComponent

    @property
    def error_kw(self) -> np.ndarray:
        return self.requested_kw - self.delivered_kw

    @property
    def soc(self) -> np.ndarray:
        return self.stored_energy_kwh / self.battery.capacity_kwh

    @property
    def sustainable_kw(self) -> np.ndarray:
        """Symmetric power the stored energy holds for MINIMUM_ACTIVATION_HOURS (n + 1)."""
        return sustainable_kw(self.battery, self.stored_energy_kwh)

    @property
    def ready_kw(self) -> np.ndarray:
        """Largest R the battery can hold during each step (energy before the step)."""
        return self.sustainable_kw[:-1]

    def readiness_shortfall_kw(self, capacity_kw: np.ndarray) -> np.ndarray:
        """Shortfall a full activation of ``capacity_kw`` held for MINIMUM_ACTIVATION_HOURS
        would cause, from the energy before each step."""
        return np.maximum(capacity_kw - self.ready_kw, 0.0)

    @property
    def available_kw(self) -> np.ndarray:
        """Largest R offerable from each state: energy and power limits (n + 1)."""
        b = self.battery
        return np.minimum(np.maximum(self.sustainable_kw, 0.0), min(b.max_charge_kw, b.max_discharge_kw))


def sustainable_kw(battery: BatteryComponent, stored_kwh: np.ndarray) -> np.ndarray:
    """Symmetric power ``stored_kwh`` can hold for MINIMUM_ACTIVATION_HOURS both ways."""
    b = battery
    down = (stored_kwh - b.min_soc * b.capacity_kwh) * b.discharge_efficiency
    up = (b.max_soc * b.capacity_kwh - stored_kwh) / b.charge_efficiency
    return np.minimum(down, up) / MINIMUM_ACTIVATION_HOURS


def _per_step(value: float | np.ndarray, n: int, name: str) -> np.ndarray:
    array = np.broadcast_to(np.asarray(value, dtype=float), (n,)).copy()
    if not np.all(np.isfinite(array)):
        raise ValueError(f"{name} must be finite")
    return array


def replay_fcr(
    activation: np.ndarray,
    *,
    dt_s: float,
    baseline_kw: float | np.ndarray,
    capacity_kw: float | np.ndarray,
    battery: BatteryComponent,
) -> FCRReplay:
    """Replay the requested FCR power on one battery, starting at ``battery.initial_soc``.

    Same clamping and efficiencies as ``battery.apply_power_request``, inlined because
    that call costs ~2 us per step (about a minute per battery-year at 1 s).
    """

    if not dt_s > 0.0:
        raise ValueError("dt_s must be positive")
    activation = np.asarray(activation, dtype=float)
    n = activation.shape[0]
    if activation.ndim != 1 or np.any(np.abs(activation) > 1.0):
        raise ValueError("activation must be a 1-D array in [-1, 1]")
    capacity = _per_step(capacity_kw, n, "capacity_kw")
    if np.any(capacity < 0.0):
        raise ValueError("capacity_kw must be non-negative")
    requested = _per_step(baseline_kw, n, "baseline_kw") - capacity * activation

    hours = dt_s / 3600.0
    e_min = battery.min_soc * battery.capacity_kwh
    e_max = battery.max_soc * battery.capacity_kwh
    eta_c, eta_d = battery.charge_efficiency, battery.discharge_efficiency
    p_c, p_d = battery.max_charge_kw, battery.max_discharge_kw
    stored = battery.initial_soc * battery.capacity_kwh
    delivered = [0.0] * n
    energy = [stored] + [0.0] * n
    for i, p in enumerate(requested.tolist()):
        if p >= 0.0:
            p = min(p, p_c, (e_max - stored) / eta_c / hours)
            stored = min(stored + p * hours * eta_c, e_max)
        else:
            p = -min(-p, p_d, (stored - e_min) * eta_d / hours)
            stored = max(stored + p * hours / eta_d, e_min)
        delivered[i] = p
        energy[i + 1] = stored
    return FCRReplay(
        dt_s=dt_s,
        capacity_kw=capacity,
        requested_kw=requested,
        delivered_kw=np.array(delivered),
        stored_energy_kwh=np.array(energy),
        battery=battery,
    )


def _longest_run(mask: np.ndarray) -> int:
    if not mask.any():
        return 0
    edges = np.diff(np.concatenate(([0], mask.astype(np.int8), [0])))
    return int((np.flatnonzero(edges == -1) - np.flatnonzero(edges == 1)).max())


def delivery_metrics(
    replay: FCRReplay,
    *,
    product_steps: int,
    tolerance: float = 0.01,
    min_duration_s: float = 2.0,
) -> dict[str, np.ndarray]:
    """Per-product delivery metrics as columns (pass to ``pandas.DataFrame``).

    ``replay`` is an ``FCRReplay`` or any replay with the same arrays,
    ``readiness_shortfall_kw`` and ``available_kw`` (e.g. ``community.CommunityReplay``).

    - ``non_delivery``: shortfall above ``tolerance * R`` for at least ``min_duration_s``
      in a row (study choice; RTE asks response to start within 2 s, art. 4.G.2).
    - ``e_p_max`` / ``e_p_rms``: power error divided by R.
    - ``e_e``: undelivered energy divided by ``R * T_b``, T_b the product length
      (papers/epita-refinement.md).
    - ``not_ready_s``: time in the product when a full activation held for
      MINIMUM_ACTIVATION_HOURS in either direction would be a non-delivery: its
      shortfall would exceed ``tolerance * R`` (outside the ready band); a risk
      indicator, nonzero under ordinary SOC drift.
    - ``recovery_s``: from the product's last shortfall step to the first step back in
      the ready band, possibly in a later product; NaN without a shortfall. If the
      replay ends first, it runs to the end and ``recovery_censored`` is True.
    - ``next_available_kw``: largest symmetric R the end-of-product energy and power
      limits support for MINIMUM_ACTIVATION_HOURS, ignoring the baseline.

    Normalised metrics are NaN for products with R = 0.
    """

    n = replay.requested_kw.shape[0]
    if product_steps <= 0 or n % product_steps:
        raise ValueError("product_steps must divide the number of steps")
    shape = (n // product_steps, product_steps)
    capacity = replay.capacity_kw.reshape(shape)
    r = capacity[:, 0]
    if np.any(capacity != r[:, None]):
        raise ValueError("capacity_kw must be constant within each product")
    error = np.abs(replay.error_kw).reshape(shape)
    hours = replay.dt_s / 3600.0
    min_steps = max(1, math.ceil(min_duration_s / replay.dt_s - 1e-9))

    shortfall = replay.readiness_shortfall_kw(replay.capacity_kw).reshape(shape)
    ready = shortfall <= tolerance * capacity + 1e-9

    bad = (error > tolerance * r[:, None]) & (r[:, None] > 0.0)
    # index of the first ready step at or after each step (n if none)
    candidates = np.where(ready.ravel(), np.arange(n), n)
    next_ready = np.r_[np.minimum.accumulate(candidates[::-1])[::-1], n]
    last_bad = np.arange(shape[0]) * product_steps + product_steps - 1 - bad[:, ::-1].argmax(axis=1)
    back = next_ready[last_bad + 1]
    has_shortfall = bad.any(axis=1)

    with np.errstate(invalid="ignore", divide="ignore"):
        denom = np.where(r > 0.0, r, np.nan)
        return {
            "capacity_kw": r,
            "non_delivery": np.array(
                [rk > 0.0 and _longest_run(row) >= min_steps for rk, row in zip(r, bad)]
            ),
            "undelivered_kwh": error.sum(axis=1) * hours,
            "e_p_max": error.max(axis=1) / denom,
            "e_p_rms": np.sqrt((error**2).mean(axis=1)) / denom,
            "e_e": error.sum(axis=1) / (denom * product_steps),
            "not_ready_s": (~ready).sum(axis=1) * replay.dt_s,
            "recovery_s": np.where(has_shortfall, (back - last_bad - 1) * replay.dt_s, np.nan),
            "recovery_censored": has_shortfall & (back == n),
            "next_available_kw": replay.available_kw[product_steps::product_steps],
        }


__all__ = [
    "FCRReplay",
    "FULL_ACTIVATION_DEVIATION_HZ",
    "MINIMUM_ACTIVATION_HOURS",
    "NOMINAL_FREQUENCY_HZ",
    "delivery_metrics",
    "fcr_activation",
    "replay_fcr",
    "sustainable_kw",
]
