# Tasks: BNM Currency Converter

**Input**: Design documents from `specs/001-bnm-currency-converter/`

**Prerequisites**: `plan.md` and `spec.md`; design details are in `data-model.md`,
`contracts/`, `research.md`, and `quickstart.md`.

**Tests**: Unit-test tasks are included for `rates`, `conversion`, `validation`, and `cache`, as
requested. Service orchestration is also tested. Run the suite with `python -m pytest`.

**Organization**: Tasks are grouped by user story and ordered tests-first within each story.
Follow the plan's stage branches: specification artifacts on `specs`, application modules on
`implementation`, and unit tests/fixtures on `tests`. Merge each stage into `main` only through
a pull request; use meaningful commit messages. Tests-first is authoring order only; branch
merge order is `specs`, then `implementation`, then `tests`.

## Phase 1: Setup

**Purpose**: Create the application skeleton, dependency files, usage documentation, and cache
ignore rules.

- [ ] T001 [P] Create the top-level launcher in `app.py` and package initializer in `currency_converter/__init__.py`.
- [ ] T002 [P] Add conditional Windows `tzdata` runtime dependency in `requirements.txt` and include `-r requirements.txt` plus `pytest` in `requirements-dev.txt`.
- [ ] T003 [P] Document installation, GUI launch, `python -m pytest`, and the BNM source in `README.md`; ignore `rates_cache.json`, bytecode, and pytest artifacts in `.gitignore`.

---

## Phase 2: Foundational

**Purpose**: Define shared domain types before implementing user stories.

- [ ] T004 Define `CurrencyRate` and `RateSet` in `currency_converter/models.py` with fields and constraints cited from `data-model.md`: `CurrencyRate.code`, `CurrencyRate.name`, `CurrencyRate.numeric_code`, `CurrencyRate.nominal`, `CurrencyRate.value_mdl`, `CurrencyRate.unit_value_mdl`, `RateSet.requested_date`, `RateSet.lookup_date`, `RateSet.effective_date`, `RateSet.source`, `RateSet.source_url`, `RateSet.rates`, and `RateSet.origin`.
- [ ] T005 Define `ConversionRequest` and `ConversionResult` in `currency_converter/models.py` with fields and constraints cited from `data-model.md`: `ConversionRequest.amount`, `ConversionRequest.source_code`, `ConversionRequest.target_code`, `ConversionResult.input_amount`, `ConversionResult.source_code`, `ConversionResult.target_code`, `ConversionResult.amount`, `ConversionResult.effective_date`, `ConversionResult.source`, and `ConversionResult.origin`.

**Checkpoint**: Shared types are ready; user-story work can begin.

---

## Phase 3: User Story 1 - Convert an amount (Priority: P1) - MVP

**Goal**: Convert positive amounts in either direction with nominal-aware BNM rates, two-decimal
`ROUND_HALF_UP` results, and clear rate details.

**Independent Test**: With a mocked, valid BNM XML response, convert between two currencies and
reverse the conversion; verify nominal handling, two-decimal rounding, source/effective date,
same-currency behavior, invalid-input feedback, and disabled Convert button. Core tests run
without a network connection or Tk window.

### Tests for User Story 1

Write tests before their implementations and verify the new tests fail for the missing behavior.

- [x] T006 [P] [US1] Add representative BNM XML fixture and parser tests for effective date, currency fields, nominal values, MDL reference rate, and malformed input in `tests/fixtures/bnm_sample.xml` and `tests/test_rates.py`.
- [x] T007 [P] [US1] Test forward/reverse MDL-based conversion, nominal handling, same-currency identity, and `ROUND_HALF_UP` boundaries in `tests/test_conversion.py`.
- [x] T008 [P] [US1] Test positive finite amounts, empty/whitespace/text/zero/negative/non-finite amounts, and selected currency-code validation in `tests/test_validation.py`.
- [x] T009 [P] [US1] Test successful online conversion orchestration and returned rate provenance with mocked rate data in `tests/test_service.py`.

### Implementation for User Story 1

