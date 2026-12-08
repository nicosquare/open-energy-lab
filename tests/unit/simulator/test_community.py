"""Tests for community capability summaries, pooling and the joint fixed-share replay."""

from __future__ import annotations

import numpy as np
import pytest

from open_energy_lab.simulator.community import (
    aggregate,
    capability_summary,
    replay_community,
    shares_from_capability,
)
from open_energy_lab.simulator.fcr_frequency import delivery_metrics, replay_fcr
from open_energy_lab.simulator.scenario import BatteryComponent


def _battery(capacity_kwh: float = 10.0, power_kw: float = 5.0, initial_soc: float = 0.5) -> BatteryComponent:
    return BatteryComponent(
        name="b", capacity_kwh=capacity_kwh, max_charge_kw=power_kw, max_discharge_kw=power_kw,
        charge_efficiency=0.95, discharge_efficiency=0.95,
        initial_soc=initial_soc, min_soc=0.1, max_soc=0.9,
    )


def test_capability_summary_matches_hand_values_and_scales_with_availability() -> None:
    # 5 kWh stored (1 kWh..9 kWh window), charging at 1 kW
    s = capability_summary([_battery()], stored_kwh=np.array([5.0]), baseline_kw=1.0)
    assert s["p_up_kw"][0] == pytest.approx(6.0)  # stop charging, then discharge 5 kW
    assert s["p_down_kw"][0] == pytest.approx(4.0)
    assert s["e_up_kwh"][0] == pytest.approx(0.95 * 4.0)
    assert s["e_down_kwh"][0] == pytest.approx(4.0 / 0.95)
    assert s["sustainable_kw"][0] == pytest.approx(4.0)  # power-limited, not energy-limited
    half = capability_summary([_battery()], stored_kwh=np.array([5.0]), baseline_kw=1.0, availability=0.5)
    assert half["sustainable_kw"][0] == pytest.approx(2.0)
    with pytest.raises(ValueError):
        capability_summary([_battery()], stored_kwh=np.array([0.5]))  # below the SOC window


def test_aggregate_and_proportional_shares() -> None:
    batteries = [_battery(), _battery(capacity_kwh=2.0)]
    s = capability_summary(batteries, stored_kwh=np.array([5.0, 1.0]))
    c = s["sustainable_kw"]
    assert aggregate(s)["sustainable_kw"] == pytest.approx(c.sum())
    np.testing.assert_allclose(shares_from_capability(c), c / c.sum())
    np.testing.assert_allclose(shares_from_capability(np.zeros(2)), 0.0)
    # pooling: K communities stacked on the last axis sum the same way
    pool = aggregate({k: np.stack([v, v], axis=-1) for k, v in aggregate(s).items()})
    assert pool["sustainable_kw"] == pytest.approx(2 * c.sum())


def test_single_participant_matches_single_battery_replay() -> None:
    rng = np.random.default_rng(0)
    activation = np.clip(np.cumsum(rng.normal(0.0, 0.2, 720)), -1.0, 1.0)
    battery = _battery(initial_soc=0.2)
    single = replay_fcr(activation, dt_s=10.0, baseline_kw=0.5, capacity_kw=4.0, battery=battery)
    community = replay_community(
        activation, dt_s=10.0, batteries=[battery], shares=np.ones((2, 1)),
        capacity_kw=4.0, baseline_kw=0.5, product_steps=360,
    )
    np.testing.assert_allclose(community.delivered_kw, single.delivered_kw, atol=1e-9)
    np.testing.assert_allclose(community.stored_energy_kwh[:, 0], single.stored_energy_kwh, atol=1e-9)
    for r in (0.0, 4.0, 40.0):
        np.testing.assert_allclose(
            community.readiness_shortfall_kw(np.full(720, r)),
            single.readiness_shortfall_kw(np.full(720, r)), atol=1e-9,
        )


def test_fixed_shares_do_not_reallocate_a_saturated_participant() -> None:
    big, small = _battery(capacity_kwh=100.0, power_kw=50.0), _battery(capacity_kwh=2.0)
    r = replay_community(
        np.ones(1800), dt_s=1.0, batteries=[big, small], shares=np.array([[0.5, 0.5]]),
        capacity_kw=8.0, product_steps=1800,
    )
    # the big battery delivers exactly its 4 kW share, even after the small one is empty
    np.testing.assert_allclose(r.participant_delivered_kw[:, 0], -4.0)
    assert r.participant_delivered_kw[-1, 1] == 0.0
    np.testing.assert_allclose(r.error_kw, r.participant_requested_kw[:, 1] - r.participant_delivered_kw[:, 1])
    # only the small member falls short of its 4 kW share for 15 min
    c_small = min(0.95 * 0.8 / 0.25, 0.8 / 0.95 / 0.25)
    assert r.readiness_shortfall_kw(r.capacity_kw)[0] == pytest.approx(4.0 - c_small)
    m = delivery_metrics(r, product_steps=1800)
    assert m["non_delivery"][0]
    assert m["next_available_kw"][0] == pytest.approx(r.available_kw[-1])


def test_default_shares_follow_capability_at_each_product_start() -> None:
    batteries = [_battery(initial_soc=0.5), _battery(initial_soc=0.2)]
    activation = np.r_[np.ones(900), np.zeros(900)]
    r = replay_community(
        activation, dt_s=1.0, batteries=batteries, shares=None, capacity_kw=4.0, product_steps=900,
    )
    for start in (0, 900):
        c = capability_summary(batteries, stored_kwh=r.stored_energy_kwh[start])["sustainable_kw"]
        np.testing.assert_allclose(r.shares[start], c / c.sum())
    assert not np.allclose(r.shares[0], r.shares[900])  # the first product moved energy


def test_invalid_shares_are_rejected() -> None:
    kwargs = dict(dt_s=1.0, batteries=[_battery(), _battery()], capacity_kw=1.0, product_steps=4)
    with pytest.raises(ValueError):
        replay_community(np.zeros(4), shares=np.array([[0.7, 0.7]]), **kwargs)
    with pytest.raises(ValueError):
        replay_community(np.zeros(4), shares=np.array([0.5, 0.5]), **kwargs)
    replay_community(np.zeros(4), shares=np.zeros((1, 2)), **kwargs)  # no commitment is valid


def test_readiness_tolerates_the_non_delivery_threshold() -> None:
    # 100 members at 5 % SOC above the window: c_i = 0.95 * 0.5 / 0.25 = 1.9 kW each
    members = [_battery(initial_soc=0.15) for _ in range(100)]
    weak = _battery(initial_soc=0.11)  # c = 0.95 * 0.1 / 0.25 = 0.38 kW
    shares = np.full((1, 101), 1 / 101)
    # at 1.9 kW per share only the weak member is short (1.52 kW < 1 % of R = 1.92 kW);
    # at 2 kW per share all 101 members are short (10.1 kW > 2.02 kW)
    for r_kw, ready in ((101 * 1.9, True), (101 * 2.0, False)):
        replay = replay_community(
            np.zeros(4), dt_s=1.0, batteries=[*members, weak], shares=shares,
            capacity_kw=r_kw, product_steps=4,
        )
        assert bool(delivery_metrics(replay, product_steps=4)["not_ready_s"][0] == 0.0) is ready
