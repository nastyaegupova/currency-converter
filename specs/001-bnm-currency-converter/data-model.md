# Data Model: BNM Currency Converter

## CurrencyRate

Represents one BNM rate quote.

| Field | Type | Constraints and meaning |
|---|---|---|
| `code` | string | Required uppercase BNM `CharCode`; unique within a rate set. |
| `name` | string | Required display name from BNM `Name`. |
| `numeric_code` | string or null | BNM `NumCode`; preserve as text so leading zeroes are not lost. |
| `nominal` | positive integer | Required BNM `Nominal`; number of currency units represented by `value_mdl`. |
| `value_mdl` | Decimal | Required positive BNM `Value`; MDL amount for `nominal` currency units. |
| `unit_value_mdl` | Decimal | Derived as `value_mdl / nominal`; MDL value of one currency unit. |

MDL is represented by a synthetic `CurrencyRate` with code `MDL`, nominal 1, and both rate
values equal to 1.

## RateSet

Represents one successful, non-empty BNM response and its use in a conversion.

| Field | Type | Constraints and meaning |
|---|---|---|
| `requested_date` | date | The initial date requested, calculated in `Europe/Chisinau`. |
| `lookup_date` | date | The date query that returned this response; may precede `requested_date` by at most seven days. |
| `effective_date` | date | Required date parsed from BNM's `ValCurs Date`; this is the displayed rate date. |
| `source` | string | Identifies National Bank of Moldova as the provider. |
| `source_url` | string | BNM endpoint used to retrieve the response. |
| `rates` | map[string, CurrencyRate] | Non-empty map keyed by currency code; includes synthetic MDL. |
| `origin` | enum | `current-date`, `earlier-date`, or `cache`; distinguishes live, prior-date, and cached use. |

An empty or invalid response is not a `RateSet` and must not replace the persistent cache.
When loading a saved response, set `origin` to `cache` while preserving its effective date.

## ConversionRequest

Represents the user's requested conversion.

| Field | Type | Constraints and meaning |
|---|---|---|
| `amount` | Decimal | Required, finite, and greater than zero. |
| `source_code` | string | Required code present in the selected `RateSet`. |
| `target_code` | string | Required code present in the selected `RateSet`; may equal `source_code`. |

Empty, non-numeric, zero, negative, and non-finite amounts are rejected before calculation.

## ConversionResult

Represents the user-visible result.

| Field | Type | Constraints and meaning |
|---|---|---|
| `input_amount` | Decimal | Original validated amount. |
| `source_code` | string | Source currency code. |
| `target_code` | string | Target currency code. |
| `amount` | Decimal | Final amount rounded to `0.01` with `ROUND_HALF_UP`. |
| `effective_date` | date or null | Effective date of the `RateSet` used; null for an identity conversion that uses no exchange rate. |
| `source` | string or null | BNM provider for a rate-based result; null when no exchange rate was needed. |
| `origin` | enum or null | Rate-set origin (`current-date`, `earlier-date`, or `cache`); null for identity conversion. |

## Conversion Rule

For rate-based conversions, calculate each unit quote as `value_mdl / nominal`. Convert the
source amount to MDL using the source unit quote, divide by the target unit quote, and round
only the final displayed target amount to two decimal places using `ROUND_HALF_UP`.

For equal source and target codes, return the entered amount rounded to two decimal places and
mark the result as requiring no exchange rate.

## Cache Record

The local JSON cache stores the last successful non-empty `RateSet`: schema version,
requested/lookup/effective dates, source metadata, and each rate's code, name, numeric code,
nominal, and MDL value. Decimal values are serialized as strings and parsed back as `Decimal`.
A failed request, empty feed, or invalid XML never replaces the existing record.
