"""Input validation for conversion amounts and currency selections."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Iterable

from currency_converter.models import ConversionRequest


class ValidationError(ValueError):
    """Raised when user conversion input is invalid."""


def validate_amount(raw_amount: str) -> Decimal:
    """Validate and parse a positive finite Decimal amount from user input."""
    if not isinstance(raw_amount, str):
        raise ValidationError("Amount must be a text value.")

    text = raw_amount.strip()
    if not text:
        raise ValidationError("Enter an amount to convert.")

    if "_" in text:
        raise ValidationError("Enter a valid numeric amount.")

    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValidationError("Enter a valid numeric amount.") from exc

    if not amount.is_finite():
        raise ValidationError("Amount must be a finite number.")

    if amount <= Decimal("0"):
        raise ValidationError("Amount must be greater than zero.")

    return amount


def validate_currency_code(
    raw_code: str,
    *,
    label: str,
    available_codes: Iterable[str] | None = None,
) -> str:
    """Validate that a currency code is selected and optionally present in available codes."""
    if not isinstance(raw_code, str) or not raw_code.strip():
        raise ValidationError(f"Select a {label} currency.")

    code = raw_code.strip().upper()
    if available_codes is not None and code not in set(available_codes):
        raise ValidationError(f"Selected {label} currency ({code}) is not available.")

    return code


def validate_conversion_request(
    raw_amount: str,
    source_code: str,
    target_code: str,
    *,
    available_codes: Iterable[str] | None = None,
) -> ConversionRequest:
    """Validate amount and currency selections and return a ConversionRequest."""
    amount = validate_amount(raw_amount)
    codes = set(available_codes) if available_codes is not None else None
    src = validate_currency_code(source_code, label="source", available_codes=codes)
    dst = validate_currency_code(target_code, label="target", available_codes=codes)
    return ConversionRequest(amount=amount, source_code=src, target_code=dst)
