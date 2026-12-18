import numpy as np
import pytest

from open_energy_lab.simulator.community import offer_kw
from open_energy_lab.simulator.fcr_frequency import fcr_activation
from open_energy_lab.simulator.fcr_performance import (
    PerformanceEvent,
    excursions,
    fast_variations,
    notified_at,
    performance_events,
)

R = 1000.0


def _drop(depth_hz=0.05, ramp_s=10, before_s=100, hold_s=1200):
    """50 Hz, a linear ramp down by ``depth_hz`` over ``ramp_s``, then held (1 s steps)."""
    return np.concatenate([
        np.full(before_s, 50.0),
        50.0 - depth_hz * np.arange(1, ramp_s + 1) / ramp_s,
        np.full(hold_s, 50.0 - depth_hz),
    ])


def _lagged(x, tau_s):
    y, out = 0.0, np.empty_like(x)
    for k, v in enumerate(x):
        out[k] = y = y + (1.0 - np.exp(-1.0 / tau_s)) * (v - y)
    return out


def _by_check(events):
    return {(e.check, e.case): e for e in events}


def test_a_50_mhz_step_is_both_a_fast_variation_and_an_excursion():
    f = _drop()
    (t0, direction), = fast_variations(f, dt_s=1.0)
    assert direction == 1 and 90 <= t0 <= 100
    assert excursions(f, dt_s=1.0) == [(99, 1)]  # last instant at 50 Hz
    assert excursions(100.0 - f, dt_s=1.0) == [(99, -1)]  # mirrored rise
    assert fast_variations(_drop(depth_hz=0.05, ramp_s=20), dt_s=1.0) == []  # 2.5 mHz/s
    assert excursions(_drop(hold_s=100), dt_s=1.0) == []  # held under 120 s


def test_ideal_response_passes_every_check():
    f = _drop()
    events = performance_events(f, R * fcr_activation(f), R, dt_s=1.0)
    assert set(_by_check(events)) == {("F4", 1), ("F2", 1), ("F2", 2)}
    assert all(e.outside_share == 0.0 for e in events)


def test_a_store_emptied_after_five_minutes_fails_f2_only():
    f = _drop()
    response = R * fcr_activation(f)
    response[100 + 300:] = 0.0
    events = _by_check(performance_events(f, response, R, dt_s=1.0))
    assert not events["F4", 1].deviation
    assert events["F2", 1].deviation and events["F2", 2].deviation
    assert events["F2", 2].outside_share == pytest.approx(600 / 900, abs=0.01)


def test_a_slow_response_fails_f4_and_a_20_s_lag_does_not():
    f = _drop()
    ideal = R * fcr_activation(f)
    assert _by_check(performance_events(f, _lagged(ideal, 60.0), R, dt_s=1.0))["F4", 1].deviation
    assert not _by_check(performance_events(f, _lagged(ideal, 20.0), R, dt_s=1.0))["F4", 1].deviation


def test_rise_checks_the_upper_edge():
    f = 100.0 - _drop()
    response = R * fcr_activation(f)
    assert not any(e.deviation for e in performance_events(f, response, R, dt_s=1.0))
    response[400:] = 0.0  # stops absorbing: above the envelope
    assert _by_check(performance_events(f, response, R, dt_s=1.0))["F2", 2].deviation


def test_quantisation_margin_absorbs_a_small_bias():
    f = _drop()
    biased = R * fcr_activation(f) - 0.005 * R * (np.arange(f.size) >= 100)
    assert _by_check(performance_events(f, biased, R, dt_s=1.0))["F2", 2].deviation
    events = performance_events(f, biased, R, dt_s=1.0, quantisation_kw=0.01 * R)
    assert not any(e.deviation for e in events)


def test_events_without_capacity_or_a_full_window_are_skipped():
    f = _drop()
    assert performance_events(f, np.zeros_like(f), 0.0, dt_s=1.0) == []
    short = _drop(hold_s=300)
    assert {(e.check, e.case) for e in performance_events(short, R * fcr_activation(short), R, dt_s=1.0)} == {("F4", 1)}


def test_three_deviations_within_twelve_months_are_notified():
    day = 86400.0
    events = [PerformanceEvent("F2", 2, t * day, 1, 0.5) for t in (0, 100, 400, 480, 500)]
    events.append(PerformanceEvent("F2", 1, 460 * day, 1, 0.1))  # not a deviation
    assert notified_at(events, "F2") == [500 * day]
    assert notified_at(events, "F4") == []


def test_offers_are_whole_megawatts():
    np.testing.assert_array_equal(
        offer_kw([-5.0, 999.0, 999.9999999, 1000.0, 2999.0]), [0.0, 0.0, 1000.0, 1000.0, 2000.0]
    )
    assert offer_kw(7.5, step_kw=3.0) == 6.0


def test_float_rounding_size_errors_are_never_outside():
    f = _drop()
    f[110:] = np.linspace(49.95, 50.0, f.size - 110)  # slow recovery: the lower edge is the expected change
    noise = 1e-12 * R * np.random.default_rng(0).uniform(-1.0, 1.0, f.size)  # float-rounding size
    events = performance_events(f, R * fcr_activation(f) + noise, R, dt_s=1.0)
    assert not any(e.deviation for e in events)


def test_telemetry_step_hides_dips_between_samples():
    f = _drop()
    response = R * fcr_activation(f)
    for start in range(101, 100 + 900, 10):  # 5 s dips between 10 s samples from t0 = 99
        response[start:start + 5] = 0.0
    assert _by_check(performance_events(f, response, R, dt_s=1.0))["F2", 2].deviation
    sampled = performance_events(f, response, R, dt_s=1.0, telemetry_step_s=10.0)
    assert not _by_check(sampled)["F2", 2].deviation
