"""The energy-community walkthrough runs offline on synthetic data."""

from __future__ import annotations

from pathlib import Path

import pytest


pytestmark = pytest.mark.notebook

NOTEBOOK_PATH = Path("examples/fcr_community/fcr_community_walkthrough.ipynb")


def test_walkthrough_executes_and_shows_the_fixed_share_cost() -> None:
    nbformat = pytest.importorskip("nbformat", reason="notebook group is optional")
    nbclient = pytest.importorskip("nbclient", reason="notebook group is optional")
    notebook = nbformat.read(NOTEBOOK_PATH, as_version=4)
    notebook.cells.append(
        nbformat.v4.new_code_cell(
            "assert k_needed == 5\n"
            "assert table[('community', 'non_delivery')].tolist() == [False, False, True, False, False, False]\n"
            "assert not table[('virtual battery', 'non_delivery')].any()",
            id="test-assertions",
        )
    )
    nbclient.NotebookClient(notebook, timeout=300, kernel_name="python3").execute(
        cwd=str(Path.cwd())
    )
