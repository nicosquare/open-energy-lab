"""Energy-community FCR: participant capability summaries, pooling and a joint replay.

Each participant i reports F_i = (P_up, P_down, E_up, E_down, q_i) (refinement
proposal, papers/epita-refinement.md). A coordinator adds them up; a reserve
provider adds communities until the pool reaches the 1 MW minimum offer (RTE
Regles SSY 4.H.3.2). During delivery each participant's battery follows frequency
locally with a fixed share of the community commitment per product: no
reallocation between batteries within the product.

Battery power is charge-positive; activation > 0 is upward (discharge), as in
``fcr_frequency``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .fcr_frequency import MINIMUM_ACTIVATION_HOURS, sustainable_kw
from .scenario import BatteryComponent

MIN_OFFER_KW = 1000.0  # RTE Regles SSY 4.H.3.2: 1 MW minimum FCR offer


def offer_kw(capacity_kw: float | np.ndarray, step_kw: float = MIN_OFFER_KW) -> np.ndarray:
    """Largest offer in whole ``step_kw`` steps not above ``capacity_kw``; 0 below one step.

    RTE Regles SSY 4.H.3.2: offers of at least 1 MW in 1 MW steps.
    """
    if step_kw <= 0.0:
        raise ValueError("step_kw must be positive")
    # The small margin keeps sums like 999.9999999 kW from losing a whole step.
    return np.floor(np.maximum(np.asarray(capacity_kw, dtype=float), 0.0) / step_kw + 1e-9) * step_kw


def _params(batteries: Sequence[BatteryComponent]) -> dict[str, np.ndarray]:
    if not batteries:
        raise ValueError("at least one participant battery is required")
    return {
        name: np.array([getattr(b, name) for b in batteries], dtype=float)
        for name in (
            "capacity_kwh", "max_charge_kw", "max_discharge_kw",
            "charge_efficiency", "discharge_efficiency", "min_soc", "max_soc",
        )
    }


def capability_summary(
    batteries: Sequence[BatteryComponent],
    *,
    stored_kwh: np.ndarray,
    baseline_kw: float | np.ndarray = 0.0,
    availability: float | np.ndarray = 1.0,
) -> dict[str, np.ndarray]:
    """Capability F_i per participant; the participant axis is last.

    ``stored_kwh``, ``baseline_kw`` (charge-positive) and ``availability`` (q_i in
    [0, 1], scales every term) broadcast against each other, e.g. shape (N,) or (T, N).
    ``sustainable_kw`` = q_i min(P_up, P_down, E_up/T_min, E_down/T_min) with
    T_min = 15 min: the symmetric R participant i can hold in both directions.
    """

    p = _params(batteries)
    stored = np.asarray(stored_kwh, dtype=float)
    base = np.asarray(baseline_kw, dtype=float)
    q = np.asarray(availability, dtype=float)
    if np.any((q < 0.0) | (q > 1.0)):
        raise ValueError("availability must be in [0, 1]")
    e_min, e_max = p["min_soc"] * p["capacity_kwh"], p["max_soc"] * p["capacity_kwh"]
    if np.any((stored < e_min - 1e-9) | (stored > e_max + 1e-9)):
        raise ValueError("stored_kwh must lie within each battery's SOC window")
    summary = {
        # a charging baseline can be stopped first, so it adds upward headroom
        "p_up_kw": q * np.maximum(p["max_discharge_kw"] + base, 0.0),
        "p_down_kw": q * np.maximum(p["max_charge_kw"] - base, 0.0),
        "e_up_kwh": q * p["discharge_efficiency"] * (stored - e_min),
        "e_down_kwh": q * (e_max - stored) / p["charge_efficiency"],
    }
    summary["sustainable_kw"] = np.maximum(
        np.minimum.reduce([
            summary["p_up_kw"], summary["p_down_kw"],
            summary["e_up_kwh"] / MINIMUM_ACTIVATION_HOURS,
            summary["e_down_kwh"] / MINIMUM_ACTIVATION_HOURS,
        ]),
        0.0,
    )
    return summary


def aggregate(summary: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Sum over the last axis: participants into a community, or communities into a pool.

    The summed ``sustainable_kw`` is what fixed shares proportional to each member's
    ``sustainable_kw`` can deliver; the summed power and energy terms are an optimistic
    envelope (they assume energy can move freely between members).
    """

    return {key: value.sum(axis=-1) for key, value in summary.items()}


def shares_from_capability(sustainable: np.ndarray) -> np.ndarray:
    """Shares proportional to each member's sustainable capacity (last axis sums to 1)."""

    c = np.asarray(sustainable, dtype=float)
    total = c.sum(axis=-1, keepdims=True)
    return np.divide(c, total, out=np.zeros_like(c), where=total > 0.0)


