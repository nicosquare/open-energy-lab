"""Surrogate tank policy: a regression model fitted to another controller's decisions (e.g. MPC).

The features of an hour are computed the same way when building training data from a replay
trace (``surrogate_dataset``) and when acting online (``surrogate_policy``), so any model with
``predict`` (a tree ensemble from ``fit_surrogate``, or a neural network) can stand in for the
controller it imitates. scikit-learn is an optional dependency (``open-energy-lab[learn]``).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .plant import Replay

FEATURE_NAMES = (
    "hour_of_day",
    "hours_to_window",
    "in_window",
    "soc_fraction",
    "load_forecast_now",
    "load_forecast_max_4h",
    "load_forecast_mean_4h",
    "load_forecast_max_24h",
    "load_forecast_mean_24h",
    "price",
    "price_max_24h_ratio",
    "peak_so_far_kw",
    "window_peak_so_far_kw",
    "temperature_factor",
)


@dataclass(frozen=True)
class SurrogateInputs:
    """What the controller knows: true load and the forecast error it sees (as in ``mpc``), the
    clock, prices, the peak window and the billing periods (-1: hour not billed)."""

    load_rt: np.ndarray
    temperature_factor: np.ndarray
    price_per_kwh: np.ndarray
    hour_of_day: np.ndarray
    in_window: np.ndarray
    capacity_rth: float
    load_error: np.ndarray | None = None
    billing_period: np.ndarray | None = None

    def __post_init__(self) -> None:
        n = np.asarray(self.load_rt).shape
        for name in ("temperature_factor", "price_per_kwh", "hour_of_day", "in_window"):
            object.__setattr__(self, name, np.broadcast_to(np.asarray(getattr(self, name)), n))
        period = np.zeros(n, dtype=int) if self.billing_period is None else np.asarray(self.billing_period, dtype=int)
        if period.shape != n:
            raise ValueError("billing_period must match load_rt")
        object.__setattr__(self, "load_rt", np.asarray(self.load_rt, dtype=float))
        object.__setattr__(self, "billing_period", period)


def surrogate_features(inputs: SurrogateInputs, t: int, soc_rth: float, peak_kw: float, window_peak_kw: float) -> np.ndarray:
    """Feature vector (``FEATURE_NAMES``) for hour ``t`` from the stored cooling at the start of the
    hour and the metered peaks so far in the current billing period."""

    x = inputs
    n = x.load_rt.size
    day = slice(t, min(t + 24, n))
    seen = x.load_rt[day] if x.load_error is None else np.maximum(x.load_rt[day] * (1.0 + x.load_error[t, : day.stop - t]), 0.0)
    ahead = np.flatnonzero(x.in_window[day])
    price = float(x.price_per_kwh[t])
    return np.array([
        x.hour_of_day[t],
        ahead[0] if ahead.size else 24,
        float(x.in_window[t]),
        soc_rth / x.capacity_rth,
        seen[0],
        seen[:4].max(),
        seen[:4].mean(),
        seen.max(),
        seen.mean(),
        price,
        x.price_per_kwh[day].max() / price if price > 0 else 1.0,
        peak_kw,
        window_peak_kw,
        x.temperature_factor[t],
    ], dtype=float)


def _peaks_so_far(inputs: SurrogateInputs, kw: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Metered peak (all hours, window hours) in each hour's billing period before that hour."""

    n = kw.size
    peak, window_peak = np.zeros(n), np.zeros(n)
    best: dict[int, list[float]] = {}
    for t in range(n):
        p = int(inputs.billing_period[t])
        if p != -1:
            peak[t], window_peak[t] = best.get(p, [0.0, 0.0])
            seen = best.setdefault(p, [0.0, 0.0])
            seen[0] = max(seen[0], kw[t])
            if inputs.in_window[t]:
                seen[1] = max(seen[1], kw[t])
    return peak, window_peak


def surrogate_dataset(trace: Replay, inputs: SurrogateInputs, initial_soc_rth: float) -> tuple[np.ndarray, np.ndarray]:
    """Training rows from a replay of the controller to imitate: features of every hour and the
    tank flow it applied (RT, > 0 charges)."""

    n = trace.tank_rt.size
    soc_start = np.concatenate([[initial_soc_rth], trace.soc_rth[:-1]])
    peak, window_peak = _peaks_so_far(inputs, trace.total_kw)
    features = np.vstack([surrogate_features(inputs, t, soc_start[t], peak[t], window_peak[t]) for t in range(n)])
    return features, trace.tank_rt.copy()


def surrogate_policy(model, inputs: SurrogateInputs):
    """``replay`` policy: each hour, the tank request ``model.predict`` gives for the hour's features.

    ``replay`` reports the metered kW through ``policy.observe``, which keeps the peak features."""

    best: dict[int, list[float]] = {}

    def policy(t: int, soc_rth: float) -> float:
        p = int(inputs.billing_period[t])
        peak, window_peak = best.get(p, [0.0, 0.0]) if p != -1 else (0.0, 0.0)
        x = surrogate_features(inputs, t, soc_rth, peak, window_peak)
        return float(model.predict(x[None, :])[0])

    def observe(t: int, kw: float) -> None:
        p = int(inputs.billing_period[t])
        if p != -1:
            seen = best.setdefault(p, [0.0, 0.0])
            seen[0] = max(seen[0], kw)
            if inputs.in_window[t]:
                seen[1] = max(seen[1], kw)

    policy.observe = observe
    return policy


def fit_surrogate(features, tank_rt, *, seed: int = 0, **params):
    """Gradient-boosted regression trees (scikit-learn ``HistGradientBoostingRegressor``) from
    features to tank flow; ``params`` override the scikit-learn defaults."""

    try:
        from sklearn.ensemble import HistGradientBoostingRegressor
    except ImportError as exc:  # optional dependency
        raise ImportError("fit_surrogate needs scikit-learn: install open-energy-lab[learn]") from exc
    return HistGradientBoostingRegressor(random_state=seed, **params).fit(np.asarray(features), np.asarray(tank_rt))
