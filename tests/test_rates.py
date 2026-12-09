"""Unit tests for BNM URL construction, XML parsing, Chisinau dates, and fallback."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
import socket
import urllib.error
import pytest

from currency_converter.models import BNM_SOURCE_NAME
from currency_converter.rates import (
    DeadlineExceededError,
    EmptyRatesError,
    InvalidFeedError,
    NetworkRatesError,
    TimeoutRatesError,
    build_bnm_url,
    chisinau_today,
    fetch_bnm_xml,
    fetch_latest_rates,
    parse_bnm_xml,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "bnm_sample.xml"


def _empty_xml(date_str: str = "09.12.2026") -> str:
    return f'<ValCurs Date="{date_str}" name="Official exchange rate"></ValCurs>'


def test_build_bnm_url() -> None:
    url = build_bnm_url(date(2026, 12, 9))
    assert url == "https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=09.12.2026"


def test_parse_bnm_xml_sample_fixture() -> None:
    xml_text = FIXTURE_PATH.read_text(encoding="utf-8")
    req_date = date(2026, 12, 9)
    url = build_bnm_url(req_date)

    rate_set = parse_bnm_xml(
        xml_text,
        requested_date=req_date,
        lookup_date=req_date,
        source_url=url,
        origin="current-date",
    )

    assert rate_set.effective_date == date(2026, 12, 9)
    assert rate_set.requested_date == req_date
    assert rate_set.lookup_date == req_date
    assert rate_set.source == BNM_SOURCE_NAME
    assert rate_set.source_url == url
    assert rate_set.origin == "current-date"

    # Synthetic MDL reference rate
    assert "MDL" in rate_set.rates
    mdl = rate_set.rates["MDL"]
    assert mdl.nominal == 1
    assert mdl.value_mdl == Decimal("1")
    assert mdl.unit_value_mdl == Decimal("1")

    # Nominal=10 currency with leading-zero NumCode
    all_rate = rate_set.rates["ALL"]
    assert all_rate.code == "ALL"
    assert all_rate.name == "Albanian lek"
    assert all_rate.numeric_code == "008"
    assert all_rate.nominal == 10
    assert all_rate.value_mdl == Decimal("2.2455")
    assert all_rate.unit_value_mdl == Decimal("0.22455")

    # Nominal=100 currency
    jpy_rate = rate_set.rates["JPY"]
    assert jpy_rate.nominal == 100
    assert jpy_rate.value_mdl == Decimal("11.8500")
    assert jpy_rate.unit_value_mdl == Decimal("0.1185")


def test_parse_bnm_xml_accepts_bytes() -> None:
    xml_bytes = FIXTURE_PATH.read_bytes()
    req_date = date(2026, 12, 9)
    rate_set = parse_bnm_xml(
        xml_bytes,
        requested_date=req_date,
        lookup_date=req_date,
        source_url=build_bnm_url(req_date),
    )
    assert rate_set.rates["EUR"].value_mdl == Decimal("19.5000")


def test_parse_bnm_xml_empty_valcurs_raises_empty_rates_error() -> None:
    req_date = date(2026, 12, 6)
    with pytest.raises(EmptyRatesError):
        parse_bnm_xml(
            _empty_xml("06.12.2026"),
            requested_date=req_date,
            lookup_date=req_date,
            source_url=build_bnm_url(req_date),
        )


@pytest.mark.parametrize(
    "bad_xml",
    [
        "",
        "   ",
        "<ValCurs><broken",
        "<Rates Date='09.12.2026'></Rates>",
        "<ValCurs name='NoDate'></ValCurs>",
        "<ValCurs Date='2026-12-09'></ValCurs>",
        "<ValCurs Date='09.12.2026'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name></Valute></ValCurs>",
        "<ValCurs Date='09.12.2026'><Valute><CharCode>EUR</CharCode><Nominal>0</Nominal><Name>Euro</Name><Value>19.5</Value></Valute></ValCurs>",
        "<ValCurs Date='09.12.2026'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>-5</Value></Valute></ValCurs>",
        "<ValCurs Date='09.12.2026'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>NaN</Value></Valute></ValCurs>",
    ],
)
def test_parse_bnm_xml_invalid_feed_raises_invalid_feed_error(bad_xml: str) -> None:
    req_date = date(2026, 12, 9)
    with pytest.raises(InvalidFeedError):
        parse_bnm_xml(
            bad_xml,
            requested_date=req_date,
            lookup_date=req_date,
            source_url=build_bnm_url(req_date),
        )


def test_chisinau_today_crosses_utc_midnight() -> None:
    # 22:30 UTC in December (UTC+2 in Chisinau) is 00:30 the next day in Chisinau.
    utc_dt = datetime(2026, 12, 9, 22, 30, tzinfo=timezone.utc)
    assert chisinau_today(now_provider=lambda: utc_dt) == date(2026, 12, 10)


def test_fetch_latest_rates_falls_back_through_empty_dates() -> None:
    sample_xml = FIXTURE_PATH.read_bytes()
    req_date = date(2026, 12, 12)  # Saturday
    seen_urls: list[str] = []

    def fake_fetcher(url: str, timeout: float = 5.0) -> bytes:
        seen_urls.append(url)
        assert timeout <= 5.0
        if "date=12.12.2026" in url or "date=11.12.2026" in url:
            return _empty_xml("12.12.2026").encode("utf-8")
        if "date=10.12.2026" in url:
            return sample_xml
        raise AssertionError(f"Unexpected URL requested: {url}")

    rate_set = fetch_latest_rates(req_date, fetcher=fake_fetcher)

    assert len(seen_urls) == 3
    assert rate_set.requested_date == date(2026, 12, 12)
    assert rate_set.lookup_date == date(2026, 12, 10)
    assert rate_set.effective_date == date(2026, 12, 9)
    assert rate_set.origin == "earlier-date"


def test_fetch_latest_rates_stops_after_seven_preceding_days() -> None:
    req_date = date(2026, 12, 10)
    requested_dates: list[str] = []

    def always_empty(url: str, timeout: float = 5.0) -> bytes:
        requested_dates.append(url.split("date=")[-1])
        return _empty_xml().encode("utf-8")

    with pytest.raises(EmptyRatesError):
        fetch_latest_rates(req_date, fetcher=always_empty)

    # Today + 7 preceding calendar days = 8 attempts total
    assert len(requested_dates) == 8
    assert requested_dates[0] == "10.12.2026"
    assert requested_dates[-1] == "03.12.2026"


def test_fetch_latest_rates_stops_immediately_on_invalid_feed() -> None:
    calls = 0

    def invalid_fetcher(url: str, timeout: float = 5.0) -> bytes:
        nonlocal calls
        calls += 1
        return b"<ValCurs>broken"

    with pytest.raises(InvalidFeedError):
        fetch_latest_rates(date(2026, 12, 9), fetcher=invalid_fetcher)

    assert calls == 1


def test_fetch_latest_rates_enforces_10_second_total_deadline() -> None:
    ticks = iter([0.0, 4.0, 8.5, 10.1])
    timeouts_seen: list[float] = []

    def slow_empty_fetcher(url: str, timeout: float = 5.0) -> bytes:
        timeouts_seen.append(timeout)
        return _empty_xml().encode("utf-8")

    with pytest.raises(DeadlineExceededError):
        fetch_latest_rates(
            date(2026, 12, 9),
            fetcher=slow_empty_fetcher,
            clock=lambda: next(ticks),
        )

    # First call has 5.0s cap, second has 1.5s remaining before deadline=10.0
    assert timeouts_seen == [5.0, 5.0, 1.5]


def test_fetch_bnm_xml_maps_timeout_and_network_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_timeout(request, timeout=5.0):
        assert timeout <= 5.0
        raise urllib.error.URLError(socket.timeout("timed out"))

    monkeypatch.setattr("urllib.request.urlopen", raise_timeout)
    with pytest.raises(TimeoutRatesError):
        fetch_bnm_xml("https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=09.12.2026", timeout=12.0)

    def raise_network(request, timeout=5.0):
        raise urllib.error.URLError("Name resolution failed")

    monkeypatch.setattr("urllib.request.urlopen", raise_network)
    with pytest.raises(NetworkRatesError):
        fetch_bnm_xml("https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=09.12.2026")
