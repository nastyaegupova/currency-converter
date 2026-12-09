# Research: BNM Currency Converter

## BNM XML Feed and MDL Rates

**Decision**: Fetch the public BNM XML endpoint with a `date=DD.MM.YYYY` query. Parse the
`ValCurs` root's `Date` attribute and each `Valute` entry's `NumCode`, `CharCode`, `Nominal`,
`Name`, and `Value` fields. Treat `Value` as the MDL quote for `Nominal` units of that currency;
derive the unit quote as `Value / Nominal`. Add MDL as a synthetic reference rate of 1 MDL per
MDL because it is not listed as a `Valute` in the sampled response.

**Rationale**: The official feed response is an XML document with those fields. For example, the
sample dated 09.12.2026 includes ALL with `Nominal=10` and `Value=2.2455`, so the unit quote is
0.22455 MDL per ALL. The returned `ValCurs Date` is the effective date to display, even when it
differs from the date requested.

**Alternatives considered**: Treating every `Value` as a one-unit quote was rejected because it
would produce incorrect conversions for currencies whose nominal is 10 or 100. Using a second
currency API was rejected because the feature requires the official BNM feed.

**Source**: [BNM XML response for 09.12.2026](https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=09.12.2026)

## Chisinau Date Selection

**Decision**: Determine today's request date using `ZoneInfo("Europe/Chisinau")`. If the valid
XML response contains no `Valute` entries, request the previous calendar date, one day at a
time, through seven days before today. The first non-empty response is the latest available
response in that search window.

**Rationale**: The request date must follow Chisinau's calendar, not the computer's potentially
different local date. Python's `zoneinfo` uses system IANA data or the `tzdata` package; Windows
may not include an IANA database, so include `tzdata` as a conditional Windows dependency.

**Alternatives considered**: Using the host's local date was rejected because it may differ from
Chisinau's date or DST rules. A fixed UTC offset was rejected because it does not track daylight
saving transitions.

**Source**: [Python 3.11 `zoneinfo` documentation](https://docs.python.org/3.11/library/zoneinfo.html)

## Request Deadlines and Tkinter Responsiveness

**Decision**: Use `urllib.request.urlopen` with a timeout of at most 5 seconds for each request
and enforce a 10-second total fallback-search deadline using a monotonic clock. Perform the
blocking service call in a worker thread. The UI thread receives the completed result through a
queue and applies it from the Tk event loop.

**Rationale**: The per-request timeout bounds a blocking network operation; the separate total
deadline bounds a multi-date search. Tkinter's event loop must remain available to process user
input, so network work does not run in a widget callback on the UI thread.

**Alternatives considered**: A synchronous request in the UI event handler was rejected because
it can make the window unresponsive. Relying only on the per-request timeout was rejected
because several date lookups could exceed the total deadline.

**Sources**: [Python 3.11 `urllib.request.urlopen`](https://docs.python.org/3.11/library/urllib.request.html#urllib.request.urlopen);
[Python 3.11 Tkinter threading model](https://docs.python.org/3.11/library/tkinter.html#threading-model)

## Conversion Precision

**Decision**: Use `Decimal` values parsed from XML text. Convert through MDL using each currency's
unit quote, then round only the final displayed amount to `0.01` with `ROUND_HALF_UP`.

**Rationale**: Decimal arithmetic preserves base-10 rate values and supports the explicitly
requested rounding rule. Rounding only the final result avoids accumulating display rounding
in intermediate steps.

**Alternatives considered**: Binary floating point and rounding each intermediate conversion
were rejected because they can introduce avoidable representation or accumulated rounding
differences.

**Source**: [Python 3.11 `decimal` documentation](https://docs.python.org/3.11/library/decimal.html#rounding-modes)

## Branch Workflow

**Decision**: Keep specification artifacts on `specs`, application modules on `implementation`,
and unit tests/fixtures on `tests`. Merge each stage into `main` only through a pull request.

**Rationale**: This follows the user's stage-to-branch mapping and the constitution's separate
branch and pull-request requirements.

**Alternatives considered**: A single feature branch for all stages was rejected because it
would not represent the required stage separation.
