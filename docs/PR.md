# feat: independent local QA workbench

## Summary

Implement a generic QA control center with an independent API, session-scoped SQLite storage and a structured interface for project import and test execution.

## Changes

- Project discovery and bounded ZIP/folder import.
- Configurable catalog, opt-in project commands and HTTP checks.
- Execution state machine, cancellation and structured findings.
- On-demand PDF and JSON reporting.
- Local-only privacy boundaries, ephemeral storage and test coverage.

## Validation

Run the integration suite and verify the browser workflow described in QA.md.

## Commit sugerido

feat: implement local QA workbench with project automation and reports
