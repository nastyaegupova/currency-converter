# Quickstart: BNM Currency Converter

## Prerequisites

- Python 3.11 or newer with Tkinter available.
- On Windows, install `tzdata` through the runtime requirements so `Europe/Chisinau` is
  available when the system has no IANA time-zone database.
- Network access to the official BNM exchange-rate feed for live rates.

Confirm Tkinter is installed with:

```powershell
python -m tkinter
```

## Install

From the repository root, install the development dependencies (including runtime requirements):

```powershell
python -m pip install -r requirements-dev.txt
```

## Run the Application

```powershell
python app.py
```

The application requests today's rate date in Chisinau time. If BNM returns a valid empty
response, it checks prior dates one at a time, up to seven days before today. The displayed date
is the effective date returned by BNM for the rate set used.

## Run Unit Tests

```powershell
python -m pytest
```

Tests use representative XML fixtures and mocked network responses; the core suite does not
require a live BNM connection or a Tk window.

## Validation Scenarios

1. **Online conversion**: Convert a positive amount between two currencies in both directions.
   Verify each rate-based result shows BNM, the returned effective date, and two decimal places.
   Include a currency whose BNM nominal is greater than one.
2. **Identity conversion**: Select the same source and target and verify the amount is returned
   to two decimal places without a rate-based error.
3. **Input validation**: Try an empty amount, letters, zero, and a negative amount. Confirm
   Convert is disabled for missing required fields and invalid amounts never produce a result.
4. **Earlier-date rates**: Use a mocked empty response for today's date followed by a populated
   earlier response. Confirm the result identifies the effective date returned by BNM and that
   an earlier date was used.
5. **Timeout and cache**: With a successful response already cached, simulate a request timeout.
   Confirm the UI offers the saved rates with their effective date and identifies them as cached.
6. **Unavailable rates**: Simulate a timeout with no cache or a search that reaches its
   10-second deadline. Confirm a clear unavailable-rates message and no rate-based result.
7. **Restart persistence**: Fetch a successful response, close and restart the app, simulate
   network failure, and verify that the saved rates remain available as an explicit fallback.

For deterministic checks of date boundaries and deadlines, use mocked responses and a controlled
clock in unit tests rather than depending on the live BNM calendar or network timing.
