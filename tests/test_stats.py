import numpy as np
import pandas as pd
import pytest

from drift_monitor import stats


def test_psi_is_near_zero_for_same_distribution():
    rng = np.random.default_rng(0)
    a = rng.normal(size=20_000)
    b = rng.normal(size=20_000)
    assert stats.population_stability_index(a, b) < 0.01


def test_psi_grows_with_shift():
    rng = np.random.default_rng(1)
    ref = rng.normal(size=10_000)
    small = stats.population_stability_index(ref, rng.normal(0.2, 1, 10_000))
    large = stats.population_stability_index(ref, rng.normal(1.0, 1, 10_000))
    assert 0 < small < large
    assert large > 0.25


def test_psi_handles_constant_reference():
    assert stats.population_stability_index([5.0] * 50, [5.0] * 50) == pytest.approx(0, abs=1e-9)
    assert stats.population_stability_index([5.0] * 50, [7.0] * 50) > 0.25


def test_psi_ignores_nulls_and_rejects_empty():
    value = stats.population_stability_index([1, 2, 3, None, np.nan], [1, 2, 3])
    assert value == pytest.approx(0, abs=0.05)
    with pytest.raises(ValueError):
        stats.population_stability_index([np.nan], [1.0])


def test_psi_rejects_too_few_bins():
    with pytest.raises(ValueError):
        stats.population_stability_index([1, 2], [1, 2], bins=1)


def test_ks_detects_shift_and_not_sameness():
    rng = np.random.default_rng(2)
    _, p_same = stats.ks_test(rng.normal(size=3000), rng.normal(size=3000))
    _, p_shift = stats.ks_test(rng.normal(size=3000), rng.normal(0.5, 1, 3000))
    assert p_same > 0.01
    assert p_shift < 1e-6


def test_categorical_psi_counts_new_category():
    ref = pd.Series(["a", "b"] * 500)
    cur = pd.Series(["a", "b", "c"] * 333)
    assert stats.categorical_psi(ref, cur) > 0.25
    assert stats.categorical_psi(ref, ref) == pytest.approx(0, abs=1e-9)


def test_js_divergence_bounds():
    same = stats.categorical_js_divergence(pd.Series(["a", "b"]), pd.Series(["a", "b"]))
    disjoint = stats.categorical_js_divergence(pd.Series(["a"]), pd.Series(["b"]))
    assert same == pytest.approx(0, abs=1e-9)
    assert disjoint == pytest.approx(1, abs=1e-9)


def test_chi_square_single_category_is_not_significant():
    assert stats.chi_square_pvalue(pd.Series(["x"] * 10), pd.Series(["x"] * 10)) == 1.0
