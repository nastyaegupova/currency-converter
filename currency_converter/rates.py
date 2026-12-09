"""BNM XML exchange rate fetching, Chisinau date selection, and bounded fallback."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import socket
import time
from typing import Callable
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

from currency_converter.models import (
    BNM_SOURCE_NAME,
    CurrencyRate,
    RateOrigin,
    RateSet,
)

BNM_URL_TEMPLATE = "https://www.bnm.md/en/official_exchange_rates?get_xml=1&date={date_str}"
CHISINAU_TZ_NAME = "Europe/Chisinau"
REQUEST_TIMEOUT_SECONDS = 5.0
SEARCH_DEADLINE_SECONDS = 10.0
MAX_FALLBACK_DAYS = 7


class RatesError(Exception):
    """Base error for BNM rate retrieval and parsing."""


class EmptyRatesError(RatesError):
    """Raised when BNM returns a valid ValCurs document with no Valute entries."""


class InvalidFeedError(RatesError):
    """Raised when BNM returns malformed XML or invalid/missing rate fields."""


class NetworkRatesError(RatesError):
    """Raised when a transport or HTTP error prevents reaching BNM."""


class TimeoutRatesError(RatesError):
    """Raised when a BNM HTTP request times out."""


class DeadlineExceededError(RatesError):
    """Raised when the total 10-second fallback search deadline is exceeded."""


def chisinau_today(now_provider: Callable[[], datetime] | None = None) -> date:
    """Return today's calendar date in the Europe/Chisinau time zone."""
    tz = ZoneInfo(CHISINAU_TZ_NAME)
    if now_provider is not None:
        current = now_provider()
        if current.tzinfo is None:
            return current.replace(tzinfo=tz).date()
        return current.astimezone(tz).date()
    return datetime.now(tz).date()


def build_bnm_url(target_date: date) -> str:
    """Build the BNM XML feed URL for a given date."""
    return BNM_URL_TEMPLATE.format(date_str=target_date.strftime("%d.%m.%Y"))


def make_synthetic_mdl_rate() -> CurrencyRate:
    """Return the synthetic 1:1 MDL reference rate."""
    return CurrencyRate(
        code="MDL",
        name="Moldovan Leu",
        numeric_code="498",
        nominal=1,
        value_mdl=Decimal("1"),
        unit_value_mdl=Decimal("1"),
    )


def _parse_bnm_date(raw_date: str | None) -> date:
    if not raw_date or not raw_date.strip():
        raise InvalidFeedError("BNM response is missing the ValCurs Date attribute.")
    try:
        return datetime.strptime(raw_date.strip(), "%d.%m.%Y").date()
    except ValueError as exc:
        raise InvalidFeedError(f"Invalid BNM ValCurs Date: {raw_date!r}.") from exc


def _read_required_text(parent: ET.Element, tag: str) -> str:
    elem = parent.find(tag)
    if elem is None or elem.text is None or not elem.text.strip():
        raise InvalidFeedError(f"Missing or empty <{tag}> in Valute entry.")
    return elem.text.strip()


def _parse_positive_int(raw: str, tag: str) -> int:
    if "_" in raw:
        raise InvalidFeedError(f"Invalid <{tag}> value: {raw!r}.")
    try:
        value = int(raw)
    except ValueError as exc:
        raise InvalidFeedError(f"Invalid <{tag}> integer: {raw!r}.") from exc
    if value <= 0:
        raise InvalidFeedError(f"<{tag}> must be positive, got {value}.")
    return value


def _parse_positive_decimal(raw: str, tag: str) -> Decimal:
    if "_" in raw:
        raise InvalidFeedError(f"Invalid <{tag}> value: {raw!r}.")
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise InvalidFeedError(f"Invalid <{tag}> decimal: {raw!r}.") from exc
    if not value.is_finite() or value <= Decimal("0"):
        raise InvalidFeedError(f"<{tag}> must be a finite positive decimal, got {raw!r}.")
    return value


