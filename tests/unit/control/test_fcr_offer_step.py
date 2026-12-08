"""Whole-step FCR offers in the 08:00 rolling bidder (RTE Regles SSY 4.H.3.2)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from open_energy_lab.control import build_rolling_fcr_experiment_profile
from open_energy_lab.control.fcr_rolling_backtest import RollingFCRValidationError
from open_energy_lab.control.robust_fcr_rolling import solve_robust_fcr_rolling_bid
from tests.fcr_rolling_case_utils import build_authored_rolling_problem

PROFILE = "script-14-restriction-rolling-0800-v1"


def test_offer_step_is_refused_outside_the_0800_profile() -> None:
    profile = build_rolling_fcr_experiment_profile("script-12-restriction-reset-midnight-v1")
    with pytest.raises(RollingFCRValidationError, match="08:00"):
        replace(profile, fcr_offer_step_kw=1000.0)
    with pytest.raises(RollingFCRValidationError, match="positive"):
        replace(build_rolling_fcr_experiment_profile(PROFILE), fcr_offer_step_kw=0.0)


def test_unset_step_keeps_the_profile_fingerprint() -> None:
    profile = build_rolling_fcr_experiment_profile(PROFILE)
    assert "fcr_offer_step_kw" not in profile.to_dict()
    assert replace(profile, fcr_offer_step_kw=3.0).profile_fingerprint != profile.profile_fingerprint


def test_current_blocks_are_whole_steps_and_fixed_blocks_are_untouched() -> None:
    pyo = pytest.importorskip("pyomo.environ")
    from pyomo.repn import generate_standard_repn

    from open_energy_lab.control._robust_fcr_formulation import assemble_rolling_0800_model

    problem = build_authored_rolling_problem(PROFILE)
    stepped = replace(problem, profile=replace(problem.profile, fcr_offer_step_kw=1000.0))
    model = assemble_rolling_0800_model(stepped, pyomo_environ=pyo).model

    assert tuple(model.n_offer) == tuple(range(1, 7))  # predecessor blocks -3..0 stay fixed
    assert all(var.is_integer() and var.lb == 0 for var in model.n_offer.values())
    for b, con in zip(range(1, 7), model.c_fcr_offer_step.values(), strict=True):
        repn = generate_standard_repn(con.body)
        coefficients = {v.name: c for v, c in zip(repn.linear_vars, repn.linear_coefs)}
        assert coefficients == {model.xr[b].name: 1.0, model.n_offer[b].name: -1000.0}
        assert con.lower == con.upper == 0.0
    assert not hasattr(assemble_rolling_0800_model(problem, pyomo_environ=pyo).model, "n_offer")
