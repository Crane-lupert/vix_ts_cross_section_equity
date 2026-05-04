"""Phase 1 Day 10-11 runner: Gate L / K / M audits.

Loads Day 3 CAR panel + Day 8 PnL, runs:
  - Gate L: shift sweep (decay ≥ 0.5)
  - Gate K: sub-period ratio (≥ 0.5 + sign agreement)
  - Gate M: net-of-cost (Sharpe ≥ 0)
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
from vix_ts_cross_section_equity.gate_k import gate_k_audit  # noqa: E402
from vix_ts_cross_section_equity.gate_l import gate_l_audit  # noqa: E402
from vix_ts_cross_section_equity.gate_m import gate_m_audit  # noqa: E402
from vix_ts_cross_section_equity.layer_d import build_event_daily_pnl  # noqa: E402
from vix_ts_cross_section_equity.sector_panel import (  # noqa: E402
    attach_market_adj_returns,
    fetch_crsp_dsf_panel,
)

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
ANALYSIS = REPO / "analysis"
MANIFEST = REPO / "data" / "manifest_day10_gates.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase1_gates_klm"}

    car = pd.read_parquet(ANALYSIS / "forward_car_panel.parquet")
    factors = pd.read_parquet(RAW / "ff5_mom.parquet")
    permnos = sorted(car["permno"].dropna().astype(int).unique().tolist())
    print(f"Refetching CRSP dsf for {len(permnos):,} PERMNOs ...")
    panel = fetch_crsp_dsf_panel(permnos, date_min="2007-06-01", date_max="2026-12-31")
    panel = attach_market_adj_returns(panel, factors)

    # Gate L (shift sweep)
    print("\n[Gate L] shift sweep ...")
    gl = gate_l_audit(panel, car, horizon_days=5, top_k_sectors=3)
    out["gate_l"] = gl
    print(f"  decay_ratio = {gl['decay_ratio']}, pass = {gl['pass_gate_l']}")

    # Gate K (sub-period)
    print("\n[Gate K] sub-period 2008-2019 vs 2020-2026 ...")
    gk = gate_k_audit(panel, car, horizon_days=5, top_k_sectors=3)
    out["gate_k"] = gk
    print(f"  ratio = {gk['ratio']}, sign_agree = {gk['sign_agreement_across_periods']}, pass = {gk['pass_gate_k']}")

    # Gate M (cost-adjusted)
    print("\n[Gate M] net-of-cost ...")
    pnl = build_event_daily_pnl(panel, car, horizon_days=5, top_k_sectors=3, return_col="abn_ret")
    n_events = car["event_t"].nunique()
    n_years = 17.5  # 2008-2026
    n_events_per_yr = n_events / n_years
    gm = gate_m_audit(pnl, n_events_per_year=n_events_per_yr, bp_per_round_trip=5.0, sides=2)
    out["gate_m"] = gm
    print(f"  gross sharpe = {gm.get('sharpe_gross')}, net = {gm.get('sharpe_net')}, pass = {gm.get('pass_gate_m')}")

    out["all_gates_pass"] = bool(
        out["gate_l"]["pass_gate_l"] and out["gate_k"]["pass_gate_k"] and out["gate_m"]["pass_gate_m"]
    )
    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
