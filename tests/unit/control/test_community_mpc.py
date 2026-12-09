"""Small synthetic checks of the community planner (decisions 11, 12, 14 of the EPITA study)."""

from dataclasses import replace

import numpy as np
import pytest

from open_energy_lab.control.community_mpc import CommunityMPCProblem, solve_community_mpc
from open_energy_lab.simulator.scenario import BatteryComponent

STEPS = 32  # 8 h: two 4-h blocks


def _battery(capacity: float = 10.0, power: float = 5.0) -> BatteryComponent:
    return BatteryComponent(name="b", capacity_kwh=capacity, max_charge_kw=power,
                            max_discharge_kw=power, charge_efficiency=0.95,
                            discharge_efficiency=0.95, initial_soc=0.5, min_soc=0.1, max_soc=0.9)


def _problem(members: int = 3, *, fixed=(np.nan, np.nan), price=(50.0, 50.0), **changes):
    rng = np.random.default_rng(0)
    base = CommunityMPCProblem(
        batteries=[_battery() for _ in range(members)],
        initial_kwh=np.full(members, 5.0),
        load_kw=rng.uniform(0.2, 1.0, (STEPS, members)),
        pv_kw=np.zeros((STEPS, members)),
        import_price_eur_per_kwh=np.full(STEPS, 0.1361),
        export_price_eur_per_kwh=np.full(STEPS, 0.011),
        shared_price_eur_per_kwh=np.full(STEPS, 0.0437),
        block_of_step=np.repeat([0, 1], STEPS // 2),
        capacity_price_eur_per_mw=np.array(price, dtype=float),
        fixed_reserve_kw=np.array(fixed, dtype=float),
    )
    return replace(base, **changes)


def test_zero_reserve_is_self_consumption_and_a_price_buys_reserve() -> None:
    sc = solve_community_mpc(_problem(fixed=(0.0, 0.0)))
    fcr = solve_community_mpc(_problem())

    assert np.allclose(sc.reserve_kw, 0.0)
    assert np.all(fcr.reserve_kw > 1.0)
    assert np.all(fcr.reserve_kw <= 3 * 5.0 + 1e-6)
    assert fcr.objective_eur < sc.objective_eur
    assert np.allclose(fcr.shares.sum(axis=1), 1.0)


def test_activation_budget_never_raises_the_offer() -> None:
    nominal = solve_community_mpc(_problem())
    robust = solve_community_mpc(_problem(gamma_hours=1.0))

    assert np.all(robust.reserve_kw <= nominal.reserve_kw + 1e-6)
    assert robust.reserve_kw.sum() < nominal.reserve_kw.sum()


def test_low_energy_limits_the_offer_through_the_15_minute_rule() -> None:
    # 0.5 kWh above the floor at the start of the first block: r <= 0.5 * 0.95 / 0.25
    plan = solve_community_mpc(_problem(members=1, initial_kwh=np.array([1.5]),
                                        final_kwh_min=np.array([1.0])))

    assert plan.member_reserve_kw[0, 0] == pytest.approx(0.5 * 0.95 / 0.25, abs=1e-6)


def test_whole_step_offers_and_fixed_blocks() -> None:
    plan = solve_community_mpc(_problem(fixed=(2.0, np.nan), offer_step_kw=4.0))

    assert plan.reserve_kw[0] == pytest.approx(2.0)
    assert plan.reserve_kw[1] / 4.0 == pytest.approx(round(plan.reserve_kw[1] / 4.0), abs=1e-6)
    assert plan.reserve_kw[1] >= 4.0


def test_pv_surplus_of_one_member_is_shared_with_the_others() -> None:
    pv = np.zeros((STEPS, 2))
    pv[:, 0] = 3.0
    plan = solve_community_mpc(_problem(members=2, fixed=(0.0, 0.0), pv_kw=pv,
                                        load_kw=np.ones((STEPS, 2))))

    shared = np.minimum(plan.import_kw.sum(axis=1), plan.export_kw.sum(axis=1))
    assert np.allclose(plan.shared_kw, shared, atol=1e-6)
    assert plan.shared_kw.sum() > 0


def test_invalid_shapes_are_rejected() -> None:
    with pytest.raises(ValueError, match="pv"):
        solve_community_mpc(_problem(pv_kw=np.zeros((STEPS, 2))))
