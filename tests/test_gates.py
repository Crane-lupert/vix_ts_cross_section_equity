"""Tests for gate_l, gate_k, gate_m core math (pure)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from vix_ts_cross_section_equity.gate_m import gate_m_audit


def test_gate_m_zero_cost_match():
    s = pd.Series(np.linspace(-0.001, 0.002, 252))
    r = gate_m_audit(s, n_events_per_year=15, bp_per_round_trip=0.0)
    # zero cost → net = gross
    assert abs(r["sharpe_gross"] - r["sharpe_net"]) < 1e-9


def test_gate_m_short_series_nan():
    s = pd.Series([0.001, 0.002, -0.001])   # len < 5 → nan
    r = gate_m_audit(s, n_events_per_year=15, bp_per_round_trip=5.0)
    assert np.isnan(r["sharpe_gross"])
    assert np.isnan(r["sharpe_net"])


def test_gate_m_finite_realistic():
    rng = np.random.default_rng(42)
    s = pd.Series(rng.standard_normal(1000) * 0.005 + 0.0003)
    r = gate_m_audit(s, n_events_per_year=15, bp_per_round_trip=5.0)
    assert r["sharpe_gross"] > r["sharpe_net"]   # cost reduces sharpe
    assert isinstance(r["pass_gate_m"], bool)
