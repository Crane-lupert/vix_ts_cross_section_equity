"""Day 14 V2 Recovery — runs all academically-standard adaptive methods sequentially.

Methods run (h=5d default; horizons 5, 21):
  1. Macro-conditional sort (VIX tercile state)
  2. Macro-conditional sort (VIX binary, threshold=20)
  3. Markov 2-state HMM on log-VIX
  4. EMA-decay walk-forward (half-life 1y / 2y)
  5. market_beta_to_VIX residualization (F6 4-of-4 strict)
  6. Robust spec PC1 events (k=2.0, 190 events) — Layer A + Layer D OOS

For each method: gross + FF5+Mom resid Sharpe → Δ Sharpe → pass/fail at 0.30.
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
    regress_residualize,
)
from vix_ts_cross_section_equity.layer_d_oos import walk_forward_layer_d  # noqa: E402
from vix_ts_cross_section_equity.layer_d_v2 import (  # noqa: E402
    fit_2state_hmm_on_vix,
    walk_forward_ema_decay,
    walk_forward_macro_conditional,
)
from vix_ts_cross_section_equity.macro_states import (  # noqa: E402
    attach_macro_state_to_events,
    vix_binary_state,
    vix_tercile_state,
)
from vix_ts_cross_section_equity.market_beta_to_vix import (  # noqa: E402
    compute_delta_vix,
    residualize_with_vix_beta,
)
from vix_ts_cross_section_equity.sector_panel import (  # noqa: E402
    attach_market_adj_returns,
    fetch_crsp_dsf_panel,
)

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
ANALYSIS = REPO / "analysis"
MANIFEST = REPO / "data" / "manifest_day14_v2_recovery.json"


def _delta(gross: float, resid: float) -> float | None:
    import numpy as np
    if any(np.isnan([gross, resid])):
        return None
    return float(gross - resid)


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase1_v2_recovery"}

    # Load core inputs
    car = pd.read_parquet(ANALYSIS / "forward_car_panel.parquet")
    factors = pd.read_parquet(RAW / "ff5_mom.parquet")
    vix_full = pd.read_parquet(RAW / "vix_ts.parquet")
    vix = vix_full["VIX"].dropna()

    permnos = sorted(car["permno"].dropna().astype(int).unique().tolist())
    print(f"[setup] Refetching CRSP dsf for {len(permnos):,} PERMNOs ...")
    panel = fetch_crsp_dsf_panel(permnos, date_min="2007-06-01", date_max="2026-12-31")
    panel = attach_market_adj_returns(panel, factors)

    ff5_cols = [c for c in ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom") if c in factors.columns]
    print(f"[setup] FF5+Mom residualization on {ff5_cols} ...")
    panel_resid = regress_residualize(panel, factors, ff5_cols, return_col="ret", out_col="abn_ret_resid")
    panel_with_resid = panel.merge(panel_resid, on=["date", "permno"], how="left")
    panel_resid_strategy = panel_with_resid.copy()
    panel_resid_strategy["abn_ret"] = panel_resid_strategy["abn_ret_resid"].fillna(panel_resid_strategy["abn_ret"])
    print(f"[setup] panel rows = {len(panel):,}, resid rows = {panel_resid_strategy['abn_ret_resid'].notna().sum():,}")

    # Macro states
    print("[setup] computing VIX states ...")
    vix_terc = vix_tercile_state(vix, lookback=252)
    vix_bin = vix_binary_state(vix, threshold=20.0)

    event_dates = sorted(pd.to_datetime(car["event_t"].unique()))
    state_terc_events = attach_macro_state_to_events(pd.Index(event_dates), vix_terc).to_dict()
    state_bin_events = attach_macro_state_to_events(pd.Index(event_dates), vix_bin).to_dict()

    # HMM
    print("[setup] fitting 2-state HMM on log-VIX ...")
    try:
        hmm_states, hmm_audit = fit_2state_hmm_on_vix(vix)
        out["hmm_audit"] = hmm_audit
        state_hmm_events = attach_macro_state_to_events(pd.Index(event_dates), hmm_states).to_dict()
    except Exception as e:
        out["hmm_audit"] = {"error": str(e)}
        state_hmm_events = None

    out["methods"] = {}
    elapsed_sofar = round(time.time() - t0, 1)
    print(f"[setup] elapsed {elapsed_sofar}s")

    def _run(label: str, fn, *args, **kwargs):
        t1 = time.time()
        print(f"\n[{label}] starting ...")
        pnl, audit = fn(*args, **kwargs)
        sharpe = float(_annualised_sharpe(pnl))
        elapsed = round(time.time() - t1, 1)
        rec = {"sharpe": sharpe, "n_pnl_days": int(len(pnl.dropna())), "elapsed_sec": elapsed, **audit}
        out["methods"][label] = rec
        print(f"[{label}] Sharpe = {sharpe:.3f}, elapsed {elapsed}s")
        return rec

    # ===== Method 1: Macro-conditional VIX tercile =====
    for hzn in (5, 21):
        for label, p in [("gross", panel), ("resid", panel_resid_strategy)]:
            tag = f"macro_terc_h{hzn}_{label}"
            _run(tag, walk_forward_macro_conditional,
                 p, car,
                 macro_state_at_event=state_terc_events,
                 horizon_days=hzn, top_k_sectors=3,
                 min_train_events_per_state=20, purge_overlap=True)

    # ===== Method 2: Macro-conditional VIX binary =====
    for hzn in (5,):
        for label, p in [("gross", panel), ("resid", panel_resid_strategy)]:
            tag = f"macro_bin_h{hzn}_{label}"
            _run(tag, walk_forward_macro_conditional,
                 p, car,
                 macro_state_at_event=state_bin_events,
                 horizon_days=hzn, top_k_sectors=3,
                 min_train_events_per_state=20, purge_overlap=True)

    # ===== Method 3: Markov 2-state HMM =====
    if state_hmm_events is not None:
        for hzn in (5, 21):
            for label, p in [("gross", panel), ("resid", panel_resid_strategy)]:
                tag = f"hmm_h{hzn}_{label}"
                _run(tag, walk_forward_macro_conditional,
                     p, car,
                     macro_state_at_event=state_hmm_events,
                     horizon_days=hzn, top_k_sectors=3,
                     min_train_events_per_state=20, purge_overlap=True)

    # ===== Method 4: EMA-decay walk-forward =====
    for hl in (365.0, 730.0):  # 1y, 2y half-life
        for hzn in (5,):
            for label, p in [("gross", panel), ("resid", panel_resid_strategy)]:
                tag = f"ema_hl{int(hl)}_h{hzn}_{label}"
                _run(tag, walk_forward_ema_decay,
                     p, car,
                     horizon_days=hzn, top_k_sectors=3,
                     min_train_events=50, half_life_days=hl, purge_overlap=True)

    # ===== Method 5: market_beta_to_VIX residualization =====
    print("\n[F6 4-of-4] residualizing with FF5+Mom + ΔVIX ...")
    delta_vix = compute_delta_vix(vix)
    panel_resid_vix = residualize_with_vix_beta(
        panel, factors, delta_vix, ff5_cols, return_col="ret", out_col="abn_ret_resid_vix"
    )
    panel_with_resid_vix = panel.merge(panel_resid_vix, on=["date", "permno"], how="left")
    panel_full_resid = panel_with_resid_vix.copy()
    panel_full_resid["abn_ret"] = panel_full_resid["abn_ret_resid_vix"].fillna(panel_full_resid["abn_ret"])

    # Run baseline walk-forward on FF5+Mom+ΔVIX-residualized panel
    for hzn in (5, 21):
        tag = f"baseline_wf_with_dvix_resid_h{hzn}"
        _run(tag, walk_forward_layer_d,
             panel_full_resid, car,
             horizon_days=hzn, top_k_sectors=3,
             min_train_events=50, purge_overlap=True)

    # ===== Summary: best method by horizon =====
    summary = {}
    import numpy as np
    for hzn in (5, 21):
        candidates = []
        for tag, rec in out["methods"].items():
            if f"_h{hzn}_" not in tag and not tag.endswith(f"h{hzn}"):
                continue
            sh = rec.get("sharpe", float("nan"))
            if np.isfinite(sh):
                candidates.append((tag, sh))
        candidates.sort(key=lambda x: -x[1])
        summary[f"top_3_h{hzn}"] = candidates[:5]
    out["summary_by_horizon"] = summary

    # Pairwise Δ Sharpe (gross - resid) per method
    delta_pairs = {}
    for hzn in (5, 21):
        for prefix in ("macro_terc", "macro_bin", "hmm", "ema_hl365", "ema_hl730"):
            g_tag = f"{prefix}_h{hzn}_gross"
            r_tag = f"{prefix}_h{hzn}_resid"
            g = out["methods"].get(g_tag, {}).get("sharpe", float("nan"))
            r = out["methods"].get(r_tag, {}).get("sharpe", float("nan"))
            d = _delta(g, r)
            delta_pairs[f"{prefix}_h{hzn}"] = {
                "sharpe_gross": g,
                "sharpe_resid_ff5mom": r,
                "delta_ff5mom": d,
                "pass_phase1_3_30": (d is not None) and (d >= 0.30),
            }
    out["delta_summary"] = delta_pairs

    out["any_method_passes"] = any(
        v.get("pass_phase1_3_30") for v in delta_pairs.values()
    )
    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    print(f"\n=== Any method passes Δ ≥ 0.30: {out['any_method_passes']} ===")
    return out


if __name__ == "__main__":
    main()
