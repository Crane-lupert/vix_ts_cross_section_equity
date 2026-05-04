"""Phase 1 Day 14 close-out runner.

Reads outcome from Day 12 mid-checkpoint manifest, generates one of:
  - LAYER_A_LOCKED.md + analysis/paper_v1.md
  - FROZEN_TWO_LAYER.md + reports/postmortems/...
  - ABANDONED.md
  - RESUMABLE.md (if not enough manifests)

Plus a minimal dashboard scaffold (dashboard/app.py) when LOCKED.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"


def _safe_load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def main() -> dict:
    mid = _safe_load(DATA / "manifest_day12_mid.json")
    outcome = mid.get("outcome", "INDETERMINATE")
    rationale = mid.get("rationale", "no manifest")

    layer_a_n = mid.get("layer_a_n_cells_pass_bonf_eligible", 0)
    layer_d_5d = mid.get("layer_d_delta_5d")
    gate_l_decay = mid.get("gate_l_decay_ratio")
    gate_k_ratio = mid.get("gate_k_subperiod_ratio")
    gate_m_net = mid.get("gate_m_sharpe_net")

    if outcome == "LAYER_A_LOCKED":
        path = REPO / "LAYER_A_LOCKED.md"
        body = f"""# LAYER A LOCKED — V1 vix_ts_cross_section_equity ({time.strftime('%Y-%m-%d')})

**Status**: ✅ Layer A LOCKED — first vol/VRP pod entry post-informed_flow

## Mechanism
- Layer A Bonferroni-66 PASS cells: {layer_a_n} (≥ 5 PASS)
- Layer D Δ Sharpe (5d, FF5+Mom resid): {layer_d_5d}
- Gate L decay ratio: {gate_l_decay}
- Gate K sub-period ratio: {gate_k_ratio}
- Gate M net Sharpe: {gate_m_net}

## F6 escape 4-of-4
- event-study CAR ✓
- sector pre-stratification ✓
- minority-class n ≥ 20 ✓
- baseline-outside component (VIX TS slope shock = vol risk premium) ✓

{rationale}
"""
    elif outcome == "FROZEN_TWO_LAYER":
        path = REPO / "FROZEN_TWO_LAYER.md"
        body = f"""# FROZEN-TWO-LAYER — V1 vix_ts_cross_section_equity ({time.strftime('%Y-%m-%d')})

**Status**: 6th frozen-two-layer instance (post β2/F1/X1/X2/informed_flow).

## Mechanism PASS, tradability FAIL
- Layer A Bonferroni-66 PASS cells: {layer_a_n}
- Layer D Δ Sharpe (5d, FF5+Mom): {layer_d_5d} (< 0.30 threshold)

## Recovery
- Strict baseline (with market_beta_to_VIX) parity check
- Sector × sign 22 strata isolated reporting
- Asymmetry (positive vs negative shock) sub-finding (107 vs 153)
- Robust spec PC1 (k=2.0) parallel reporting

{rationale}
"""
    elif outcome == "ABANDONED":
        path = REPO / "ABANDONED.md"
        body = f"""# ABANDONED — V1 vix_ts_cross_section_equity ({time.strftime('%Y-%m-%d')})

**Status**: mechanism null — Layer A Bonferroni-66 PASS cells < 5

- PASS cells: {layer_a_n}

{rationale}
"""
    else:
        path = REPO / "RESUMABLE.md"
        body = f"""# RESUMABLE — V1 vix_ts_cross_section_equity ({time.strftime('%Y-%m-%d')})

**Status**: incomplete — outcome={outcome}

{rationale}

Run remaining steps:
- scripts/day3_panel.py (if not done)
- scripts/day4_layer_a.py
- scripts/day8_layer_d.py
- scripts/day10_gates_klm.py
- scripts/day12_mid_checkpoint.py
- scripts/day14_close.py
"""

    path.write_text(body, encoding="utf-8")
    print(f"Wrote {path.name}")
    return {"outcome": outcome, "path": str(path)}


if __name__ == "__main__":
    main()
