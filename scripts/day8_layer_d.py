"""Phase 1 Day 8-9 runner: Layer D — L/S sector portfolio Sharpe Δ.

Strategy: long top-K sectors by mean CAR within each event, short bottom-K.
Compares strategy Sharpe vs FF5+Mom-residualized strategy Sharpe (Δ Sharpe).

Phase 1 trigger #3: Δ Sharpe ≥ 0.30.
"""
from __future__ import annotations
import sys
import time
from pathlib import Path
import pandas as pd

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from vix_ts_cross_section_equity.atomic_io import atomic_write_json, sha256_of_file  # noqa: E402
from vix_ts_cross_section_equity.layer_d import layer_d_test  # noqa: E402
from vix_ts_cross_section_equity.sector_panel import attach_market_adj_returns  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
ANALYSIS = REPO / "analysis"
MANIFEST = REPO / "data" / "manifest_day8_layer_d.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase1_layer_d"}

    # Load Day 3 outputs
    car_path = ANALYSIS / "forward_car_panel.parquet"
    car = pd.read_parquet(car_path)
    print(f"CAR panel: {len(car):,} rows")

    factors_path = RAW / "ff5_mom.parquet"
    factors = pd.read_parquet(factors_path)
    print(f"Factors: {len(factors):,} rows")

    # CRSP daily panel — re-merge from manifest_day3 we don't store separately, so re-fetch
    # Cleaner: store panel_with_abn in Day 3. For now re-derive from CAR's underlying needs.
    # We need (date, permno, ret, abn_ret) for all event-window dates.
    # For efficiency we re-fetch via fetch_crsp_dsf_panel using event-impacted permnos.
    from vix_ts_cross_section_equity.sector_panel import fetch_crsp_dsf_panel
    permnos = sorted(car["permno"].dropna().astype(int).unique().tolist())
    print(f"[1/4] Refetching CRSP dsf for {len(permnos):,} PERMNOs ...")
    panel = fetch_crsp_dsf_panel(permnos, date_min="2007-06-01", date_max="2026-12-31")
    panel = attach_market_adj_returns(panel, factors)
    print(f"  panel rows: {len(panel):,}")

    # Multi-spec results — each run writes its own dict
    results: dict = {}
    for horizon in (5, 21):
        for top_k in (3,):
            print(f"\n[Layer D] horizon={horizon}d, top_k={top_k} ...")
            res = layer_d_test(
                panel=panel,
                car_panel=car,
                factors=factors,
                horizon_days=horizon,
                top_k_sectors=top_k,
                delta_threshold=0.30,
            )
            tag = f"h{horizon}_k{top_k}"
            results[tag] = res
            print(f"  Sharpe(strategy) = {res['sharpe_strategy']:.3f}")
            print(f"  Sharpe(resid FF5+Mom) = {res['sharpe_resid_ff5mom']:.3f}")
            print(f"  Delta Sharpe = {res['delta_ff5mom']}")
            print(f"  Pass(>=0.30) = {res['pass_ff5mom']}")
            print(f"  n PnL days = {res['n_pnl_days_strategy']}")

    out["layer_d_results"] = results

    # Phase 1 trigger #3 — Δ Sharpe ≥ 0.30 across both 5d and 21d horizons (with FF5+Mom)
    pass_5d = results.get("h5_k3", {}).get("pass_ff5mom", False)
    pass_21d = results.get("h21_k3", {}).get("pass_ff5mom", False)
    out["trigger_phase1_3_delta_sharpe"] = {
        "threshold": 0.30,
        "delta_5d": results.get("h5_k3", {}).get("delta_ff5mom"),
        "delta_21d": results.get("h21_k3", {}).get("delta_ff5mom"),
        "pass_5d": pass_5d,
        "pass_21d": pass_21d,
        "pass_either": pass_5d or pass_21d,
    }

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
