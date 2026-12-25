import json

import pandas as pd

from drift_monitor.cli import main


def test_demo_then_check_exits_with_alert(tmp_path):
    assert main(["demo", "--out", str(tmp_path)]) == 0
    code = main(
        [
            "check",
            "--reference",
            str(tmp_path / "reference.csv"),
            "--current",
            str(tmp_path / "current.csv"),
            "--markdown",
            str(tmp_path / "report.md"),
            "--json",
            str(tmp_path / "report.json"),
        ]
    )
    assert code == 2
    markdown = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Overall severity: ALERT" in markdown
    payload = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert payload["overall_severity"] == "alert"
    assert {c["column"] for c in payload["columns"]} == {
        "latency_ms",
        "age",
        "plan",
        "country",
        "referrer",
    }


def test_identical_files_exit_zero(tmp_path):
    df = pd.DataFrame({"x": range(200), "c": ["a", "b"] * 100})
    path = tmp_path / "same.csv"
    df.to_csv(path, index=False)
    assert main(["check", "--reference", str(path), "--current", str(path)]) == 0


def test_bad_input_exits_three(tmp_path, capsys):
    code = main(
        [
            "check",
            "--reference",
            str(tmp_path / "missing.csv"),
            "--current",
            str(tmp_path / "missing.csv"),
        ]
    )
    assert code == 3
    assert "error" in capsys.readouterr().err


def test_columns_option_limits_checks(tmp_path):
    main(["demo", "--out", str(tmp_path)])
    code = main(
        [
            "check",
            "--reference",
            str(tmp_path / "reference.csv"),
            "--current",
            str(tmp_path / "current.csv"),
            "--columns",
            "referrer",
        ]
    )
    assert code == 0
