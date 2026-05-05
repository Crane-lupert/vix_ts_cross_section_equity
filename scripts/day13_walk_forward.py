"""Day 13 walk-forward + split 50/50 OOS Layer D.

Two academic-standard methods replacing the in-sample (lookahead) and
shift=6 (over-conservative) Sharpe measurements.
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
from vix_ts_cross_section_equity.layer_d import _annualised_sharpe, regress_residualize  # noqa: E402
from vix_ts_cross_section_equity.layer_d_oos import (  # noqa: E402
    split_50_50_layer_d,
    walk_forward_layer_d,
)
from vix_ts_cross_section_equity.sector_panel import (  # noqa: E402
    attach_market_adj_returns,
    fetch_crsp_dsf_panel,
)

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
ANALYSIS = REPO / "analysis"
MANIFEST = REPO / "data" / "manifest_day13_oos.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase1_oos_layer_d"}

    car = pd.read_parquet(ANALYSIS / "forward_car_panel.parquet")
    factors = pd.read_parquet(RAW / "ff5_mom.parquet")
    permnos = sorted(car["permno"].dropna().astype(int).unique().tolist())
    print(f"Refetching CRSP dsf for {len(permnos):,} PERMNOs ...")
    panel = fetch_crsp_dsf_panel(permnos, date_min="2007-06-01", date_max="2026-12-31")
    panel = attach_market_adj_returns(panel, factors)

    # Residualized panel (FF5+Mom)
    ff5_cols = [c for c in ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom") if c in factors.columns]
    print(f"Residualizing on {ff5_cols} ...")
    panel_resid = regress_residualize(panel, factors, ff5_cols, return_col="ret", out_col="abn_ret_resid")
    panel_with_resid = panel.merge(panel_resid, on=["date", "permno"], how="left")
    panel_resid_strategy = panel_with_resid.copy()
    panel_resid_strategy["abn_ret"] = panel_resid_strategy["abn_ret_resid"].fillna(panel_resid_strategy["abn_ret"])

    out["methods"] = {}

    # --- Option β: walk-forward expanding ---
    for hzn in (5, 21):
        for label, p in [("gross", panel), ("resid_ff5mom", panel_resid_strategy)]:
            print(f"\n[walk-forward {label} h={hzn}d] ...")
            t1 = time.time()
            pnl, audit = walk_forward_layer_d(
                p, car, horizon_days=hzn, top_k_sectors=3, min_train_events=50, purge_overlap=True
            )
            sharpe = float(_annualised_sharpe(pnl))
            elapsed = round(time.time() - t1, 1)
            tag = f"wf_h{hzn}_{label}"
            out["methods"][tag] = {
                "sharpe": sharpe,
                "n_pnl_days": int(len(pnl.dropna())),
                "elapsed_sec": elapsed,
                **audit,
            }
            print(f"  Sharpe = {sharpe:.3f}, n_pnl_days = {len(pnl.dropna())}, elapsed {elapsed}s")

    # --- Option α: single 50/50 split ---
    for hzn in (5, 21):
        for label, p in [("gross", panel), ("resid_ff5mom", panel_resid_strategy)]:
            print(f"\n[split-50-50 {label} h={hzn}d] ...")
            t1 = time.time()
            pnl, audit = split_50_50_layer_d(
                p, car, horizon_days=hzn, top_k_sectors=3
            )
            sharpe = float(_annualised_sharpe(pnl))
            elapsed = round(time.time() - t1, 1)
            tag = f"split_h{hzn}_{label}"
            out["methods"][tag] = {
                "sharpe": sharpe,
                "n_pnl_days": int(len(pnl.dropna())),
                "elapsed_sec": elapsed,
                **audit,
            }
            print(f"  Sharpe = {sharpe:.3f}, n_pnl_days = {len(pnl.dropna())}, elapsed {elapsed}s")

    # Δ Sharpe summary (compare gross vs resid for each method/horizon)
    summary = {}
    for hzn in (5, 21):
        for prefix in ("wf", "split"):
            g = out["methods"].get(f"{prefix}_h{hzn}_gross", {}).get("sharpe", float("nan"))
            r = out["methods"].get(f"{prefix}_h{hzn}_resid_ff5mom", {}).get("sharpe", float("nan"))
            delta = g - r if pd.notna(g) and pd.notna(r) else None
            summary[f"{prefix}_h{hzn}"] = {
                "sharpe_gross": g,
                "sharpe_resid_ff5mom": r,
                "delta_ff5mom": delta,
                "pass_phase1_3_30": (delta is not None) and (delta >= 0.30),
            }
    out["summary_delta"] = summary

    # Outcome verdict
    wf5_delta = summary["wf_h5"]["delta_ff5mom"]
    split5_delta = summary["split_h5"]["delta_ff5mom"]
    out["verdict"] = {
        "shift_6_honest_delta_h5": 0.154,    # from Day 11
        "wf_oos_delta_h5": wf5_delta,
        "split_5050_delta_h5": split5_delta,
        "academic_main_method": "walk_forward_expanding_purged",
        "robustness_method": "split_50_50_chronological",
        "phase1_3_pass_oos": (wf5_delta is not None and wf5_delta >= 0.30)
            or (split5_delta is not None and split5_delta >= 0.30),
    }

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
