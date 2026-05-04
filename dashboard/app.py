"""Streamlit dashboard — V1 vix_ts_cross_section_equity (Day 14 deliverable)."""
from __future__ import annotations
import json
from pathlib import Path

import pandas as pd
import streamlit as st

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
ANALYSIS = REPO / "analysis"
RAW = DATA / "raw"


def _safe_load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


st.set_page_config(page_title="VIX TS × cross-section equity (V1)", layout="wide")
st.title("VIX TS × cross-section equity (V1)")
st.caption("Path α volatility/VRP pod — Phase 0+1 (2026-05-04, 14d hard cap)")

mid = _safe_load(DATA / "manifest_day12_mid.json")
day1 = _safe_load(DATA / "manifest_day1.json")
day2 = _safe_load(DATA / "manifest_day2.json")
day3 = _safe_load(DATA / "manifest_day3.json")
day4 = _safe_load(DATA / "manifest_day4_layer_a.json")
day8 = _safe_load(DATA / "manifest_day8_layer_d.json")
day10 = _safe_load(DATA / "manifest_day10_gates.json")

outcome = mid.get("outcome", "INDETERMINATE")
color = {"LAYER_A_LOCKED": "🟢", "FROZEN_TWO_LAYER": "🟡", "FROZEN_WITH_CAVEAT": "🟡",
         "ABANDONED": "🔴", "INDETERMINATE": "⚪"}.get(outcome, "⚪")
st.header(f"{color} Outcome: {outcome}")
if mid:
    st.write(f"**Rationale**: {mid.get('rationale', '—')}")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Events @ k=1.75", day2.get("events_primary_relax_trail", [{}])[-1].get("n_events", "—"))
c1.metric("Events @ k=2.0", day2.get("events_primary_2sigma", {}).get("n_events", "—"))
c2.metric("GICS coverage %",
          day1.get("universe_r3000", {}).get("coverage", {}).get("coverage_gsector_pct", "—"))
c2.metric("Unique PERMNOs (R3000)",
          day1.get("universe_r3000", {}).get("coverage", {}).get("n_unique_permnos", "—"))
c3.metric("Layer A PASS cells (Bonf-66)",
          day4.get("layer_a_summary", {}).get("n_cells_pass_bonf_eligible", "—"))
c3.metric("Layer D Δ Sharpe (5d, FF5+Mom)",
          day8.get("layer_d_results", {}).get("h5_k3", {}).get("delta_ff5mom", "—"))
c4.metric("Gate L decay ratio", day10.get("gate_l", {}).get("decay_ratio", "—"))
c4.metric("Gate M net Sharpe", day10.get("gate_m", {}).get("sharpe_net", "—"))

with st.expander("Day 1 — universe + GICS"):
    st.json(day1.get("universe_r3000", {}).get("coverage", {}))

with st.expander("Day 2 — events"):
    st.json(day2.get("events_primary_relax_trail", []))
    st.json(day2.get("primary_vs_robust_agreement", {}))

with st.expander("Day 3 — sector panel"):
    st.json(day3.get("trigger_phase0_5_per_cell_n_5d", {}))
    if day3.get("per_cell_n_5d"):
        st.dataframe(pd.DataFrame(day3["per_cell_n_5d"]))

with st.expander("Day 4 — Layer A"):
    if day4.get("layer_a_summary", {}).get("pass_eligible_cells"):
        st.dataframe(pd.DataFrame(day4["layer_a_summary"]["pass_eligible_cells"]))

with st.expander("Day 8 — Layer D"):
    if day8.get("layer_d_results"):
        st.json(day8["layer_d_results"])

with st.expander("Day 10 — Gates K / L / M"):
    st.json({
        "gate_l": day10.get("gate_l", {}),
        "gate_k": day10.get("gate_k", {}),
        "gate_m": day10.get("gate_m", {}),
    })

st.caption("Source: github.com/Crane-lupert/vix_ts_cross_section_equity")
