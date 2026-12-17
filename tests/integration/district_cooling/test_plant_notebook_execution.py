"""Headless execution of the district-cooling walkthroughs."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

pytestmark = pytest.mark.notebook

NOTEBOOK_PATH = Path("examples/district_cooling/plant_walkthrough.ipynb")
CONTROLLERS_PATH = Path("examples/district_cooling/controllers_walkthrough.ipynb")
MPC_PATH = Path("examples/district_cooling/mpc_walkthrough.ipynb")
SURROGATE_PATH = Path("examples/district_cooling/surrogate_walkthrough.ipynb")


def test_plant_notebook_executes_and_is_committed_without_outputs(tmp_path: Path, monkeypatch) -> None:
    _execute_with_checks(
        NOTEBOOK_PATH,
        "assert storage.unmet_rt.sum() < baseline.unmet_rt.sum()\n"
        "assert dr['shifted_kwh'] > 0 and dr['sustained_hours'] >= 1\n"
        "assert len(replay_figure.axes) == 4\n"
        "assert (wet_bulb_by_day['humid'] > wet_bulb_by_day['dry']).all()",
        tmp_path,
        monkeypatch,
    )


def test_controllers_notebook_executes_and_is_committed_without_outputs(tmp_path: Path, monkeypatch) -> None:
    _execute_with_checks(
        CONTROLLERS_PATH,
        "assert sweep.loc[1.0, 'tank value %'] < 0.05 < sweep.loc[1.6, 'tank value %']\n"
        "assert traces['MILP'].soc_rth[-1] >= S0 - 1e-6 and dr.cap_excess_kw.sum() < 1e-6\n"
        "assert kpis.loc['MILP', 'cost'] <= kpis.loc['MILP, no tank', 'cost']",
        tmp_path,
        monkeypatch,
    )



def test_mpc_notebook_executes_and_is_committed_without_outputs(tmp_path: Path, monkeypatch) -> None:
    _execute_with_checks(
        MPC_PATH,
        "assert 0.08 < errors[:, 23].std() < 0.12\n"
        "assert (table['gap to perfect (%)'].drop('perfect forecast') > -1.0).all()\n"
        "assert margins['excess over cap (kWh)'].iloc[-1] <= margins['excess over cap (kWh)'].iloc[0]\n"
        "assert exact_excess < 1.0\n"
        "assert demand_table.loc['MPC, charge 5', 'peak kW'] < demand_table.loc['MPC, charge 0', 'peak kW']\n"
        "assert scenario_mean.loc['scenario MPC, K=2', 'bill with charge'] < scenario_mean.loc['MPC', 'bill with charge']",
        tmp_path,
        monkeypatch,
    )

def test_surrogate_notebook_executes_and_is_committed_without_outputs(tmp_path: Path, monkeypatch) -> None:
    pytest.importorskip("sklearn")
    _execute_with_checks(
        SURROGATE_PATH,
        "assert features.shape[1] == len(FEATURE_NAMES)\n"
        "assert surrogate_table.loc['surrogate, 0% error', 'saving (%)'] > 0.5 * surrogate_table.loc['MPC, 0% error', 'saving (%)'] > 0"
        "\nassert event_features.shape[1] == len(FEATURE_NAMES) + len(EVENT_FEATURE_NAMES)"
        "\nassert event_table.loc['MPC, 0% error', 'missed hours'] == 0",
        tmp_path,
        monkeypatch,
    )


def _execute_with_checks(path: Path, checks: str, tmp_path: Path, monkeypatch) -> None:
    import nbclient
    import nbformat

    source_bytes = path.read_bytes()
    notebook = nbformat.reads(source_bytes.decode("utf-8"), as_version=4)
    assert all(
        cell.get("execution_count") is None and cell.get("outputs", []) == []
        for cell in notebook.cells
        if cell.cell_type == "code"
    )
    check = nbformat.v4.new_code_cell(checks)
    check["id"] = "test-result-markers"
    notebook.cells.append(check)

    kernel_dir = tmp_path / "kernels" / "oel-district-cooling"
    kernel_dir.mkdir(parents=True)
    (kernel_dir / "kernel.json").write_text(
        json.dumps({
            "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
            "display_name": "OEL district cooling test kernel",
            "language": "python",
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("JUPYTER_PATH", str(tmp_path))
    nbclient.NotebookClient(notebook, timeout=180, kernel_name="oel-district-cooling").execute(
        cwd=str(Path.cwd())
    )
    assert path.read_bytes() == source_bytes
