# data-drift-monitor

[![CI](https://github.com/Skrutz-Z/data-drift-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/Skrutz-Z/data-drift-monitor/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A small, dependency-light tool that answers one question for every column of a
dataset: **has the data changed since the model or report was built?**

It compares a **reference** dataset (the data a model was trained on, or last
month's data) with a **current** dataset (today's data). For each column it
computes effect sizes and significance tests, assigns a severity of `ok`,
`warn` or `alert`, and writes a Markdown or JSON report. The exit code tells a
CI job whether to fail.

## Contents

- [Why it exists](#why-it-exists)
- [Architecture at a glance](#architecture-at-a-glance)
- [Features](#features)
- [Quick start](#quick-start)
- [Usage](#usage)
- [Example report](#example-report)
- [How the checks work](#how-the-checks-work)
- [Design decisions](#design-decisions)
- [Limitations](#limitations)
- [Project layout](#project-layout)
- [Development](#development)
- [Roadmap](#roadmap)
- [License](#license)

## Why it exists

Models and dashboards fail quietly when their inputs drift. A feature's scale
changes after an upstream release, a categorical field gains a new value, or a
null rate jumps because a join broke. Each of these produces no error, just
worse predictions. This project makes those changes visible per column, with a
clear threshold, before they reach users.

## Architecture at a glance

The system has four layers. Each layer depends only on the one below it.

```text
   reference.csv ──┐                                   ┌──────────────────┐
                   ├──► Input layer ──► Check layer ──►│ Severity layer   │──► Exit code
   current.csv ────┘    (pandas)       (monitor.py)    │ (ok/warn/alert)  │    0 / 1 / 2
                                           │           └────────┬─────────┘
                                           ▼                    ▼
                                  Statistics layer        Report layer
                                  (stats.py)              (report.py: Markdown, JSON)
```

| Layer | Module | Responsibility |
|---|---|---|
| Input | `cli.py`, `pandas` | Read CSVs, validate arguments, map errors to exit code 3 |
| Check | `monitor.py` | Decide each column's kind (numeric or categorical), run the right tests, handle nulls and schema changes |
| Statistics | `stats.py` | Pure functions: PSI, KS test, chi-square, Jensen-Shannon divergence |
| Severity | `monitor.py` | Turn effect sizes into `ok`, `warn` or `alert`, and escalate on null shifts and category changes |
| Report | `report.py` | Render results as a Markdown table or JSON for people and pipelines |

`data.py` is a separate helper that makes a reproducible demo dataset with
planted drift. The smoke test and the README example use it.

For the component-level view, data flow, and extension points, see
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Features

- **Per-column checks** for numeric and categorical columns, chosen from the
  reference dtype.
- **Population Stability Index (PSI)** as the primary effect size, with
  quantile bins for numbers and category shares for text.
- **Significance tests:** two-sample Kolmogorov-Smirnov for numbers and
  chi-square for categories. Their p-values are reported as supporting evidence.
- **Null-rate tracking:** a change of more than 5 percentage points raises at
  least `warn`.
- **Schema checks:** a missing column, a changed type, an all-null column, or
  a new or vanished category each get an explicit note and severity.
- **Two report formats**, Markdown for humans and JSON for dashboards.
- **CI-friendly exit codes:** `0` all ok, `1` at least one warning, `2` at
  least one alert, `3` invalid input.
- **Reproducible demo** that plants known drift, so the behavior is testable.

## Quick start

Requires Python 3.10 or newer.

```bash
git clone https://github.com/Skrutz-Z/data-drift-monitor.git
cd data-drift-monitor
pip install -e ".[dev]"

drift-monitor demo --out demo
drift-monitor check --reference demo/reference.csv --current demo/current.csv \
  --markdown demo/report.md --json demo/report.json
echo $?   # prints 2: the demo data has planted alerts
```

## Usage

```bash
# Check every column the reference has
drift-monitor check --reference ref.csv --current today.csv

# Check selected columns and write reports
drift-monitor check --reference ref.csv --current today.csv \
  --columns latency_ms plan country --markdown report.md --json report.json

# Tune thresholds (defaults shown)
drift-monitor check --reference ref.csv --current today.csv \
  --psi-warn 0.10 --psi-alert 0.25 --alpha 0.01 --bins 10
```

Use it from Python:

```text
from drift_monitor import check_drift, overall_severity
from drift_monitor.report import to_markdown

results = check_drift(reference_df, current_df, columns=["latency_ms", "plan"])
print(overall_severity(results))      # "ok", "warn" or "alert"
print(to_markdown(results))
```

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Every checked column is `ok` |
| 1 | At least one column is `warn`, and none is `alert` |
| 2 | At least one column is `alert` |
| 3 | Invalid input: missing file, unknown column, or bad threshold |

In CI, a job can fail on code 2 and only annotate on code 1.

## Example report

Output of `drift-monitor demo`, which plants drift in five columns:

| Column | Kind | PSI | p-value | Severity | Notes |
|---|---|---:|---:|---|---|
| latency_ms | numeric | 0.442 | 4.8e-165 | ALERT | KS test significant (D=0.274) |
| age | numeric | 0.002 | 0.92 | WARN | null rate moved from 2.0% to 15.4% |
| plan | categorical | 0.713 | 0 | ALERT | chi-square significant |
| country | categorical | 3.160 | 7.2e-187 | ALERT | new categories: BR |
| referrer | categorical | 0.000 | 0.56 | OK | - |

The `age` column has no distribution change, so its PSI is near zero. It is still
flagged, because the share of missing values rose sharply. Summary numbers
(PSI, p-values) are shown per column so a reader can see why each severity was
assigned.

## How the checks work

**Population Stability Index.** For numeric columns, the reference sample sets
bin edges at its own deciles. The current sample is put into the same bins.
PSI is the sum over bins of `(current share − reference share) × ln(current share / reference share)`,
with a small epsilon so empty bins do not divide by zero. For categories, the
same formula runs over the union of observed categories, so a new category
contributes a large term.

**Severity thresholds.** `psi >= 0.25` is `alert`. `0.10 <= psi < 0.25` is `warn`.
Below 0.10 is `ok`, unless a null-rate change or a new or vanished category
escalates it to `warn`.

**Significance tests.** The KS test compares the two numeric samples. The
chi-square test checks whether the category mix depends on the dataset. Both
are reported. Severity does not depend on them, because with tens of thousands
of rows a trivial shift becomes "significant".

**Missing values** are excluded from PSI and tests. Null rates are reported
separately.

## Design decisions

- **PSI decides severity, p-values inform.** Significance rises with sample
  size, so a p-value alone would alert on noise in large tables. PSI is a
  magnitude measure with conventional cut-offs, so it is easier to explain to
  owners of the data.
- **Open-ended outer bins.** Values outside the reference range still count, so
  a shift past the historical maximum is measured rather than dropped.
- **A constant reference is handled explicitly.** A column that was always the
  same value gets a band around that value, so any later change is detected.
- **Escalation for schema-level changes.** A new category or a null-rate jump
  can matter even when PSI is small, so those raise at least `warn`.
- **Pure statistics module.** `stats.py` has no I/O and no pandas-specific
  behavior beyond conversion, so each function is unit-tested on synthetic
  samples.
- **Deterministic demo.** The demo uses a fixed seed, which makes the planted
  drift and the expected severities part of the test suite.

## Limitations

- Compares marginal distributions only. It does not detect changes in the
  relationship between columns, such as a feature that stays the same but
  stops predicting the target. Joint drift checks are a planned extension.
- Assumes the reference and current data are independent samples. Repeated
  measures on the same entities need a different test.
- Thresholds are conventions, not calibrated to a cost. Tune them per dataset
  using a period you know was stable.
- Continuous high-cardinality text is not handled. Such columns should be
  excluded with `--columns`.
- No time-series scheduling or alert delivery. The tool returns codes and
  reports, and a scheduler or CI job is responsible for acting on them.

## Project layout

```text
data-drift-monitor/
├── src/drift_monitor/
│   ├── __init__.py    public API
│   ├── stats.py       PSI, KS, chi-square, Jensen-Shannon
│   ├── monitor.py     per-column checks and severity
│   ├── report.py      Markdown and JSON renderers
│   ├── data.py        reproducible demo data with planted drift
│   ├── cli.py         `drift-monitor` command
│   └── __main__.py    `python -m drift_monitor`
├── tests/             unit tests for stats, monitor and CLI
├── docs/ARCHITECTURE.md
├── .github/workflows/ci.yml
├── pyproject.toml
├── CHANGELOG.md
├── CONTRIBUTING.md
└── LICENSE
```

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
ruff format --check src tests
pytest -q
```

CI runs lint and tests on Python 3.10 and 3.12, then runs the demo and checks
for exit code 2.

## Roadmap

- Joint drift between columns, such as a conditional-distribution check.
- Calibrated thresholds from a stable reference period.
- An HTML report with charts.
- Optional JSON Lines input for streaming batches.

## License

MIT. See [LICENSE](LICENSE).
