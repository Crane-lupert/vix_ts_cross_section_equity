"""Tests for slope_construct."""
from __future__ import annotations

import numpy as np
import pandas as pd

from vix_ts_cross_section_equity.slope_construct import (
    delta_slope,
    event_count_audit,
    event_indicator,
    primary_slope,
    primary_vs_robust_agreement,
    relax_threshold_if_needed,
    robust_pc1_slope,
)


def _toy_vix_df(n: int = 500, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2008-01-01", periods=n)
    base = 18.0 + 5.0 * rng.standard_normal(n).cumsum() / np.sqrt(n)
    df = pd.DataFrame({
        "VIX": np.maximum(8, base + rng.standard_normal(n) * 1.5),
        "VIX3M": np.maximum(9, base + 1.0 + rng.standard_normal(n) * 1.0),
        "VIX9D": np.maximum(7, base - 0.3 + rng.standard_normal(n) * 1.2),
        "VIX6M": np.maximum(10, base + 1.5 + rng.standard_normal(n) * 0.8),
    }, index=idx)
    return df


def test_primary_slope_is_diff():
    df = _toy_vix_df(50)
    s = primary_slope(df)
    assert s.name == "slope_primary"
    np.testing.assert_array_almost_equal(s.values, (df["VIX3M"] - df["VIX"]).values)


def test_robust_pc1_dimensions():
    df = _toy_vix_df(400)
    s = robust_pc1_slope(df, z_window=100)
    assert isinstance(s, pd.Series)
    # rolling z drops first window-1 rows; pc1 length matches dropna of z
    assert len(s) > 0
    assert len(s) <= len(df) - 99


def test_robust_pc1_sign_aligned():
    df = _toy_vix_df(400)
    s = robust_pc1_slope(df, z_window=100)
    primary = (df["VIX3M"] - df["VIX"]).reindex(s.index)
    assert primary.corr(s) >= 0  # alignment enforced


def test_event_indicator_shapes():
    df = _toy_vix_df(500)
    s = primary_slope(df)
    ev = event_indicator(delta_slope(s), sigma_window=100, k=2.0)
    assert {"delta", "sigma", "event", "sign"}.issubset(ev.columns)
    assert ev["event"].dtype == bool
    assert set(ev["sign"].unique()).issubset({-1, 0, 1})


def test_event_count_audit_consistency():
    df = _toy_vix_df(500)
    ev = event_indicator(delta_slope(primary_slope(df)), sigma_window=100, k=1.5)
    a = event_count_audit(ev)
    assert a["n_events"] == a["n_positive_shocks"] + a["n_negative_shocks"]


def test_relax_picks_first_passing_k():
    # Construct a series with very stable Δ → high k yields zero events
    rng = np.random.default_rng(42)
    s = pd.Series(rng.standard_normal(2000), index=pd.bdate_range("2008-01-01", periods=2000))
    s = s.cumsum()
    ds = s.diff()
    out_df, chosen_k, trail = relax_threshold_if_needed(
        ds, target_min_events=20, candidates_k=(3.0, 2.0, 1.5), sigma_window=100
    )
    assert chosen_k in {3.0, 2.0, 1.5}
    # at chosen_k events ≥ 20 if possible
    chosen_audit = next(t for t in trail if t["k"] == chosen_k)
    if chosen_audit["n_events"] >= 20:
        assert chosen_k == max(t["k"] for t in trail if t["n_events"] >= 20)


def test_primary_vs_robust_agreement():
    # Construct two event sets with known overlap and agreement
    idx = pd.bdate_range("2020-01-01", periods=10)
    p = pd.DataFrame({
        "event": [True, True, False, True, True, False, False, True, True, False],
        "sign": [1, -1, 0, 1, 1, 0, 0, -1, -1, 0],
    }, index=idx)
    r = pd.DataFrame({
        "event": [True, True, False, True, False, False, True, True, True, False],
        "sign": [1, 1, 0, 1, 0, 0, -1, -1, 1, 0],   # row 2 disagrees
    }, index=idx)
    a = primary_vs_robust_agreement(p, r)
    # Overlapping events: rows 0,1,3,7,8 = 5
    assert a["n_overlap_events"] == 5
    # Agree on rows 0,3,7 = 3 (row 1 disagrees, row 8 disagrees)
    assert a["n_agree"] == 3
    assert a["n_disagree"] == 2
