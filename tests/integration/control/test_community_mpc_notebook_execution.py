"""The community planner walkthrough runs offline on synthetic data."""

from __future__ import annotations

from pathlib import Path

import pytest


pytestmark = pytest.mark.notebook

NOTEBOOK_PATH = Path("examples/community_mpc/community_mpc_walkthrough.ipynb")


def test_walkthrough_executes_and_robust_offers_stay_below_nominal() -> None:
    nbformat = pytest.importorskip("nbformat", reason="notebook group is optional")
    nbclient = pytest.importorskip("nbclient", reason="notebook group is optional")
    notebook = nbformat.read(NOTEBOOK_PATH, as_version=4)
    notebook.cells.append(
        nbformat.v4.new_code_cell(
            "assert (offers['SC (R = 0)'] == 0).all()\n"
            "assert (offers['NOM (Γ = 0)'] > 30).all()\n"
            "assert (offers['ROB (Γ = 0.5 h)'] <= offers['NOM (Γ = 0)']).all()\n"
            "assert value.loc['objective (EUR)', 'NOM (Γ = 0)'] < value.loc['objective (EUR)', 'SC (R = 0)']\n"
            "assert np.allclose(shares.sum(axis=0), 1.0, atol=0.02)",
            id="test-assertions",
        )
    )
    nbclient.NotebookClient(notebook, timeout=300, kernel_name="python3").execute(
        cwd=str(Path.cwd())
    )
