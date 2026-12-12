"""Measured grid frequency from the pre-processed TransnetBW record on Zenodo.

Kruse, Schaefer and Witthaut, "Pre-Processed Power Grid Frequency Time
Series" v3 (doi:10.5281/zenodo.5105820). Each ``<year>_cleansed.zip``
holds ``<year>_cleansed/TransnetBW/<year>.zip``, itself holding one CSV
without header: ``YYYY-MM-DD HH:MM:SS,<Hz>`` at 1 s, naive German local
time (CET/CEST), NaN for corrupt or missing readings. TransnetBW keeps the
copyright: callers keep the data local.
"""

from __future__ import annotations

from datetime import date
import io
from pathlib import Path
import zipfile

import numpy as np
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


def screen_frequency_days(
    series: pd.Series, *, max_gap_s: int, max_step_hz: float, timezone: str
) -> dict[date, pd.Series]:
    """Full local days of a 1 s series without a long gap or a jump, gaps filled.

    A day is dropped if it is incomplete, if a NaN run lasts more than
    ``max_gap_s`` seconds or touches the day's edge, or if consecutive
    readings differ by more than ``max_step_hz``. Shorter gaps are filled by
    linear interpolation.
    """

    midnight = series.index.tz_convert(timezone).normalize()
    kept = {}
    for start, day in series.groupby(midnight):
        length = int(((start + pd.DateOffset(days=1)) - start).total_seconds())  # 23 or 25 h on DST days
        values = day.to_numpy()
        if len(values) != length or day.index[0] != start:
            continue
        if np.nanmax(np.abs(np.diff(values)), initial=0.0) > max_step_hz:
            continue
        missing = np.isnan(values)
        if missing.any():
            edges = np.diff(np.concatenate([[0], missing.astype(np.int8), [0]]))
            run_starts, run_ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
            if missing[0] or missing[-1] or (run_ends - run_starts).max() > max_gap_s:
                continue
            day = day.interpolate(method="linear")
        kept[start.date()] = day
    return kept
