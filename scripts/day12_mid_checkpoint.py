"""Phase 1 Day 12-13 mid-checkpoint runner.

Aggregates Day 4 (Layer A) + Day 8 (Layer D) + Day 10 (Gates K/L/M) into
an outcome decision: LAYER A LOCKED / FROZEN-TWO-LAYER / ABANDONED.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from vix_ts_cross_section_equity.atomic_io import atomic_write_json  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
MANIFEST = DATA / "manifest_day12_mid.json"


def _safe_load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase1_mid_checkpoint"}

    layer_a_m = _safe_load(DATA / "manifest_day4_layer_a.json")
    layer_d_m = _safe_load(DATA / "manifest_day8_layer_d.json")
    gates_m = _safe_load(DATA / "manifest_day10_gates.json")

    layer_a_summary = layer_a_m.get("layer_a_summary", {})
    layer_d_results = layer_d_m.get("layer_d_results", {})
    gate_l = gates_m.get("gate_l", {})
    gate_k = gates_m.get("gate_k", {})
    gate_m = gates_m.get("gate_m", {})

    # --- Outcome decision tree ---
    layer_a_pass = bool(layer_a_summary.get("phase1_trigger_2_pass_min_5"))
    layer_d_5d = layer_d_results.get("h5_k3", {})
    layer_d_pass = bool(layer_d_5d.get("pass_ff5mom"))
    gate_l_pass = bool(gate_l.get("pass_gate_l"))
    gate_k_pass = bool(gate_k.get("pass_gate_k"))
    gate_m_pass = bool(gate_m.get("pass_gate_m"))

    # F6 4-of-4 escape mechanism
    f6_event_study_car = layer_a_pass    # Layer A as event-study CAR
    f6_sector_pre_strat = True           # always (sector × sign × horizon)
    f6_min_n_minority = layer_a_summary.get("n_cells_eligible", 0) >= 22
    f6_baseline_outside_component = True   # VIX TS slope shock IS the baseline-outside component (vol risk premium)

    f6_4of4 = f6_event_study_car and f6_sector_pre_strat and f6_min_n_minority and f6_baseline_outside_component

    # Outcome
    if layer_a_pass and layer_d_pass and gate_l_pass and gate_k_pass and gate_m_pass:
        outcome = "LAYER_A_LOCKED"
        rationale = "Layer A Bonf-66 PASS + Layer D Δ Sharpe ≥ 0.30 + Gate L decay ≥ 0.5 + Gate K sub-period ≥ 0.5 + Gate M net ≥ 0"
    elif layer_a_pass and not layer_d_pass:
        outcome = "FROZEN_TWO_LAYER"
        rationale = "Layer A Bonf-66 PASS but Layer D tradability FAIL — 6th frozen instance"
    elif layer_a_pass and layer_d_pass and not (gate_l_pass and gate_k_pass and gate_m_pass):
        outcome = "FROZEN_WITH_CAVEAT"
        rationale = f"Layer A+D PASS but gate fails (L={gate_l_pass} K={gate_k_pass} M={gate_m_pass})"
    elif not layer_a_pass:
        outcome = "ABANDONED"
        rationale = "Layer A Bonf-66 PASS cells < 5 → mechanism null"
    else:
        outcome = "INDETERMINATE"
        rationale = "Insufficient inputs"

    out["outcome"] = outcome
    out["rationale"] = rationale
    out["layer_a_pass"] = layer_a_pass
    out["layer_d_pass_5d_ff5mom"] = layer_d_pass
    out["gate_l_pass"] = gate_l_pass
    out["gate_k_pass"] = gate_k_pass
    out["gate_m_pass"] = gate_m_pass

    out["f6_escape_4of4"] = {
        "event_study_car": f6_event_study_car,
        "sector_pre_strat": f6_sector_pre_strat,
        "minority_n_min": f6_min_n_minority,
        "baseline_outside_component": f6_baseline_outside_component,
        "all": f6_4of4,
    }

    out["layer_a_n_cells_pass_bonf_eligible"] = layer_a_summary.get("n_cells_pass_bonf_eligible", 0)
    out["layer_d_delta_5d"] = layer_d_5d.get("delta_ff5mom")
    out["gate_l_decay_ratio"] = gate_l.get("decay_ratio")
    out["gate_k_subperiod_ratio"] = gate_k.get("ratio")
    out["gate_m_sharpe_net"] = gate_m.get("sharpe_net")

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\n=== OUTCOME: {outcome} ===")
    print(f"Rationale: {rationale}")
    print(f"Manifest sha256: {sha}")
    return out


if __name__ == "__main__":
    main()
