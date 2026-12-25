"""Per-column drift checks and severity assignment."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import pandas as pd
from pandas.api.types import is_bool_dtype, is_numeric_dtype

from drift_monitor import stats

SEVERITIES = ("ok", "warn", "alert")
NULL_SHIFT_THRESHOLD = 0.05


@dataclass(frozen=True)
class ColumnDrift:
    """Drift result for one column."""

    column: str
    kind: str  # "numeric", "categorical", "missing", "dtype-changed", or "empty"
    psi: float | None
    p_value: float | None
    null_rate_reference: float | None
    null_rate_current: float | None
    severity: str
    notes: tuple[str, ...] = ()


def _is_numeric(series: pd.Series) -> bool:
    return bool(is_numeric_dtype(series) and not is_bool_dtype(series))


def _severity_from_psi(psi: float, psi_warn: float, psi_alert: float) -> str:
    if psi >= psi_alert:
        return "alert"
    if psi >= psi_warn:
        return "warn"
    return "ok"


def _check_column(
    name: str,
    ref: pd.Series,
    cur: pd.Series,
    *,
    psi_warn: float,
    psi_alert: float,
    alpha: float,
    bins: int,
) -> ColumnDrift:
    null_ref = float(ref.isna().mean())
    null_cur = float(cur.isna().mean())
    notes: list[str] = []
    escalate = False

    if abs(null_cur - null_ref) > NULL_SHIFT_THRESHOLD:
        notes.append(f"null rate moved from {null_ref:.1%} to {null_cur:.1%}")
        escalate = True

    if ref.dropna().empty or cur.dropna().empty:
        return ColumnDrift(
            name,
            "empty",
            None,
            None,
            null_ref,
            null_cur,
            "alert",
            tuple(notes + ["no non-null values to compare"]),
        )

    if _is_numeric(ref) != _is_numeric(cur):
        return ColumnDrift(
            name,
            "dtype-changed",
            None,
            None,
            null_ref,
            null_cur,
            "alert",
            tuple(notes + ["column type changed between reference and current"]),
        )

    if _is_numeric(ref):
        kind = "numeric"
        psi = stats.population_stability_index(ref, cur, bins=bins)
        ks_stat, p_value = stats.ks_test(ref, cur)
        if p_value < alpha:
            notes.append(f"KS test significant (D={ks_stat:.3f}, p={p_value:.2g})")
    else:
        kind = "categorical"
        psi = stats.categorical_psi(ref, cur)
        p_value = stats.chi_square_pvalue(ref, cur)
        ref_set = set(ref.dropna().astype(str))
        cur_set = set(cur.dropna().astype(str))
        new = sorted(cur_set - ref_set)
        gone = sorted(ref_set - cur_set)
        if new:
            notes.append(f"new categories: {', '.join(new[:5])}")
            escalate = True
        if gone:
            notes.append(f"categories no longer present: {', '.join(gone[:5])}")
            escalate = True
        if p_value < alpha:
            notes.append(f"chi-square significant (p={p_value:.2g})")

    severity = _severity_from_psi(psi, psi_warn, psi_alert)
    if severity == "ok" and escalate:
        severity = "warn"
    return ColumnDrift(name, kind, psi, p_value, null_ref, null_cur, severity, tuple(notes))


def check_drift(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    *,
    columns: Sequence[str] | None = None,
    psi_warn: float = 0.1,
    psi_alert: float = 0.25,
    alpha: float = 0.01,
    bins: int = 10,
) -> list[ColumnDrift]:
    """Compare every requested column of ``current`` against ``reference``."""
    if not 0 < psi_warn < psi_alert:
        raise ValueError("require 0 < psi_warn < psi_alert")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    names = list(columns) if columns is not None else list(reference.columns)
    results: list[ColumnDrift] = []
    for name in names:
        if name not in reference.columns:
            raise ValueError(f"column {name!r} is not in the reference data")
        if name not in current.columns:
            results.append(
                ColumnDrift(
                    name,
                    "missing",
                    None,
                    None,
                    None,
                    None,
                    "alert",
                    ("column missing from current data",),
                )
            )
            continue
        results.append(
            _check_column(
                name,
                reference[name],
                current[name],
                psi_warn=psi_warn,
                psi_alert=psi_alert,
                alpha=alpha,
                bins=bins,
            )
        )
    return results


def summarize(results: Sequence[ColumnDrift]) -> dict[str, int]:
    """Count columns per severity."""
    counts = Counter(r.severity for r in results)
    return {level: counts.get(level, 0) for level in SEVERITIES}


def overall_severity(results: Sequence[ColumnDrift]) -> str:
    """The worst severity across all columns, or "ok" when there are none."""
    worst = "ok"
    for result in results:
        if SEVERITIES.index(result.severity) > SEVERITIES.index(worst):
            worst = result.severity
    return worst
