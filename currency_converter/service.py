"""Non-UI conversion service orchestrating validation, rate retrieval, fallback, and cache."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable

from currency_converter.cache import RateCache
from currency_converter.conversion import convert_amount
from currency_converter.models import BNM_SOURCE_NAME, ConversionResult, RateSet
from currency_converter.rates import (
    RatesError,
    chisinau_today,
    fetch_latest_rates,
)
from currency_converter.validation import ValidationError, validate_conversion_request


def format_unavailable_message(reason: str = "") -> str:
    """Build a clear unavailable-rates message identifying BNM and missing date/rate."""
    detail = f" {reason.strip()}" if reason and reason.strip() else ""
    return (
        f"Could not retrieve exchange rates from {BNM_SOURCE_NAME}.{detail} "
        "No usable rate or effective date is available."
    )


@dataclass(frozen=True)
class RateLoadOutcome:
    """Outcome of attempting to load live rates with cache fallback."""

    status: str  # "loaded", "cache_offer", "unavailable"
    rate_set: RateSet | None = None
    cached_rate_set: RateSet | None = None
    message: str = ""


@dataclass(frozen=True)
class ServiceOutcome:
    """Outcome returned by CurrencyConverterService to the UI."""

    status: str  # "success", "validation_error", "cache_offer", "unavailable"
    result: ConversionResult | None = None
    rate_set: RateSet | None = None
    cached_rate_set: RateSet | None = None
    message: str = ""


class CurrencyConverterService:
    """Coordinates rate retrieval, date fallback, caching, validation, and conversion."""

    def __init__(
        self,
        *,
        cache: RateCache | None = None,
        cache_path: Path | str | None = None,
        rate_fetcher: Callable[[date], RateSet] | None = None,
        today_provider: Callable[[], date] | None = None,
    ) -> None:
        if cache is not None:
            self._cache: RateCache | None = cache
        elif cache_path is not None:
            self._cache = RateCache(cache_path)
        else:
            self._cache = None

        self._rate_fetcher = rate_fetcher or (lambda d: fetch_latest_rates(requested_date=d))
        self._today_provider = today_provider or chisinau_today

    def load_rates(self) -> RateSet:
        """Fetch live rates with fallback and save to cache; raise RatesError on failure."""
        rate_set = self._rate_fetcher(self._today_provider())
        if self._cache is not None:
            self._cache.save(rate_set)
        return rate_set

    def load_rates_outcome(self) -> RateLoadOutcome:
        """Attempt live rate retrieval; offer cached rates or report unavailability on failure."""
        try:
            rate_set = self.load_rates()
            return RateLoadOutcome(status="loaded", rate_set=rate_set)
        except RatesError as exc:
            cached = self._cache.load() if self._cache is not None else None
            if cached is not None:
                date_str = cached.effective_date.strftime("%d.%m.%Y")
                return RateLoadOutcome(
                    status="cache_offer",
                    cached_rate_set=cached,
                    message=(
                        f"{exc} Cached rates from {cached.source} "
                        f"(effective {date_str}) are available."
                    ),
                )
            return RateLoadOutcome(
                status="unavailable",
                message=format_unavailable_message(str(exc)),
            )

    def convert(
        self,
        raw_amount: str,
        source_code: str,
        target_code: str,
        *,
        rate_set: RateSet | None = None,
        use_cached: bool = False,
    ) -> ServiceOutcome:
        """Validate inputs, obtain rates (or offer cache), and compute ConversionResult."""
        try:
            basic_request = validate_conversion_request(raw_amount, source_code, target_code)
        except ValidationError as exc:
            return ServiceOutcome(
                status="validation_error",
                rate_set=rate_set,
                message=str(exc),
            )

        if basic_request.source_code == basic_request.target_code:
            result = convert_amount(basic_request, rate_set=None)
            return ServiceOutcome(status="success", result=result, rate_set=rate_set)

        active_rates = rate_set
        if active_rates is None:
            if use_cached:
                cached = self._cache.load() if self._cache is not None else None
                if cached is None:
                    return ServiceOutcome(
                        status="unavailable",
                        message=format_unavailable_message("No cached rates are available."),
                    )
                active_rates = cached
            else:
                load_outcome = self.load_rates_outcome()
                if load_outcome.status == "loaded" and load_outcome.rate_set is not None:
                    active_rates = load_outcome.rate_set
                elif load_outcome.status == "cache_offer":
                    return ServiceOutcome(
                        status="cache_offer",
                        cached_rate_set=load_outcome.cached_rate_set,
                        message=load_outcome.message,
                    )
                else:
                    return ServiceOutcome(
                        status="unavailable",
                        message=load_outcome.message,
                    )

        try:
            checked_request = validate_conversion_request(
                raw_amount,
                source_code,
                target_code,
                available_codes=active_rates.rates.keys(),
            )
        except ValidationError as exc:
            return ServiceOutcome(
                status="validation_error",
                rate_set=active_rates,
                message=str(exc),
            )

        result = convert_amount(checked_request, rate_set=active_rates)
        return ServiceOutcome(status="success", result=result, rate_set=active_rates)
