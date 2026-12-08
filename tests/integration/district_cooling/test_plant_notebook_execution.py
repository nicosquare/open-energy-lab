"""Headless execution of the district-cooling plant walkthrough."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

pytestmark = pytest.mark.notebook

NOTEBOOK_PATH = Path("examples/district_cooling/plant_walkthrough.ipynb")


def test_plant_notebook_executes_and_is_committed_without_outputs(tmp_path: Path, monkeypatch) -> None:
    import nbclient
    import nbformat

    source_bytes = NOTEBOOK_PATH.read_bytes()
    notebook = nbformat.reads(source_bytes.decode("utf-8"), as_version=4)
    assert all(
        cell.get("execution_count") is None and cell.get("outputs", []) == []
        for cell in notebook.cells
        if cell.cell_type == "code"
    )
    check = nbformat.v4.new_code_cell(
        "assert storage.unmet_rt.sum() < baseline.unmet_rt.sum()\n"
        "assert dr['shifted_kwh'] > 0 and dr['sustained_hours'] >= 1\n"
        "assert len(replay_figure.axes) == 4\n"
        "assert (wet_bulb_by_day['humid'] > wet_bulb_by_day['dry']).all()"
    )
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
    assert NOTEBOOK_PATH.read_bytes() == source_bytes
