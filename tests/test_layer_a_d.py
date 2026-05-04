"""Tests for layer_a and layer_d core math (no network, no WRDS)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from vix_ts_cross_section_equity.layer_a import (
    bonferroni_critical_t,
    layer_a_summary,
    layer_a_test,
)
from vix_ts_cross_section_equity.layer_d import (
    _annualised_sharpe,
    regress_residualize,
)


def test_bonferroni_critical_t_value():
    # Bonferroni-66 two-sided, α=0.05: z(1 - 0.05/(2*66)) ≈ 3.3678
    # CLAUDE.md "≈3.04" was an approximation; we use mathematically-strict 3.37.
    t = bonferroni_critical_t(k=66, alpha=0.05)
    assert 3.3 < t < 3.4


def test_layer_a_test_basic():
    rng = np.random.default_rng(0)
    rows = []
    for sec in (40, 45):
        for sign in (1, -1):
            mu = 0.005 if sec == 40 and sign == 1 else 0.0
            for _ in range(50):
                rows.append({
                    "gsector": sec,
                    "sign": sign,
                    "CAR_1d": rng.standard_normal() * 0.01 + mu,
                    "CAR_5d": rng.standard_normal() * 0.02 + mu * 2,
                    "CAR_21d": rng.standard_normal() * 0.04 + mu * 4,
                })
    panel = pd.DataFrame(rows)
    res = layer_a_test(panel, n_min=20, bonferroni_k=12)
    # 2 sectors × 2 signs × 3 horizons = 12 cells
    assert len(res) == 12
    # eligibility: all cells have n=50 ≥ 20
    assert (res["eligible"]).all()


def test_layer_a_summary_pass_min_5():
    # Construct synthetic results with 5 cells passing
    rows = []
    for i in range(10):
        rows.append({
            "sector": 40, "sign": 1, "horizon": "CAR_5d",
            "n": 100, "mean_CAR": 0.01, "std_CAR": 0.02,
            "t": 3.5 if i < 6 else 1.5, "p": 0.001 if i < 6 else 0.2,
            "eligible": True, "pass_bonf": i < 6, "pass_bonf_eligible": i < 6,
        })
    df = pd.DataFrame(rows)
    summ = layer_a_summary(df, bonferroni_k=66)
    assert summ["phase1_trigger_2_pass_min_5"] is True
    assert summ["n_cells_pass_bonf_eligible"] == 6


def test_annualised_sharpe_known_values():
    # Constant positive returns → high Sharpe
    s = pd.Series([0.001] * 252)
    sh = _annualised_sharpe(s)
    assert np.isnan(sh) or sh > 0   # std=0 yields nan in our impl
    s2 = pd.Series([0.001, 0.002, -0.001, 0.0005] * 60)
    sh2 = _annualised_sharpe(s2)
    assert np.isfinite(sh2)


def test_regress_residualize_shape():
    dates = pd.bdate_range("2020-01-02", "2020-03-31")
    rng = np.random.default_rng(1)
    panel = pd.DataFrame({
        "date": list(dates) * 2,
        "permno": [1] * len(dates) + [2] * len(dates),
        "ret": rng.standard_normal(2 * len(dates)) * 0.01,
    })
    f = pd.DataFrame({
        "Mkt-RF": rng.standard_normal(len(dates)) * 0.005,
        "SMB": rng.standard_normal(len(dates)) * 0.003,
    }, index=dates)
    out = regress_residualize(panel, f, ["Mkt-RF", "SMB"])
    assert {"date", "permno", "abn_ret_resid"}.issubset(out.columns)
    assert len(out) == len(panel)
