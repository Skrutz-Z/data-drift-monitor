"""Command-line interface.

Exit codes for ``check``: 0 all ok, 1 at least one WARN, 2 at least one ALERT,
3 invalid input. ``demo`` exits 0.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from drift_monitor import __version__
from drift_monitor.data import make_demo_frames
from drift_monitor.monitor import check_drift, overall_severity, summarize
from drift_monitor.report import to_json, to_markdown

EXIT_CODES = {"ok": 0, "warn": 1, "alert": 2}
EXIT_INPUT_ERROR = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="drift-monitor", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="compare a current CSV against a reference CSV")
    check.add_argument("--reference", required=True, type=Path)
    check.add_argument("--current", required=True, type=Path)
    check.add_argument(
        "--columns", nargs="+", help="columns to check (default: all reference columns)"
    )
    check.add_argument("--psi-warn", type=float, default=0.10)
    check.add_argument("--psi-alert", type=float, default=0.25)
    check.add_argument("--alpha", type=float, default=0.01)
    check.add_argument("--bins", type=int, default=10)
    check.add_argument("--markdown", type=Path, help="write a Markdown report here")
    check.add_argument("--json", type=Path, dest="json_path", help="write a JSON report here")

    demo = sub.add_parser("demo", help="write a reference and a drifted current CSV")
    demo.add_argument("--out", required=True, type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "demo":
        args.out.mkdir(parents=True, exist_ok=True)
        reference, current = make_demo_frames()
        reference.to_csv(args.out / "reference.csv", index=False)
        current.to_csv(args.out / "current.csv", index=False)
        print(f"Wrote {args.out / 'reference.csv'} and {args.out / 'current.csv'}")
        return 0

    try:
        reference = pd.read_csv(args.reference)
        current = pd.read_csv(args.current)
        results = check_drift(
            reference,
            current,
            columns=args.columns,
            psi_warn=args.psi_warn,
            psi_alert=args.psi_alert,
            alpha=args.alpha,
            bins=args.bins,
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    if args.markdown:
        args.markdown.write_text(
            to_markdown(results, n_reference=len(reference), n_current=len(current)),
            encoding="utf-8",
        )
    if args.json_path:
        args.json_path.write_text(to_json(results), encoding="utf-8")

    counts = summarize(results)
    severity = overall_severity(results)
    print(f"overall={severity} ok={counts['ok']} warn={counts['warn']} alert={counts['alert']}")
    for r in results:
        if r.severity != "ok":
            print(
                f"  {r.severity.upper():5} {r.column}: "
                f"{'; '.join(r.notes) or 'PSI above threshold'}"
            )
    return EXIT_CODES[severity]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
