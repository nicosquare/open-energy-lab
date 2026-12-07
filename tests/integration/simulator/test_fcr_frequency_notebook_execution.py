"""The frequency-response walkthrough runs offline on synthetic data."""

from __future__ import annotations

from pathlib import Path

import pytest


pytestmark = pytest.mark.notebook

NOTEBOOK_PATH = Path("examples/fcr_frequency_response/fcr_frequency_walkthrough.ipynb")


def test_walkthrough_executes_and_shows_a_failed_product() -> None:
    nbformat = pytest.importorskip("nbformat", reason="notebook group is optional")
    nbclient = pytest.importorskip("nbclient", reason="notebook group is optional")
    notebook = nbformat.read(NOTEBOOK_PATH, as_version=4)
    notebook.cells.append(
        nbformat.v4.new_code_cell(
            "assert table['non_delivery'].tolist() == [False, False, True, False, False, False]\n"
            "assert table['recovery_s'].notna().tolist() == [False, False, True, False, False, False]\n"
            "assert not table['recovery_censored'].any()",
            id="test-assertions",
        )
    )
    nbclient.NotebookClient(notebook, timeout=120, kernel_name="python3").execute(
        cwd=str(Path.cwd())
    )
