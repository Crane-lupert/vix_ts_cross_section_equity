"""Gate L — lookahead shift sweep audit (informed_flow_crypto_perp Pitfall 2).

Strategy: shift event entry by `shift` days into the future (artificial lookahead),
sweep shift = 1 → 2 × forward_horizon (e.g., 1..10 for 5d horizon).
Sharpe ratio decay (Sharpe@shift_max / Sharpe@shift_1) ≥ 0.5 → PASS.

Decay < 0.5 → lookahead bias detected → honest shift(forward_horizon+1) re-fit.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .layer_d import _annualised_sharpe, build_event_daily_pnl


def gate_l_audit(
    panel: pd.DataFrame,
    car_panel: pd.DataFrame,
    horizon_days: int = 5,
    top_k_sectors: int = 3,
    shift_range: tuple[int, ...] | None = None,
) -> dict:
    """Run shift sweep on Layer D portfolio.

    For each shift in shift_range, recompute the daily PnL by *shifting CAR_h
    panel's event_t* by `shift` days forward and re-running build_event_daily_pnl.
    """
    if shift_range is None:
        shift_range = tuple(range(1, 2 * horizon_days + 1))

    sharpes = {}
    for sh in shift_range:
        # shift event_t by sh days
        car_shift = car_panel.copy()
        car_shift["event_t"] = pd.to_datetime(car_shift["event_t"]) + pd.Timedelta(days=int(sh))
        pnl = build_event_daily_pnl(panel, car_shift, horizon_days, top_k_sectors, "abn_ret")
        sharpes[int(sh)] = float(_annualised_sharpe(pnl))

    s_first = sharpes[shift_range[0]]
    s_last = sharpes[shift_range[-1]]
    decay_ratio = (s_last / s_first) if (s_first not in (0.0, np.nan) and not np.isnan(s_first)) else None

    return {
        "shift_range": [int(s) for s in shift_range],
        "sharpes_by_shift": sharpes,
        "shift_first": int(shift_range[0]),
        "shift_last": int(shift_range[-1]),
        "sharpe_first": s_first,
        "sharpe_last": s_last,
        "decay_ratio": decay_ratio,
        "pass_gate_l": (decay_ratio is not None) and (decay_ratio >= 0.5),
    }
