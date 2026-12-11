"""Measured grid frequency from the pre-processed TransnetBW record on Zenodo.

Kruse, Schaefer and Witthaut, "Pre-Processed Power Grid Frequency Time
Series" v3 (doi:10.5281/zenodo.5105820). Each ``<year>_cleansed.zip``
holds ``<year>_cleansed/TransnetBW/<year>.zip``, itself holding one CSV
without header: ``YYYY-MM-DD HH:MM:SS,<Hz>`` at 1 s, naive German local
time (CET/CEST), NaN for corrupt or missing readings. TransnetBW keeps the
copyright: callers keep the data local.
"""

from __future__ import annotations

import io
from pathlib import Path
import zipfile

import pandas as pd


def read_transnetbw_frequency(path: str | Path) -> pd.Series:
    """Frequency in Hz on a full 1 s UTC grid; missing seconds become NaN."""

    with zipfile.ZipFile(path) as outer:
        inner_name = next(n for n in outer.namelist() if "/TransnetBW/" in n and n.endswith(".zip"))
        with zipfile.ZipFile(io.BytesIO(outer.read(inner_name))) as inner:
            (csv_name,) = inner.namelist()
            with inner.open(csv_name) as handle:
                frame = pd.read_csv(handle, header=None, names=["time", "hz"], dtype={"hz": float})
    local = pd.DatetimeIndex(pd.to_datetime(frame["time"], format="%Y-%m-%d %H:%M:%S"))
    # The autumn hour repeats in order, so its position tells CET from CEST.
    index = local.tz_localize("Europe/Berlin", ambiguous="infer").tz_convert("UTC")
    series = pd.Series(frame["hz"].to_numpy(), index=index, name="frequency_hz")
    if not series.index.is_unique or not series.index.is_monotonic_increasing:
        raise ValueError(f"{csv_name}: timestamps are not strictly increasing")
    grid = pd.date_range(series.index[0], series.index[-1], freq="1s")
    return series.reindex(grid)
