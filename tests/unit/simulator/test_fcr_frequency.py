"""Tests for frequency-driven FCR response, fast replay and delivery metrics."""

from __future__ import annotations

import numpy as np
import pytest

from open_energy_lab.simulator.battery import apply_power_request, build_initial_state
from open_energy_lab.simulator.fcr_frequency import delivery_metrics, fcr_activation, replay_fcr
from open_energy_lab.simulator.scenario import BatteryComponent


def _battery(initial_soc: float = 0.5, **overrides: float) -> BatteryComponent:
    values = dict(
        name="battery",
        capacity_kwh=10.0,
        max_charge_kw=5.0,
        max_discharge_kw=5.0,
        charge_efficiency=0.95,
        discharge_efficiency=0.95,
        initial_soc=initial_soc,
        min_soc=0.1,
        max_soc=0.9,
    )
    values.update(overrides)
    return BatteryComponent(**values)


def test_activation_is_linear_from_50_hz_with_full_response_at_200_mhz() -> None:
    f = np.array([50.0, 49.9, 49.8, 49.7, 50.05, 50.2, 50.3])
    np.testing.assert_allclose(fcr_activation(f), [0.0, 0.5, 1.0, 1.0, -0.25, -1.0, -1.0])


def test_deadband_zeroes_small_deviations_and_keeps_full_activation_at_200_mhz() -> None:
    f = np.array([49.995, 49.99, 49.895, 49.8, 50.105])
    np.testing.assert_allclose(
        fcr_activation(f, deadband_hz=0.01), [0.0, 0.0, 0.5, 1.0, -0.5], atol=1e-12
    )
    with pytest.raises(ValueError):
        fcr_activation(f, deadband_hz=0.2)


def test_replay_matches_battery_transition_step_by_step() -> None:
    rng = np.random.default_rng(0)
    battery = _battery(initial_soc=0.2)
    activation = np.clip(np.cumsum(rng.normal(0.0, 0.2, 3600)), -1.0, 1.0)
    replay = replay_fcr(activation, dt_s=10.0, baseline_kw=0.5, capacity_kw=4.0, battery=battery)

    state = build_initial_state(battery)
    for i, a in enumerate(activation):
        step = apply_power_request(
            component=battery,
            state=state,
            requested_power_kw=0.5 - 4.0 * a,
            time_step_hours=10.0 / 3600.0,
            step_index=i,
        )
        state = step.state
        assert replay.delivered_kw[i] == pytest.approx(step.realized_power_kw, abs=1e-9)
        assert replay.stored_energy_kwh[i + 1] == pytest.approx(state.stored_energy_kwh, abs=1e-9)
    # the trace must hit both SOC limits for the parity check to mean anything
    assert replay.soc.min() == pytest.approx(0.1) and replay.soc.max() == pytest.approx(0.9)


def test_unsaturated_replay_delivers_exactly_what_is_requested() -> None:
    activation = fcr_activation(50.0 + 0.05 * np.sin(np.arange(3600) / 60.0))
    replay = replay_fcr(activation, dt_s=1.0, baseline_kw=0.0, capacity_kw=1.0, battery=_battery())
    np.testing.assert_allclose(replay.delivered_kw, replay.requested_kw)
    metrics = delivery_metrics(replay, product_steps=1800)
    assert not metrics["non_delivery"].any()
    np.testing.assert_allclose(metrics["e_e"], 0.0)
    np.testing.assert_allclose(metrics["not_ready_s"], 0.0)
    assert np.isnan(metrics["recovery_s"]).all() and not metrics["recovery_censored"].any()