@dataclass(frozen=True, slots=True)
class CommunityReplay:
    """Joint replay; ``participant_*`` arrays have shape (n, N), stored energy (n + 1, N)."""

    dt_s: float
    capacity_kw: np.ndarray
    shares: np.ndarray
    participant_requested_kw: np.ndarray
    participant_delivered_kw: np.ndarray
    stored_energy_kwh: np.ndarray
    batteries: tuple[BatteryComponent, ...]

    @property
    def requested_kw(self) -> np.ndarray:
        return self.participant_requested_kw.sum(axis=1)

    @property
    def delivered_kw(self) -> np.ndarray:
        return self.participant_delivered_kw.sum(axis=1)

    @property
    def error_kw(self) -> np.ndarray:
        return self.requested_kw - self.delivered_kw

    @property
    def participant_sustainable_kw(self) -> np.ndarray:
        return np.column_stack(
            [sustainable_kw(b, self.stored_energy_kwh[:, i]) for i, b in enumerate(self.batteries)]
        )

    def readiness_shortfall_kw(self, capacity_kw: np.ndarray) -> np.ndarray:
        """Shortfall a full activation of ``capacity_kw`` held for MINIMUM_ACTIVATION_HOURS
        would cause under the step's shares: sum over members of max(0, share_i R - c_i)."""
        c = self.participant_sustainable_kw[:-1]
        return np.maximum(self.shares * np.asarray(capacity_kw)[:, None] - c, 0.0).sum(axis=1)

    @property
    def available_kw(self) -> np.ndarray:
        """Largest community R for a new split: the sum of members' offerable capacity."""
        cap = np.array([min(b.max_charge_kw, b.max_discharge_kw) for b in self.batteries])
        return np.minimum(np.maximum(self.participant_sustainable_kw, 0.0), cap).sum(axis=1)


def replay_community(
    activation: np.ndarray,
    *,
    dt_s: float,
    batteries: Sequence[BatteryComponent],
    shares: np.ndarray | None,
    capacity_kw: float | np.ndarray,
    baseline_kw: float | np.ndarray = 0.0,
    product_steps: int,
    stored_kwh: np.ndarray | None = None,
) -> CommunityReplay:
    """Replay the community commitment on all participant batteries together.

    ``shares`` has one row per product (shape (P, N), rows sum to 1 or 0); participant i
    is asked ``baseline_i - share_i * R * a``. ``None`` recomputes shares at each product
    start, proportional to each member's ``sustainable_kw`` (decision 8 default). Starts at ``stored_kwh`` or each battery's
    ``initial_soc``. Same clamping and efficiencies as ``battery.apply_power_request``.
    """

    batteries = tuple(batteries)
    p = _params(batteries)
    activation = np.asarray(activation, dtype=float)
    n, n_part = activation.shape[0], len(batteries)
    if activation.ndim != 1 or np.any(np.abs(activation) > 1.0):
        raise ValueError("activation must be a 1-D array in [-1, 1]")
    if not dt_s > 0.0 or product_steps <= 0 or n % product_steps:
        raise ValueError("dt_s must be positive and product_steps must divide the steps")
    if shares is not None:
        shares = np.asarray(shares, dtype=float)
        if shares.shape != (n // product_steps, n_part) or np.any(shares < 0.0):
            raise ValueError("shares must be non-negative with shape (products, participants)")
        sums = shares.sum(axis=1)
        if np.any((np.abs(sums - 1.0) > 1e-9) & (sums != 0.0)):
            raise ValueError("each row of shares must sum to 1 (or 0 for no commitment)")
    capacity = np.broadcast_to(np.asarray(capacity_kw, dtype=float), (n,)).copy()
    if np.any(capacity < 0.0) or not np.all(np.isfinite(capacity)):
        raise ValueError("capacity_kw must be finite and non-negative")
    baseline = np.broadcast_to(np.asarray(baseline_kw, dtype=float), (n, n_part))

    hours = dt_s / 3600.0
    e_min, e_max = p["min_soc"] * p["capacity_kwh"], p["max_soc"] * p["capacity_kwh"]
    eta_c, eta_d = p["charge_efficiency"], p["discharge_efficiency"]
    if stored_kwh is None:
        e = p["capacity_kwh"] * np.array([b.initial_soc for b in batteries])
    else:
        e = np.asarray(stored_kwh, dtype=float)
    if e.shape != (n_part,) or np.any((e < e_min - 1e-9) | (e > e_max + 1e-9)):
        raise ValueError("stored_kwh must have one value per participant within its SOC window")
    step_shares = np.empty((n, n_part))
    requested = np.empty((n, n_part))
    delivered = np.empty((n, n_part))
    energy = np.empty((n + 1, n_part))
    energy[0] = e
    # shortcut: numpy per-step overhead (~20 us/step for N=50, ~11 min per community-year);
    # move to numba or chunked vectorisation if test-year runs become the bottleneck
    for i in range(n):
        if i % product_steps == 0:
            row = (
                shares_from_capability(
                    capability_summary(batteries, stored_kwh=e, baseline_kw=baseline[i])["sustainable_kw"]
                )
                if shares is None
                else shares[i // product_steps]
            )
        step_shares[i] = row
        req = requested[i] = baseline[i] - row * capacity[i] * activation[i]
        charge = np.minimum(np.minimum(req, p["max_charge_kw"]), (e_max - e) / eta_c / hours)
        discharge = -np.minimum(np.minimum(-req, p["max_discharge_kw"]), (e - e_min) * eta_d / hours)
        power = np.where(req >= 0.0, charge, discharge)
        e = np.where(
            power >= 0.0,
            np.minimum(e + power * hours * eta_c, e_max),
            np.maximum(e + power * hours / eta_d, e_min),
        )
        delivered[i] = power
        energy[i + 1] = e
    return CommunityReplay(
        dt_s=dt_s,
        capacity_kw=capacity,
        shares=step_shares,
        participant_requested_kw=requested,
        participant_delivered_kw=delivered,
        stored_energy_kwh=energy,
        batteries=batteries,
    )


__all__ = [
    "CommunityReplay",
    "MIN_OFFER_KW",
    "aggregate",
    "capability_summary",
    "offer_kw",
    "replay_community",
    "shares_from_capability",
]
