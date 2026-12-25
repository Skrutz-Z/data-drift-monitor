import numpy as np
import pandas as pd
import pytest

from drift_monitor import check_drift, overall_severity, summarize
from drift_monitor.data import make_demo_frames


@pytest.fixture(scope="module")
def demo_results():
    reference, current = make_demo_frames()
    return {r.column: r for r in check_drift(reference, current)}


def test_planted_drift_is_alerted(demo_results):
    assert demo_results["latency_ms"].severity == "alert"
    assert demo_results["plan"].severity == "alert"
    assert demo_results["country"].severity == "alert"


def test_unchanged_column_is_ok(demo_results):
    assert demo_results["referrer"].severity == "ok"


def test_null_rate_shift_warns_and_is_noted(demo_results):
    age = demo_results["age"]
    assert age.severity == "warn"
    assert any("null rate" in note for note in age.notes)


def test_new_category_is_named(demo_results):
    assert any("BR" in note for note in demo_results["country"].notes)


def test_same_data_is_all_ok():
    reference, _ = make_demo_frames(seed=3)
    results = check_drift(reference, reference.copy())
    assert overall_severity(results) == "ok"
    assert summarize(results) == {"ok": len(results), "warn": 0, "alert": 0}


def test_missing_column_is_alert():
    ref = pd.DataFrame({"x": [1.0, 2.0, 3.0], "y": [1.0, 2.0, 3.0]})
    cur = pd.DataFrame({"x": [1.0, 2.0, 3.0]})
    results = {r.column: r for r in check_drift(ref, cur)}
    assert results["y"].kind == "missing"
    assert results["y"].severity == "alert"


def test_dtype_change_is_alert():
    ref = pd.DataFrame({"x": [1.0, 2.0, 3.0]})
    cur = pd.DataFrame({"x": ["a", "b", "c"]})
    (result,) = check_drift(ref, cur)
    assert result.kind == "dtype-changed"
    assert result.severity == "alert"


def test_all_null_column_is_alert():
    ref = pd.DataFrame({"x": [1.0, 2.0]})
    cur = pd.DataFrame({"x": [np.nan, np.nan]})
    (result,) = check_drift(ref, cur)
    assert result.severity == "alert"
    assert result.kind == "empty"


def test_unknown_reference_column_raises():
    ref = pd.DataFrame({"x": [1.0, 2.0]})
    with pytest.raises(ValueError):
        check_drift(ref, ref, columns=["nope"])


@pytest.mark.parametrize("warn,alert", [(0.3, 0.2), (0, 0.2), (0.1, 0.1)])
def test_threshold_validation(warn, alert):
    ref = pd.DataFrame({"x": [1.0, 2.0]})
    with pytest.raises(ValueError):
        check_drift(ref, ref, psi_warn=warn, psi_alert=alert)
