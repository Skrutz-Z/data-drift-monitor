# Architecture

This document describes how `data-drift-monitor` is put together and why. The
README has the short version; this file covers the detail.

## Goals and non-goals

Goals:

- Flag, per column, when a dataset has moved away from a reference.
- Keep every decision explainable: each severity comes with the numbers behind it.
- Stay small, with few dependencies, pure statistics, and deterministic tests.
- Be usable from a shell in CI, and from Python in a notebook or pipeline.

Non-goals:

- Joint or multivariate drift, model-performance monitoring, and alert delivery.
  These belong in a surrounding system, and the extension points below show where.

## Components

```text
+-----------------------------------------------------------+
|  cli.py  (argparse)                                       |
|    check  -> read CSVs -> check_drift -> write reports    |
|    demo   -> data.make_demo_frames -> write CSVs          |
+----------------------------+------------------------------+
                             |
                             v
+-----------------------------------------------------------+
|  monitor.py                                               |
|    check_drift()     validates thresholds, loops columns  |
|    _check_column()   kind selection, nulls, schema checks |
|    _severity_from_psi() + escalation rules                |
|    summarize(), overall_severity()                        |
+----------------------------+------------------------------+
                             |
                             v
+-----------------------------------------------------------+
|  stats.py  (pure functions, no I/O)                       |
|    population_stability_index   numeric PSI on quantiles  |
|    categorical_psi              PSI over category union   |
|    ks_test                      two-sample KS             |
|    chi_square_pvalue            category independence     |
|    categorical_js_divergence    bounded 0..1 divergence   |
+-----------------------------------------------------------+

+-----------------------------------------------------------+
|  report.py   to_markdown(), to_json()  (pure rendering)   |
+-----------------------------------------------------------+
```

## Data flow

1. `cli.main` parses arguments and reads both CSVs with pandas. A read failure
   or invalid threshold returns exit code `3` and a message on stderr.
2. `check_drift` validates `0 < psi_warn < psi_alert` and `0 < alpha < 1`, then
   resolves the column list. Unknown reference columns are an input error.
3. For each column, `_check_column` does the following in order:
   1. Compute null rates for both sides, and note a shift above 5 points.
   2. Return `empty` if either side has no non-null values.
   3. Return `dtype-changed` if one side is numeric and the other is not.
   4. For numeric columns, compute PSI and the KS test.
      For categorical columns, compute PSI, the chi-square p-value, and the new
      and vanished categories.
   5. Map PSI to a severity, then escalate `ok` to `warn` on a null shift or a
      category change.
4. The list of `ColumnDrift` records goes to `summarize`, `overall_severity`,
   and the renderers. The CLI maps the overall severity to an exit code.

Missing columns are reported as `alert` with kind `missing`, rather than raising,
so one bad column does not hide the rest of the report.

## Key data types

`ColumnDrift` is a frozen dataclass with these fields:

| Field | Meaning |
|---|---|
| `column` | Column name |
| `kind` | `numeric`, `categorical`, `missing`, `dtype-changed`, or `empty` |
| `psi` | Population Stability Index, or `None` when not computable |
| `p_value` | Test p-value for the kind, or `None` |
| `null_rate_reference`, `null_rate_current` | Fraction of nulls on each side |
| `severity` | `ok`, `warn` or `alert` |
| `notes` | Human-readable reasons, in order |

## Decisions and trade-offs

| Decision | Alternative considered | Why this way |
|---|---|---|
| PSI sets severity | Severity from p-values | P-values shrink with sample size, so large tables would alert on noise |
| Quantile bins from reference | Equal-width bins | Quantiles keep bins populated and comparable across skewed data |
| Open outer bins | Clip to reference range | Keeps out-of-range values in the measure |
| Epsilon in shares | Drop empty bins | Keeps PSI finite and comparable when a category vanishes |
| Escalation for null and category change | PSI only | Schema changes matter even when distributions barely move |
| Missing column is a result | Raise | One bad column should not hide the rest of the report |

## Failure modes

| Situation | Behavior |
|---|---|
| Empty CSV or no non-null values | `empty` kind, `alert` |
| Column present in reference only | `missing`, `alert` |
| Numeric reference, text current (or the reverse) | `dtype-changed`, `alert` |
| Constant reference column | Band around its value, so any change is detected |
| Threshold misconfigured | `ValueError` before any work, exit code `3` |
| Unreadable file | `OSError` mapped to exit code `3` |

## Extension points

- **New test:** add a function to `stats.py`, call it from `_check_column`,
  and extend `ColumnDrift.notes`. Keep it pure so it can be tested on samples.
- **New output:** add a renderer next to `report.py`. It only needs the
  `ColumnDrift` list.
- **Joint drift:** a new module that takes two column sets and checks their
  conditional distributions. It would reuse `ColumnDrift` for its results.
- **Large data:** reading in chunks and merging bin counts would let PSI run on
  files that do not fit in memory. The bin edges come from a reference sample,
  so only counts need to be merged.

## Testing strategy

- `tests/test_stats.py` checks each statistic on synthetic samples with known
  answers: identical samples give PSI near zero, a shift increases PSI,
  constant references are handled, and divergence stays within 0 and 1.
- `tests/test_monitor.py` checks planted drift from the demo, unchanged columns,
  escalation rules, schema failures, and threshold validation.
- `tests/test_cli.py` runs the full pipeline through `main`, checks exit codes
  and report files, and covers the input-error path.
- CI runs the demo through the installed command and asserts exit code 2.