def test_empty_battery_fails_delivery_and_reports_recovery_and_availability() -> None:
    # 1 kWh usable above min_soc; 4 kW discharge empties it in under 16 min.
    battery = _battery(initial_soc=0.2)
    steps = 3600  # two 30-min products at 1 s
    activation = np.r_[np.ones(1800), np.zeros(1800)]
    replay = replay_fcr(
        activation, dt_s=1.0, baseline_kw=np.r_[np.zeros(1800), np.full(1800, 4.0)],
        capacity_kw=4.0, battery=battery,
    )
    m = delivery_metrics(replay, product_steps=1800)

    assert m["non_delivery"].tolist() == [True, False]
    undelivered_kwh = 4.0 * 0.5 - 1.0 * 0.95
    assert m["undelivered_kwh"][0] == pytest.approx(undelivered_kwh)
    assert m["e_e"][0] == pytest.approx(undelivered_kwh / (4.0 * 0.5))  # R x 30-min product
    assert m["e_p_max"][0] == pytest.approx(1.0)
    # never ready in product 1 (1 kWh < 4 kW x 15 min)
    assert m["not_ready_s"][0] == 1800
    # product 2 charges at 4 kW x 0.95: ready again once a 15 min full activation would
    # fall short by at most 1 % of R, i.e. 0.99/0.95 kWh is stored, after ~987 s
    assert m["not_ready_s"][1] == pytest.approx(0.99 / 0.95 / 3.8 * 3600, abs=1.0)
    # the shortfall lasts to the end of product 1, so recovery spans into product 2
    assert m["recovery_s"][0] == m["not_ready_s"][1]
    assert np.isnan(m["recovery_s"][1])
    assert not m["recovery_censored"].any()
    assert replay.soc[-1] == pytest.approx(0.1 + 1.9 / 10.0)
    # 1.9 kWh x 0.95 / 0.25 h = 7.2 kW of energy, capped by the 5 kW power limit
    assert m["next_available_kw"].tolist() == pytest.approx([0.0, 5.0])
    assert steps == replay.delivered_kw.size


def test_short_shortfall_below_two_seconds_is_not_non_delivery() -> None:
    battery = _battery(initial_soc=0.1 + 1e-5)  # ~0.34 s of 1 kW discharge left
    replay = replay_fcr(np.ones(10), dt_s=1.0, baseline_kw=0.0, capacity_kw=1.0, battery=battery)
    assert delivery_metrics(replay, product_steps=10)["non_delivery"][0]
    replay = replay_fcr(
        np.r_[1.0, 1.0, -np.ones(8)], dt_s=1.0, baseline_kw=0.0, capacity_kw=1.0,
        battery=_battery(initial_soc=0.1 + 4.4e-5),  # ~1.5 s left
    )
    # only step 2 falls short (step 1 is fully served), so the run is 1 s < 2 s
    assert not delivery_metrics(replay, product_steps=10)["non_delivery"][0]


def test_recovery_is_censored_when_the_replay_ends_first() -> None:
    battery = _battery(initial_soc=0.2)
    replay = replay_fcr(np.ones(1800), dt_s=1.0, baseline_kw=0.0, capacity_kw=4.0, battery=battery)
    m = delivery_metrics(replay, product_steps=1800)
    assert m["recovery_censored"][0] and m["recovery_s"][0] == 0.0


def test_zero_capacity_product_has_nan_normalised_metrics() -> None:
    replay = replay_fcr(np.ones(4), dt_s=1.0, baseline_kw=0.0, capacity_kw=0.0, battery=_battery())
    m = delivery_metrics(replay, product_steps=4)
    assert not m["non_delivery"][0] and np.isnan(m["e_e"][0])


def test_invalid_inputs_are_rejected() -> None:
    with pytest.raises(ValueError):
        replay_fcr(np.array([1.5]), dt_s=1.0, baseline_kw=0.0, capacity_kw=1.0, battery=_battery())
    replay = replay_fcr(np.ones(6), dt_s=1.0, baseline_kw=0.0, capacity_kw=np.r_[1, 1, 2, 2, 2, 2],
                        battery=_battery())
    with pytest.raises(ValueError):
        delivery_metrics(replay, product_steps=4)
    with pytest.raises(ValueError):
        delivery_metrics(replay, product_steps=3)
