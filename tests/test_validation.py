"""Unit tests for amount and currency-selection validation."""

from __future__ import annotations

from decimal import Decimal
import pytest

from currency_converter.validation import (
    ValidationError,
    validate_amount,
    validate_conversion_request,
    validate_currency_code,
)


@pytest.mark.parametrize(
    ("raw_amount", "expected"),
    [
        ("100", Decimal("100")),
        ("  12.345  ", Decimal("12.345")),
        ("0.01", Decimal("0.01")),
        ("0.0001", Decimal("0.0001")),
    ],
)
def test_validate_amount_accepts_positive_finite_decimals(
    raw_amount: str, expected: Decimal
) -> None:
    assert validate_amount(raw_amount) == expected


@pytest.mark.parametrize(
    "bad_amount",
    [
        "",
        "   ",
        "abc",
        "12.34.56",
        "1_000",
        "0",
        "0.00",
        "-1",
        "-0.01",
        "NaN",
        "Infinity",
        "-Infinity",
        "sNaN",
    ],
)
def test_validate_amount_rejects_invalid_inputs(bad_amount: str) -> None:
    with pytest.raises(ValidationError):
        validate_amount(bad_amount)


def test_validate_currency_code_requires_selection_and_membership() -> None:
    with pytest.raises(ValidationError):
        validate_currency_code("", label="source")

    with pytest.raises(ValidationError):
        validate_currency_code("   ", label="target")

    with pytest.raises(ValidationError):
        validate_currency_code("XYZ", label="source", available_codes={"EUR", "MDL"})

    assert validate_currency_code("eur", label="source", available_codes={"EUR", "MDL"}) == "EUR"


def test_validate_conversion_request_allows_same_currency() -> None:
    req = validate_conversion_request(
        "50.5",
        "EUR",
        "EUR",
        available_codes={"EUR", "MDL"},
    )
    assert req.amount == Decimal("50.5")
    assert req.source_code == "EUR"
    assert req.target_code == "EUR"
