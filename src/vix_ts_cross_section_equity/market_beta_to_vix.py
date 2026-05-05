"""market_beta_to_VIX residualization (F6 4-of-4 strict baseline component).

For each permno × date, compute 60d rolling β to ΔVIX. Then residualize daily ret:
  ret_resid = ret - β_to_VIX * ΔVIX_t - α (FF5+Mom OLS)

Returns the augmented residualized panel.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_delta_vix(vix_series: pd.Series) -> pd.Series:
    """Daily change in VIX (level points, not pct)."""
    s = vix_series.dropna().diff().rename("delta_vix")
    return s


def rolling_beta_to_vix(
    panel: pd.DataFrame,
    delta_vix: pd.Series,
    window: int = 60,
    min_periods: int = 30,
) -> pd.DataFrame:
    """Compute per-permno rolling β of ret on ΔVIX.

    Returns: long-format DataFrame with [date, permno, beta_vix].
    """
    panel = panel.sort_values(["permno", "date"]).copy()
    panel["date"] = pd.to_datetime(panel["date"])
    delta_vix.index = pd.to_datetime(delta_vix.index)

    panel = panel.merge(
        delta_vix.reset_index().rename(columns={"DATE": "date", delta_vix.name: "delta_vix"}),
        on="date",
        how="left",
    )

    out_rows = []
    for permno, g in panel.groupby("permno"):
        gg = g[["date", "ret", "delta_vix"]].dropna().copy()
        if len(gg) < min_periods:
            continue
        # Rolling cov(ret, delta_vix) / var(delta_vix)
        roll_cov = gg["ret"].rolling(window, min_periods=min_periods).cov(gg["delta_vix"])
        roll_var = gg["delta_vix"].rolling(window, min_periods=min_periods).var()
        beta = roll_cov / roll_var.replace(0, np.nan)
        out = pd.DataFrame({
            "date": gg["date"].values,
            "permno": permno,
            "beta_vix": beta.values,
        })
        out_rows.append(out)
    if not out_rows:
        return pd.DataFrame(columns=["date", "permno", "beta_vix"])
    return pd.concat(out_rows, ignore_index=True)


def residualize_with_vix_beta(
    panel: pd.DataFrame,
    factors: pd.DataFrame,
    delta_vix: pd.Series,
    factor_cols: list[str],
    return_col: str = "ret",
    out_col: str = "abn_ret_resid_vix",
) -> pd.DataFrame:
    """OLS residualize per-permno on factor_cols + ΔVIX.

    r_i,t = α_i + Σ β_i,k * f_k,t + γ_i * ΔVIX_t + ε_i,t

    Returns long-format [date, permno, abn_ret_resid_vix].
    """
    f = factors.copy()
    f.index = pd.to_datetime(f.index)
    p = panel.copy()
    p["date"] = pd.to_datetime(p["date"])

    p = p.merge(
        f[factor_cols].reset_index().rename(columns={"index": "date"}),
        on="date",
        how="left",
    )
    p = p.merge(
        delta_vix.rename("delta_vix").reset_index().rename(columns={delta_vix.index.name or "index": "date"}),
        on="date",
        how="left",
    )

    out = []
    cols_with_vix = factor_cols + ["delta_vix"]
    for _permno, g in p.groupby("permno"):
        gg = g.dropna(subset=[return_col] + cols_with_vix).copy()
        if len(gg) < len(cols_with_vix) + 5:
            gg[out_col] = gg[return_col]
        else:
            X = gg[cols_with_vix].values
            X = np.column_stack([np.ones(len(X)), X])
            y = gg[return_col].values
            try:
                beta, *_ = np.linalg.lstsq(X, y, rcond=None)
                yhat = X @ beta
                gg[out_col] = y - yhat
            except np.linalg.LinAlgError:
                gg[out_col] = gg[return_col]
        out.append(gg[["date", "permno", out_col]])
    if not out:
        return pd.DataFrame(columns=["date", "permno", out_col])
    return pd.concat(out, ignore_index=True).sort_values(["permno", "date"]).reset_index(drop=True)
