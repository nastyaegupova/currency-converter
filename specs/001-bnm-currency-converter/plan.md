# Implementation Plan: BNM Currency Converter

**Branch**: `specs` | **Feature**: `001-bnm-currency-converter` | **Date**: 2026-12-09 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-bnm-currency-converter/spec.md`

## Summary

Build a small Python desktop currency converter with Tkinter. It retrieves and parses official
BNM XML rates, converts through MDL while accounting for each currency's nominal, and presents
the result rounded to two decimal places using `Decimal` with `ROUND_HALF_UP`. It requests rates
for today's date in the `Europe/Chisinau` time zone and checks preceding dates one at a time when
BNM returns no rates. Each request has a 5-second timeout and the whole search has a 10-second
deadline. On timeout, network failure, invalid feed data, or exhausted search, the app offers its
persistent JSON cache or clearly reports that rates are unavailable. The GUI only calls testable
non-UI functions and renders their outcomes.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: Python standard library (`tkinter`, `urllib.request`,
`xml.etree.ElementTree`, `json`, `decimal`, `pathlib`, `datetime`, `zoneinfo`, `threading`,
`queue`, and `time`). Add the `tzdata` package on Windows when an IANA time-zone database is
not otherwise available. Use `pytest` for development tests only.

**Storage**: A local JSON cache file, `rates_cache.json`, beside the application launcher.

**Testing**: `python -m pytest` from the repository root; core behavior is tested without opening
a GUI window.

**Target Platform**: Desktop systems with Python 3.11+ and Tkinter available; development and
verification on Windows.

**Project Type**: Python desktop application.

**Performance Goals**: Each BNM request times out after 5 seconds; the complete date fallback
search has a 10-second monotonic deadline. The UI remains responsive throughout.

**Constraints**: Request today's date in Chisinau time using `DD.MM.YYYY`. If the valid response
has no rates, step back by one calendar day, for at most seven days before today. Display the
effective date returned with the rate set actually used. Convert through MDL using each rate's
nominal. Round only the final displayed amount to `0.01` with `ROUND_HALF_UP`. Persist only
successful, non-empty rate data; never overwrite a valid cache with an empty or failed response.
On timeout, network failure, invalid feed data, or an exhausted search, offer cached data if
available; otherwise report that rates are unavailable. Keep runtime dependencies in the
standard library except for conditional Windows time-zone data.

**Scale/Scope**: Single-user desktop app; currencies are those published by BNM plus MDL as the
reference currency. No account, payment, or historical-date-picker features.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Gate | Status |
|---|---|---|
| Simplicity | Standard-library runtime; only the requested pytest development dependency; keep the application structure small. | PASS |
| Resilience | Bound network waits, isolate them from the UI thread, handle invalid/empty/malformed responses, and report actionable messages. | PASS |
| Testability | Keep fetching/parsing, conversion, validation, and cache operations outside the GUI; run unit tests with one command. | PASS |
| Transparency | Show BNM source, effective date, and whether rates are cached or from an earlier available date. | PASS |
| Caching | Persist the last successful response locally and preserve it across restarts and failed/empty fetches. | PASS |
| Git Workflow | Use `specs`, `implementation`, and `tests` for their named stages; merge each into `main` only via pull request and use meaningful commit messages. | PASS |
| Application Scope | Deliver a graphical desktop app, not a console-only application. | PASS |

No constitution violations are identified. The workspace is not a Git repository, so the branch
names below are planning decisions; no branches are created in this workspace.

### Branch Workflow

| Stage | Branch | Changes | Merge policy |
|---|---|---|---|
| Specification | `specs` | `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `tasks.md` | Pull request to `main` |
| Application | `implementation` | `app.py` and `currency_converter/` application modules | Pull request to `main` |
| Unit tests | `tests` | `tests/`, test fixtures, and test-only configuration | Pull request to `main` |

Commits on each stage branch MUST have meaningful messages. No stage may merge directly to
`main`; every merge requires a reviewed pull request.

Tests-first describes task authoring order only, not branch merge order. Merge the `specs`
branch first, then `implementation`, then `tests`, each through its own pull request. Tests may
be authored before implementation, but the `tests` branch is merged after the implementation.

## Project Structure

### Documentation (this feature)

```text
specs/001-bnm-currency-converter/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── bnm-feed.md
│   └── user-interface.md
└── tasks.md
```

### Source Code (repository root)

```text
app.py
currency_converter/
├── __init__.py
├── gui.py
├── service.py
├── rates.py
├── conversion.py
├── validation.py
├── cache.py
└── models.py
tests/
├── test_rates.py
├── test_service.py
├── test_conversion.py
├── test_validation.py
└── test_cache.py
README.md
requirements.txt
requirements-dev.txt
.gitignore
rates_cache.json       # created locally at runtime; not committed
```

**Structure Decision**: Use one small Python package with a top-level launcher. The Tkinter UI
validates inputs through `validation.py`, calls the testable non-UI service, and renders returned
states only. The service coordinates rate fetching, date fallback, caching, and conversion;
network/XML handling, arithmetic, validation, and JSON persistence remain outside the GUI.
Network work runs off the Tk event loop and results return to the UI thread through a queue.
Unit tests exercise core modules without creating a Tk window. The JSON cache sits beside
`app.py` as requested.
