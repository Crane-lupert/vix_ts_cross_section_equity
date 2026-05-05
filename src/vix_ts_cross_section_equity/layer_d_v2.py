"""V2 Layer D — adaptive sector ranking methods.

Implements 4 academically-standard adaptive methods on top of layer_d_oos.py:
  1. Macro-conditional sort (state-stratified walk-forward)
  2. Markov regime-switching (2-state HMM via VIX level)
  3. EMA-decay rolling window walk-forward
  4. market_beta_to_VIX residualization (F6 4-of-4)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .layer_d import _annualised_sharpe
from .layer_d_oos import _aggregate_event_pnl


def compute_sector_signs_ema(
    train_car: pd.DataFrame,
    top_k: int,
    horizon_col: str,
    half_life_days: float,
    ref_date: pd.Timestamp,
) -> dict:
    """Like compute_sector_signs_from_train but with EMA weighting by event recency.

    weight_i = exp(-ln(2) * age_i / half_life_days)
    """
    df = train_car.dropna(subset=[horizon_col, "gsector"]).copy()
    df["event_t"] = pd.to_datetime(df["event_t"])
    df["age_days"] = (ref_date - df["event_t"]).dt.days.clip(lower=0)
    df["w"] = np.exp(-np.log(2.0) * df["age_days"] / half_life_days)

    grouped = df.groupby(["sign", "gsector"]).apply(
        lambda g: (g[horizon_col] * g["w"]).sum() / g["w"].sum() if g["w"].sum() > 0 else np.nan,
        include_groups=False,
    ).reset_index()
    grouped.columns = ["sign", "gsector", horizon_col]

    signs = {}
    for s in (1, -1):
        sub = grouped[grouped["sign"] == s].dropna(subset=[horizon_col]).sort_values(horizon_col, ascending=False)
        long_secs = sub.head(top_k)["gsector"].tolist() if len(sub) >= top_k else sub["gsector"].tolist()
        short_secs = sub.tail(top_k)["gsector"].tolist() if len(sub) >= top_k else []
        signs[s] = {"long": long_secs, "short": short_secs}
    return signs


def walk_forward_ema_decay(
    panel: pd.DataFrame,
    car_panel: pd.DataFrame,
    horizon_days: int = 5,
    top_k_sectors: int = 3,
    min_train_events: int = 50,
    half_life_days: float = 365.0,  # 1 year default
    purge_overlap: bool = True,
    return_col: str = "abn_ret",
) -> tuple[pd.Series, dict]:
    """Walk-forward expanding with EMA-weighted training mean."""
    panel = panel.sort_values(["permno", "date"]).copy()
    panel["date"] = pd.to_datetime(panel["date"])
    by_permno = {p: g.reset_index(drop=True) for p, g in panel.groupby("permno")}

    car_panel = car_panel.copy()
    car_panel["event_t"] = pd.to_datetime(car_panel["event_t"])

    event_dates = sorted(car_panel["event_t"].unique())
    horizon_col = f"CAR_{horizon_days}d"
    n_events = len(event_dates)

    sector_signs_at_event: dict = {}
    for k in range(n_events):
        if k < min_train_events:
            continue
        ev_t = pd.Timestamp(event_dates[k])
        if purge_overlap:
            cutoff = ev_t - pd.Timedelta(days=horizon_days)
            train_dates = [pd.Timestamp(d) for d in event_dates[:k] if pd.Timestamp(d) < cutoff]
        else:
            train_dates = [pd.Timestamp(d) for d in event_dates[:k]]
        if len(train_dates) < min_train_events:
            continue
        train_car = car_panel[car_panel["event_t"].isin(train_dates)]
        signs = compute_sector_signs_ema(train_car, top_k_sectors, horizon_col, half_life_days, ev_t)
        sector_signs_at_event[event_dates[k]] = signs

    test_event_dates = list(sector_signs_at_event.keys())
    pnl = _aggregate_event_pnl(
        by_permno, car_panel, test_event_dates, sector_signs_at_event, horizon_days, return_col
    )

    return pnl, {
        "method": "walk_forward_ema_decay",
        "horizon_days": horizon_days,
        "top_k_sectors": top_k_sectors,
        "min_train_events": min_train_events,
        "half_life_days": half_life_days,
        "purge_overlap": purge_overlap,
        "n_events_total": n_events,
        "n_test_events": len(test_event_dates),
    }


def walk_forward_macro_conditional(
    panel: pd.DataFrame,
    car_panel: pd.DataFrame,
    macro_state_at_event: dict,    # event_t (Timestamp) -> state label (e.g., 'low', 'high')
    horizon_days: int = 5,
    top_k_sectors: int = 3,
    min_train_events_per_state: int = 20,
    purge_overlap: bool = True,
    return_col: str = "abn_ret",
) -> tuple[pd.Series, dict]:
    """Walk-forward with state-stratified sector ranking.

    For event_k with state s_k, train on past events with same state s_k.
    """
    panel = panel.sort_values(["permno", "date"]).copy()
    panel["date"] = pd.to_datetime(panel["date"])
    by_permno = {p: g.reset_index(drop=True) for p, g in panel.groupby("permno")}

    car_panel = car_panel.copy()
    car_panel["event_t"] = pd.to_datetime(car_panel["event_t"])

    event_dates = sorted(car_panel["event_t"].unique())
    horizon_col = f"CAR_{horizon_days}d"
    n_events = len(event_dates)

    # Map: event date -> state
    state_per_event = {pd.Timestamp(k): v for k, v in macro_state_at_event.items()}

    sector_signs_at_event: dict = {}
    for k in range(n_events):
        ev_t = pd.Timestamp(event_dates[k])
        ev_state = state_per_event.get(ev_t)
        if ev_state is None:
            continue

        # Past events in same state, purged
        if purge_overlap:
            cutoff = ev_t - pd.Timedelta(days=horizon_days)
            same_state_train = [
                pd.Timestamp(d) for d in event_dates[:k]
                if pd.Timestamp(d) < cutoff and state_per_event.get(pd.Timestamp(d)) == ev_state
            ]
        else:
            same_state_train = [
                pd.Timestamp(d) for d in event_dates[:k]
                if state_per_event.get(pd.Timestamp(d)) == ev_state
            ]

        if len(same_state_train) < min_train_events_per_state:
            continue

        train_car = car_panel[car_panel["event_t"].isin(same_state_train)]
        sec_means = (
            train_car.dropna(subset=[horizon_col, "gsector"])
            .groupby(["sign", "gsector"])[horizon_col]
            .mean()
            .reset_index()
        )
        signs = {}
        for s in (1, -1):
            sub = sec_means[sec_means["sign"] == s].sort_values(horizon_col, ascending=False)
            signs[s] = {
                "long": sub.head(top_k_sectors)["gsector"].tolist() if len(sub) >= top_k_sectors else sub["gsector"].tolist(),
                "short": sub.tail(top_k_sectors)["gsector"].tolist() if len(sub) >= top_k_sectors else [],
            }
        sector_signs_at_event[event_dates[k]] = signs

    test_event_dates = list(sector_signs_at_event.keys())
    pnl = _aggregate_event_pnl(
        by_permno, car_panel, test_event_dates, sector_signs_at_event, horizon_days, return_col
    )

    # Diagnostic: how many events per state
    state_counts = {}
    for d in event_dates:
        s = state_per_event.get(pd.Timestamp(d), "missing")
        state_counts[str(s)] = state_counts.get(str(s), 0) + 1

    return pnl, {
        "method": "walk_forward_macro_conditional",
        "horizon_days": horizon_days,
        "top_k_sectors": top_k_sectors,
        "min_train_events_per_state": min_train_events_per_state,
        "purge_overlap": purge_overlap,
        "n_events_total": n_events,
        "n_test_events": len(test_event_dates),
        "events_per_state": state_counts,
    }


def fit_2state_hmm_on_vix(vix_series: pd.Series, n_iter: int = 50, seed: int = 0) -> tuple[pd.Series, dict]:
    """Simple 2-state Gaussian HMM on VIX log-level.

    Uses Baum-Welch via hmmlearn. State labels: 'calm' (lower mean), 'stress' (higher mean).
    """
    try:
        from hmmlearn import hmm
    except ImportError as e:
        raise RuntimeError("hmmlearn not installed; run `uv add hmmlearn`") from e

    s = vix_series.dropna()
    X = np.log(s.values).reshape(-1, 1)
    model = hmm.GaussianHMM(n_components=2, covariance_type="diag", n_iter=n_iter, random_state=seed)
    model.fit(X)
    states_int = model.predict(X)

    # Identify which state has higher mean (stress)
    state_means = [model.means_[i, 0] for i in range(2)]
    stress_state = int(np.argmax(state_means))
    label_map = {stress_state: "stress", 1 - stress_state: "calm"}

    states = pd.Series([label_map[int(x)] for x in states_int], index=s.index, name="hmm_state")
    audit = {
        "model": "GaussianHMM",
        "n_components": 2,
        "log_means": [float(m) for m in state_means],
        "stress_state_idx": int(stress_state),
        "transition_matrix": model.transmat_.tolist(),
        "n_obs": int(len(X)),
    }
    return states, audit
