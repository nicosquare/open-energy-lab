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


def test_batteries_end_at_least_where_they_started_unless_told_otherwise() -> None:
    held = solve_community_mpc(_problem())
    released = solve_community_mpc(_problem(final_kwh_min=np.full(3, 1.0)))

    assert np.all(held.stored_kwh[-1] >= 5.0 - 1e-6)
    assert released.objective_eur <= held.objective_eur + 1e-9
    assert released.stored_kwh[-1].sum() < held.stored_kwh[-1].sum()


@pytest.mark.slow
def test_study_size_day_solves_quickly_without_simultaneous_flows() -> None:
    """50 members from 08:00 D-1 to 24:00 D: 160 steps, 4 fixed and 6 decided blocks."""

    rng = np.random.default_rng(1)
    steps, members = 160, 50
    capacity = rng.choice([5.0, 10.0, 15.0], members)
    hours = (8 + 0.25 * np.arange(steps)) % 24
    sun = np.clip(np.sin((hours - 6) / 12 * np.pi), 0, None)
    problem = CommunityMPCProblem(
        batteries=[replace(_battery(c, min(c / 2, 6.0))) for c in capacity],
        initial_kwh=0.5 * capacity,
        load_kw=rng.uniform(0.2, 1.2, (steps, members)),
        pv_kw=0.7 * np.outer(sun, rng.choice([3.0, 6.0, 9.0], members)),
        import_price_eur_per_kwh=np.full(steps, 0.1361),
        export_price_eur_per_kwh=np.full(steps, 0.011),
        shared_price_eur_per_kwh=np.full(steps, 0.0437),
        block_of_step=np.concatenate([np.repeat(np.arange(4), 16), np.repeat(np.arange(4, 10), 16)]),
        capacity_price_eur_per_mw=rng.uniform(5, 40, 10),
        fixed_reserve_kw=np.array([100.0] * 4 + [np.nan] * 6),
    )

    plan = solve_community_mpc(problem, threads=1)

    assert plan.solve_seconds < 60.0  # about 5 s on an idle node: a guard, not a benchmark
    assert np.all(plan.reserve_kw[4:] >= 0) and plan.reserve_kw[4:].sum() > 500
    # with positive prices and losses, charging and discharging at once never pays
    assert np.max(np.minimum(plan.charge_kw, plan.discharge_kw)) < 1e-6
    assert np.max(np.minimum(plan.import_kw, plan.export_kw)) < 1e-6


def test_a_fixed_offer_the_batteries_cannot_hold_is_reported_not_infeasible() -> None:
    # 0.5 kWh above the floor holds 0.5 * 0.95 / 0.25 = 1.9 kW for 15 min, not the 4 kW already sold
    plan = solve_community_mpc(_problem(members=1, initial_kwh=np.array([1.5]),
                                        final_kwh_min=np.array([1.0]), fixed=(4.0, 0.0)))

    assert plan.member_reserve_kw[0, 0] == pytest.approx(1.9, abs=1e-6)
    assert plan.unheld_kw == pytest.approx([4.0 - 1.9, 0.0], abs=1e-6)
    held = solve_community_mpc(_problem(fixed=(2.0, np.nan)))
    assert np.all(held.unheld_kw == 0.0) and held.reserve_kw[0] == pytest.approx(2.0)


def test_a_reserve_margin_sells_only_the_unmargined_share_of_what_is_held() -> None:
    # same 15-min limit as above: 1.9 kW held, of which (1 - 0.5) is sold
    plan = solve_community_mpc(_problem(members=1, initial_kwh=np.array([1.5]),
                                        final_kwh_min=np.array([1.0]),
                                        reserve_margin=np.array([0.5, 0.0])))

    assert plan.member_reserve_kw[0, 0] == pytest.approx(0.95, abs=1e-6)
    with pytest.raises(ValueError, match="reserve_margin"):
        solve_community_mpc(_problem(reserve_margin=np.array([1.0, 0.0])))


def test_fixed_shares_pin_each_members_part_of_a_fixed_offer() -> None:
    plan = solve_community_mpc(_problem(members=2, fixed=(2.0, np.nan),
                                        fixed_shares=np.array([[0.25, 0.75], [np.nan, np.nan]])))
    assert plan.member_reserve_kw[0] == pytest.approx([0.5, 1.5], abs=1e-6)
    assert plan.unheld_kw[0] == pytest.approx(0.0, abs=1e-6)

    # member 0 alone cannot hold 8 kW (5 kW battery): the shortfall is unheld, not moved to member 1
    short = solve_community_mpc(_problem(members=2, fixed=(8.0, np.nan),
                                         fixed_shares=np.array([[1.0, 0.0], [np.nan, np.nan]])))
    assert short.member_reserve_kw[0, 1] == pytest.approx(0.0, abs=1e-6)
    assert short.unheld_kw[0] > 2.0
    assert short.member_reserve_kw[0, 0] == pytest.approx(8.0 - short.unheld_kw[0], abs=1e-6)

    with pytest.raises(ValueError, match="fixed_shares"):  # shares on a block the planner decides
        solve_community_mpc(_problem(members=2, fixed_shares=np.array([[0.5, 0.5], [np.nan, np.nan]])))