- [ ] T010 [P] [US1] Implement BNM URL construction, one-date HTTP fetching, XML parsing, Decimal rate values, synthetic MDL, and per-request 5-second timeout in `currency_converter/rates.py`; validate `CurrencyRate.code`, `CurrencyRate.name`, `CurrencyRate.numeric_code`, `CurrencyRate.nominal`, `CurrencyRate.value_mdl`, `CurrencyRate.unit_value_mdl`, `RateSet.requested_date`, `RateSet.lookup_date`, `RateSet.effective_date`, `RateSet.source`, `RateSet.source_url`, `RateSet.rates`, and `RateSet.origin` according to `data-model.md`.
- [ ] T011 [P] [US1] Implement amount and currency-selection validation in `currency_converter/validation.py`, enforcing `ConversionRequest.amount`, `ConversionRequest.source_code`, and `ConversionRequest.target_code` from `data-model.md`.
- [ ] T012 [P] [US1] Implement nominal-aware conversion through MDL, same-currency identity, and final-only `ROUND_HALF_UP` rounding in `currency_converter/conversion.py`; produce `ConversionResult.input_amount`, `ConversionResult.source_code`, `ConversionResult.target_code`, `ConversionResult.amount`, `ConversionResult.effective_date`, `ConversionResult.source`, and `ConversionResult.origin` as defined in `data-model.md`.
- [ ] T013 [US1] Implement non-UI online conversion orchestration in `currency_converter/service.py`, calling rates, validation, and conversion functions without importing Tkinter.
- [ ] T014 [US1] Build the conversion form, required-field button state, validation feedback, and result/date/source rendering in `currency_converter/gui.py` according to `contracts/user-interface.md`.
- [ ] T015 [US1] Wire `app.py` to start the Tkinter UI and run blocking service work off the UI event loop, delivering outcomes back to widgets through the Tk event loop.

**Checkpoint**: Users can perform and reverse an online conversion without the UI freezing.

---

## Phase 4: User Story 2 - Handle unavailable or unpublished rates (Priority: P2)

**Goal**: Recover from empty-date responses, bounded date searching, and network failures; offer
cached rates without misrepresenting their date or freshness.

**Independent Test**: With mocked empty responses and a populated prior-date response, verify
the latest available date within the seven preceding calendar days is used. Separately simulate
timeouts, transport failures, and the 10-second search deadline with and without cached data;
verify a clear cached-rate offer or unavailable-rates message.

### Tests for User Story 2

Write tests before their implementations and verify the new tests fail for the missing behavior.

- [x] T016 [P] [US2] Test Chisinau "today" selection, empty-response backtracking one day at a time through seven previous days, 5-second per-request timeout, and the 10-second total deadline in `tests/test_rates.py`.
- [x] T017 [P] [US2] Test service outcomes for timeout, transport failure, invalid feed, exhausted deadline, cached-rate offer, and no-cache messaging that identifies BNM as the source and says no usable rate or effective date is available in `tests/test_service.py`.
- [x] T018 [P] [US2] Test JSON cache save/load and confirm empty or failed rate data never replaces the last successful record in `tests/test_cache.py`.

### Implementation for User Story 2

- [ ] T019 [P] [US2] Implement Chisinau-date selection and empty-response fallback through at most seven preceding calendar dates with a monotonic 10-second total deadline in `currency_converter/rates.py`; stop and report malformed or invalid feed data rather than treating it as empty, per `contracts/bnm-feed.md`.
- [ ] T020 [P] [US2] Implement JSON serialization and loading for the last successful non-empty rate set in `currency_converter/cache.py`, preserving `RateSet.requested_date`, `RateSet.lookup_date`, `RateSet.effective_date`, `RateSet.source`, `RateSet.source_url`, `RateSet.rates`, `CurrencyRate.code`, `CurrencyRate.name`, `CurrencyRate.numeric_code`, `CurrencyRate.nominal`, and `CurrencyRate.value_mdl` as defined in `data-model.md`; set the loaded `RateSet.origin` to `cache` and do not overwrite valid data on empty or failed fetches.
- [ ] T021 [US2] Extend `currency_converter/service.py` to coordinate fallback, cache access, explicit cached-rate choice, and unavailable outcomes without GUI dependencies.
- [ ] T022 [US2] Render timeout/network/invalid-feed/deadline messages and the user's cached-rate choice in `currency_converter/gui.py`; when neither live nor cached rates can be used, identify BNM as the source and state that no usable rate or effective date is available, per `contracts/user-interface.md`.

