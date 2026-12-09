from datetime import UTC, date, datetime
import io
import json
import zipfile
from zoneinfo import ZoneInfo

import pytest

from open_energy_lab.market.fcr_prices import (
    fetch_rte_procured_reserves,
    parse_fcr_cooperation_day,
    parse_rte_procured_reserves,
)
from open_energy_lab.market.rte import RTEHTTPResponse, RTETransportError

PARIS = ZoneInfo("Europe/Paris")


def _workbook(rows: list[list[object]]) -> bytes:
    """Minimal xlsx shaped like the cooperation export (inline strings, numbers)."""

    def cell(column: int, row: int, value: object) -> str:
        ref = f"{chr(65 + column)}{row}"
        if isinstance(value, str):
            return f'<c r="{ref}" t="inlineStr"><is><t>{value}</t></is></c>'
        return f'<c r="{ref}" t="n"><v>{value}</v></c>'

    body = "".join(
        f'<row r="{r}">' + "".join(cell(c, r, v) for c, v in enumerate(row)) + "</row>"
        for r, row in enumerate(rows, 1)
    )
    sheet = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{body}</sheetData></worksheet>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    return buffer.getvalue()


@pytest.mark.parametrize("column", ["FRANCE", "FR"])
def test_french_block_prices_with_either_column_spelling(column: str) -> None:
    workbook = _workbook(
        [
            ["PRODUCTNAME", "GERMANY_SETTLEMENTCAPACITY_PRICE_[EUR/MW]",
             f"{column}_SETTLEMENTCAPACITY_PRICE_[EUR/MW]"],
            ["NEGPOS_04_08", 9.0, 2.5],
            ["NEGPOS_00_04", 9.0, 1.5],
        ]
    )

    blocks = parse_fcr_cooperation_day(date(2024, 6, 1), workbook)

    assert [b.price_eur_per_mw for b in blocks] == [1.5, 2.5]
    assert blocks[0].start == datetime(2024, 6, 1, 0, tzinfo=PARIS)
    assert blocks[1].end == datetime(2024, 6, 1, 8, tzinfo=PARIS)


def test_block_ending_at_24_ends_at_next_local_midnight_across_dst() -> None:
    workbook = _workbook([["PRODUCTNAME", "FRANCE_SETTLEMENTCAPACITY_PRICE_[EUR/MW]"],
                          ["NEGPOS_00_24", 7.0]])

    (block,) = parse_fcr_cooperation_day(date(2024, 10, 27), workbook)

    assert block.end == datetime(2024, 10, 28, tzinfo=PARIS)
    # same-zone subtraction is wall-clock in Python, so compare in UTC
    assert (block.end.astimezone(UTC) - block.start.astimezone(UTC)).total_seconds() == 25 * 3600


def test_a_tender_without_results_is_skipped_but_conflicting_prices_are_not() -> None:
    header = ["PRODUCTNAME", "FRANCE_SETTLEMENTCAPACITY_PRICE_[EUR/MW]"]
    empty_second_tender = _workbook([header, ["NEGPOS_00_04", 28.2], ["NEGPOS_00_04", "-"]])
    two_prices = _workbook([header, ["NEGPOS_00_04", 28.2], ["NEGPOS_00_04", 30.0]])

    (block,) = parse_fcr_cooperation_day(date(2023, 12, 4), empty_second_tender)

    assert block.price_eur_per_mw == 28.2
    with pytest.raises(ValueError, match="2 FRANCE prices"):
        parse_fcr_cooperation_day(date(2023, 12, 4), two_prices)


def test_missing_area_or_price_is_an_error() -> None:
    no_france = _workbook([["PRODUCTNAME", "GERMANY_SETTLEMENTCAPACITY_PRICE_[EUR/MW]"],
                           ["NEGPOS_00_04", 1.0]])
    blank_price = _workbook([["PRODUCTNAME", "FRANCE_SETTLEMENTCAPACITY_PRICE_[EUR/MW]"],
                             ["NEGPOS_00_04"]])

    with pytest.raises(ValueError, match="FRANCE"):
        parse_fcr_cooperation_day(date(2024, 6, 1), no_france)
    with pytest.raises(ValueError, match="0 FRANCE prices for NEGPOS_00_04"):
        parse_fcr_cooperation_day(date(2024, 6, 1), blank_price)


SANDBOX_SHAPED = {
    "procured_reserves": [
        {
            "type": "FCR",
            "values": [
                {"start_date": "2024-06-01T00:00:00+02:00", "end_date": "2024-06-01T00:30:00+02:00",
                 "direction": "UP_DOWN", "value": 500, "price": 3.0,
                 "updated_date": "2024-05-31T09:00:00+02:00"},
            ],
        }
    ]
}


def test_rte_procured_reserves_request_and_parse() -> None:
    seen = []

    def transport(request):
        seen.append(request)
        if request.method == "POST":
            return RTEHTTPResponse(200, "application/json", b'{"access_token": "tok"}')
        return RTEHTTPResponse(200, "application/json", json.dumps(SANDBOX_SHAPED).encode())

    payload = fetch_rte_procured_reserves(
        datetime(2024, 6, 1, tzinfo=PARIS), datetime(2024, 6, 2, tzinfo=PARIS),
        client_id="id", client_secret="secret", transport=transport,
    )
    (reserve,) = parse_rte_procured_reserves(payload)

    assert "/balancing_capacity/v5/procured_reserves?start_date=2024-06-01T00" in seen[1].url
    assert seen[1].headers["Authorization"] == "Bearer tok"
    assert (reserve.reserve_type, reserve.volume_mw, reserve.price) == ("FCR", 500.0, 3.0)


def test_rte_procured_reserves_error_status_raises_without_secrets() -> None:
    def transport(request):
        if request.method == "POST":
            return RTEHTTPResponse(200, "application/json", b'{"access_token": "tok"}')
        return RTEHTTPResponse(503, "text/plain", b"")

    with pytest.raises(RTETransportError, match="503") as error:
        fetch_rte_procured_reserves(
            datetime(2024, 6, 1, tzinfo=PARIS), datetime(2024, 6, 2, tzinfo=PARIS),
            client_id="id", client_secret="secret", transport=transport,
        )
    assert "secret" not in str(error.value) and "tok" not in str(error.value)
