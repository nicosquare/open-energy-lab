from __future__ import annotations

import numpy as np
import pytest

from open_energy_lab.district_cooling import (
    FEATURE_NAMES,
    SurrogateInputs,
    fit_surrogate,
    mpc,
    replay,
    surrogate_dataset,
    surrogate_policy,
)

from .test_controllers import HOURS, LOAD, TOU, make_plant

WINDOW = (HOURS >= 12) & (HOURS < 18)


def inputs(**kw) -> SurrogateInputs:
    return SurrogateInputs(LOAD, 1.0, TOU, HOURS, WINDOW, capacity_rth=200.0, **kw)


class Replayer:
    """A 'model' that returns the teacher's flows in order and keeps the features it was given."""

    def __init__(self, flows):
        self.flows, self.seen = list(flows), []

    def predict(self, x):
        self.seen.append(x[0].copy())
        return np.array([self.flows[len(self.seen) - 1]])


def test_online_features_match_the_training_rows() -> None:
    # a policy that replays the teacher's flows sees exactly the features of the training rows
    plant, period = make_plant(), np.where(np.arange(48) < 6, -1, 0)
    x_in = inputs(billing_period=period)
    teacher = replay(plant, LOAD[:24], 1.0, mpc(plant, LOAD, 1.0, TOU, horizon_h=12, demand_charge_per_kw=5.0,
                                                 billing_period=period), 50.0)
    features, flows = surrogate_dataset(teacher, x_in, 50.0)
    assert features.shape == (24, len(FEATURE_NAMES)) and np.allclose(flows, teacher.tank_rt)
    model = Replayer(flows)
    again = replay(plant, LOAD[:24], 1.0, surrogate_policy(model, x_in), 50.0)
    assert np.allclose(again.tank_rt, teacher.tank_rt)
    assert np.allclose(np.vstack(model.seen), features)
    # unbilled hours have no peak; the window peak starts at the first window hour
    names = list(FEATURE_NAMES)
    assert features[:7, names.index("peak_so_far_kw")].max() == 0.0
    assert features[12, names.index("window_peak_so_far_kw")] == 0.0 < features[13, names.index("window_peak_so_far_kw")]
    assert features[10, names.index("hours_to_window")] == 2 and features[12, names.index("in_window")] == 1.0


def test_a_fitted_tree_imitates_a_time_of_use_plan() -> None:
    pytest.importorskip("sklearn")
    plant = make_plant()
    teacher = replay(plant, LOAD, 1.0, mpc(plant, LOAD, 1.0, TOU, horizon_h=24), 0.0)
    features, flows = surrogate_dataset(teacher, inputs(), 0.0)
    model = fit_surrogate(features, flows, min_samples_leaf=2)
    learned = replay(plant, LOAD, 1.0, surrogate_policy(model, inputs()), 0.0)
    cost = lambda tr: float(TOU @ tr.total_kw)  # noqa: E731
    none = replay(plant, LOAD, 1.0, np.zeros(48), 0.0)
    # in-sample the tree fits the flows; closed loop it saves money (48 rows: a mechanics check, not a benchmark)
    assert np.corrcoef(model.predict(features), flows)[0, 1] > 0.95
    assert cost(none) - cost(learned) > 0.3 * (cost(none) - cost(teacher))


def test_billing_period_must_match_the_load() -> None:
    with pytest.raises(ValueError):
        inputs(billing_period=np.zeros(3))
