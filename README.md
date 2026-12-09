# BNM Currency Converter

Desktop currency converter built with Python and Tkinter using official exchange rates from the National Bank of Moldova (BNM).

## Data Source

Exchange rates are retrieved from the official National Bank of Moldova (BNM) XML feed:

`https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY`

- Requests use today's date in the `Europe/Chisinau` time zone.
- If BNM returns no rates for the requested date (for example, on weekends or holidays), the application steps back one calendar day at a time (up to 7 days) and uses the latest available rates, clearly displaying the effective date returned by BNM.
- Each BNM request has a 5-second timeout, and the complete fallback search has a 10-second total deadline.
- Moldovan leu (`MDL`) is included as a 1:1 reference currency alongside the currencies published by BNM.

## Prerequisites

- Python 3.10+ (3.11+ recommended) with Tkinter available.
- On Windows, `tzdata` is required so `ZoneInfo("Europe/Chisinau")` resolves without a system IANA time-zone database.

## Installation

Install runtime and development dependencies from the repository root:

```powershell
python -m pip install -r requirements-dev.txt
```

For runtime-only installation:

```powershell
python -m pip install -r requirements.txt
```

## Launch GUI

```powershell
python app.py
```

## Caching, Offline Fallback, and Restart Behavior

- Every successful, non-empty BNM response is saved locally to `rates_cache.json` beside `app.py`.
- Failed requests, timeouts, malformed XML responses, and empty-rate responses never overwrite the last successful cache.
- If BNM cannot be reached (or times out / returns invalid data) after a restart or during a session:
  - When `rates_cache.json` contains a valid saved rate set, the application notifies you of the error and offers to use the cached rates, showing **National Bank of Moldova (BNM)** as the source, the saved **effective date**, and a clear notice that cached rates are **not current live rates**.
  - When no cached rates are available (or if you decline cached rates), the application identifies **National Bank of Moldova (BNM)** as the source, states that no usable rate or effective date is available, and performs no rate-based conversion.
  - Same-currency conversions (where source and target currencies are identical) still succeed without needing an exchange rate.
- Once network connectivity is restored, click **Refresh Rates** to fetch live BNM rates and update `rates_cache.json`.

## Run Unit Tests

```powershell
python -m pytest
```
