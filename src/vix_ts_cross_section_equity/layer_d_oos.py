"""Out-of-sample Layer D — pre-registered sector signs (walk-forward + single split).

Replaces the in-sample `build_event_daily_pnl` (which suffers from selection-on-outcome
when ranking sectors by event-day CAR for the same forward window).

Two methods:
  - walk-forward expanding (Option β, academic main): for event_k, sector signs are
    derived from training events 1..k-1 (purged of forward-window overlap with event_k).
  - single split 50/50 (Option α, robustness check): pre-register signs from the
    first half, apply to second half.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_sector_signs_from_train(
    train_car: pd.DataFrame,
    top_k: int,
    horizon_col: str,
) -> dict:
    """For training events, compute mean CAR per (sign, sector), pick top/bot K sectors per sign.

    Returns: {sign: {"long": [sectors], "short": [sectors]}}
    """
    sec_means = (
        train_car.dropna(subset=[horizon_col, "gsector"])
        .groupby(["sign", "gsector"])[horizon_col]
        .mean()
        .reset_index()
    )
    signs = {}
    for s in (1, -1):
        sub = sec_means[sec_means["sign"] == s].sort_values(horizon_col, ascending=False)
        long_secs = sub.head(top_k)["gsector"].tolist() if len(sub) >= top_k else sub["gsector"].tolist()
        short_secs = sub.tail(top_k)["gsector"].tolist() if len(sub) >= top_k else []
        signs[s] = {"long": long_secs, "short": short_secs}
    return signs


def _aggregate_event_pnl(
    panel_by_permno: dict,
    car_panel: pd.DataFrame,
    event_dates: list,
    sector_signs_at_event: dict,  # {ev_t: {sign: {"long": [...], "short": [...]}}}
    horizon_days: int,
    return_col: str,
) -> pd.Series:
    """Aggregate daily PnL across given events using each event's pre-registered signs."""
    daily_pnl: dict = {}
    for ev_t in event_dates:
        ev_ts = pd.Timestamp(ev_t)
        signs_book = sector_signs_at_event.get(ev_t)
        if signs_book is None:
            continue
        ev_grp = car_panel[car_panel["event_t"] == ev_t]
        if ev_grp.empty:
            continue
        s = int(ev_grp["sign"].iloc[0])
        sign_book = signs_book.get(s, {})
        long_secs = sign_book.get("long", [])
        short_secs = sign_book.get("short", [])

        members = ev_grp[ev_grp["gsector"].isin(long_secs + short_secs)]
        for _, row in members.iterrows():
            permno = int(row["permno"])
            sec = row["gsector"]
            sign_in_book = +1 if sec in long_secs else -1
            g = panel_by_permno.get(permno)
            if g is None or g.empty:
                continue
            i_start = int(np.searchsorted(g["date"].values, np.datetime64(ev_ts), side="right"))
            i_end = min(i_start + horizon_days, len(g))
            for i in range(i_start, i_end):
                d = g.iloc[i]["date"]
                r = g.iloc[i][return_col]
                if pd.isna(r):
                    continue
                daily_pnl.setdefault(pd.Timestamp(d), []).append(sign_in_book * float(r))

    if not daily_pnl:
        return pd.Series(dtype=float, name="ls_pnl_daily_oos")
    rows = [(d, float(np.mean(v))) for d, v in daily_pnl.items()]
    return pd.DataFrame(rows, columns=["date", "ls_pnl_daily_oos"]).set_index("date").sort_index()["ls_pnl_daily_oos"]


