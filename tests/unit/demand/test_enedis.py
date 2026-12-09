import hashlib
import io
import json
import zipfile

import pandas as pd
import pytest

from open_energy_lab.demand.enedis import (
    fetch_enedis_raw,
    fetch_enedis_table_csv,
    read_fictitious_curves,
)


def _zipped_curves() -> bytes:
    text = (
        "ID;horodate;valeur\n"
        "11;2023-11-01 00:00:00+01:00;700.0\n"
        "11;2023-11-01 00:30:00+01:00;800.0\n"
        "22;2023-11-01 00:00:00+01:00;100.0\n"
        "22;2023-11-01 00:30:00+01:00;200.0\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("RES1-3-6.csv", text.encode("windows-1252"))
    return buffer.getvalue()


def _source(files: dict[str, bytes]):
    def transport(url: str) -> bytes:
        return files[url.rsplit("/datasets/", 1)[1]]

    return transport


def test_raw_file_is_md5_checked_and_curves_pivot_by_id() -> None:
    body = _zipped_curves()
    good = {"ds": json.dumps({"originalFile": {"md5": hashlib.md5(body).hexdigest()}}).encode(),
            "ds/raw": body}

    curves = read_fictitious_curves(fetch_enedis_raw("ds", transport=_source(good)))

    assert list(curves.columns) == ["11", "22"]
    assert curves.index[0] == pd.Timestamp("2023-10-31 23:00", tz="UTC")
    assert curves["11"].sum() * 0.5 / 1000 == pytest.approx(0.75)

    bad = dict(good, ds=json.dumps({"originalFile": {"md5": "0" * 32}}).encode())
    with pytest.raises(ValueError, match="md5"):
        fetch_enedis_raw("ds", transport=_source(bad))


def test_table_csv_refuses_tables_above_the_row_limit() -> None:
    files = {"t": json.dumps({"count": 5}).encode(), "t/lines?size=10&format=csv": b"a\n1\n"}

    assert fetch_enedis_table_csv("t", max_rows=10, transport=_source(files)) == b"a\n1\n"
    with pytest.raises(ValueError, match="5 rows"):
        fetch_enedis_table_csv("t", max_rows=4, transport=_source(files))
