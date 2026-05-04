"""Gate K — multi-year sub-period reproduction.

Splits robust spec available window (2014-2019 vs 2020-2026) and computes
Layer D Sharpe in each. Sub-period ratio (Sharpe_smaller / Sharpe_larger) ≥ 0.5
required (informed_flow_crypto_perp Pitfall 1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .layer_d import _annualised_sharpe, build_event_daily_pnl


def gate_k_audit(
    panel: pd.DataFrame,
    car_panel: pd.DataFrame,
    horizon_days: int = 5,
    top_k_sectors: int = 3,
    splits: tuple[tuple[str, str], tuple[str, str]] = (
        ("2008-01-01", "2019-12-31"),
        ("2020-01-01", "2026-12-31"),
    ),
) -> dict:
    """Run Layer D Sharpe on each sub-period."""
    results = []
    for d_lo, d_hi in splits:
        d_lo_ts = pd.Timestamp(d_lo)
        d_hi_ts = pd.Timestamp(d_hi)
        car_sub = car_panel[
            (pd.to_datetime(car_panel["event_t"]) >= d_lo_ts)
            & (pd.to_datetime(car_panel["event_t"]) <= d_hi_ts)
        ]
        n_events = car_sub["event_t"].nunique()
        if n_events == 0:
            results.append({
                "period": f"{d_lo}_{d_hi}",
                "n_events": 0,
                "sharpe": float("nan"),
                "n_pnl_days": 0,
            })
            continue
        pnl = build_event_daily_pnl(panel, car_sub, horizon_days, top_k_sectors, "abn_ret")
        sharpe = float(_annualised_sharpe(pnl))
        results.append({
            "period": f"{d_lo}_{d_hi}",
            "n_events": int(n_events),
            "sharpe": sharpe,
            "n_pnl_days": int(len(pnl.dropna())),
        })

    finite_sharpes = [r["sharpe"] for r in results if not np.isnan(r["sharpe"])]
    if len(finite_sharpes) >= 2:
        s_min = min(abs(s) for s in finite_sharpes)
        s_max = max(abs(s) for s in finite_sharpes)
        ratio = s_min / s_max if s_max > 0 else None
    else:
        ratio = None

    # Also require sign-agreement across sub-periods
    sign_ok = (
        len(finite_sharpes) >= 2
        and all(np.sign(s) == np.sign(finite_sharpes[0]) for s in finite_sharpes)
    )

    return {
        "splits": [list(s) for s in splits],
        "horizon_days": horizon_days,
        "top_k_sectors": top_k_sectors,
        "subperiod_results": results,
        "ratio": ratio,
        "sign_agreement_across_periods": bool(sign_ok),
        "pass_gate_k": (ratio is not None) and (ratio >= 0.5) and sign_ok,
    }
