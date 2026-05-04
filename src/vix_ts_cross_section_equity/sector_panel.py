"""Forward CAR (1d / 5d / 21d) panel building.

For each event date t with sign s, for each PERMNO in the dynamic R3000 universe
on the most-recent month-end ≤ t, compute:

    CAR_h = sum over [t+1, t+h] of (ret_i,τ - r_market_τ)

Simpler "market-adjusted" return is used by default (subtract Mkt-RF + RF =
total market return) — equivalent to first-pass abnormal return. FF5+Mom factor
adjustment is applied at Layer A/D stages, not on CAR construction.

The 'event-window leak' guard: CAR window starts at t+1 (not t) to ensure no
contemporaneous bias.
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

_COURIER_SRC = "e:/wrds-data-courier/src"
if _COURIER_SRC not in sys.path:
    sys.path.insert(0, _COURIER_SRC)

from wrds_courier_client import query  # noqa: E402


def fetch_crsp_dsf_panel(
    permnos: list[int],
    date_min: str = "2007-01-01",
    date_max: str | None = None,
) -> pd.DataFrame:
    """CRSP daily ret for given PERMNOs over [date_min, date_max].

    Uses CRSP `dsf` (already dumped 2.13GB). For very large permno lists, split.
    Returns: date, permno, ret.
    """
    if not permnos:
        return pd.DataFrame(columns=["date", "permno", "ret"])
    # If too many permnos, IN-list bombs the SQL parser; use a temp join via VALUES.
    # Simpler: chunk by 1000 and concat.
    chunks = []
    chunk_size = 1000
    end_clause = f"AND date <= DATE '{date_max}'" if date_max else ""
    for i in range(0, len(permnos), chunk_size):
        sub = permnos[i:i + chunk_size]
        in_list = ",".join(str(int(p)) for p in sub)
        sql = f"""
            SELECT date, permno, ret
            FROM crsp_a_stock.dsf
            WHERE permno IN ({in_list})
              AND ret IS NOT NULL
              AND date >= DATE '{date_min}' {end_clause}
        """
        chunks.append(query(sql))
    out = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame(columns=["date", "permno", "ret"])
    out["date"] = pd.to_datetime(out["date"])
    out = out.sort_values(["permno", "date"]).reset_index(drop=True)
    return out


def attach_market_adj_returns(
    panel: pd.DataFrame,
    factors: pd.DataFrame,
) -> pd.DataFrame:
    """Add `mkt_ret` (Mkt-RF + RF, total market return) and `excess_ret` (ret − RF) cols."""
    f = factors.copy()
    f.index = pd.to_datetime(f.index)
    f["mkt_ret"] = f["Mkt-RF"] + f["RF"]
    panel = panel.merge(
        f[["mkt_ret", "RF"]].reset_index().rename(columns={"index": "date"}),
        on="date",
        how="left",
    )
    panel["abn_ret"] = panel["ret"] - panel["mkt_ret"]
    return panel


def build_forward_car_fast(
    panel: pd.DataFrame,
    events: pd.DataFrame,
    universe_monthly: pd.DataFrame,
    horizons: tuple[int, ...] = (1, 5, 21),
) -> pd.DataFrame:
    """Vectorized forward CAR build.

    For each permno, compute cumulative abn_ret series, then for each event date
    look up rolling windows via numpy slicing. ~50× faster than build_forward_car.
    """
    panel = panel[["date", "permno", "abn_ret"]].copy()
    panel["date"] = pd.to_datetime(panel["date"])
    panel = panel.sort_values(["permno", "date"]).reset_index(drop=True)
    universe_monthly = universe_monthly.copy()
    universe_monthly["date"] = pd.to_datetime(universe_monthly["date"])

    event_dates = events.index[events["event"]].tolist()
    if not event_dates:
        return pd.DataFrame(
            columns=["event_t", "permno", "gsector", "gics_sector_name", "sign"]
            + [f"CAR_{h}d" for h in horizons]
        )
    sign_map = events.loc[event_dates, "sign"].to_dict()

    # Per-permno arrays of (date, abn_ret) and cumsum
    by_permno: dict[int, dict] = {}
    for permno, g in panel.groupby("permno"):
        d = g["date"].values
        a = g["abn_ret"].values.astype(float)
        a = np.nan_to_num(a, nan=0.0)
        # cumsum so CAR over [t+1, t+h] = cumsum[i_end-1] - cumsum[i_start-1] (with 0-based)
        cs = np.concatenate([[0.0], np.cumsum(a)])
        by_permno[int(permno)] = {"dates": d, "cs": cs, "n": len(d)}

    # universe monthly: groupby date for fast member lookup
    me_dates = sorted(universe_monthly["date"].unique())
    me_dates_arr = np.array([pd.Timestamp(d).value for d in me_dates])
    members_by_me: dict = {}
    for d, grp in universe_monthly.groupby("date"):
        members_by_me[pd.Timestamp(d)] = grp[["permno", "gsector", "gics_sector_name"]].values

    rows = []
    max_h = max(horizons)
    for ev_t in event_dates:
        ev_ts = pd.Timestamp(ev_t)
        i_me = np.searchsorted(me_dates_arr, ev_ts.value, side="right") - 1
        if i_me < 0:
            continue
        me_d = pd.Timestamp(me_dates[i_me])
        members = members_by_me.get(me_d)
        if members is None:
            continue
        s = int(sign_map[ev_t])
        ev_dt64 = np.datetime64(ev_ts)
        for permno, gsector, sec_name in members:
            permno_int = int(permno)
            d = by_permno.get(permno_int)
            if d is None:
                continue
            i_start = int(np.searchsorted(d["dates"], ev_dt64, side="right"))
            if i_start >= d["n"]:
                continue
            row = {
                "event_t": ev_ts, "permno": permno_int, "sign": s,
                "gsector": gsector, "gics_sector_name": sec_name,
            }
            cs = d["cs"]
            for h in horizons:
                i_end = i_start + h
                if i_end > d["n"]:
                    row[f"CAR_{h}d"] = np.nan
                else:
                    row[f"CAR_{h}d"] = float(cs[i_end] - cs[i_start])
            rows.append(row)

    out = pd.DataFrame(rows)
    return out


def build_forward_car(
    panel: pd.DataFrame,
    events: pd.DataFrame,
    universe_monthly: pd.DataFrame,
    horizons: tuple[int, ...] = (1, 5, 21),
) -> pd.DataFrame:
    """For each (event_t, ticker_in_universe), compute forward CAR over [t+1, t+h].

    Inputs:
      - panel: DataFrame with [date, permno, abn_ret]
      - events: DataFrame with index=date, cols include 'sign' (+1/-1) for event days
      - universe_monthly: DataFrame [date (month-end), permno, gsector, gics_sector_name]
      - horizons: list of h values

    Returns long-format DataFrame:
      [event_t, permno, gsector, gics_sector_name, sign, CAR_1d, CAR_5d, CAR_21d]
    """
    panel = panel.sort_values(["permno", "date"]).reset_index(drop=True)
    panel["date"] = pd.to_datetime(panel["date"])
    universe_monthly = universe_monthly.copy()
    universe_monthly["date"] = pd.to_datetime(universe_monthly["date"])

    # Pre-compute per-permno cumulative abnormal returns indexed by date
    # For efficient forward windows, group by permno and use rolling.

    # Restrict to event days only (signs ±1)
    event_dates = events.index[events["event"]].tolist()
    if not event_dates:
        return pd.DataFrame(
            columns=["event_t", "permno", "gsector", "gics_sector_name", "sign"]
            + [f"CAR_{h}d" for h in horizons]
        )
    sign_map = events.loc[event_dates, "sign"].to_dict()

    rows = []
    # Group panel by permno → fast index lookups
    by_permno = {p: g.reset_index(drop=True) for p, g in panel.groupby("permno")}

    # Also pre-build month-end cumulative for universe membership: for each event date,
    # find latest month-end ≤ event_date in universe_monthly.
    me_dates = sorted(universe_monthly["date"].unique())
    me_arr = np.array([pd.Timestamp(d).value for d in me_dates])

    # Sector lookup by (me_date, permno)
    sec_map = universe_monthly.set_index(["date", "permno"])[["gsector", "gics_sector_name"]]

    for ev_t in event_dates:
        # Latest month-end ≤ ev_t
        idx = np.searchsorted(me_arr, pd.Timestamp(ev_t).value, side="right") - 1
        if idx < 0:
            continue
        me_d = me_dates[idx]
        try:
            members = universe_monthly[universe_monthly["date"] == me_d]
        except Exception:
            continue
        if members.empty:
            continue
        s = int(sign_map[ev_t])

        for permno in members["permno"].values:
            g = by_permno.get(permno)
            if g is None or g.empty:
                continue
            # Find position of first date strictly after ev_t (CAR window starts t+1)
            i_start = np.searchsorted(g["date"].values, np.datetime64(pd.Timestamp(ev_t)), side="right")
            if i_start >= len(g):
                continue
            row = {"event_t": pd.Timestamp(ev_t), "permno": int(permno), "sign": s}
            try:
                row["gsector"] = sec_map.loc[(me_d, permno), "gsector"]
                row["gics_sector_name"] = sec_map.loc[(me_d, permno), "gics_sector_name"]
            except KeyError:
                row["gsector"] = np.nan
                row["gics_sector_name"] = None
            valid = True
            for h in horizons:
                i_end = i_start + h
                if i_end > len(g):
                    row[f"CAR_{h}d"] = np.nan
                    valid = False
                    continue
                row[f"CAR_{h}d"] = float(g.iloc[i_start:i_end]["abn_ret"].sum())
            rows.append(row)

    out = pd.DataFrame(rows)
    return out


def per_cell_n_audit(
    car_df: pd.DataFrame,
    horizon_col: str = "CAR_5d",
    n_min: int = 20,
) -> pd.DataFrame:
    """Cell counts for (sector × sign) at given horizon.

    Returns DataFrame with sector, sign, n_with_CAR, pass_n_min.
    """
    sub = car_df.dropna(subset=[horizon_col])
    counts = (
        sub.groupby(["gsector", "sign"])[horizon_col]
        .count()
        .reset_index()
        .rename(columns={horizon_col: "n_with_CAR"})
    )
    counts["pass_n_min"] = counts["n_with_CAR"] >= n_min
    return counts.sort_values(["gsector", "sign"]).reset_index(drop=True)
