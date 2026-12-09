# Report: BNM Currency Converter (Spec-Driven Development)

## 1. Data source choice
I used the official XML feed of the National Bank of Moldova (BNM). It is the
official source of MDL exchange rates, needs no API key and is free. Rates are
quoted against MDL with a nominal (for example 10 or 100 units), which the spec
and the code handle explicitly. I chose this source myself as the default.

## 2. Models used
- Specifications (constitution, spec, plan, tasks, analyze): GitHub Copilot Chat
  in VS Code with GitHub Spec Kit. I did not change or record the model there.
- Implementation stage (Google Antigravity): Gemini 4 Hydrogen (Medium).
- Unit tests stage (Google Antigravity): Gemini 4 Hydrogen (Medium).
The other models in the Antigravity model list (Gemini 4 Carbon, Gemini 4 Neon,
Claude Opus 5.5, Claude Sonnet 5.5) are paid and were not available on my plan,
so I did not try them.

## 3. What the agent got right the first time
- The application launched on the first run without errors and loaded the
  current BNM rates.
- The Convert button is disabled until the fields are filled.
- The code is split into modules (models, validation, conversion, rates, cache,
  service, gui) as described in plan.md.
- 62 of 63 unit tests passed on the first run.
- Input validation, a normal conversion and the Swap button worked correctly in
  the window when I tried them.

## 4. Where the agent made mistakes and what I fixed manually
- The test test_fetch_latest_rates_enforces_10_second_total_deadline expected
  three requests ([5.0, 5.0, 1.5]). With the fake clock readings 0.0, 4.0, 8.5
  and 10.1 the code correctly makes two requests ([5.0, 1.5]) and stops when the
  10 second deadline is reached. The application code was right and the test was
  wrong. I fixed the expected value in the test manually (one line).
- The agent verified only that all modules import. It did not run the
  application, so it never found out whether the window works. I ran it myself.
- Environment mismatch: Python on my computer is 3.10.3, while the plan says
  3.11+. The tzdata package was missing for the Europe/Chisinau time zone on
  Windows, so a Windows-only tzdata dependency was added to requirements.txt.
- The agent left task T026 (run python -m pytest) unchecked because it could not
  run the tests with the application files present; I ran the tests and marked
  it done.

## 5. How close the code is to the specification
All application tasks and test tasks in tasks.md are done (T001-T026) and the
code follows the structure in plan.md. The logic (BNM parsing, nominal handling,
forward and reverse conversion, rounding, input validation, same currency,
empty or invalid feed, fallback to previous days, cache and offline fallback)
is covered by 63 unit tests that pass with `python -m pytest`.
Manual checks in the window: I entered invalid text (abc), entered a valid
amount (100) and pressed Convert, and used the Swap button. All three worked as
described in the specification.
Not checked by hand: the offline dialog with the saved rate (no network). This
behavior is covered only by unit tests.
Known deviation: Python 3.10.3 was used instead of the planned 3.11+.
