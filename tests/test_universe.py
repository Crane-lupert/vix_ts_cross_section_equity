"""Tests for universe module — pure functions only (no WRDS network).

Network-dependent functions (fetch_*) are smoke-tested in scripts/day1_fetch.py.
"""
from __future__ import annotations

import pandas as pd

from vix_ts_cross_section_equity.universe import (
    GICS_SECTOR_NAME,
    attach_gics_sector,
    build_dynamic_r3000,
    coverage_diagnostic,
)


def test_gics_sector_name_has_11():
    assert len(GICS_SECTOR_NAME) == 11
    assert set(GICS_SECTOR_NAME.keys()) == {10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60}


def test_build_dynamic_r3000_top_n():
    # 5 dates × 4 firms — top_n=3 → 3 firms per date kept
    rows = []
    for d in pd.date_range("2010-01-31", periods=5, freq="ME"):
        for i, mcap in enumerate([100.0, 50.0, 80.0, 30.0]):
            rows.append({"date": d, "permno": 1000 + i, "mcap": mcap})
    df = pd.DataFrame(rows)
    out = build_dynamic_r3000(df, top_n=3)
    # exactly 3 per date
    assert (out.groupby("date").size() == 3).all()
    # mcap=30 (rank 4) excluded
    assert (out["mcap"] >= 50.0).all()


def test_attach_gics_sector_basic():
    universe = pd.DataFrame({
        "date": pd.to_datetime(["2020-06-30", "2020-06-30"]),
        "permno": [10001, 10002],
        "mcap": [100.0, 200.0],
    })
    link = pd.DataFrame({"permno": [10001, 10002], "gvkey": ["G1", "G2"]})
    gics = pd.DataFrame({"gvkey": ["G1", "G2"], "gsector": [40, 45]})
    out = attach_gics_sector(universe, link, gics)
    assert list(out["gsector"]) == [40, 45]
    assert out.loc[0, "gics_sector_name"] == "Financials"
    assert out.loc[1, "gics_sector_name"] == "Information Technology"


def test_coverage_diagnostic_counts():
    df = pd.DataFrame({
        "permno": [1, 2, 3, 4],
        "gvkey": ["G1", "G2", None, "G4"],
        "gsector": [40, 45, None, 25],
    })
    cov = coverage_diagnostic(df)
    assert cov["n_total_rows"] == 4
    assert cov["n_with_gvkey"] == 3
    assert cov["n_with_gsector"] == 3
    assert cov["coverage_gsector_pct"] == 75.0
    assert cov["n_sectors_represented"] == 3
