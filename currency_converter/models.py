"""Domain models for the BNM Currency Converter."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal

RateOrigin = Literal["current-date", "earlier-date", "cache"]
VALID_ORIGINS: tuple[str, ...] = ("current-date", "earlier-date", "cache")
BNM_SOURCE_NAME = "National Bank of Moldova (BNM)"


def _validate_positive_decimal(value: Decimal, field_name: str) -> Decimal:
    if not isinstance(value, Decimal):
        raise ValueError(f"{field_name} must be a Decimal.")
    if not value.is_finite() or value <= Decimal("0"):
        raise ValueError(f"{field_name} must be a finite positive Decimal.")
    return value


@dataclass(frozen=True)
class CurrencyRate:
    """Represents one BNM rate quote (or synthetic MDL reference rate)."""

    code: str
    name: str
    numeric_code: str | None
    nominal: int
    value_mdl: Decimal
    unit_value_mdl: Decimal | None = field(default=None)

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("CurrencyRate.code must be a non-empty string.")
        normalized_code = self.code.strip().upper()
        if normalized_code != self.code:
            object.__setattr__(self, "code", normalized_code)

        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("CurrencyRate.name must be a non-empty string.")

        if self.numeric_code is not None and not isinstance(self.numeric_code, str):
            raise ValueError("CurrencyRate.numeric_code must be a string or None.")

        if isinstance(self.nominal, bool) or not isinstance(self.nominal, int) or self.nominal <= 0:
            raise ValueError("CurrencyRate.nominal must be a positive integer.")

        _validate_positive_decimal(self.value_mdl, "CurrencyRate.value_mdl")

        if self.unit_value_mdl is None:
            computed = self.value_mdl / Decimal(self.nominal)
            object.__setattr__(self, "unit_value_mdl", computed)
        else:
            _validate_positive_decimal(self.unit_value_mdl, "CurrencyRate.unit_value_mdl")


@dataclass(frozen=True)
class RateSet:
    """Represents one successful, non-empty BNM response and its use in a conversion."""

    requested_date: date
    lookup_date: date
    effective_date: date
    source: str
    source_url: str
    rates: dict[str, CurrencyRate]
    origin: RateOrigin

    def __post_init__(self) -> None:
        if not isinstance(self.requested_date, date):
            raise ValueError("RateSet.requested_date must be a date.")
        if not isinstance(self.lookup_date, date):
            raise ValueError("RateSet.lookup_date must be a date.")
        if not isinstance(self.effective_date, date):
            raise ValueError("RateSet.effective_date must be a date.")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("RateSet.source must be a non-empty string.")
        if not isinstance(self.source_url, str) or not self.source_url.strip():
            raise ValueError("RateSet.source_url must be a non-empty string.")
        if not isinstance(self.rates, dict) or not self.rates:
            raise ValueError("RateSet.rates must be a non-empty mapping.")
        for key, rate in self.rates.items():
            if not isinstance(rate, CurrencyRate):
                raise ValueError("RateSet.rates values must be CurrencyRate instances.")
            if key != rate.code:
                raise ValueError(f"RateSet.rates key {key!r} does not match rate.code {rate.code!r}.")
        if self.origin not in VALID_ORIGINS:
            raise ValueError(f"RateSet.origin must be one of {VALID_ORIGINS}.")


@dataclass(frozen=True)
class ConversionRequest:
    """Represents the user's requested conversion."""

    amount: Decimal
    source_code: str
    target_code: str

    def __post_init__(self) -> None:
        _validate_positive_decimal(self.amount, "ConversionRequest.amount")
        if not isinstance(self.source_code, str) or not self.source_code.strip():
            raise ValueError("ConversionRequest.source_code must be a non-empty string.")
        if not isinstance(self.target_code, str) or not self.target_code.strip():
            raise ValueError("ConversionRequest.target_code must be a non-empty string.")
        object.__setattr__(self, "source_code", self.source_code.strip().upper())
        object.__setattr__(self, "target_code", self.target_code.strip().upper())


@dataclass(frozen=True)
class ConversionResult:
    """Represents the user-visible conversion result."""

    input_amount: Decimal
    source_code: str
    target_code: str
    amount: Decimal
    effective_date: date | None
    source: str | None
    origin: RateOrigin | None

    def __post_init__(self) -> None:
        _validate_positive_decimal(self.input_amount, "ConversionResult.input_amount")
        if not isinstance(self.amount, Decimal) or not self.amount.is_finite() or self.amount < Decimal("0"):
            raise ValueError("ConversionResult.amount must be a finite non-negative Decimal.")
        if not isinstance(self.source_code, str) or not self.source_code.strip():
            raise ValueError("ConversionResult.source_code must be a non-empty string.")
        if not isinstance(self.target_code, str) or not self.target_code.strip():
            raise ValueError("ConversionResult.target_code must be a non-empty string.")
        if self.origin is not None and self.origin not in VALID_ORIGINS:
            raise ValueError(f"ConversionResult.origin must be None or one of {VALID_ORIGINS}.")
