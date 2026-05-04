"""Layer A — Welch one-sample t-test on CAR vs zero, per (sector × sign × horizon).

Bonferroni-K = 11 sectors × 2 signs × 3 horizons = 66.
Critical |t| at α=0.05 two-sided after Bonferroni: t_crit ≈ 3.04 (large-df).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

HORIZON_COLS = ("CAR_1d", "CAR_5d", "CAR_21d")


def bonferroni_critical_t(k: int = 66, alpha: float = 0.05) -> float:
    """Two-sided critical t at α/k under large-df normal approx."""
    return float(stats.norm.ppf(1.0 - (alpha / k) / 2.0))


def layer_a_test(
    panel_df: pd.DataFrame,
    horizons: tuple[str, ...] = HORIZON_COLS,
    n_min: int = 20,
    bonferroni_k: int = 66,
    alpha: float = 0.05,
) -> pd.DataFrame:
    """Run Welch t-tests on each (sector × sign × horizon) cell.

    Output columns:
      sector, sign, horizon, n, mean_CAR, std_CAR, t, p, eligible (n≥n_min),
      pass_bonf, pass_bonf_eligible (eligible AND pass_bonf).
    """
    t_crit = bonferroni_critical_t(k=bonferroni_k, alpha=alpha)
    results = []
    sectors = sorted(panel_df["gsector"].dropna().unique())
    for sector in sectors:
        for sign in (1, -1):
            for h_col in horizons:
                cell = panel_df[
                    (panel_df["gsector"] == sector) & (panel_df["sign"] == sign)
                ][h_col].dropna()
                n = int(len(cell))
                if n == 0:
                    results.append({
                        "sector": int(sector), "sign": sign, "horizon": h_col,
                        "n": 0, "mean_CAR": np.nan, "std_CAR": np.nan,
                        "t": np.nan, "p": np.nan,
                        "eligible": False, "pass_bonf": False, "pass_bonf_eligible": False,
                    })
                    continue
                mean = float(cell.mean())
                std = float(cell.std(ddof=1)) if n > 1 else np.nan
                if n > 1 and std > 0:
                    t_stat, p_val = stats.ttest_1samp(cell, 0.0)
                    t_stat = float(t_stat)
                    p_val = float(p_val)
                else:
                    t_stat, p_val = np.nan, np.nan
                eligible = n >= n_min
                pass_bonf = (not np.isnan(t_stat)) and (abs(t_stat) >= t_crit)
                results.append({
                    "sector": int(sector), "sign": sign, "horizon": h_col,
                    "n": n, "mean_CAR": mean, "std_CAR": std,
                    "t": t_stat, "p": p_val,
                    "eligible": eligible, "pass_bonf": pass_bonf,
                    "pass_bonf_eligible": eligible and pass_bonf,
                })
    return pd.DataFrame(results)


def layer_a_summary(results: pd.DataFrame, bonferroni_k: int = 66) -> dict:
    """Summary diagnostics for Phase 1 trigger #2 (PASS cells ≥ 5)."""
    eligible = results[results["eligible"]]
    pass_eligible = results[results["pass_bonf_eligible"]]
    return {
        "bonferroni_k": bonferroni_k,
        "critical_t_2sided": round(bonferroni_critical_t(k=bonferroni_k), 4),
        "n_cells_total": int(len(results)),
        "n_cells_eligible": int(len(eligible)),
        "n_cells_pass_bonf_eligible": int(len(pass_eligible)),
        "phase1_trigger_2_pass_min_5": bool(len(pass_eligible) >= 5),
        "pass_eligible_cells": pass_eligible[["sector", "sign", "horizon", "n", "mean_CAR", "t", "p"]]
            .to_dict(orient="records"),
        "ineligible_count_by_reason": {
            "n_lt_n_min": int((results["n"] > 0).sum() - len(eligible) + (results["n"] == 0).sum()),
        },
    }