def parse_bnm_xml(
    xml_content: str | bytes,
    *,
    requested_date: date,
    lookup_date: date,
    source_url: str,
    origin: RateOrigin = "current-date",
) -> RateSet:
    """Parse a BNM XML response into a RateSet.

    Raises EmptyRatesError if ValCurs is valid but contains no Valute entries.
    Raises InvalidFeedError if XML is malformed or any required field is invalid.
    """
    if isinstance(xml_content, bytes):
        try:
            xml_text = xml_content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise InvalidFeedError("BNM response is not valid UTF-8.") from exc
    else:
        xml_text = xml_content

    if not xml_text or not xml_text.strip():
        raise InvalidFeedError("BNM response body is empty.")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise InvalidFeedError("Malformed BNM XML response.") from exc

    if root.tag != "ValCurs":
        raise InvalidFeedError(f"Expected <ValCurs> root element, got <{root.tag}>.")

    effective_date = _parse_bnm_date(root.attrib.get("Date"))
    valutes = root.findall("Valute")
    if not valutes:
        raise EmptyRatesError(
            f"BNM returned no exchange rates for {lookup_date.strftime('%d.%m.%Y')}."
        )

    rates: dict[str, CurrencyRate] = {}
    for valute in valutes:
        code = _read_required_text(valute, "CharCode").upper()
        if code in rates:
            raise InvalidFeedError(f"Duplicate currency code {code!r} in BNM response.")
        name = _read_required_text(valute, "Name")
        num_elem = valute.find("NumCode")
        numeric_code = (
            num_elem.text.strip()
            if num_elem is not None and num_elem.text is not None and num_elem.text.strip()
            else None
        )
        nominal = _parse_positive_int(_read_required_text(valute, "Nominal"), "Nominal")
        value_mdl = _parse_positive_decimal(_read_required_text(valute, "Value"), "Value")

        rates[code] = CurrencyRate(
            code=code,
            name=name,
            numeric_code=numeric_code,
            nominal=nominal,
            value_mdl=value_mdl,
        )

    if "MDL" not in rates:
        rates["MDL"] = make_synthetic_mdl_rate()

    return RateSet(
        requested_date=requested_date,
        lookup_date=lookup_date,
        effective_date=effective_date,
        source=BNM_SOURCE_NAME,
        source_url=source_url,
        rates=rates,
        origin=origin,
    )


def fetch_bnm_xml(url: str, timeout: float = REQUEST_TIMEOUT_SECONDS) -> bytes:
    """Fetch raw XML bytes from BNM with a bounded per-request timeout."""
    effective_timeout = min(float(timeout), REQUEST_TIMEOUT_SECONDS)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "BNMCurrencyConverter/1.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=effective_timeout) as response:
            return response.read()
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            raise TimeoutRatesError("Request to BNM timed out.") from exc
        raise NetworkRatesError(f"Could not reach BNM: {exc.reason}") from exc
    except (TimeoutError, socket.timeout) as exc:
        raise TimeoutRatesError("Request to BNM timed out.") from exc
    except OSError as exc:
        raise NetworkRatesError(f"Network error while contacting BNM: {exc}") from exc


def fetch_rates_for_date(
    lookup_date: date,
    *,
    requested_date: date | None = None,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
    fetcher: Callable[..., bytes] = fetch_bnm_xml,
) -> RateSet:
    """Fetch and parse BNM rates for a single calendar date."""
    req_date = requested_date or lookup_date
    url = build_bnm_url(lookup_date)
    raw_xml = fetcher(url, timeout=timeout)
    origin: RateOrigin = "current-date" if lookup_date == req_date else "earlier-date"
    return parse_bnm_xml(
        raw_xml,
        requested_date=req_date,
        lookup_date=lookup_date,
        source_url=url,
        origin=origin,
    )


def fetch_latest_rates(
    requested_date: date | None = None,
    *,
    fetcher: Callable[..., bytes] = fetch_bnm_xml,
    clock: Callable[[], float] = time.monotonic,
    max_fallback_days: int = MAX_FALLBACK_DAYS,
    per_request_timeout: float = REQUEST_TIMEOUT_SECONDS,
    total_deadline_seconds: float = SEARCH_DEADLINE_SECONDS,
) -> RateSet:
    """Fetch BNM rates for requested_date (default Chisinau today), stepping back
    one calendar day at a time for up to max_fallback_days on empty-rate responses.

    Stops immediately on malformed/invalid feed data, timeout, transport error,
    or when the monotonic total deadline is reached.
    """
    start_date = requested_date or chisinau_today()
    deadline = clock() + total_deadline_seconds

    for day_offset in range(0, max_fallback_days + 1):
        remaining = deadline - clock()
        if remaining <= 0:
            raise DeadlineExceededError(
                "Timed out while searching for available BNM exchange rates."
            )

        lookup_date = start_date - timedelta(days=day_offset)
        request_timeout = min(per_request_timeout, remaining)

        try:
            return fetch_rates_for_date(
                lookup_date,
                requested_date=start_date,
                timeout=request_timeout,
                fetcher=fetcher,
            )
        except EmptyRatesError:
            if day_offset == max_fallback_days:
                raise EmptyRatesError(
                    f"BNM returned no exchange rates for {start_date.strftime('%d.%m.%Y')} "
                    f"or the preceding {max_fallback_days} days."
                )
            continue

    raise EmptyRatesError("No exchange rates available from BNM.")
