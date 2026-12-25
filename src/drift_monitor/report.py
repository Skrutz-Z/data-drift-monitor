"""Render drift results as Markdown or JSON."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Sequence

from drift_monitor.monitor import ColumnDrift, overall_severity, summarize

_ICON = {"ok": "OK", "warn": "WARN", "alert": "ALERT"}


def _fmt(value: float | None, spec: str) -> str:
    return "n/a" if value is None else format(value, spec)


def to_markdown(
    results: Sequence[ColumnDrift],
    *,
    title: str = "Data drift report",
    n_reference: int | None = None,
    n_current: int | None = None,
) -> str:
    lines = [f"# {title}", ""]
    if n_reference is not None and n_current is not None:
        lines += [f"Reference rows: {n_reference:,}. Current rows: {n_current:,}.", ""]
    lines += [f"**Overall severity: {_ICON[overall_severity(results)]}**", ""]
    counts = summarize(results)
    lines += [
        f"Columns checked: {len(results)} "
        f"(ok {counts['ok']}, warn {counts['warn']}, alert {counts['alert']}).",
        "",
        "| Column | Kind | PSI | p-value | Severity | Notes |",
        "|---|---|---:|---:|---|---|",
    ]
    for r in results:
        notes = "; ".join(r.notes).replace("|", "/") or "-"
        lines.append(
            f"| {r.column} | {r.kind} | {_fmt(r.psi, '.3f')} | "
            f"{_fmt(r.p_value, '.2g')} | {_ICON[r.severity]} | {notes} |"
        )
    lines += [
        "",
        "## How to read this",
        "",
        "- PSI below 0.10 is stable, 0.10 to 0.25 is a moderate shift, and 0.25 or more is major.",
        "- p-values come from a two-sample KS test (numeric) or a chi-square test (categorical).",
        "  Large samples can make small shifts significant, so PSI decides severity.",
        "- A null-rate change above 5 points, or a new or vanished category, raises at least WARN.",
        "",
    ]
    return "\n".join(lines)


def to_json(results: Sequence[ColumnDrift]) -> str:
    payload = {
        "overall_severity": overall_severity(results),
        "summary": summarize(results),
        "columns": [dataclasses.asdict(r) | {"notes": list(r.notes)} for r in results],
    }
    return json.dumps(payload, indent=2, default=float)
