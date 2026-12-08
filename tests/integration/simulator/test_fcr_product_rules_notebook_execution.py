"""The French product rules walkthrough runs offline on synthetic data."""

from __future__ import annotations

from pathlib import Path

import pytest


pytestmark = pytest.mark.notebook

NOTEBOOK_PATH = Path("examples/fcr_product_rules/fcr_product_rules_walkthrough.ipynb")


def test_walkthrough_executes_and_flags_only_the_depleted_community() -> None:
    nbformat = pytest.importorskip("nbformat", reason="notebook group is optional")
    nbclient = pytest.importorskip("nbclient", reason="notebook group is optional")
    notebook = nbformat.read(NOTEBOOK_PATH, as_version=4)
    notebook.cells.append(
        nbformat.v4.new_code_cell(
            "assert offers.tolist() == [0.0] * 5 + [1000.0] * 6 + [2000.0]\n"
            "assert table.loc['community', 'deviation'].tolist() == [False] * 4 + [True] * 3\n"
            "assert not table.loc['virtual battery', 'deviation'].any()\n"
            "assert sensitivity.loc['F4 1 08:59'].max() < 25\n"
            "assert sensitivity.loc['F2 2 00:00', 'q = 0% R'] > 25 > sensitivity.loc['F2 2 00:00', 'q = 1% R']",
            id="test-assertions",
        )
    )
    nbclient.NotebookClient(notebook, timeout=300, kernel_name="python3").execute(
        cwd=str(Path.cwd())
    )
