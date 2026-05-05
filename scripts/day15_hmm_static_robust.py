"""Day 15 follow-up: 3 additional V2 audits.

1. HMM h=21d sub-period Gate K (2008-2019 vs 2020-2026)
2. Static signs from Layer A 32 PASS cells (V2 recovery roadmap #1)
3. Robust spec PC1 events (k=2.0, 190 events) Layer A re-run
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from vix_ts_cross_section_equity.atomic_io import atomic_write_json  # noqa: E402
from vix_ts_cross_section_equity.layer_a import layer_a_summary, layer_a_test  # noqa: E402
from vix_ts_cross_section_equity.layer_d import (  # noqa: E402
    _annualised_sharpe,
    regress_residualize,
)
from vix_ts_cross_section_equity.layer_d_oos import _aggregate_event_pnl  # noqa: E402
from vix_ts_cross_section_equity.layer_d_v2 import (  # noqa: E402
    fit_2state_hmm_on_vix,
    walk_forward_macro_conditional,
)
from vix_ts_cross_section_equity.macro_states import (  # noqa: E402
    attach_macro_state_to_events,
)
from vix_ts_cross_section_equity.sector_panel import (  # noqa: E402
    attach_market_adj_returns,
    build_forward_car_fast,
    fetch_crsp_dsf_panel,
)
from vix_ts_cross_section_equity.slope_construct import (  # noqa: E402
    delta_slope,
    event_indicator,
    primary_slope,
    robust_pc1_slope,
)

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
ANALYSIS = REPO / "analysis"
MANIFEST = REPO / "data" / "manifest_day15_hmm_static_robust.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase1_v2_followups"}

    # Setup
    car = pd.read_parquet(ANALYSIS / "forward_car_panel.parquet")
    factors = pd.read_parquet(RAW / "ff5_mom.parquet")
    layer_a_results = pd.read_parquet(ANALYSIS / "layer_a_results.parquet")
    vix_full = pd.read_parquet(RAW / "vix_ts.parquet")

    permnos = sorted(car["permno"].dropna().astype(int).unique().tolist())
    print(f"[setup] Refetching CRSP dsf for {len(permnos):,} PERMNOs ...")
    panel = fetch_crsp_dsf_panel(permnos, date_min="2007-06-01", date_max="2026-12-31")
    panel = attach_market_adj_returns(panel, factors)

    ff5_cols = [c for c in ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom") if c in factors.columns]
    print(f"[setup] FF5+Mom residualization ...")
    panel_resid = regress_residualize(panel, factors, ff5_cols, return_col="ret", out_col="abn_ret_resid")
    panel_with_resid = panel.merge(panel_resid, on=["date", "permno"], how="left")
    panel_resid_strategy = panel_with_resid.copy()
    panel_resid_strategy["abn_ret"] = panel_resid_strategy["abn_ret_resid"].fillna(panel_resid_strategy["abn_ret"])

    # Per-permno sorted dict for use in static-signs aggregator
    panel.sort_values(["permno", "date"], inplace=True)
    panel["date"] = pd.to_datetime(panel["date"])
    by_permno_gross = {p: g.reset_index(drop=True) for p, g in panel.groupby("permno")}
    panel_resid_strategy.sort_values(["permno", "date"], inplace=True)
    panel_resid_strategy["date"] = pd.to_datetime(panel_resid_strategy["date"])
    by_permno_resid = {p: g.reset_index(drop=True) for p, g in panel_resid_strategy.groupby("permno")}

    out["methods"] = {}

    # ===== 1. HMM h=21d Gate K sub-period =====
    print("\n[HMM h=21d Gate K] fit HMM + state classify ...")
    vix = vix_full["VIX"].dropna()
    hmm_states, hmm_audit = fit_2state_hmm_on_vix(vix)
    out["hmm_audit"] = hmm_audit
    event_dates = sorted(pd.to_datetime(car["event_t"].unique()))
    state_hmm_events = attach_macro_state_to_events(pd.Index(event_dates), hmm_states).to_dict()

    for period_name, (d_lo, d_hi) in [("2008-2019", ("2008-01-01", "2019-12-31")),
                                       ("2020-2026", ("2020-01-01", "2026-12-31"))]:
        car_sub = car[
            (pd.to_datetime(car["event_t"]) >= pd.Timestamp(d_lo))
            & (pd.to_datetime(car["event_t"]) <= pd.Timestamp(d_hi))
        ]
        n_events = car_sub["event_t"].nunique()
        if n_events == 0:
            out["methods"][f"hmm_h21_subperiod_{period_name}_gross"] = {"sharpe": float("nan"), "n_events": 0}
            continue
        for label, p in [("gross", panel), ("resid", panel_resid_strategy)]:
            tag = f"hmm_h21_subperiod_{period_name}_{label}"
            print(f"\n[{tag}] starting ...")
            t1 = time.time()
            pnl, audit = walk_forward_macro_conditional(
                p, car_sub,
                macro_state_at_event=state_hmm_events,
                horizon_days=21, top_k_sectors=3,
                min_train_events_per_state=10, purge_overlap=True
            )
            sharpe = float(_annualised_sharpe(pnl))
            elapsed = round(time.time() - t1, 1)
            out["methods"][tag] = {
                "sharpe": sharpe, "n_pnl_days": int(len(pnl.dropna())),
                "n_events_in_period": int(n_events), "elapsed_sec": elapsed, **audit,
            }
            print(f"[{tag}] Sharpe = {sharpe:.3f}, n_events = {n_events}, elapsed {elapsed}s")

    # Gate K verdict for HMM 21d
    s_2008 = out["methods"].get("hmm_h21_subperiod_2008-2019_gross", {}).get("sharpe", float("nan"))
    s_2020 = out["methods"].get("hmm_h21_subperiod_2020-2026_gross", {}).get("sharpe", float("nan"))
    if np.isfinite(s_2008) and np.isfinite(s_2020) and abs(max(s_2008, s_2020)) > 0:
        ratio = min(abs(s_2008), abs(s_2020)) / max(abs(s_2008), abs(s_2020))
        sign_agree = np.sign(s_2008) == np.sign(s_2020)
    else:
        ratio = None
        sign_agree = None
    out["gate_k_hmm_h21"] = {
        "sharpe_2008_2019": s_2008,
        "sharpe_2020_2026": s_2020,
        "ratio": ratio,
        "sign_agreement": bool(sign_agree) if sign_agree is not None else None,
        "pass_gate_k": (ratio is not None) and (ratio >= 0.5) and bool(sign_agree),
    }

    # ===== 2. Static signs from Layer A 32 PASS cells =====
    print("\n[static_signs_layer_a] extracting signs from Layer A PASS cells ...")
    pass_cells = layer_a_results[layer_a_results["pass_bonf_eligible"]].copy()
    print(f"  PASS cells: {len(pass_cells)}")

    # Per (sign × horizon) aggregate sector signs
    # sectors with mean_CAR > 0 → long; mean_CAR < 0 → short
    static_signs = {1: {"long": [], "short": []}, -1: {"long": [], "short": []}}
    for sign in (1, -1):
        sub = pass_cells[pass_cells["sign"] == sign]
        # Use 5d horizon as primary
        sub_5d = sub[sub["horizon"] == "CAR_5d"].sort_values("mean_CAR", ascending=False)
        long_sec = sub_5d[sub_5d["mean_CAR"] > 0]["sector"].tolist()
        short_sec = sub_5d[sub_5d["mean_CAR"] < 0]["sector"].tolist()
        static_signs[sign] = {
            "long": long_sec[:3] if len(long_sec) >= 1 else long_sec,
            "short": short_sec[:3] if len(short_sec) >= 1 else short_sec,
        }
    out["static_signs_extracted"] = {
        "+1": {"long": [int(s) for s in static_signs[1]["long"]],
               "short": [int(s) for s in static_signs[1]["short"]]},
        "-1": {"long": [int(s) for s in static_signs[-1]["long"]],
               "short": [int(s) for s in static_signs[-1]["short"]]},
    }
    print(f"  +1 long: {static_signs[1]['long']}, short: {static_signs[1]['short']}")
    print(f"  -1 long: {static_signs[-1]['long']}, short: {static_signs[-1]['short']}")

    # Apply to all events as fixed signs (this is *full-sample* evaluation —
    # in-sample for sign extraction, but signs are mechanism-derived from Layer A)
    sector_signs_at_event = {ev_t: static_signs for ev_t in event_dates}

    for hzn in (5, 21):
        for label, by_pp in [("gross", by_permno_gross), ("resid", by_permno_resid)]:
            tag = f"static_signs_h{hzn}_{label}"
            print(f"\n[{tag}] starting ...")
            t1 = time.time()
            pnl = _aggregate_event_pnl(
                by_pp, car, event_dates, sector_signs_at_event, hzn, "abn_ret"
            )
            sharpe = float(_annualised_sharpe(pnl))
            elapsed = round(time.time() - t1, 1)
            out["methods"][tag] = {
                "sharpe": sharpe, "n_pnl_days": int(len(pnl.dropna())),
                "elapsed_sec": elapsed, "method": "static_signs_layer_a_full_sample",
            }
            print(f"[{tag}] Sharpe = {sharpe:.3f}, elapsed {elapsed}s")

    # Δ Sharpe for static_signs
    for hzn in (5, 21):
        g = out["methods"].get(f"static_signs_h{hzn}_gross", {}).get("sharpe", float("nan"))
        r = out["methods"].get(f"static_signs_h{hzn}_resid", {}).get("sharpe", float("nan"))
        delta = g - r if (np.isfinite(g) and np.isfinite(r)) else None
        out["methods"][f"static_signs_h{hzn}_delta"] = {
            "sharpe_gross": g, "sharpe_resid": r,
            "delta_ff5mom": delta,
            "pass_phase1_3_30": (delta is not None) and (delta >= 0.30),
        }

    # ===== 3. Robust spec PC1 events Layer A =====
    print("\n[robust_spec_pc1] re-running Layer A on PC1-derived events (k=2.0) ...")
    vix_full2 = pd.read_parquet(RAW / "vix_ts_full.parquet")
    have_4 = all(c in vix_full2.columns for c in ("VIX9D", "VIX", "VIX3M", "VIX6M"))
    if have_4:
        s_robust = robust_pc1_slope(vix_full2[["VIX9D", "VIX", "VIX3M", "VIX6M"]], z_window=252)
        ds_robust = delta_slope(s_robust)
        events_robust = event_indicator(ds_robust, sigma_window=252, k=2.0)
        # Build CAR panel for robust events
        from vix_ts_cross_section_equity.universe import attach_gics_sector  # noqa: E402
        universe = pd.read_parquet(RAW / "universe_monthly_r3000.parquet")
        universe = universe.dropna(subset=["gsector", "permno"]).copy()
        universe["date"] = pd.to_datetime(universe["date"])
        universe["permno"] = universe["permno"].astype("int64")
        car_robust = build_forward_car_fast(panel, events_robust, universe, horizons=(1, 5, 21))
        n_robust_events = car_robust["event_t"].nunique()
        print(f"  CAR panel for robust events: {len(car_robust):,} rows / {n_robust_events} events")
        # Layer A on robust
        res_robust = layer_a_test(car_robust, n_min=20, bonferroni_k=66, alpha=0.05)
        summ_robust = layer_a_summary(res_robust, bonferroni_k=66)
        out["robust_spec_layer_a"] = {
            "n_events_robust": int(n_robust_events),
            "summary": summ_robust,
        }
        print(f"  Robust Layer A: {summ_robust['n_cells_pass_bonf_eligible']}/66 PASS")
    else:
        out["robust_spec_layer_a"] = {"note": "VIX9D+VIX6M not available"}

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")

    print(f"\n=== Gate K (HMM 21d sub-period) PASS: {out['gate_k_hmm_h21']['pass_gate_k']} ===")
    print(f"=== Static signs h=5d Δ: {out['methods'].get('static_signs_h5_delta', {}).get('delta_ff5mom')}, h=21d Δ: {out['methods'].get('static_signs_h21_delta', {}).get('delta_ff5mom')} ===")
    if "summary" in out["robust_spec_layer_a"]:
        print(f"=== Robust spec Layer A PASS cells: {out['robust_spec_layer_a']['summary']['n_cells_pass_bonf_eligible']}/66 ===")
    return out


if __name__ == "__main__":
    main()
