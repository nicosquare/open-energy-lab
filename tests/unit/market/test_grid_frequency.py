"""Reader for the TransnetBW frequency zips of Zenodo record 5105820 (synthetic data only)."""

from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd

from open_energy_lab.market.grid_frequency import read_transnetbw_frequency


def _record_zip(path, rows):
    # Same nesting as 2021_cleansed.zip, with a Fingrid sibling to skip.
    csv = "".join(f"{t},{hz}\n" for t, hz in rows)
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as z:
        z.writestr("2021.csv", csv)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("2021_cleansed/Fingrid/2021.zip", b"not read")
        z.writestr("2021_cleansed/TransnetBW/2021.zip", inner.getvalue())


def test_autumn_dst_hour_maps_to_utc_and_gaps_become_nan(tmp_path):
    # 2021-10-31: local 02:00-03:00 occurs twice (CEST then CET).
    seconds = pd.date_range("2021-10-31 01:59:59", "2021-10-31 02:59:59", freq="1s").strftime("%Y-%m-%d %H:%M:%S")
    times = [*seconds, *seconds[1:], "2021-10-31 03:00:00"]
    rows = [(t, "50.010000") for t in times]
    rows[5] = (rows[5][0], "NaN")
    del rows[10]  # a dropped second
    path = tmp_path / "2021_cleansed.zip"
    _record_zip(path, rows)

    series = read_transnetbw_frequency(path)

    assert series.index[0] == pd.Timestamp("2021-10-30 23:59:59", tz="UTC")
    assert series.index[-1] == pd.Timestamp("2021-10-31 02:00:00", tz="UTC")
    assert len(series) == 2 * 3600 + 2 == len(times)
    assert (series.index.to_series().diff().dropna() == pd.Timedelta(seconds=1)).all()
    assert np.isnan(series.iloc[5]) and np.isnan(series.iloc[10])
    assert series.drop(series.index[[5, 10]]).eq(50.01).all()
