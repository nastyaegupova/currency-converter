"""Unit tests for non-UI CurrencyConverterService orchestration and fallback."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
import pytest

from currency_converter.cache import RateCache
from currency_converter.models import BNM_SOURCE_NAME, RateSet
from currency_converter.rates import (
    DeadlineExceededError,
    EmptyRatesError,
    InvalidFeedError,
    NetworkRatesError,
    TimeoutRatesError,
    build_bnm_url,
    parse_bnm_xml,
)
from currency_converter.service import CurrencyConverterService

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "bnm_sample.xml"


def _sample_rate_set() -> RateSet:
    req_date = date(2026, 12, 9)
    return parse_bnm_xml(
        FIXTURE_PATH.read_text(encoding="utf-8"),
        requested_date=req_date,
        lookup_date=req_date,
        source_url=build_bnm_url(req_date),
        origin="current-date",
    )


def test_service_online_conversion_and_reverse() -> None:
    sample = _sample_rate_set()
    service = CurrencyConverterService(
        rate_fetcher=lambda _d: sample,
        today_provider=lambda: date(2026, 12, 9),
    )

    forward = service.convert("100", "EUR", "USD")
    assert forward.status == "success"
    assert forward.result is not None
    # 100 * 19.5 / 18.0 = 108.3333... -> 108.33
    assert forward.result.amount == Decimal("108.33")
    assert forward.result.effective_date == date(2026, 12, 9)
    assert forward.result.source == BNM_SOURCE_NAME
    assert forward.result.origin == "current-date"

    reverse = service.convert("108.33", "USD", "EUR", rate_set=forward.rate_set)
    assert reverse.status == "success"
    assert reverse.result is not None
    # 108.33 * 18.0 / 19.5 = 99.9969... -> 100.00
    assert reverse.result.amount == Decimal("100.00")


def test_service_validation_error_and_same_currency_without_fetching() -> None:
    called = False

    def fail_if_called(_d: date) -> RateSet:
        nonlocal called
        called = True
        raise AssertionError("rate_fetcher should not be called")

    service = CurrencyConverterService(rate_fetcher=fail_if_called)

    bad = service.convert("-5", "EUR", "MDL")
    assert bad.status == "validation_error"
    assert bad.result is None
    assert not called

    same = service.convert("10.005", "EUR", "EUR")
    assert same.status == "success"
    assert same.result is not None
    assert same.result.amount == Decimal("10.01")
    assert same.result.effective_date is None
    assert same.result.source is None
    assert same.result.origin is None
    assert not called


@pytest.mark.parametrize(
    "error",
    [
        TimeoutRatesError("Request to BNM timed out."),
        NetworkRatesError("Could not reach BNM."),
        InvalidFeedError("Malformed BNM XML response."),
        DeadlineExceededError("Timed out while searching for available BNM exchange rates."),
        EmptyRatesError("No rates found in 7-day window."),
    ],
)
def test_service_failure_without_cache_identifies_bnm_and_unavailable_date(
    error: Exception,
) -> None:
    def failing_fetcher(_d: date) -> RateSet:
        raise error

    service = CurrencyConverterService(rate_fetcher=failing_fetcher)
    outcome = service.convert("100", "EUR", "MDL")

    assert outcome.status == "unavailable"
    assert outcome.result is None
    assert "National Bank of Moldova (BNM)" in outcome.message
    assert "No usable rate or effective date is available" in outcome.message


@pytest.mark.parametrize(
    "error",
    [
        TimeoutRatesError("Request to BNM timed out."),
        NetworkRatesError("Could not reach BNM."),
        InvalidFeedError("Malformed BNM XML response."),
        DeadlineExceededError("Timed out while searching for available BNM exchange rates."),
    ],
)
def test_service_failure_with_cache_offers_saved_rates_and_converts_when_accepted(
    tmp_path: Path, error: Exception
) -> None:
    cache_file = tmp_path / "rates_cache.json"
    RateCache(cache_file).save(_sample_rate_set())

    def failing_fetcher(_d: date) -> RateSet:
        raise error

    service = CurrencyConverterService(
        cache_path=cache_file,
        rate_fetcher=failing_fetcher,
        today_provider=lambda: date(2026, 12, 10),
    )

    offer = service.convert("100", "EUR", "MDL")
    assert offer.status == "cache_offer"
    assert offer.result is None
    assert offer.cached_rate_set is not None
    assert offer.cached_rate_set.origin == "cache"
    assert offer.cached_rate_set.effective_date == date(2026, 12, 9)
    assert "09.12.2026" in offer.message
    assert BNM_SOURCE_NAME in offer.message

    accepted = service.convert("100", "EUR", "MDL", use_cached=True)
    assert accepted.status == "success"
    assert accepted.result is not None
    assert accepted.result.amount == Decimal("1950.00")
    assert accepted.result.origin == "cache"
    assert accepted.result.effective_date == date(2026, 12, 9)
    assert accepted.result.source == BNM_SOURCE_NAME


def test_service_restart_offline_fallback_using_same_cache_file(tmp_path: Path) -> None:
    cache_file = tmp_path / "rates_cache.json"
    sample = _sample_rate_set()

    # Session 1: online fetch populates rates_cache.json
    online_service = CurrencyConverterService(
        cache_path=cache_file,
        rate_fetcher=lambda _d: sample,
        today_provider=lambda: date(2026, 12, 9),
    )
    first_outcome = online_service.convert("10", "ALL", "MDL")
    assert first_outcome.status == "success"
    assert first_outcome.result is not None
    assert first_outcome.result.amount == Decimal("2.25")

    # Session 2: fresh service instance after restart with network failure
    def offline_fetcher(_d: date) -> RateSet:
        raise NetworkRatesError("Network unreachable")

    restarted_service = CurrencyConverterService(
        cache_path=cache_file,
        rate_fetcher=offline_fetcher,
        today_provider=lambda: date(2026, 12, 10),
    )
    load_outcome = restarted_service.load_rates_outcome()
    assert load_outcome.status == "cache_offer"
    assert load_outcome.cached_rate_set is not None
    assert load_outcome.cached_rate_set.effective_date == date(2026, 12, 9)
    assert load_outcome.cached_rate_set.source == BNM_SOURCE_NAME
    assert load_outcome.cached_rate_set.origin == "cache"

    fallback_conv = restarted_service.convert(
        "10", "ALL", "MDL", rate_set=load_outcome.cached_rate_set
    )
    assert fallback_conv.status == "success"
    assert fallback_conv.result is not None
    assert fallback_conv.result.amount == Decimal("2.25")
    assert fallback_conv.result.origin == "cache"
