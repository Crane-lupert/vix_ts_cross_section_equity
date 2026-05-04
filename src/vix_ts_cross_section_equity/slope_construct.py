"""VIX term structure slope construction (primary + robust PC1)."""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


def primary_slope(vix_df: pd.DataFrame) -> pd.Series:
    """Johnson 2017 JFQA spec: VIX3M − VIX (in vol points)."""
    s = (vix_df["VIX3M"] - vix_df["VIX"]).rename("slope_primary")
    return s.dropna()


def robust_pc1_slope(
    ts_df: pd.DataFrame,
    cols: tuple[str, ...] = ("VIX9D", "VIX", "VIX3M", "VIX6M"),
    z_window: int = 252,
) -> pd.Series:
    """PC1 of {VIX9D, VIX, VIX3M, VIX6M} z-scored on 252d rolling window.

    Sign convention: aligns PC1 to be increasing in 'longer-horizon dominance'
    by enforcing positive correlation with the primary slope (VIX3M − VIX).
    Returns Series indexed by date.
    """
    used = [c for c in cols if c in ts_df.columns]
    if len(used) < 2:
        raise ValueError(f"Need at least 2 of {cols}; found {used}")

    sub = ts_df[used].dropna()
    if len(sub) < z_window + 10:
        raise ValueError(f"Insufficient rows for {z_window}-window z-score: got {len(sub)}")

    mu = sub.rolling(z_window).mean()
    sd = sub.rolling(z_window).std()
    z = (sub - mu) / sd
    z = z.dropna()

    # Center for PCA (z is already standardized)
    X = z.values
    # SVD-based PCA, keep PC1
    Xc = X - X.mean(axis=0, keepdims=True)
    _, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    pc1 = Xc @ Vt[0]
    s = pd.Series(pc1, index=z.index, name="slope_robust_pc1")

    # Align sign with primary slope sign on overlap
    if "VIX3M" in used and "VIX" in used:
        primary = (sub["VIX3M"] - sub["VIX"]).reindex(s.index)
        if primary.corr(s) < 0:
            s = -s

    return s


def delta_slope(slope_series: pd.Series) -> pd.Series:
    return slope_series.diff().rename(f"delta_{slope_series.name}")


def event_indicator(
    delta_series: pd.Series,
    sigma_window: int = 252,
    k: float = 2.0,
) -> pd.DataFrame:
    """Identify events where |Δslope_t| > k × σ_252.

    Returns DataFrame with columns:
      - delta: raw Δslope
      - sigma: rolling σ_252 of delta
      - event: True/False
      - sign: +1 (positive shock) / -1 (negative) / 0 (no event)
    """
    sigma = delta_series.rolling(sigma_window).std()
    abs_delta = delta_series.abs()
    event = abs_delta > (k * sigma)
    event = event.fillna(False)
    sign = np.sign(delta_series).where(event, 0).fillna(0).astype(int)
    out = pd.DataFrame({
        "delta": delta_series,
        "sigma": sigma,
        "event": event.astype(bool),
        "sign": sign,
    })
    return out


def event_count_audit(events_df: pd.DataFrame) -> dict:
    n_total = int(events_df["event"].sum())
    n_pos = int((events_df["sign"] == 1).sum())
    n_neg = int((events_df["sign"] == -1).sum())
    return {
        "n_events": n_total,
        "n_positive_shocks": n_pos,
        "n_negative_shocks": n_neg,
        "rows_total": int(len(events_df)),
        "event_rate_pct": round(100.0 * n_total / max(len(events_df), 1), 3),
    }


def primary_vs_robust_agreement(
    primary_events: pd.DataFrame,
    robust_events: pd.DataFrame,
) -> dict:
    """Compare event signs on overlapping dates.

    Returns:
      n_overlap_events / n_agree / n_disagree / agreement_pct
    """
    p = primary_events[primary_events["event"]][["sign"]].rename(columns={"sign": "sign_primary"})
    r = robust_events[robust_events["event"]][["sign"]].rename(columns={"sign": "sign_robust"})
    j = p.join(r, how="inner")
    if len(j) == 0:
        return {"n_overlap_events": 0, "n_agree": 0, "n_disagree": 0, "agreement_pct": None}
    agree = (j["sign_primary"] == j["sign_robust"]).sum()
    return {
        "n_overlap_events": int(len(j)),
        "n_agree": int(agree),
        "n_disagree": int(len(j) - agree),
        "agreement_pct": round(100.0 * agree / len(j), 2),
    }


def relax_threshold_if_needed(
    delta_series: pd.Series,
    target_min_events: int = 240,
    candidates_k: tuple[float, ...] = (2.0, 1.75, 1.5),
    sigma_window: int = 252,
) -> tuple[pd.DataFrame, float, list[dict]]:
    """If 2σ events < target_min_events, try smaller k (one relaxation only per spec).

    Returns: (events_df at the chosen k, chosen_k, audit_trail).
    """
    trail = []
    chosen_df: Optional[pd.DataFrame] = None
    chosen_k: Optional[float] = None
    for k in candidates_k:
        ev = event_indicator(delta_series, sigma_window=sigma_window, k=k)
        a = event_count_audit(ev)
        a["k"] = k
        trail.append(a)
        if chosen_df is None and a["n_events"] >= target_min_events:
            chosen_df = ev
            chosen_k = k
            break
    if chosen_df is None:
        # All failed — return the lowest-k attempt
        ev = event_indicator(delta_series, sigma_window=sigma_window, k=candidates_k[-1])
        chosen_df = ev
        chosen_k = candidates_k[-1]
    return chosen_df, float(chosen_k), trail
