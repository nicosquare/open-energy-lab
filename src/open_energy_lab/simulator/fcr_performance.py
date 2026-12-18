"""RTE's continuous FCR performance checks F2 and F4 on a replayed response.

RTE Regles SSY ch. 4 V02-20260101, art. 4.L.3.2.2:

- Expected change from the start of an event t0: ``R * (a(t) - a(t0))`` with ``a`` the
  activation of ``fcr_activation`` (K * (50 - f), capped at +-R).
- Envelope: between that change and the same change through a first-order filter of
  time constant 20 s. For a frequency drop the response must not stay below the lower
  edge minus q (above the upper edge plus q for a rise) for more than 25 % of the window.
- F4 (dynamics): events are frequency variations of more than 35 mHz at 3.5 mHz/s or
  faster; window 120 s.
- F2 (sustained delivery): case 1 uses the F4 events, case 2 excursions of at least
  50 mHz held for 120 s, with t0 the last instant at 50 Hz before them; window 900 s.
- Three deviations of the same check within 12 rolling months are notified.

Choices the text leaves open (Decision 10): a variation qualifies when |f(t) - f(t0)|
exceeds 35 mHz within 10 s (35 mHz / 3.5 mHz/s); F4 events do not overlap their 120 s
window; RTE's filter on the estimated gain (0.8 < K_est / K_th < 1.2) is skipped because
the replay's gain is exact; q, RTE's power-measurement quantisation, defaults to 0 (a
margin of 1e-9 R stays, so float rounding in a summed response is never outside).
RTE checks its 10 s power telemetry (art. 4.F.2: "telemesure de puissance active au pas
10 secondes"); ``telemetry_step_s`` samples the window every that many seconds from t0.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .fcr_frequency import NOMINAL_FREQUENCY_HZ, fcr_activation

FILTER_TIME_CONSTANT_S = 20.0
OUTSIDE_SHARE_LIMIT = 0.25
F2_WINDOW_S = 900.0
F4_WINDOW_S = 120.0
F4_AMPLITUDE_HZ = 0.035
F4_SLOPE_HZ_PER_S = 0.0035
EXCURSION_HZ = 0.05
EXCURSION_DURATION_S = 120.0
ROLLING_WINDOW_S = 365.0 * 86400.0
NOTIFIED_COUNT = 3


@dataclass(frozen=True, slots=True)
class PerformanceEvent:
    """One checked event; ``direction`` is +1 for a frequency drop (upward response)."""

    check: str  # "F2" or "F4"
    case: int  # 1: fast variation (F4 events), 2: 50 mHz excursion (F2 only)
    t0_s: float
    direction: int
    outside_share: float

    @property
    def deviation(self) -> bool:
        return self.outside_share > OUTSIDE_SHARE_LIMIT


def fast_variations(frequency_hz: np.ndarray, *, dt_s: float) -> list[tuple[int, int]]:
    """(t0 index, direction) of F4 variations, each followed by its 120 s window."""
    f = np.asarray(frequency_hz, dtype=float)
    lags = max(1, math.floor(F4_AMPLITUDE_HZ / F4_SLOPE_HZ_PER_S / dt_s + 1e-9))
    change = np.zeros((lags, f.size))
    for k in range(1, lags + 1):
        change[k - 1, : f.size - k] = f[k:] - f[:-k]
    hit = np.abs(change) > F4_AMPLITUDE_HZ
    first = hit.argmax(axis=0)
    events, next_free = [], 0
    for i in np.flatnonzero(hit.any(axis=0)):
        if i >= next_free:
            events.append((int(i), -int(np.sign(change[first[i], i]))))
            next_free = i + round(F4_WINDOW_S / dt_s)
    return events


def excursions(frequency_hz: np.ndarray, *, dt_s: float) -> list[tuple[int, int]]:
    """(t0 index, direction) of excursions of at least 50 mHz held for 120 s."""
    deviation = NOMINAL_FREQUENCY_HZ - np.asarray(frequency_hz, dtype=float)
    limit = EXCURSION_HZ - 1e-9  # 50 - 49.95 is 0.0499999... in floating point
    side = np.where(deviation >= limit, 1, np.where(deviation <= -limit, -1, 0))
    starts = np.flatnonzero(np.diff(side, prepend=0) != 0)
    ends = np.append(starts[1:], side.size)
    events = []
    for start, end in zip(starts, ends):
        direction = int(side[start])
        if direction == 0 or (end - start) * dt_s < EXCURSION_DURATION_S:
            continue
        at_50 = np.flatnonzero(direction * deviation[:start] <= 0.0)
        if at_50.size:  # no 50 Hz instant before it in the data: t0 undefined
            events.append((int(at_50[-1]), direction))
    return events


def _outside_share(f, response, capacity, t0, direction, steps, dt_s, q, stride):
    window = slice(t0, t0 + steps + 1)
    a = fcr_activation(f[window])
    expected = capacity[window] * a - capacity[t0] * a[0]
    filtered = np.empty_like(expected)
    alpha, y = 1.0 - math.exp(-dt_s / FILTER_TIME_CONSTANT_S), 0.0
    for k, x in enumerate(expected):
        filtered[k] = y = y + alpha * (x - y)
    measured = response[window] - response[t0]
    if direction > 0:
        outside = measured < np.minimum(expected, filtered) - q
    else:
        outside = measured > np.maximum(expected, filtered) + q
    return float(outside[stride::stride].mean())


def performance_events(
    frequency_hz: np.ndarray,
    response_kw: np.ndarray,
    capacity_kw: float | np.ndarray,
    *,
    dt_s: float,
    quantisation_kw: float | np.ndarray = 0.0,
    telemetry_step_s: float | None = None,
) -> list[PerformanceEvent]:
    """F4 and F2 events of one replay, ordered by start time.

    ``response_kw`` is the delivered FCR power, upward positive. For a replay of
    ``activation`` it is ``capacity_kw * activation + replay.error_kw``. Events whose
    window runs past the data or that start with no capacity committed are skipped.
    ``quantisation_kw`` (q) may vary per sample like ``capacity_kw``; the value at t0
    applies. ``telemetry_step_s`` (None: every sample) is the step of the measurement
    the envelope is checked on.
    """
    f = np.asarray(frequency_hz, dtype=float)
    response = np.asarray(response_kw, dtype=float)
    capacity = np.broadcast_to(np.asarray(capacity_kw, dtype=float), f.shape)
    q = np.broadcast_to(np.asarray(quantisation_kw, dtype=float), f.shape)
    stride = 1 if telemetry_step_s is None else max(1, round(telemetry_step_s / dt_s))
    if response.shape != f.shape:
        raise ValueError("response_kw must have one value per frequency sample")
    fast = fast_variations(f, dt_s=dt_s)
    checks = [("F4", 1, F4_WINDOW_S, fast), ("F2", 1, F2_WINDOW_S, fast),
              ("F2", 2, F2_WINDOW_S, excursions(f, dt_s=dt_s))]
    events = []
    for check, case, window_s, starts in checks:
        steps = round(window_s / dt_s)
        for t0, direction in starts:
            if t0 + steps < f.size and capacity[t0] > 0.0:
                margin = q[t0] + 1e-9 * capacity[t0]
                share = _outside_share(f, response, capacity, t0, direction, steps, dt_s, margin, stride)
                events.append(PerformanceEvent(check, case, t0 * dt_s, direction, share))
    return sorted(events, key=lambda e: (e.t0_s, e.check, e.case))


def notified_at(events: list[PerformanceEvent], check: str) -> list[float]:
    """Start times at which ``check`` reaches three deviations within 12 rolling months."""
    times = [e.t0_s for e in events if e.check == check and e.deviation]
    return [t for i, t in enumerate(times)
            if i + 1 >= NOTIFIED_COUNT and t - times[i + 1 - NOTIFIED_COUNT] <= ROLLING_WINDOW_S]


__all__ = [
    "PerformanceEvent",
    "excursions",
    "fast_variations",
    "notified_at",
    "performance_events",
]
