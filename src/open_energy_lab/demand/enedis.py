"""Enedis open-data datasets (data-fair API): fictitious residential load curves.

Enedis publishes GAN-generated household load curves per profile and kVA
band (e.g. RES1 ]3-6 kVA], dataset ``3ket93wc3f10d6z-rym-eyn6``), each a
zipped ``ID;horodate;valeur`` CSV of 30-min mean power in W, and a
characteristics table (``7qfw76boszg70pojeei4tvti``) with each curve's annual
kWh and ratios. Licence Ouverte 2.0.
"""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile

import pandas as pd

from open_energy_lab.market._http import open_bounded

ENEDIS_DATASETS_URL = "https://opendata.enedis.fr/data-fair/api/v1/datasets"
_MAX_BYTES = 512 * 1024 * 1024


def fetch_enedis_raw(
    dataset_id: str, *, transport: Callable[[str], bytes] | None = None
) -> bytes:
    """The dataset's original file, checked against the md5 Enedis publishes."""

    get = transport or _https_get
    metadata = json.loads(get(f"{ENEDIS_DATASETS_URL}/{dataset_id}"))
    body = get(f"{ENEDIS_DATASETS_URL}/{dataset_id}/raw")
    expected = metadata.get("originalFile", {}).get("md5")
    if expected is None or hashlib.md5(body, usedforsecurity=False).hexdigest() != expected:
        raise ValueError(f"Enedis dataset {dataset_id}: raw file does not match its md5")
    return body


def fetch_enedis_table_csv(
    dataset_id: str, *, max_rows: int = 10_000, transport: Callable[[str], bytes] | None = None
) -> bytes:
    """A small dataset as CSV in one request; refuses tables larger than ``max_rows``."""

    get = transport or _https_get
    count = json.loads(get(f"{ENEDIS_DATASETS_URL}/{dataset_id}"))["count"]
    if count > max_rows:
        raise ValueError(f"Enedis dataset {dataset_id} has {count} rows, above {max_rows}")
    return get(f"{ENEDIS_DATASETS_URL}/{dataset_id}/lines?size={max_rows}&format=csv")


def read_fictitious_curves(source: Path | str | bytes) -> pd.DataFrame:
    """Load curves in W: index local timestamps (UTC-aware), one column per curve ID."""

    data = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        (name,) = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        with archive.open(name) as handle:
            frame = pd.read_csv(handle, sep=";", encoding="windows-1252", dtype={"ID": str})
    frame["horodate"] = pd.to_datetime(frame["horodate"], utc=True)
    return frame.pivot(index="horodate", columns="ID", values="valeur").sort_index()


def _https_get(url: str) -> bytes:
    response = open_bounded(urllib.request.Request(url), timeout=600.0, max_bytes=_MAX_BYTES)
    if response.status != 200:
        raise RuntimeError(f"GET {url} returned HTTP {response.status}")
    return response.body


__all__ = ["fetch_enedis_raw", "fetch_enedis_table_csv", "read_fictitious_curves"]
