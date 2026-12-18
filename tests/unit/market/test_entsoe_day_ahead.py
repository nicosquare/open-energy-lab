"""A44-only hourly day-ahead fetch over several delivery days."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from open_energy_lab.market.entsoe import (
    EntsoeCoverageError,
    fetch_entsoe_day_ahead_prices,
)
from tests.unit.market.test_entsoe_transport import (
    SENTINEL_TOKEN,
    ScriptedTransport,
    _request,
    _response,
)

START = datetime(2022, 8, 18, 22, tzinfo=UTC)  # 19 Aug 00:00 in Paris


def _series(mrid: str, start: datetime, prices: list[float]) -> str:
    end = start + timedelta(hours=len(prices))
    points = "".join(
        f"<Point><position>{i}</position><price.amount>{p}</price.amount></Point>"
        for i, p in enumerate(prices, start=1)
    )
    return f"""
  <TimeSeries>
    <mRID>{mrid}</mRID>
    <businessType>A62</businessType>
    <in_Domain.mRID codingScheme="A01">10YFR-RTE------C</in_Domain.mRID>
    <out_Domain.mRID codingScheme="A01">10YFR-RTE------C</out_Domain.mRID>
    <currency_Unit.name>EUR</currency_Unit.name>
    <price_Measure_Unit.name>MWH</price_Measure_Unit.name>
    <curveType>A01</curveType>
    <Period>
      <timeInterval><start>{start:%Y-%m-%dT%H:%MZ}</start><end>{end:%Y-%m-%dT%H:%MZ}</end></timeInterval>
      <resolution>PT60M</resolution>{points}
    </Period>
  </TimeSeries>"""


def _document(days: list[list[float]]) -> bytes:
    series = "".join(
        _series(str(d + 1), START + timedelta(days=d), prices)
        for d, prices in enumerate(days)
    )
    end = START + timedelta(days=len(days))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Project-authored synthetic fixture; not an ENTSO-E response. -->
<Publication_MarketDocument xmlns="urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:3">
  <mRID>synthetic-a44-two-days</mRID>
  <revisionNumber>1</revisionNumber>
  <type>A44</type>
  <createdDateTime>2022-08-20T10:00:00Z</createdDateTime>
  <period.timeInterval><start>{START:%Y-%m-%dT%H:%MZ}</start><end>{end:%Y-%m-%dT%H:%MZ}</end></period.timeInterval>{series}
</Publication_MarketDocument>""".encode()


def test_one_request_returns_hourly_prices_for_several_days_without_a81() -> None:
    day1 = [float(h) for h in range(24)]
    day2 = [-5.0] + [100.0] * 23
    transport = ScriptedTransport([_response(body=_document([day1, day2]))])
    prices = fetch_entsoe_day_ahead_prices(
        _request(requested_start_utc=START, requested_end_utc=START + timedelta(days=2)),
        api_token=SENTINEL_TOKEN,
        transport=transport,
    )
    assert len(transport.calls) == 1  # A44 only, no FCR series
    assert [p.value for p in prices] == day1 + day2
    assert prices[0].interval.start_utc == START
    assert prices[-1].interval.end_utc == START + timedelta(days=2)


def test_a_missing_day_is_a_coverage_error() -> None:
    transport = ScriptedTransport([_response(body=_document([[50.0] * 24]))])
    with pytest.raises(EntsoeCoverageError):
        fetch_entsoe_day_ahead_prices(
            _request(requested_start_utc=START, requested_end_utc=START + timedelta(days=2)),
            api_token=SENTINEL_TOKEN,
            transport=transport,
        )
