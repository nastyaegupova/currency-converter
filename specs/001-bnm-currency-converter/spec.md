# Feature Specification: BNM Currency Converter

**Feature ID**: `001-bnm-currency-converter`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "Build a currency converter with a graphical interface. The user enters an amount, selects a source currency and a target currency, and clicks a Convert button. The button is disabled until all required fields are filled. The app shows the conversion result, the exchange rate date and the data source. Exchange rates come from the official National Bank of Moldova (BNM) XML feed: https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY (published on working days, usually before 13:00 Chisinau time, valid for the next working day). Required behavior: (1) No network: the app does not crash, shows a clear message and, if cached data exists, offers to use the last successfully fetched rate with its date. (2) Weekends and holidays: if the source returns no rates for the selected date, the app uses the latest available rate and clearly tells the user. (3) Invalid input: negative amount, zero, letters or empty field show an error and no conversion is performed. (4) Same currency in both lists is handled without error. (5) Caching: the last successful source response is saved locally and survives an app restart. Conversion works in both directions."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Convert an amount (Priority: P1)

As a user, I want to enter an amount, select its source and target currencies, and convert it so
that I can see the equivalent amount using official exchange rates.

**Why this priority**: Currency conversion is the app's primary purpose.

**Independent Test**: With valid amount and currency selections and available BNM rates, complete
a conversion, verify its result and rate details, then repeat with the currencies reversed.

**Acceptance Scenarios**:

1. **Given** a positive amount, two selected currencies, and available rates, **When** the user
   clicks Convert, **Then** the app shows the converted amount, the rate's effective date, and
   BNM as the data source.
2. **Given** one or more required fields are empty, **When** the user views the form, **Then**
   Convert is disabled.
3. **Given** the same currency is selected as source and target, **When** the user converts a
   valid amount, **Then** the app returns the amount rounded to two decimal places using
   `ROUND_HALF_UP` without a conversion error.
4. **Given** a valid conversion has been performed in one direction, **When** the user reverses
   the source and target currencies, **Then** the app can perform the reverse conversion.
5. **Given** the amount is empty, non-numeric, zero, or negative, **When** the input is
   validated, **Then** the app shows an error and performs no conversion.

### User Story 2 - Handle unavailable or unpublished rates (Priority: P2)

As a user, I want clear guidance when BNM data cannot be retrieved or is not published for a
requested date, so that I can understand whether a conversion used current or older data.

**Why this priority**: Clear fallback behavior prevents users from mistaking stale rates for
current rates.

**Independent Test**: Simulate an empty response for a weekend or holiday and a separate network
failure; verify the latest available rate is identified in the first case and cached data is
offered in the second.

**Acceptance Scenarios**:

1. **Given** BNM returns no rates for the requested date and rates are available for an earlier
   date, **When** the app retrieves rates, **Then** it uses the latest available rates and
   clearly identifies their effective date and that an earlier date was used.
2. **Given** the network is unavailable and a successful response is cached, **When** the user
   requests a conversion, **Then** the app shows a clear network message and offers the cached
   rates with their effective date and source.
3. **Given** the network is unavailable and the user accepts the cached rates, **When** the
   conversion is performed, **Then** the result is clearly identified as using cached data.
4. **Given** BNM cannot be reached and no successful response is cached, **When** the user
   requests a conversion, **Then** the app shows a clear message and performs no rate-based
   conversion.

### User Story 3 - Reuse rates after restarting (Priority: P3)

As a user, I want the last successful BNM response to remain available after restarting the app,
so that I can choose to convert with those rates when the network is unavailable.

**Why this priority**: Persistent cached rates provide a useful fallback across app sessions.

**Independent Test**: Fetch a successful response, restart the app, disconnect the network, and
verify that the app offers the saved rates with their effective date.

**Acceptance Scenarios**:

1. **Given** the app has received a successful, non-empty BNM response, **When** the app is
   restarted, **Then** that response remains available as a fallback.
2. **Given** a successful response is cached and a later request fails or returns no rates,
   **When** the response is processed, **Then** the previous successful cache remains available.

### Edge Cases

- If the requested date falls on a weekend or holiday and BNM returns no rates, use the latest
  available rate and identify its effective date.
- If no earlier rate can be retrieved, show a clear message and do not produce a rate-based
  conversion.
