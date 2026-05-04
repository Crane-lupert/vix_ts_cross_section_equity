"""Day 11 honest-shift Layer D — runs Layer D with event_t shifted by
forward_horizon+1 (= 6 days for h=5d), per CLAUDE.md rule #9 fallback.

Computes:
  - shift=0 (lookahead-contaminated, baseline)
  - shift=6 (honest, h=5+1)
  - residualized FF5+Mom for both
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from vix_ts_cross_section_equity.atomic_io import atomic_write_json  # noqa: E402
from vix_ts_cross_section_equity.layer_d import (  # noqa: E402
    _annualised_sharpe,
    build_event_daily_pnl,
    regress_residualize,
)
from vix_ts_cross_section_equity.sector_panel import (  # noqa: E402
    attach_market_adj_returns,
    fetch_crsp_dsf_panel,
)

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
ANALYSIS = REPO / "analysis"
MANIFEST = REPO / "data" / "manifest_day11_honest_shift.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase1_honest_shift"}

    car = pd.read_parquet(ANALYSIS / "forward_car_panel.parquet")
    factors = pd.read_parquet(RAW / "ff5_mom.parquet")
    permnos = sorted(car["permno"].dropna().astype(int).unique().tolist())
    print(f"Refetching CRSP dsf for {len(permnos):,} PERMNOs ...")
    panel = fetch_crsp_dsf_panel(permnos, date_min="2007-06-01", date_max="2026-12-31")
    panel = attach_market_adj_returns(panel, factors)

    # FF5+Mom residualized panel for honest "Δ Sharpe" computation
    ff5_cols = [c for c in ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom") if c in factors.columns]
    print(f"Residualizing on {ff5_cols} ...")
    panel_resid = regress_residualize(panel, factors, ff5_cols, return_col="ret", out_col="abn_ret_resid")
    panel_with_resid = panel.merge(panel_resid, on=["date", "permno"], how="left")
    # Use FF5+Mom-residualized abnormal returns for resid path
    panel_resid_strategy = panel_with_resid.copy()
    panel_resid_strategy["abn_ret"] = panel_resid_strategy["abn_ret_resid"].fillna(panel_resid_strategy["abn_ret"])

    results: dict = {}
    for shift_days, label in [(0, "lookahead_baseline"), (6, "honest_h5_plus1")]:
        print(f"\n[shift={shift_days}, {label}] computing both gross + resid Sharpes ...")
        car_shift = car.copy()
        car_shift["event_t"] = pd.to_datetime(car_shift["event_t"]) + pd.Timedelta(days=int(shift_days))

        pnl_gross = build_event_daily_pnl(panel, car_shift, horizon_days=5, top_k_sectors=3, return_col="abn_ret")
        sharpe_gross = float(_annualised_sharpe(pnl_gross))

        pnl_resid = build_event_daily_pnl(panel_resid_strategy, car_shift, horizon_days=5, top_k_sectors=3, return_col="abn_ret")
        sharpe_resid = float(_annualised_sharpe(pnl_resid))

        delta = sharpe_gross - sharpe_resid

        results[f"shift_{shift_days}"] = {
            "label": label,
            "sharpe_gross": sharpe_gross,
            "sharpe_resid_ff5mom": sharpe_resid,
            "delta_ff5mom": delta,
            "n_pnl_days_gross": int(len(pnl_gross.dropna())),
            "n_pnl_days_resid": int(len(pnl_resid.dropna())),
            "pass_phase1_3": delta >= 0.30,
        }
        print(f"  gross = {sharpe_gross:.3f}, resid = {sharpe_resid:.3f}, delta = {delta:.3f}")
        print(f"  Phase 1 trigger #3 (>=0.30) = {delta >= 0.30}")

    out["honest_shift_results"] = results

    # Verdict
    out["verdict"] = {
        "lookahead_baseline_delta": results["shift_0"]["delta_ff5mom"],
        "honest_delta": results["shift_6"]["delta_ff5mom"],
        "lookahead_inflation_pp": results["shift_0"]["delta_ff5mom"] - results["shift_6"]["delta_ff5mom"],
        "honest_passes_phase1_3": results["shift_6"]["pass_phase1_3"],
        "frozen_two_layer_confirmed": not results["shift_6"]["pass_phase1_3"],
    }

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