def walk_forward_layer_d(
    panel: pd.DataFrame,
    car_panel: pd.DataFrame,
    horizon_days: int = 5,
    top_k_sectors: int = 3,
    min_train_events: int = 50,
    purge_overlap: bool = True,
    return_col: str = "abn_ret",
) -> tuple[pd.Series, dict]:
    """Walk-forward expanding-window OOS Layer D.

    For each event_k (k >= min_train_events), train on events 1..k-1 with forward
    windows ending strictly before event_k (purged). Apply derived sector signs
    to event_k's [t+1, t+horizon] window.

    Returns: (daily_pnl Series, audit dict).
    """
    panel = panel.sort_values(["permno", "date"]).copy()
    panel["date"] = pd.to_datetime(panel["date"])
    by_permno = {p: g.reset_index(drop=True) for p, g in panel.groupby("permno")}

    car_panel = car_panel.copy()
    car_panel["event_t"] = pd.to_datetime(car_panel["event_t"])

    event_dates = sorted(car_panel["event_t"].unique())
    horizon_col = f"CAR_{horizon_days}d"
    n_events = len(event_dates)

    sector_signs_at_event: dict = {}
    n_train_per_event: dict = {}

    for k in range(n_events):
        if k < min_train_events:
            continue
        ev_t = pd.Timestamp(event_dates[k])

        # Determine purged training set
        if purge_overlap:
            cutoff = ev_t - pd.Timedelta(days=horizon_days)
            train_dates = [pd.Timestamp(d) for d in event_dates[:k] if pd.Timestamp(d) < cutoff]
        else:
            train_dates = [pd.Timestamp(d) for d in event_dates[:k]]

        if len(train_dates) < min_train_events:
            continue

        train_car = car_panel[car_panel["event_t"].isin(train_dates)]
        signs = compute_sector_signs_from_train(train_car, top_k_sectors, horizon_col)
        sector_signs_at_event[event_dates[k]] = signs
        n_train_per_event[event_dates[k]] = len(train_dates)

    test_event_dates = list(sector_signs_at_event.keys())
    pnl = _aggregate_event_pnl(
        by_permno, car_panel, test_event_dates, sector_signs_at_event, horizon_days, return_col
    )

    audit = {
        "method": "walk_forward_expanding_purged",
        "horizon_days": horizon_days,
        "top_k_sectors": top_k_sectors,
        "min_train_events": min_train_events,
        "purge_overlap": purge_overlap,
        "n_events_total": n_events,
        "n_test_events": len(test_event_dates),
        "n_train_avg": float(np.mean(list(n_train_per_event.values()))) if n_train_per_event else 0,
        "n_train_first_test": int(list(n_train_per_event.values())[0]) if n_train_per_event else 0,
        "n_train_last_test": int(list(n_train_per_event.values())[-1]) if n_train_per_event else 0,
    }
    return pnl, audit


def split_50_50_layer_d(
    panel: pd.DataFrame,
    car_panel: pd.DataFrame,
    horizon_days: int = 5,
    top_k_sectors: int = 3,
    return_col: str = "abn_ret",
) -> tuple[pd.Series, dict]:
    """Single 50/50 chronological split Layer D.

    Train: first half of events. Test: second half.
    Apply pre-registered signs from train fold to all test events.
    """
    panel = panel.sort_values(["permno", "date"]).copy()
    panel["date"] = pd.to_datetime(panel["date"])
    by_permno = {p: g.reset_index(drop=True) for p, g in panel.groupby("permno")}

    car_panel = car_panel.copy()
    car_panel["event_t"] = pd.to_datetime(car_panel["event_t"])

    event_dates = sorted(car_panel["event_t"].unique())
    horizon_col = f"CAR_{horizon_days}d"
    n_events = len(event_dates)
    split_idx = n_events // 2

    train_dates = [pd.Timestamp(d) for d in event_dates[:split_idx]]
    test_dates = [pd.Timestamp(d) for d in event_dates[split_idx:]]

    train_car = car_panel[car_panel["event_t"].isin(train_dates)]
    signs_per_sign = compute_sector_signs_from_train(train_car, top_k_sectors, horizon_col)

    # Apply same signs to all test events
    sector_signs_at_event = {ev_t: signs_per_sign for ev_t in test_dates}
    pnl = _aggregate_event_pnl(
        by_permno, car_panel, test_dates, sector_signs_at_event, horizon_days, return_col
    )

    audit = {
        "method": "split_50_50_chronological",
        "horizon_days": horizon_days,
        "top_k_sectors": top_k_sectors,
        "split_idx": int(split_idx),
        "n_train_events": len(train_dates),
        "n_test_events": len(test_dates),
        "train_period": [str(train_dates[0].date()), str(train_dates[-1].date())] if train_dates else [],
        "test_period": [str(test_dates[0].date()), str(test_dates[-1].date())] if test_dates else [],
        "registered_signs_pos_long": [int(x) for x in signs_per_sign.get(1, {}).get("long", [])],
        "registered_signs_pos_short": [int(x) for x in signs_per_sign.get(1, {}).get("short", [])],
        "registered_signs_neg_long": [int(x) for x in signs_per_sign.get(-1, {}).get("long", [])],
        "registered_signs_neg_short": [int(x) for x in signs_per_sign.get(-1, {}).get("short", [])],
    }
    return pnl, audit