- If a network failure occurs with no cached response, report that rates are unavailable and do
  not crash.
- If the user enters whitespace, letters, zero, or a negative amount, show validation feedback
  and do not produce a conversion.
- If the user selects the same currency twice, return the entered positive amount rounded to
  two decimal places using `ROUND_HALF_UP`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The app MUST provide a graphical form with an amount field, source-currency
  selection, target-currency selection, and a Convert button.
- **FR-002**: Convert MUST be disabled until the amount and both currency selections are filled.
- **FR-003**: The app MUST accept only positive numeric amounts. Empty, non-numeric, zero, and
  negative amounts MUST produce a clear validation error and MUST NOT produce a conversion.
- **FR-004**: The app MUST convert between supported currencies in either direction using BNM
  official exchange rates.
- **FR-005**: Selecting the same source and target currency MUST NOT cause an error; the result
  MUST equal the entered amount rounded to two decimal places using `ROUND_HALF_UP`.
- **FR-006**: The app MUST obtain official rates from the National Bank of Moldova XML feed:
  `https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY`.
- **FR-007**: The app MUST request rates for today's date in Chisinau time. If a valid response
  contains no rates, the app MUST step back one calendar day at a time for up to seven days
  before today, use the latest available rates, and clearly disclose that their effective date
  differs from the requested date. If no available rates can be retrieved, it MUST explain that
  conversion is unavailable.
- **FR-008**: Each BNM request MUST have a 5-second timeout, and the complete fallback search
  MUST have a 10-second total deadline. If a request times out, the network is unavailable, or
  the deadline expires, the app MUST remain usable and show a clear message. If cached rates
  exist, it MUST offer the user the option to use them and identify their effective date; it
  MUST NOT present them as current rates.
  If neither live nor cached rates can be used, the app MUST identify BNM as the source, state
  that no usable rate or effective date is available, and perform no rate-based conversion.
- **FR-009**: The app MUST show the effective date and data source for every rate-based result.
  Displayed results MUST be rounded to two decimal places using `ROUND_HALF_UP`. When cached
  rates are used, the app MUST identify them as cached. For a same-currency result, it MUST
  indicate that no exchange rate was needed.
- **FR-010**: The app MUST save the last successful, non-empty BNM response locally and preserve
  it across app restarts. A failed or empty response MUST NOT replace it.
- **FR-011**: Rate-response interpretation, conversion calculations, and input validation MUST
  be testable separately from the UI and covered by unit tests runnable with one documented
  command.

### Key Entities *(include if feature involves data)*

- **Conversion request**: The amount and selected source and target currencies supplied by the
  user.
- **Exchange-rate response**: Rates supplied by BNM, including their effective date and source;
  the last successful response may be retained for later fallback.
- **Conversion result**: The calculated target amount and, when rates are used, the effective
  date and source of those rates.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In all tested valid conversions with available rates, users receive a result in
  both directions, with the displayed amount matching the expected result rounded to two decimal
  places using `ROUND_HALF_UP`.
- **SC-002**: In 100% of tests using empty, non-numeric, zero, or negative amounts, the app shows
  an error and produces no conversion.
- **SC-003**: In 100% of rate-based conversion results, the effective rate date and data source
  are visible; cached and earlier-date fallbacks are explicitly identified.
- **SC-004**: In all tested weekend or holiday cases where the requested date has no rates and
  an earlier response is available within the seven preceding calendar days, the app uses the
  latest available response and identifies its effective date.
- **SC-005**: After a successful rate response and app restart, the last successful response is
  still available for the user's offline fallback choice.
- **SC-007**: A single documented command runs unit tests covering rate-response interpretation,
  conversion calculations, and input validation separately from the UI.

## Assumptions

- The initial version does not include a user-selectable historical-date field; it requests
  today's BNM rates using Chisinau time. BNM's supplied effective date is used for display.
- BNM rates are published on working days, usually before 13:00 Chisinau time, and are valid
  for the next working day. If no rates are returned for the requested date, the latest
  available published rates are used.
- The available currency choices are those supported by BNM's official rates, including
  Moldovan leu as the reference currency.
- Positive decimal amounts are valid. Displayed results are rounded to two decimal places using
  `ROUND_HALF_UP`.