**Checkpoint**: Empty responses and network failures lead to clear, non-crashing fallback behavior.

---

## Phase 5: User Story 3 - Reuse rates after restarting (Priority: P3)

**Goal**: Make a successful cached BNM response available as an explicit fallback in a fresh
application session.

**Independent Test**: Save a successful response, create a fresh cache and service instance
using the same local JSON file, simulate network failure, and verify that the saved rates,
effective date, and BNM source are offered as cached.

### Tests for User Story 3

- [x] T023 [US3] Test persistence across fresh cache/service instances and offline fallback using a temporary `rates_cache.json` in `tests/test_cache.py` and `tests/test_service.py`.

### Implementation for User Story 3

- [ ] T024 [US3] Configure `app.py` and `currency_converter/service.py` to use `rates_cache.json` beside `app.py` so a newly started application can offer the saved rate set after a live request fails.
- [ ] T025 [US3] Document restart/offline fallback steps, expected cached-rate date/source labels, and recovery behavior in `README.md`.

**Checkpoint**: A successful response remains available and clearly identified after restart.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Verify the complete test suite and the documented manual scenarios.

- [ ] T026 Run `python -m pytest` and validate the online, identity, invalid-input, earlier-date, timeout/cache, unavailable-rates, and restart scenarios in `specs/001-bnm-currency-converter/quickstart.md`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies; T001-T003 can run in parallel.
- **Foundational (Phase 2)**: Depends on Setup; T004-T005 block all user-story work.
- **User Story 1 (Phase 3)**: Depends on the foundational models; provides the online conversion
  and UI path.
- **User Story 2 (Phase 4)**: Extends US1 with date fallback and cached-rate outcomes.
- **User Story 3 (Phase 5)**: Extends US2 by validating the cache through fresh application
  instances.
- **Polish (Phase 6)**: Depends on the desired user stories being complete.

### User Story Dependencies

- **US1 (P1)**: Starts after T004-T005; no dependency on another user story.
- **US2 (P2)**: Depends on US1's rate access, service, and GUI.
- **US3 (P3)**: Depends on US2's cache persistence and fallback integration.

### Within Each User Story

- Write and run the story's tests before its implementation tasks.
- In US1, T006-T009 can run in parallel; after tests are written, T010-T012 can run in parallel,
  followed by service and UI integration.
- In US2, T016-T018 can run in parallel; after tests are written, T019-T020 can run in parallel,
  followed by service and UI integration.
- In US3, T023 validates persistence before T024 wires the fresh-start flow; T025 documents the
  finished behavior.

### Dependency Graph

```text
T001-T003 -> T004-T005
T004-T005 -> T006-T009 -> T010-T012 -> T013 -> T014-T015
T015 -> T016-T018 -> T019-T020 -> T021 -> T022
T022 -> T023 -> T024 -> T025 -> T026
```

---

## Parallel Execution Examples

### User Story 1

```text
After T004-T005:
T006 -> tests/fixtures/bnm_sample.xml, tests/test_rates.py
T007 -> tests/test_conversion.py
T008 -> tests/test_validation.py
T009 -> tests/test_service.py

After the tests are in place:
T010 -> currency_converter/rates.py
T011 -> currency_converter/validation.py
T012 -> currency_converter/conversion.py
```

### User Story 2

```text
T016 -> tests/test_rates.py
T017 -> tests/test_service.py
T018 -> tests/test_cache.py

After the tests are in place:
T019 -> currency_converter/rates.py
T020 -> currency_converter/cache.py
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Setup and Foundational phases.
2. Complete User Story 1, including unit tests for rates, conversion, validation, and service.
3. Validate online and reverse conversion, same-currency handling, required-field state, and
   invalid-input feedback.
4. Stop at the US1 checkpoint; the result is the smallest usable converter MVP.

### Incremental Delivery

1. Setup and shared models establish the project.
2. US1 delivers a working online converter.
3. US2 adds empty-date, timeout, network, and cache fallback behavior.
4. US3 verifies cache use after restart.
5. Run the full suite and the documented manual scenarios.
