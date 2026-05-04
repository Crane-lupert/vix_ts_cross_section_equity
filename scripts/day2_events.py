"""Phase 0 Day 2 runner: slope construct (primary + robust PC1) + event extract.

Inputs: data/raw/vix_ts.parquet (Day 1)
Optional: Cboe VIX9D + VIX6M (network -- failure tolerated; primary still computed).

Outputs:
- data/raw/vix_ts_full.parquet (with VIX9D + VIX6M if Cboe ok)
- data/raw/events_primary.parquet
- data/raw/events_robust.parquet (if 4-series PC1 computable)
- data/manifest_day2.json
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
from vix_ts_cross_section_equity.slope_construct import (  # noqa: E402
    delta_slope,
    event_count_audit,
    event_indicator,
    primary_slope,
    primary_vs_robust_agreement,
    relax_threshold_if_needed,
    robust_pc1_slope,
)
from vix_ts_cross_section_equity.vix_ts_fetch import fetch_cboe_vix9d_vix6m  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
MANIFEST = REPO / "data" / "manifest_day2.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase0_day2"}

    # 1. Load Day 1 VIX
    vix = pd.read_parquet(RAW / "vix_ts.parquet")
    print(f"Loaded vix_ts.parquet: {len(vix):,} rows, cols={list(vix.columns)}")

    # 2. Cboe VIX9D + VIX6M
    print("[1/5] Fetching Cboe VIX9D + VIX6M ...")
    try:
        cboe = fetch_cboe_vix9d_vix6m()
        if not cboe.empty and cboe.shape[1] > 0:
            full = vix.join(cboe, how="outer").sort_index()
            full_path = RAW / "vix_ts_full.parquet"
            full.to_parquet(full_path, engine="pyarrow")
            out["vix_ts_full"] = {
                "rows": int(len(full)),
                "cols": list(map(str, full.columns)),
                "n_vix9d_nonnull": int(full["VIX9D"].notna().sum()) if "VIX9D" in full.columns else 0,
                "n_vix6m_nonnull": int(full["VIX6M"].notna().sum()) if "VIX6M" in full.columns else 0,
                "path": str(full_path),
                "sha256": sha256_of_file(full_path),
            }
            print(f"  Cboe added: VIX9D={out['vix_ts_full']['n_vix9d_nonnull']:,} VIX6M={out['vix_ts_full']['n_vix6m_nonnull']:,}")
        else:
            full = vix
            out["vix_ts_full"] = {"note": "Cboe fetch empty -- using FRED-only"}
    except Exception as e:
        full = vix
        out["vix_ts_full"] = {"note": f"Cboe fetch failed (tolerated): {e}"}
        print(f"  Cboe fetch failed (tolerated): {e}")

    # 3. Primary slope
    print("[2/5] Constructing primary slope (VIX3M - VIX) ...")
    s_primary = primary_slope(full[["VIX", "VIX3M"]].dropna())
    ds_primary = delta_slope(s_primary)
    out["primary_slope"] = {
        "n": int(s_primary.notna().sum()),
        "date_min": str(s_primary.index.min().date()),
        "date_max": str(s_primary.index.max().date()),
    }
    print(f"  primary slope n={out['primary_slope']['n']:,}")

    # 4. Robust PC1
    print("[3/5] Constructing robust PC1 slope ...")
    have_4_series = all(c in full.columns for c in ("VIX9D", "VIX", "VIX3M", "VIX6M"))
    have_4_series = have_4_series and full[["VIX9D", "VIX", "VIX3M", "VIX6M"]].dropna().shape[0] > 300
    s_robust = None
    if have_4_series:
        try:
            s_robust = robust_pc1_slope(full[["VIX9D", "VIX", "VIX3M", "VIX6M"]], z_window=252)
            out["robust_pc1_slope"] = {
                "n": int(s_robust.notna().sum()),
                "date_min": str(s_robust.index.min().date()),
                "date_max": str(s_robust.index.max().date()),
            }
            print(f"  robust PC1 n={out['robust_pc1_slope']['n']:,}")
        except Exception as e:
            print(f"  robust PC1 failed: {e}")
            s_robust = None
            out["robust_pc1_slope"] = {"note": f"failed: {e}"}
    else:
        out["robust_pc1_slope"] = {"note": "insufficient overlap of 4 series (Cboe not loaded?)"}

    # 5. Event extraction (primary)
    print("[4/5] Extracting events on primary slope (k=2.0, sigma_252) ...")
    ev_primary = event_indicator(ds_primary, sigma_window=252, k=2.0)
    audit_primary = event_count_audit(ev_primary)
    audit_primary["k"] = 2.0
    out["events_primary_2sigma"] = audit_primary
    print(f"  events primary @ k=2.0: total={audit_primary['n_events']} (+{audit_primary['n_positive_shocks']} / -{audit_primary['n_negative_shocks']})")

    # Phase 0 trigger #4 -- events ≥ 240
    out["trigger_phase0_4_events_ge_240"] = {
        "threshold": 240,
        "actual": audit_primary["n_events"],
        "pass": audit_primary["n_events"] >= 240,
    }

    # If trigger #4 fails, attempt one relaxation
    chosen_primary = ev_primary
    chosen_k_primary = 2.0
    relax_trail = []
    if audit_primary["n_events"] < 240:
        print("  Phase 0 trigger #4 FIRE @ 2sigma -- attempting relaxation kin{1.75,1.5} (one-time per spec) ...")
        chosen_primary, chosen_k_primary, relax_trail = relax_threshold_if_needed(
            ds_primary, target_min_events=240, candidates_k=(2.0, 1.75, 1.5), sigma_window=252
        )
        out["events_primary_relax_trail"] = relax_trail
        out["events_primary_chosen_k"] = chosen_k_primary
    else:
        out["events_primary_chosen_k"] = 2.0

    # Save primary events parquet
    events_primary_path = RAW / "events_primary.parquet"
    chosen_primary.to_parquet(events_primary_path, engine="pyarrow")
    out["events_primary_path"] = str(events_primary_path)
    out["events_primary_path_sha256"] = sha256_of_file(events_primary_path)

    # 6. Event extraction (robust) + agreement
    if s_robust is not None and len(s_robust) > 252:
        ds_robust = delta_slope(s_robust)
        ev_robust = event_indicator(ds_robust, sigma_window=252, k=2.0)
        audit_robust = event_count_audit(ev_robust)
        audit_robust["k"] = 2.0
        out["events_robust_2sigma"] = audit_robust
        events_robust_path = RAW / "events_robust.parquet"
        ev_robust.to_parquet(events_robust_path, engine="pyarrow")
        out["events_robust_path"] = str(events_robust_path)
        out["events_robust_path_sha256"] = sha256_of_file(events_robust_path)
        print(f"  events robust @ k=2.0: total={audit_robust['n_events']} (+{audit_robust['n_positive_shocks']} / -{audit_robust['n_negative_shocks']})")

        # Agreement (Phase 0 trigger #6)
        agree = primary_vs_robust_agreement(chosen_primary, ev_robust)
        out["primary_vs_robust_agreement"] = agree
        # Trigger #6 -- disagreement > 30% → spec instability
        if agree["agreement_pct"] is not None:
            out["trigger_phase0_6_agreement"] = {
                "threshold_pct": 70.0,
                "actual_pct": agree["agreement_pct"],
                "pass": agree["agreement_pct"] >= 70.0,
            }
        else:
            out["trigger_phase0_6_agreement"] = {"note": "no overlapping events"}
    else:
        out["events_robust_2sigma"] = {"note": "robust PC1 unavailable -- primary spec only"}
        out["primary_vs_robust_agreement"] = {"note": "robust unavailable"}
        out["trigger_phase0_6_agreement"] = {"note": "robust unavailable -- Phase 0 #6 deferred"}

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
