"""Gate M — net-of-cost (informed_flow_crypto_perp Pitfall 3).

Cost model: 5bp round-trip × ~ event_freq × 2 (long+short) per year.
Default: 5d hold, ~15 events/yr × 2 sides = ~10.4%/yr cost.
Net Sharpe = Sharpe(strategy) − cost_penalty / annualised_vol.

PASS: net Sharpe ≥ 0.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from .layer_d import _annualised_sharpe


def gate_m_audit(
    daily_pnl: pd.Series,
    n_events_per_year: float,
    bp_per_round_trip: float = 5.0,
    sides: int = 2,  # long + short
    annual_periods: int = 252,
) -> dict:
    """Apply transaction cost penalty to daily PnL series.

    cost_per_event_per_side = bp_per_round_trip / 1e4
    annual_cost = cost_per_event_per_side × sides × n_events_per_year
    daily_cost_drag = annual_cost / annual_periods
    """
    s = daily_pnl.dropna()
    if len(s) == 0:
        return {"pass_gate_m": False, "note": "empty pnl"}

    cost_per_side = bp_per_round_trip / 1e4
    annual_cost = cost_per_side * sides * n_events_per_year
    daily_cost = annual_cost / annual_periods

    sharpe_gross = float(_annualised_sharpe(s))
    s_net = s - daily_cost
    sharpe_net = float(_annualised_sharpe(s_net))

    return {
        "n_pnl_days": int(len(s)),
        "n_events_per_year": float(n_events_per_year),
        "bp_per_round_trip": float(bp_per_round_trip),
        "sides": int(sides),
        "annual_cost_pct": round(annual_cost * 100.0, 4),
        "daily_cost_drag_bp": round(daily_cost * 1e4, 4),
        "sharpe_gross": sharpe_gross,
        "sharpe_net": sharpe_net,
        "pass_gate_m": sharpe_net >= 0.0,
    }
