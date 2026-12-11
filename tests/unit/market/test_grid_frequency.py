"""Reader for the TransnetBW frequency zips of Zenodo record 5105820 (synthetic data only)."""

from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd

from open_energy_lab.market.grid_frequency import read_transnetbw_frequency, screen_frequency_days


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


def _days(start, n_days, tz="Europe/Paris"):
    first = pd.Timestamp(start, tz=tz)
    grid = pd.date_range(first, first + pd.DateOffset(days=n_days), freq="1s", inclusive="left")
    return pd.Series(50.0, index=grid.tz_convert("UTC"))


def _screen(series):
    return screen_frequency_days(series, max_gap_s=300, max_step_hz=0.1, timezone="Europe/Paris")


def test_screen_fills_short_gaps_and_drops_bad_days():
    s = _days("2021-03-01", 6)
    day = lambda i: s.index[0] + pd.Timedelta(days=i)  # no DST change in this week
    s[day(0) + pd.Timedelta(hours=1): day(0) + pd.Timedelta(hours=1, seconds=299)] = np.nan  # 300 s: filled
    s[day(0) + pd.Timedelta(hours=1, seconds=300)] = 50.03  # ramp end so the fill is checkable
    s[day(1) + pd.Timedelta(hours=1): day(1) + pd.Timedelta(hours=1, seconds=300)] = np.nan  # 301 s: dropped
    s[day(2) + pd.Timedelta(hours=5)] = 50.2  # one-second spike: dropped
    s[day(3): day(4) - pd.Timedelta(seconds=1)] = 50.0 - np.linspace(0, 0.26, 86400)  # slow real-like drop: kept
    s[day(4)] = np.nan  # gap touching midnight: dropped
    s = s[: -10]  # last day incomplete: dropped

    kept = _screen(s)

    assert sorted(str(d) for d in kept) == ["2021-03-01", "2021-03-04"]
    first = kept[pd.Timestamp("2021-03-01").date()]
    assert not first.isna().any()
    gap = first[day(0) + pd.Timedelta(hours=1): day(0) + pd.Timedelta(hours=1, seconds=299)]
    np.testing.assert_allclose(gap.to_numpy(), 50.0 + 0.03 * np.arange(1, 301) / 301)


def test_screen_keeps_a_23_hour_dst_day():
    kept = _screen(_days("2021-03-28", 1))

    (series,) = kept.values()
    assert len(series) == 23 * 3600
