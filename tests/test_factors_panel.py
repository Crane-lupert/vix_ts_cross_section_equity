"""Lightweight tests for factors and sector_panel (no network/WRDS)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from vix_ts_cross_section_equity.sector_panel import (
    attach_market_adj_returns,
    build_forward_car,
    per_cell_n_audit,
)


def _toy_panel():
    dates = pd.bdate_range("2020-01-02", "2020-03-31")
    rows = []
    rng = np.random.default_rng(0)
    for permno in (1001, 1002, 1003):
        for d in dates:
            rows.append({"date": d, "permno": permno, "ret": rng.standard_normal() * 0.01})
    return pd.DataFrame(rows)


def _toy_factors(idx):
    rng = np.random.default_rng(1)
    return pd.DataFrame({
        "Mkt-RF": rng.standard_normal(len(idx)) * 0.005,
        "SMB": np.zeros(len(idx)),
        "HML": np.zeros(len(idx)),
        "RMW": np.zeros(len(idx)),
        "CMA": np.zeros(len(idx)),
        "RF": np.full(len(idx), 0.0001),
        "Mom": np.zeros(len(idx)),
    }, index=idx)


def _toy_universe(dates):
    rows = []
    for d in dates:
        for permno, sec in [(1001, 40), (1002, 45), (1003, 25)]:
            rows.append({"date": d, "permno": permno, "gsector": sec,
                         "gics_sector_name": "X"})
    return pd.DataFrame(rows)


def test_attach_market_adj_returns_columns():
    panel = _toy_panel()
    f = _toy_factors(pd.bdate_range("2020-01-02", "2020-03-31"))
    out = attach_market_adj_returns(panel, f)
    assert {"mkt_ret", "RF", "abn_ret"}.issubset(out.columns)
    # abn_ret = ret − mkt_ret, finite where ret finite
    assert np.isclose(
        out["abn_ret"].iloc[0], out["ret"].iloc[0] - out["mkt_ret"].iloc[0]
    )


def test_build_forward_car_basic_shape():
    dates = pd.bdate_range("2020-01-02", "2020-03-31")
    panel = _toy_panel()
    f = _toy_factors(dates)
    panel2 = attach_market_adj_returns(panel, f)
    universe_me = pd.DataFrame([
        # month-end snapshots ≤ event date
        {"date": pd.Timestamp("2020-01-31"), "permno": p, "gsector": s,
         "gics_sector_name": "X"}
        for p, s in [(1001, 40), (1002, 45), (1003, 25)]
    ])

    # one event in Feb
    events = pd.DataFrame({
        "event": [True],
        "sign": [1],
    }, index=[pd.Timestamp("2020-02-10")])

    car = build_forward_car(panel2, events, universe_me, horizons=(1, 5))
    assert {"event_t", "permno", "sign", "CAR_1d", "CAR_5d", "gsector"}.issubset(car.columns)
    # 3 firms × 1 event = 3 rows
    assert len(car) == 3
    # All events get the right sign
    assert (car["sign"] == 1).all()


def test_per_cell_n_audit_counts():
    car = pd.DataFrame({
        "gsector": [40, 40, 40, 40, 45, 45, 45, 45],
        "sign": [1, 1, 1, -1, 1, 1, -1, -1],
        "CAR_5d": [0.01, 0.02, 0.015, -0.01, 0.005, np.nan, -0.02, -0.01],
    })
    counts = per_cell_n_audit(car, horizon_col="CAR_5d", n_min=2)
    # (40, +1) → 3 rows
    assert counts.loc[(counts["gsector"] == 40) & (counts["sign"] == 1), "n_with_CAR"].iloc[0] == 3
    # (45, +1) → 1 row (one nan dropped)
    assert counts.loc[(counts["gsector"] == 45) & (counts["sign"] == 1), "n_with_CAR"].iloc[0] == 1
