"""Per-member day-ahead planner for an energy community offering FCR.

One linear program over the community's members (EPITA FCR study, decisions
11, 12 and 14). Per member i and 15-min step t: charge ``c``, discharge
``d``, grid import ``m`` and export ``x`` (kW), stored energy ``E`` (kWh,
at step boundaries). Per member and product block b: reserve ``r[i,b]``;
the community offer is ``R[b] = sum_i r[i,b]`` and the shares are
``r[i,b] / R[b]``.

Constraints (dt = 0.25 h, T_min = 0.25 h, Gamma in hours):

* balance: load - pv + c - d = m - x
* energy: E[t+1] = E[t] + dt (eta_c c - d / eta_d), E within the SOC limits
* power headroom both ways: d - c + r <= P_dis, c - d + r <= P_ch
* energy headroom at both ends of each step, with the cumulative-activation
  budget (decision 11): E - E_min >= (T_min r + min(Gamma, tau) rmax) / eta_d
  and E_max - E >= eta_c (T_min r + min(Gamma, tau) rmax), where tau is the
  time since the start of the horizon and rmax[i,b] >= r[i,b'] for b' <= b.
  Gamma = 0 is the deterministic plan with RTE's 15-min energy rule only.
* community netting (decision 12): shared s <= sum m, s <= sum x.
* blocks with a fixed offer (already accepted, or R = 0 for self-consumption
  only) take that value, sum_i r[i,b] + u[b] = R[b]: ``u >= 0`` is the part the
  batteries can no longer hold (after forecast errors moved the stored energy),
  penalised per kW so the plan holds all it can; the others are decided, optionally in whole
  ``offer_step_kw`` steps (integer variables).
* reserve margin delta[b] in [0, 1): the batteries keep headroom for the held
  capacity r / (1 - delta) and sell r, so every r term above (and rmax >= r)
  is scaled by 1 / (1 - delta) (fixed-margin policies of the study).
* fixed shares w[b, i] (optional, fixed blocks only): each member holds its share
  of what the community holds, r[i,b] = w[b,i] (R[b] - u[b]), for blocks whose
  split is already in force (a running block on an intraday re-plan).

Objective (EUR, minimised): import price (sum m - s) + shared price s -
export price (sum x - s) - capacity price R / 1000 over decided blocks +
penalty u over fixed blocks.
The plan assumes zero net activation; delivery is replayed elsewhere.

The model is assembled as sparse arrays and passed to HiGHS directly.
Primal simplex is the default: 50 members over 40 h solved in about 6 s on
one thread of an idle host (about 30 s under heavy load), against about 50 s
with HiGHS's default dual simplex. With ``offer_step_kw`` the problem is a
MIP and took about 3 min for 50 members.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import math
import time

import numpy as np

from open_energy_lab.simulator.scenario import BatteryComponent

STEP_HOURS = 0.25
MINIMUM_HOLD_HOURS = 0.25  # RTE: limited-energy units hold full activation 15 min


@dataclass(frozen=True, slots=True)
class CommunityMPCProblem:
    """Inputs; arrays are (steps, members) or (steps,) or (blocks,)."""

    batteries: Sequence[BatteryComponent]
    initial_kwh: np.ndarray
    load_kw: np.ndarray
    pv_kw: np.ndarray
    import_price_eur_per_kwh: np.ndarray
    export_price_eur_per_kwh: np.ndarray
    shared_price_eur_per_kwh: np.ndarray
    block_of_step: np.ndarray
    capacity_price_eur_per_mw: np.ndarray
    fixed_reserve_kw: np.ndarray  # nan = decided by the planner
    gamma_hours: float = 0.0
    offer_step_kw: float | None = None
    final_kwh_min: np.ndarray | None = None  # default: the initial energy
    # EUR per kW of a fixed offer not held; above any capacity price (EUR/MW / 1000) or energy value
    unheld_penalty_eur_per_kw: float = 100.0
    reserve_margin: np.ndarray | None = None  # (blocks,) share of held capacity not sold; default 0
    fixed_shares: np.ndarray | None = None  # (blocks, members); nan rows are free; fixed blocks only


@dataclass(frozen=True, slots=True)
class CommunityMPCPlan:
    reserve_kw: np.ndarray  # (blocks,)
    member_reserve_kw: np.ndarray  # (blocks, members)
    unheld_kw: np.ndarray  # (blocks,): fixed offer minus reserve_kw; zero for decided blocks
    charge_kw: np.ndarray  # (steps, members)
    discharge_kw: np.ndarray
    import_kw: np.ndarray
    export_kw: np.ndarray
    stored_kwh: np.ndarray  # (steps + 1, members)
    shared_kw: np.ndarray  # (steps,)
    objective_eur: float
    solve_seconds: float

    @property
    def shares(self) -> np.ndarray:
        """r[i,b] / R[b]; zero where the block has no reserve."""
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.nan_to_num(self.member_reserve_kw / self.reserve_kw[:, None])


def _validated(problem: CommunityMPCProblem) -> dict[str, np.ndarray]:
    n = len(problem.batteries)
    load = np.asarray(problem.load_kw, dtype=float)
    if n == 0 or load.ndim != 2 or load.shape[1] != n:
        raise ValueError("load_kw must be (steps, members) with at least one member")
    steps = load.shape[0]
    arrays = {
        "load": load,
        "pv": np.asarray(problem.pv_kw, dtype=float),
        "initial": np.asarray(problem.initial_kwh, dtype=float),
        "import": np.asarray(problem.import_price_eur_per_kwh, dtype=float),
        "export": np.asarray(problem.export_price_eur_per_kwh, dtype=float),
        "shared": np.asarray(problem.shared_price_eur_per_kwh, dtype=float),
        "block": np.asarray(problem.block_of_step, dtype=int),
        "price": np.asarray(problem.capacity_price_eur_per_mw, dtype=float),
        "fixed": np.asarray(problem.fixed_reserve_kw, dtype=float),
    }
    margin = problem.reserve_margin
    arrays["margin"] = np.zeros(arrays["price"].shape) if margin is None else np.asarray(margin, dtype=float)
    shares = problem.fixed_shares
    arrays["shares"] = np.full((arrays["price"].shape[0], n), np.nan) if shares is None else np.asarray(shares, dtype=float)
    final = problem.final_kwh_min
    arrays["final"] = arrays["initial"] if final is None else np.asarray(final, dtype=float)
    expected = {"pv": (steps, n), "initial": (n,), "final": (n,), "import": (steps,),
                "export": (steps,), "shared": (steps,), "block": (steps,)}
    for name, shape in expected.items():
        if arrays[name].shape != shape:
            raise ValueError(f"{name} must have shape {shape}, got {arrays[name].shape}")
    blocks = arrays["price"].shape
    if arrays["fixed"].shape != blocks or arrays["block"].min() < 0 or arrays["block"].max() >= blocks[0]:
        raise ValueError("block_of_step must index capacity_price and fixed_reserve_kw")
    if arrays["margin"].shape != blocks or not np.all((arrays["margin"] >= 0) & (arrays["margin"] < 1)):
        raise ValueError("reserve_margin must be (blocks,) in [0, 1)")
    w = arrays["shares"]
    pinned = ~np.isnan(w).all(axis=1) if w.shape == (blocks[0], n) else None
    if (pinned is None or np.isnan(w[pinned]).any() or np.any(w[pinned] < 0)
            or not np.allclose(w[pinned].sum(axis=1), 1.0) or np.isnan(arrays["fixed"][pinned]).any()):
        raise ValueError("fixed_shares must be (blocks, members): nan rows, or shares >= 0 summing to 1 "
                         "on fixed blocks")
    finite = [v for k, v in arrays.items() if k not in ("fixed", "shares")]
    if not all(np.isfinite(v).all() for v in finite):
        raise ValueError("inputs must be finite (fixed_reserve_kw and fixed_shares may hold nan)")
    if not math.isfinite(problem.gamma_hours) or problem.gamma_hours < 0:
        raise ValueError("gamma_hours must be finite and non-negative")
    if not math.isfinite(problem.unheld_penalty_eur_per_kw) or problem.unheld_penalty_eur_per_kw <= 0:
        raise ValueError("unheld_penalty_eur_per_kw must be finite and positive")
    if problem.offer_step_kw is not None and not problem.offer_step_kw > 0:
        raise ValueError("offer_step_kw must be positive")
    return arrays


class _Rows:
    """Sparse rows lo <= A x <= hi, collected as COO triplets."""

    def __init__(self) -> None:
        self.count, self.lo, self.hi, self.r, self.c, self.v = 0, [], [], [], [], []

    def add(self, lo, hi, *terms) -> None:
        lo = np.atleast_1d(np.asarray(lo, dtype=float))
        rows = self.count + np.arange(lo.size)
        self.lo.append(lo)
        self.hi.append(np.broadcast_to(np.asarray(hi, dtype=float), lo.shape))
        for columns, values in terms:
            columns = np.asarray(columns)
            values = np.broadcast_to(np.asarray(values, dtype=float), columns.shape).ravel()
            columns = columns.ravel()
            # a term with k columns per row (row-major) adds k entries to each row
            self.r.append(np.repeat(rows, columns.size // lo.size))
            self.c.append(columns)
            self.v.append(values)
        self.count += lo.size


def solve_community_mpc(
    problem: CommunityMPCProblem,
    *,
    threads: int = 1,
    time_limit_s: float = 300.0,
    highs_options: Mapping[str, object] | None = None,
) -> CommunityMPCPlan:
    """Build the LP (MIP with ``offer_step_kw``) as sparse arrays and solve it with HiGHS."""

    import highspy

    a = _validated(problem)
    steps, members = a["load"].shape
    blocks = a["price"].shape[0]
    bat = problem.batteries
    eta_c = np.array([b.charge_efficiency for b in bat])
    eta_d = np.array([b.discharge_efficiency for b in bat])
    p_ch = np.array([b.max_charge_kw for b in bat])
    p_dis = np.array([b.max_discharge_kw for b in bat])
    e_min = np.array([b.min_soc * b.capacity_kwh for b in bat])
    e_max = np.array([b.max_soc * b.capacity_kwh for b in bat])
    decided = np.flatnonzero(np.isnan(a["fixed"]))
    fixed = np.flatnonzero(~np.isnan(a["fixed"]))
    integer = problem.offer_step_kw is not None and decided.size > 0

    # column layout: (steps, members) grids, then s, E, r, rmax, integer counts
    size = {"c": steps * members, "d": steps * members, "imp": steps * members,
            "exp": steps * members, "s": steps, "E": (steps + 1) * members,
            "r": blocks * members, "rmax": blocks * members, "u": fixed.size, "n": decided.size if integer else 0}
    offset = dict(zip(size, np.cumsum([0, *size.values()])[:-1]))
    n_cols = sum(size.values())

    def col(name: str, shape: tuple[int, ...]) -> np.ndarray:
        return offset[name] + np.arange(int(np.prod(shape))).reshape(shape)

    c, d, imp, exp = (col(k, (steps, members)) for k in ("c", "d", "imp", "exp"))
    s_col, E = col("s", (steps,)), col("E", (steps + 1, members))
    r, rmax = col("r", (blocks, members)), col("rmax", (blocks, members))
    r_t = r[a["block"]]  # reserve column of each step's block, (steps, members)
    rmax_t = rmax[a["block"]]
    held = 1.0 / (1.0 - a["margin"])  # held capacity per kW sold, (blocks,)
    held_t = np.broadcast_to(held[a["block"]][:, None], (steps, members))

    rows = _Rows()
    rows.add((a["pv"] - a["load"]).ravel(), (a["pv"] - a["load"]).ravel(),
             (c, 1.0), (d, -1.0), (imp, -1.0), (exp, 1.0))
    dyn = np.zeros(steps * members)
    rows.add(dyn, dyn, (E[1:], 1.0), (E[:-1], -1.0),
             (c, np.broadcast_to(-STEP_HOURS * eta_c, (steps, members))),
             (d, np.broadcast_to(STEP_HOURS / eta_d, (steps, members))))
    rows.add(a["initial"], a["initial"], (E[0], 1.0))
    rows.add(np.minimum(a["final"], e_max), np.inf, (E[-1], 1.0))
    grid = (steps, members)
    rows.add(np.full(steps * members, -np.inf), np.broadcast_to(p_dis, grid).ravel(),
             (d, 1.0), (c, -1.0), (r_t, held_t))
    rows.add(np.full(steps * members, -np.inf), np.broadcast_to(p_ch, grid).ravel(),
             (c, 1.0), (d, -1.0), (r_t, held_t))
    budget = np.minimum(problem.gamma_hours, (np.arange(steps) + 1) * STEP_HOURS)[:, None]
    # Energy at the start of every step, and at its end where the next step is in
    # another block (or there is none); elsewhere the next start row is as strict.
    last = np.append(a["block"][1:] != a["block"][:-1], True)
    for edge, at in ((E[:-1], slice(None)), (E[1:], last)):
        k = edge[at].shape[0]
        rows.add(np.broadcast_to(e_min, (k, members)).ravel(), np.inf, (edge[at], 1.0),
                 (r_t[at], -MINIMUM_HOLD_HOURS * held_t[at] / eta_d),
                 (rmax_t[at], -budget[at] / eta_d))
        rows.add(np.full(k * members, -np.inf), np.broadcast_to(e_max, (k, members)).ravel(),
                 (edge[at], 1.0), (r_t[at], MINIMUM_HOLD_HOURS * held_t[at] * eta_c),
                 (rmax_t[at], budget[at] * eta_c))
    rows.add(np.zeros(blocks * members), np.inf, (rmax, 1.0), (r, -np.broadcast_to(held[:, None], r.shape)))
    if blocks > 1:
        rows.add(np.zeros((blocks - 1) * members), np.inf, (rmax[1:], 1.0), (rmax[:-1], -1.0))
    for grid_col in (imp, exp):  # shared <= community import and export
        rows.add(np.full(steps, -np.inf), np.zeros(steps), (s_col, 1.0), (grid_col, -1.0))
    u = col("u", (fixed.size,))
    split = ~np.isnan(a["shares"][fixed]).all(axis=1)  # fixed blocks whose member split is set
    if (~split).any():
        rows.add(a["fixed"][fixed[~split]], a["fixed"][fixed[~split]], (r[fixed[~split]], 1.0), (u[~split], 1.0))
    if split.any():
        w = a["shares"][fixed[split]]
        rhs = (w * a["fixed"][fixed[split], None]).ravel()
        rows.add(rhs, rhs, (r[fixed[split]], 1.0), (np.broadcast_to(u[split, None], w.shape), w))
    if integer:
        zeros = np.zeros(decided.size)
        rows.add(zeros, zeros, (r[decided], 1.0),
                 (col("n", (decided.size,)), -float(problem.offer_step_kw)))

    cost = np.zeros(n_cols)
    cost[imp] = STEP_HOURS * a["import"][:, None]
    cost[exp] = -STEP_HOURS * a["export"][:, None]
    cost[s_col] = STEP_HOURS * (a["shared"] - a["import"] + a["export"])
    cost[r[decided]] = -a["price"][decided, None] / 1000.0
    cost[u] = problem.unheld_penalty_eur_per_kw
    lower, upper = np.zeros(n_cols), np.full(n_cols, np.inf)
    lower[E], upper[E] = np.broadcast_to(e_min, E.shape), np.broadcast_to(e_max, E.shape)

    row_index = np.concatenate(rows.r)
    col_index = np.concatenate(rows.c)
    order = np.lexsort((row_index, col_index))
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = n_cols, rows.count
    lp.col_cost_, lp.col_lower_, lp.col_upper_ = cost, lower, upper
    lp.row_lower_, lp.row_upper_ = np.concatenate(rows.lo), np.concatenate(rows.hi)
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = np.searchsorted(col_index[order], np.arange(n_cols + 1))
    lp.a_matrix_.index_ = row_index[order]
    lp.a_matrix_.value_ = np.concatenate(rows.v)[order]
    if integer:
        kinds = [highspy.HighsVarType.kContinuous] * n_cols
        for j in col("n", (decided.size,)):
            kinds[j] = highspy.HighsVarType.kInteger
        lp.integrality_ = kinds

    highs = highspy.Highs()
    # primal simplex: ~6 s for 50 members over 40 h, against ~50 s for HiGHS's default dual
    options = {"output_flag": False, "threads": threads, "time_limit": float(time_limit_s),
               "solver": "simplex", "simplex_strategy": 4, **(highs_options or {})}
    for name, value in options.items():
        highs.setOptionValue(name, value)
    highs.passModel(lp)
    started = time.perf_counter()
    highs.run()
    seconds = time.perf_counter() - started
    status = highs.getModelStatus()
    if status != highspy.HighsModelStatus.kOptimal:
        raise RuntimeError(f"community planner: HiGHS ended with {highs.modelStatusToString(status)}")
    x = np.asarray(highs.getSolution().col_value)
    member_reserve = np.maximum(x[r], 0.0)  # solver tolerance can leave -1e-9; shares must be >= 0
    unheld = np.zeros(blocks)
    unheld[fixed] = x[u]
    return CommunityMPCPlan(
        reserve_kw=member_reserve.sum(axis=1),
        member_reserve_kw=member_reserve,
        unheld_kw=unheld,
        charge_kw=x[c],
        discharge_kw=x[d],
        import_kw=x[imp],
        export_kw=x[exp],
        stored_kwh=x[E],
        shared_kw=x[s_col],
        objective_eur=float(highs.getInfo().objective_function_value),
        solve_seconds=seconds,
    )


__all__ = ["CommunityMPCPlan", "CommunityMPCProblem", "solve_community_mpc"]
