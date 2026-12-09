# BNM XML Feed Contract

## Request

- **Method**: HTTP GET
- **URL**: `https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY`
- **Date parameter**: `DD.MM.YYYY`; the initial value is today's date in `Europe/Chisinau`.
- **Request timeout**: At most 5 seconds per request.
- **Search deadline**: At most 10 seconds for the complete date fallback search.
- **Fallback dates**: If a valid response has no `Valute` entries, request the preceding calendar
  date, one day at a time, for up to seven days before the initial date. Stop on the first
  non-empty response.

## Successful Response

The response is XML. A sampled response has this structure:

```xml
<ValCurs Date="09.12.2026" name="Official exchange rate">
  <Valute ID="64">
    <NumCode>008</NumCode>
    <CharCode>ALL</CharCode>
    <Nominal>10</Nominal>
    <Name>Albanian lek</Name>
    <Value>2.2455</Value>
  </Valute>
</ValCurs>
```

The root `Date` is the effective date of the rates actually used. Each `Valute` provides a
currency code, optional numeric code, name, nominal, and value. `Value` is the MDL amount for
`Nominal` units of that currency; its unit quote is `Value / Nominal`. The feed does not include
MDL in the sampled response, so add MDL as a synthetic 1:1 reference rate.

Parse decimal values directly from their text representation. A response is usable only if the
root date is valid and it contains at least one valid currency entry.

## Empty, Invalid, and Failed Responses

- A well-formed `ValCurs` with no `Valute` entries is an empty-rate response and triggers the
  preceding-date search.
- Malformed XML, missing required fields, invalid numbers, or an invalid effective date are
  source-data errors, not empty-rate responses; report them and end the search.
- A request timeout, transport failure, or exhausted 10-second deadline ends the search.
- On a timeout, transport failure, invalid response, or exhausted search, offer the last
  successful cached rate set if present; otherwise identify BNM as the source and state that no
  usable rate or effective date is available.
- A failed, empty, or invalid response must not replace the cache.

## Returned Core Result

The non-UI rate service returns a `RateSet` as defined in [data-model.md](../data-model.md),
including requested date, lookup date, effective date, BNM source, rates, and provenance.
Prior-date results retain the actual BNM `ValCurs Date` and are labeled as earlier-date rates.
