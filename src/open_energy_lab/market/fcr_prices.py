"""FCR capacity prices per product block from public sources.

Two sources:

* FCR Cooperation results on regelleistung.net: one xlsx per delivery day,
  one row per product (``NEGPOS_00_04`` ... or ``NEGPOS_00_24`` before
  July 2020) and one settlement price column per country, in EUR per MW for
  the whole product duration (ENTSO-E: "the same settlement price per MW and
  per duration of product delivery"). Country columns were named with ISO
  codes (``FR_...``) in 2020 and with full names (``FRANCE_...``) later;
  both are accepted. Reuse of the data is not licensed: callers keep it
  local.
* RTE ``balancing_capacity`` v5 ``procured_reserves`` (OAuth). Its record
  shape is taken from RTE's sandbox; the unit of ``price`` is not
  documented here and must be checked against the cooperation results
  before use.

Fetch functions return the source bytes so callers can store them; parse
functions turn bytes into :class:`FCRBlockPrice` or :class:`ProcuredReserve`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import io
import json
from types import MappingProxyType
from urllib.parse import urlencode
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from zoneinfo import ZoneInfo

from ._http import open_bounded
from .rte import (
    RTE_SOURCE_ORIGIN,
    RTEHTTPResponse,
    RTETransportError,
    RTETransportRequest,
    _obtain_oauth_session,
    _stdlib_transport,
)

FCR_COOPERATION_RESULTS_URL = (
    "https://www.regelleistung.net/apps/cpp-publisher/api/v1/download/tenders/resultsoverview"
)
RTE_PROCURED_RESERVES_PATH = "/open_api/balancing_capacity/v5/procured_reserves"
RTE_PROCURED_RESERVES_SANDBOX_PATH = "/open_api/balancing_capacity/v5/sandbox/procured_reserves"
FCR_PRODUCT_TIMEZONE = ZoneInfo("Europe/Paris")  # CET/CEST, shared by the cooperation
_MAX_BYTES = 10 * 1024 * 1024
_AREA_CODES = MappingProxyType(
    {
        "AUSTRIA": "AT",
        "BELGIUM": "BE",
        "CZECH_REPUBLIC": "CZ",
        "DENMARK": "DK",
        "FRANCE": "FR",
        "GERMANY": "DE",
        "NETHERLANDS": "NL",
        "SLOVENIA": "SI",
        "SWITZERLAND": "CH",
    }
)
_SHEET_NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


@dataclass(frozen=True, slots=True)
class FCRBlockPrice:
    """Settlement capacity price of one product block, in EUR per MW per block."""

    start: datetime
    end: datetime
    price_eur_per_mw: float


@dataclass(frozen=True, slots=True)
class ProcuredReserve:
    """One RTE procured-reserve value; ``price`` unit unconfirmed (see module doc)."""

    reserve_type: str
    direction: str
    start: datetime
    end: datetime
    volume_mw: float
    price: float


def fcr_cooperation_results_url(day: date) -> str:
    query = urlencode(
        {
            "date": day.isoformat(),
            "exportFormat": "xlsx",
            "market": "CAPACITY",
            "productTypes": "FCR",
        }
    )
    return f"{FCR_COOPERATION_RESULTS_URL}?{query}"


def fetch_fcr_cooperation_day(
    day: date, *, transport: Callable[[str], bytes] | None = None
) -> bytes:
    """Download the FCR Cooperation results workbook for one delivery day."""

    return (transport or _https_get)(fcr_cooperation_results_url(day))


def parse_fcr_cooperation_day(
    day: date, workbook: bytes, *, area: str = "FRANCE"
) -> tuple[FCRBlockPrice, ...]:
    """French (or ``area``) settlement price per product block of ``day``."""

    rows = _read_first_sheet(workbook)
    if not rows:
        raise ValueError(f"FCR results for {day} are empty")
    header, body = rows[0], rows[1:]
    code = _AREA_CODES.get(area, area)
    candidates = (
        f"{area}_SETTLEMENTCAPACITY_PRICE_[EUR/MW]",
        f"{code}_SETTLEMENTCAPACITY_PRICE_[EUR/MW]",
    )
    price_column = next((c for c in candidates if c in header), None)
    if price_column is None or "PRODUCTNAME" not in header:
        raise ValueError(f"FCR results for {day} have no {area} settlement price")
    price_index, product_index = header.index(price_column), header.index("PRODUCTNAME")
    prices: dict[str, set[float]] = {}
    for row in body:
        row = row + [None] * (len(header) - len(row))
        product, price = row[product_index], row[price_index]
        if product is not None:
            # a tender without results (e.g. a second tender of 2023-12-04) shows "-"
            prices.setdefault(str(product), set()).update(
                [price] if isinstance(price, float) else []
            )
    blocks = []
    for product, values in prices.items():
        if len(values) != 1:
            raise ValueError(
                f"FCR results for {day}: {len(values)} {area} prices for {product}"
            )
        start_hour, end_hour = (int(part) for part in product.split("_")[-2:])
        blocks.append(
            FCRBlockPrice(_local(day, start_hour), _local(day, end_hour), values.pop())
        )
    return tuple(sorted(blocks, key=lambda block: block.start))


def fetch_rte_procured_reserves(
    start: datetime,
    end: datetime,
    *,
    client_id: str,
    client_secret: str,
    sandbox: bool = False,
    transport: Callable[[RTETransportRequest], RTEHTTPResponse] | None = None,
) -> bytes:
    """Raw JSON of RTE procured reserves between two aware datetimes."""

    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise ValueError("start and end must be timezone-aware with start < end")
    selected = transport or _stdlib_transport
    session = _obtain_oauth_session(
        client_id=client_id, client_secret=client_secret, transport=selected
    )
    path = RTE_PROCURED_RESERVES_SANDBOX_PATH if sandbox else RTE_PROCURED_RESERVES_PATH
    query = "" if sandbox else "?" + urlencode(
        {"start_date": start.isoformat(), "end_date": end.isoformat()}
    )
    response = selected(
        RTETransportRequest(
            method="GET",
            url=f"{RTE_SOURCE_ORIGIN}{path}{query}",
            headers=MappingProxyType(
                {
                    "Authorization": f"Bearer {session.access_token}",
                    "Accept": "application/json",
                }
            ),
        )
    )
    if response.status != 200:
        raise RTETransportError(f"RTE procured_reserves returned HTTP {response.status}")
    return response.body


def parse_rte_procured_reserves(payload: bytes) -> tuple[ProcuredReserve, ...]:
    records = json.loads(payload)["procured_reserves"]
    return tuple(
        ProcuredReserve(
            reserve_type=record["type"],
            direction=value["direction"],
            start=datetime.fromisoformat(value["start_date"]),
            end=datetime.fromisoformat(value["end_date"]),
            volume_mw=float(value["value"]),
            price=float(value["price"]),
        )
        for record in records
        for value in record["values"]
    )


def _local(day: date, hour: int) -> datetime:
    return datetime.combine(day + timedelta(days=hour // 24), time(hour % 24), FCR_PRODUCT_TIMEZONE)


def _https_get(url: str) -> bytes:
    response = open_bounded(urllib.request.Request(url), timeout=120.0, max_bytes=_MAX_BYTES)
    if response.status != 200:
        raise RuntimeError(f"GET {url} returned HTTP {response.status}")
    return response.body


def _read_first_sheet(workbook: bytes) -> list[list[str | float | None]]:
    """Cell values of the first sheet; enough for the cooperation's plain exports."""

    with zipfile.ZipFile(io.BytesIO(workbook)) as archive:
        names = archive.namelist()
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = ["".join(si.itertext()) for si in root.findall("x:si", _SHEET_NS)]
        # shortcut: assumes the first sheet is sheet1.xml, true for these exports
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.iterfind(".//x:sheetData/x:row", _SHEET_NS):
        values: dict[int, str | float | None] = {}
        for cell in row.iterfind("x:c", _SHEET_NS):
            kind, text = cell.get("t", "n"), cell.findtext("x:v", None, _SHEET_NS)
            if kind == "inlineStr":
                value: str | float | None = "".join(cell.find("x:is", _SHEET_NS).itertext())
            elif kind == "s":
                value = shared[int(text)]
            elif kind == "str":
                value = text
            else:
                value = None if text is None else float(text)
            values[_column_index(cell.get("r", ""))] = value
        width = max(values, default=-1) + 1
        rows.append([values.get(i) for i in range(width)])
    return rows


def _column_index(reference: str) -> int:
    index = 0
    for char in reference:
        if not char.isalpha():
            break
        index = index * 26 + ord(char.upper()) - 64
    return index - 1


__all__ = [
    "FCRBlockPrice",
    "ProcuredReserve",
    "fcr_cooperation_results_url",
    "fetch_fcr_cooperation_day",
    "fetch_rte_procured_reserves",
    "parse_fcr_cooperation_day",
    "parse_rte_procured_reserves",
]
