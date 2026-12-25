# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - 2026-12-25

### Added

- Per-column drift checks for numeric and categorical columns.
- Population Stability Index, two-sample KS test, chi-square test, and
  Jensen-Shannon divergence in `drift_monitor.stats`.
- Severity levels `ok`, `warn` and `alert`, with escalation for null-rate shifts
  and new or vanished categories.
- Markdown and JSON reports.
- `drift-monitor check` and `drift-monitor demo` commands with CI exit codes.
- Reproducible demo dataset with planted drift.
- Unit tests, CI on Python 3.10 and 3.12, and a CLI smoke test.
