"""Statistical primitives: PSI, KS, chi-square and Jensen-Shannon divergence."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps
from scipy.spatial.distance import jensenshannon

EPSILON = 1e-6


def _clean_numeric(values) -> np.ndarray:
    arr = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy(dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        raise ValueError("no non-null numeric values to compare")
    return arr


def _shares(counts: np.ndarray) -> np.ndarray:
    counts = counts.astype(float)
    return (counts + EPSILON) / (counts.sum() + EPSILON * counts.size)


def _psi_from_shares(expected: np.ndarray, actual: np.ndarray) -> float:
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def population_stability_index(reference, current, bins: int = 10) -> float:
    """PSI between two numeric samples, binned on reference quantiles.

    Rule of thumb: below 0.1 is stable, 0.1 to 0.25 is a moderate shift,
    above 0.25 is a major shift. The outer bins are open-ended so values
    outside the reference range still count.
    """
    if bins < 2:
        raise ValueError("bins must be at least 2")
    ref = _clean_numeric(reference)
    cur = _clean_numeric(current)
    inner = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1))[1:-1])
    if np.ptp(ref) == 0:
        # Constant reference: open a tiny band around its only value so
        # anything that moves off it lands in a different bin.
        eps = max(abs(float(ref[0])) * 1e-9, 1e-9)
        inner = np.array([ref[0] - eps, ref[0] + eps])
    k = inner.size + 1
    expected = _shares(np.bincount(np.digitize(ref, inner), minlength=k))
    actual = _shares(np.bincount(np.digitize(cur, inner), minlength=k))
    return _psi_from_shares(expected, actual)


def _category_counts(reference: pd.Series, current: pd.Series):
    ref = reference.dropna().astype(str)
    cur = current.dropna().astype(str)
    if ref.empty or cur.empty:
        raise ValueError("no non-null values to compare")
    categories = sorted(set(ref) | set(cur))
    ref_counts = ref.value_counts().reindex(categories, fill_value=0).to_numpy()
    cur_counts = cur.value_counts().reindex(categories, fill_value=0).to_numpy()
    return ref_counts, cur_counts


def categorical_psi(reference: pd.Series, current: pd.Series) -> float:
    """PSI over the union of categories. New or vanished categories add to it."""
    ref_counts, cur_counts = _category_counts(reference, current)
    return _psi_from_shares(_shares(ref_counts), _shares(cur_counts))


def categorical_js_divergence(reference: pd.Series, current: pd.Series) -> float:
    """Jensen-Shannon divergence in bits, between 0 (identical) and 1 (disjoint)."""
    ref_counts, cur_counts = _category_counts(reference, current)
    p = ref_counts / ref_counts.sum()
    q = cur_counts / cur_counts.sum()
    return float(jensenshannon(p, q, base=2) ** 2)


def ks_test(reference, current) -> tuple[float, float]:
    """Two-sample Kolmogorov-Smirnov test. Returns (statistic, p_value)."""
    result = sps.ks_2samp(_clean_numeric(reference), _clean_numeric(current))
    return float(result.statistic), float(result.pvalue)


def chi_square_pvalue(reference: pd.Series, current: pd.Series) -> float:
    """Chi-square test of independence between sample (reference, current) and category."""
    ref_counts, cur_counts = _category_counts(reference, current)
    if ref_counts.size < 2:
        return 1.0
    _, p_value, _, _ = sps.chi2_contingency(np.vstack([ref_counts, cur_counts]))
    return float(p_value)
