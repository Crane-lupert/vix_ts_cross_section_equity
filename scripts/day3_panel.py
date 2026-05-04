"""Phase 0 Day 3 runner: forward CAR sector panel build.

Steps:
1. Load Day 1 universe + Day 2 events
2. Fetch FF5+Mom factors (Ken French)
3. Fetch CRSP dsf for PERMNOs in event-window range
4. Compute market-adjusted abnormal returns
5. Build forward CAR panel (1d/5d/21d × all event days × all universe members)
6. Per-cell n_with_CAR audit (Phase 0 trigger #5)
7. Save panel + manifest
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
from vix_ts_cross_section_equity.factors import fetch_ff5_mom, save_factors_parquet  # noqa: E402
from vix_ts_cross_section_equity.sector_panel import (  # noqa: E402
    attach_market_adj_returns,
    build_forward_car_fast,
    fetch_crsp_dsf_panel,
    per_cell_n_audit,
)

build_forward_car = build_forward_car_fast  # use vectorized fast path

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
ANALYSIS = REPO / "analysis"
ANALYSIS.mkdir(parents=True, exist_ok=True)
MANIFEST = REPO / "data" / "manifest_day3.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase0_day3"}

    # 1. Load Day 1 + Day 2 outputs
    universe = pd.read_parquet(RAW / "universe_monthly_r3000.parquet")
    universe = universe.dropna(subset=["gsector", "permno"]).copy()
    universe["date"] = pd.to_datetime(universe["date"])
    universe["permno"] = universe["permno"].astype("int64")
    print(f"Universe: {len(universe):,} (post-dropna gsector)")

    events = pd.read_parquet(RAW / "events_primary.parquet")
    events.index = pd.to_datetime(events.index)
    print(f"Events primary: {events['event'].sum()} events")

    # 2. FF5 + Mom
    print("[1/5] Fetching FF5 + Mom factors (Ken French) ...")
    factors = fetch_ff5_mom()
    factors_path = RAW / "ff5_mom.parquet"
    save_factors_parquet(factors, factors_path)
    out["factors"] = {
        "rows": int(len(factors)),
        "cols": list(factors.columns),
        "date_min": str(factors.index.min().date()),
        "date_max": str(factors.index.max().date()),
        "path": str(factors_path),
        "sha256": sha256_of_file(factors_path),
    }
    print(f"  factors: {out['factors']['rows']:,} rows, cols={out['factors']['cols']}")

    # 3. Fetch CRSP dsf for universe PERMNOs (full date range with margin)
    permnos = universe["permno"].unique().tolist()
    print(f"[2/5] Fetching CRSP dsf for {len(permnos):,} PERMNOs ({2007}-{2026}) ...")
    panel = fetch_crsp_dsf_panel(
        permnos,
        date_min="2007-06-01",  # margin for events near 2008-01
        date_max="2026-12-31",
    )
    print(f"  CRSP panel: {len(panel):,} rows")
    out["crsp_panel"] = {"rows": int(len(panel)), "n_permno": int(panel["permno"].nunique())}

    # 4. Market-adjusted returns
    print("[3/5] Attaching market-adjusted returns ...")
    panel2 = attach_market_adj_returns(panel, factors)
    out["panel_with_abn"] = {"rows": int(len(panel2)), "n_with_abn": int(panel2["abn_ret"].notna().sum())}

    # 5. Forward CAR panel
    print("[4/5] Building forward CAR panel (1d / 5d / 21d) ...")
    car = build_forward_car(panel2, events, universe, horizons=(1, 5, 21))
    car_path = ANALYSIS / "forward_car_panel.parquet"
    car.to_parquet(car_path, engine="pyarrow", index=False)
    out["car_panel"] = {
        "rows": int(len(car)),
        "n_events": int(car["event_t"].nunique()),
        "n_permnos": int(car["permno"].nunique()),
        "path": str(car_path),
        "sha256": sha256_of_file(car_path),
    }
    print(f"  CAR panel: {len(car):,} rows / {car['event_t'].nunique()} events / {car['permno'].nunique()} permnos")

    # 6. Per-cell n_with_CAR audit @ 5d (primary horizon)
    print("[5/5] Per-cell n audit (sector x sign @ CAR_5d) ...")
    counts_5d = per_cell_n_audit(car, horizon_col="CAR_5d", n_min=20)
    out["per_cell_n_5d"] = counts_5d.to_dict(orient="records")
    n_pass_5d = int(counts_5d["pass_n_min"].sum())
    n_total_cells = int(len(counts_5d))
    out["trigger_phase0_5_per_cell_n_5d"] = {
        "n_min": 20,
        "cells_total": n_total_cells,
        "cells_pass": n_pass_5d,
        "pass": n_pass_5d == n_total_cells and n_total_cells == 22,  # 11 sectors x 2 signs
    }
    print(f"  cells {n_pass_5d}/{n_total_cells} pass n>=20 @ 5d")

    # Also for 1d and 21d
    for h in ("CAR_1d", "CAR_21d"):
        c = per_cell_n_audit(car, horizon_col=h, n_min=20)
        out[f"per_cell_n_{h}"] = c.to_dict(orient="records")

    # Cross-sector dominance audit (Phase 0 #7) — does any single sector account for ≥ 70% of events response?
    if not car.empty and "CAR_5d" in car.columns:
        sec_response_5d = (
            car.dropna(subset=["CAR_5d"])
            .groupby(["gsector"])["CAR_5d"]
            .agg(["count", "mean", "std"])
            .reset_index()
        )
        max_share = sec_response_5d["count"].max() / sec_response_5d["count"].sum() if not sec_response_5d.empty else 0
        out["sector_response_5d"] = sec_response_5d.to_dict(orient="records")
        out["trigger_phase0_7_single_sector_dominate"] = {
            "threshold_share": 0.70,
            "max_share": float(max_share),
            "pass": max_share < 0.70,
        }

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
