"""Synthetic reference and current datasets for demos and the smoke test."""

from __future__ import annotations

import numpy as np
import pandas as pd


def make_demo_frames(n: int = 5000, seed: int = 7) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (reference, current) where current has planted drift.

    Planted drift:
      latency_ms  shifts up (log-normal location and scale change)  -> alert
      plan        upsell: mix moves to pro and team                             -> alert
      country     new category "BR" appears                          -> alert
      age         null rate rises from about 2% to 15%               -> warn
      referrer    unchanged                                          -> ok
    """
    rng = np.random.default_rng(seed)

    reference = pd.DataFrame(
        {
            "latency_ms": rng.lognormal(3.5, 0.4, n),
            "age": rng.normal(40, 12, n).round(),
            "plan": rng.choice(["free", "pro", "team"], n, p=[0.6, 0.3, 0.1]),
            "country": rng.choice(["US", "IN", "GB", "DE"], n, p=[0.5, 0.25, 0.15, 0.1]),
            "referrer": rng.choice(["search", "email"], n, p=[0.7, 0.3]),
        }
    )
    reference.loc[rng.random(n) < 0.02, "age"] = np.nan

    current = pd.DataFrame(
        {
            "latency_ms": rng.lognormal(3.8, 0.5, n),
            "age": rng.normal(40, 12, n).round(),
            "plan": rng.choice(["free", "pro", "team"], n, p=[0.2, 0.5, 0.3]),
            "country": rng.choice(["US", "IN", "GB", "DE", "BR"], n, p=[0.4, 0.25, 0.1, 0.1, 0.15]),
            "referrer": rng.choice(["search", "email"], n, p=[0.7, 0.3]),
        }
    )
    current.loc[rng.random(n) < 0.15, "age"] = np.nan
    return reference, current
