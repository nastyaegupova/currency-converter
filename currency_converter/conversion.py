"""Nominal-aware currency conversion through MDL."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from currency_converter.models import ConversionRequest, ConversionResult, RateSet

TWO_PLACES = Decimal("0.01")


def round_currency(value: Decimal) -> Decimal:
    """Round a Decimal amount to two decimal places using ROUND_HALF_UP."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def convert_amount(request: ConversionRequest, rate_set: RateSet | None = None) -> ConversionResult:
    """Convert a validated request through MDL using nominal-adjusted unit quotes.

    Same-currency conversions return the entered amount rounded to two decimal places
    with no exchange rate metadata.
    """
    if request.source_code == request.target_code:
        return ConversionResult(
            input_amount=request.amount,
            source_code=request.source_code,
            target_code=request.target_code,
            amount=round_currency(request.amount),
            effective_date=None,
            source=None,
            origin=None,
        )

    if rate_set is None:
        raise ValueError("A RateSet is required when source and target currencies differ.")

    if request.source_code not in rate_set.rates:
        raise ValueError(f"Source currency {request.source_code!r} not found in rate set.")
    if request.target_code not in rate_set.rates:
        raise ValueError(f"Target currency {request.target_code!r} not found in rate set.")

    source_rate = rate_set.rates[request.source_code]
    target_rate = rate_set.rates[request.target_code]

    amount_in_mdl = request.amount * source_rate.unit_value_mdl
    raw_target = amount_in_mdl / target_rate.unit_value_mdl
    final_amount = round_currency(raw_target)

    return ConversionResult(
        input_amount=request.amount,
        source_code=request.source_code,
        target_code=request.target_code,
        amount=final_amount,
        effective_date=rate_set.effective_date,
        source=rate_set.source,
        origin=rate_set.origin,
    )
