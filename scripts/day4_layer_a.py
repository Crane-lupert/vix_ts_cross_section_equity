"""Phase 1 Day 4-7 runner: Layer A — Welch t-tests with Bonferroni-66 critical.

Loads CAR panel from Day 3, computes Welch one-sample t-tests per
(sector × sign × horizon) cell, applies Bonferroni-66 critical (≈ 3.37 z),
and reports # PASS cells (Phase 1 trigger #2 ≥ 5).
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
from vix_ts_cross_section_equity.layer_a import layer_a_summary, layer_a_test  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
ANALYSIS = REPO / "analysis"
MANIFEST = REPO / "data" / "manifest_day4_layer_a.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase1_layer_a"}

    car_path = ANALYSIS / "forward_car_panel.parquet"
    car = pd.read_parquet(car_path)
    out["car_panel_loaded"] = {"rows": int(len(car)), "sha256": sha256_of_file(car_path)}

    print(f"Loaded CAR panel: {len(car):,} rows")
    print(f"  events: {car['event_t'].nunique()}")
    print(f"  permnos: {car['permno'].nunique()}")
    print(f"  sectors: {sorted(car['gsector'].dropna().unique())}")

    res = layer_a_test(car, n_min=20, bonferroni_k=66, alpha=0.05)
    res_path = ANALYSIS / "layer_a_results.parquet"
    res.to_parquet(res_path, engine="pyarrow", index=False)
    out["results_table_path"] = str(res_path)
    out["results_table_sha256"] = sha256_of_file(res_path)

    summ = layer_a_summary(res, bonferroni_k=66)
    out["layer_a_summary"] = summ
    print(f"\nBonferroni-66 critical |t| = {summ['critical_t_2sided']}")
    print(f"Cells total: {summ['n_cells_total']}")
    print(f"Cells eligible (n>=20): {summ['n_cells_eligible']}")
    print(f"Cells PASS (eligible AND |t|>=critical): {summ['n_cells_pass_bonf_eligible']}")
    print(f"Phase 1 trigger #2 (PASS>=5): {summ['phase1_trigger_2_pass_min_5']}")

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
