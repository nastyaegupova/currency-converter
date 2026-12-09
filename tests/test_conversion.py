"""Unit tests for nominal-aware MDL conversion, identity, and ROUND_HALF_UP."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
import pytest

from currency_converter.conversion import convert_amount
from currency_converter.models import BNM_SOURCE_NAME, ConversionRequest, RateSet
from currency_converter.rates import build_bnm_url, parse_bnm_xml

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "bnm_sample.xml"


@pytest.fixture
def sample_rate_set() -> RateSet:
    req_date = date(2026, 12, 9)
    return parse_bnm_xml(
        FIXTURE_PATH.read_text(encoding="utf-8"),
        requested_date=req_date,
        lookup_date=req_date,
        source_url=build_bnm_url(req_date),
        origin="current-date",
    )


def test_forward_and_reverse_conversion_with_nominal(sample_rate_set: RateSet) -> None:
    # 100 EUR -> ALL:
    # 100 * 19.5000 = 1950 MDL; 1950 / (2.2455 / 10) = 8684.034736... -> 8684.03 ALL
    forward_req = ConversionRequest(amount=Decimal("100"), source_code="EUR", target_code="ALL")
    forward_res = convert_amount(forward_req, sample_rate_set)

    assert forward_res.amount == Decimal("8684.03")
    assert forward_res.effective_date == date(2026, 12, 9)
    assert forward_res.source == BNM_SOURCE_NAME
    assert forward_res.origin == "current-date"

    # Reverse: 8684.03 ALL -> EUR:
    # 8684.03 * 0.22455 = 1949.9989365 MDL; 1949.9989365 / 19.5 = 99.999945... -> 100.00 EUR
    reverse_req = ConversionRequest(amount=Decimal("8684.03"), source_code="ALL", target_code="EUR")
    reverse_res = convert_amount(reverse_req, sample_rate_set)

    assert reverse_res.amount == Decimal("100.00")


def test_conversion_through_synthetic_mdl(sample_rate_set: RateSet) -> None:
    # 10 ALL -> MDL: 10 * (2.2455 / 10) = 2.2455 -> 2.25 MDL (ROUND_HALF_UP)
    to_mdl = convert_amount(
        ConversionRequest(amount=Decimal("10"), source_code="ALL", target_code="MDL"),
        sample_rate_set,
    )
    assert to_mdl.amount == Decimal("2.25")

    # 18 MDL -> USD: 18 / 18.0000 = 1.00 USD
    from_mdl = convert_amount(
        ConversionRequest(amount=Decimal("18"), source_code="MDL", target_code="USD"),
        sample_rate_set,
    )
    assert from_mdl.amount == Decimal("1.00")


def test_same_currency_identity_conversion(sample_rate_set: RateSet) -> None:
    req = ConversionRequest(amount=Decimal("12.345"), source_code="EUR", target_code="EUR")
    res = convert_amount(req, rate_set=sample_rate_set)

    assert res.amount == Decimal("12.35")
    assert res.effective_date is None
    assert res.source is None
    assert res.origin is None

    # Also works without a RateSet
    res_no_rates = convert_amount(req, rate_set=None)
    assert res_no_rates.amount == Decimal("12.35")


@pytest.mark.parametrize(
    ("raw_amount", "expected"),
    [
        ("10.005", Decimal("10.01")),
        ("10.004", Decimal("10.00")),
        ("10.015", Decimal("10.02")),
        ("0.005", Decimal("0.01")),
        ("0.004", Decimal("0.00")),
    ],
)
def test_round_half_up_boundaries(raw_amount: str, expected: Decimal) -> None:
    req = ConversionRequest(amount=Decimal(raw_amount), source_code="USD", target_code="USD")
    res = convert_amount(req)
    assert res.amount == expected
