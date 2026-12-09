<!--
Sync Impact Report
Version change: unversioned scaffold -> 1.0.0 (initial complete constitution)
Modified principles: None; the previous document contained only unresolved placeholders.
Added principles: Simplicity, Resilience, Testability, Transparency, Caching, Git Workflow.
Added sections: Application Scope, Verification Requirements.
Removed sections: None.
Follow-up TODOs: Confirm the original ratification date.
-->
# Currency Converter Constitution

## Core Principles

### I. Simplicity
The application MUST use a minimal set of dependencies and keep its codebase small. New
dependencies and abstractions MUST be justified by a concrete need.

### II. Resilience
The application MUST remain usable and MUST NOT crash when network requests fail, input is
invalid, or a source response is empty. It MUST show a clear, user-friendly message explaining
the problem and any action the user can take.

### III. Testability
Response parsing, conversion calculations, and input validation MUST be implemented separately
from the UI and covered by unit tests. The unit test suite MUST be runnable with one documented
command so core behavior can be verified consistently.

### IV. Transparency
Every exchange rate shown to the user MUST identify its effective date and data source, including
when the rate comes from cached data. When no rate is available, the UI MUST clearly identify the
source and state that a rate or its date is unavailable rather than implying current data.

### V. Caching
The application MUST store the last successful, non-empty source response locally and retain it
across restarts. A failed or empty response MUST NOT replace the last successful cached response.

### VI. Git Workflow
Each development stage MUST use a separate branch. Commits MUST have meaningful messages, and
changes MUST reach `main` only through a pull request.

## Application Scope

The application MUST provide a graphical user interface as a desktop or web application.
A console-only application is out of scope.

## Verification Requirements

Changes to response parsing, conversion calculations, or input validation MUST include or update
unit tests for the affected behavior. Reviewers MUST be able to run the core unit tests with the
single documented command required by the Testability principle.

## Governance

This constitution takes precedence over conflicting project practices. Amendments MUST be made
through a pull request, document the rationale and affected principles, and receive review for
compliance before merging. Changes that remove or materially redefine a principle require a
MAJOR version increment; adding a principle or materially expanding its requirements requires a
MINOR increment; clarifications and non-semantic wording changes require a PATCH increment.
Every implementation pull request MUST be reviewed against the applicable principles, and any
exception MUST be explicitly justified and approved in that pull request.

**Version**: 1.0.0 | **Ratified**: TODO(RATIFICATION_DATE): original adoption date unknown | **Last Amended**: 2026-12-09
