"""Unit tests for JSON rate cache persistence and restart behavior."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from currency_converter.cache import RateCache
from currency_converter.models import BNM_SOURCE_NAME, RateSet
from currency_converter.rates import (
    EmptyRatesError,
    NetworkRatesError,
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


def test_cache_save_and_load_preserves_fields_and_sets_cache_origin(tmp_path: Path) -> None:
    cache_file = tmp_path / "rates_cache.json"
    cache = RateCache(cache_file)
    original = _sample_rate_set()

    cache.save(original)
    assert cache_file.exists()

    loaded = cache.load()
    assert loaded is not None
    assert loaded.origin == "cache"
    assert loaded.requested_date == original.requested_date
    assert loaded.lookup_date == original.lookup_date
    assert loaded.effective_date == original.effective_date
    assert loaded.source == BNM_SOURCE_NAME
    assert loaded.source_url == original.source_url

    assert loaded.rates["ALL"].numeric_code == "008"
    assert loaded.rates["ALL"].nominal == 10
    assert loaded.rates["ALL"].value_mdl == Decimal("2.2455")
    assert loaded.rates["ALL"].unit_value_mdl == Decimal("0.22455")
    assert loaded.rates["MDL"].value_mdl == Decimal("1")


def test_cache_load_returns_none_when_missing_or_corrupt(tmp_path: Path) -> None:
    cache_file = tmp_path / "rates_cache.json"
    cache = RateCache(cache_file)
    assert cache.load() is None

    cache_file.write_text("{not valid json", encoding="utf-8")
    assert cache.load() is None


def test_failed_or_empty_fetch_does_not_overwrite_valid_cache(tmp_path: Path) -> None:
    cache_file = tmp_path / "rates_cache.json"
    sample = _sample_rate_set()

    # First session: fetch succeeds and saves cache
    service1 = CurrencyConverterService(
        cache_path=cache_file,
        rate_fetcher=lambda _d: sample,
        today_provider=lambda: date(2026, 12, 9),
    )
    loaded = service1.load_rates()
    assert loaded.effective_date == date(2026, 12, 9)
    saved_before = cache_file.read_text(encoding="utf-8")

    # Second session: empty response and network failure must not overwrite cache
    def raise_empty(_d: date) -> RateSet:
        raise EmptyRatesError("No rates")

    service2 = CurrencyConverterService(
        cache_path=cache_file,
        rate_fetcher=raise_empty,
        today_provider=lambda: date(2026, 12, 10),
    )
    outcome_empty = service2.load_rates_outcome()
    assert outcome_empty.status == "cache_offer"
    assert cache_file.read_text(encoding="utf-8") == saved_before

    def raise_network(_d: date) -> RateSet:
        raise NetworkRatesError("Offline")

    service3 = CurrencyConverterService(
        cache_path=cache_file,
        rate_fetcher=raise_network,
        today_provider=lambda: date(2026, 12, 10),
    )
    outcome_net = service3.load_rates_outcome()
    assert outcome_net.status == "cache_offer"
    assert cache_file.read_text(encoding="utf-8") == saved_before


def test_restart_persistence_across_fresh_cache_instances(tmp_path: Path) -> None:
    cache_file = tmp_path / "rates_cache.json"
    sample = _sample_rate_set()

    writer_cache = RateCache(cache_file)
    writer_cache.save(sample)

    # Simulate app restart with a brand new RateCache instance
    restarted_cache = RateCache(cache_file)
    restored = restarted_cache.load()

    assert restored is not None
    assert restored.origin == "cache"
    assert restored.effective_date == date(2026, 12, 9)
    assert restored.source == BNM_SOURCE_NAME
    assert "EUR" in restored.rates
