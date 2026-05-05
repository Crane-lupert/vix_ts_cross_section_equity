"""Macro state classification for conditional sector sort (Ferson-Harvey style).

States considered:
- VIX level tertile (low / med / high)
- Term spread sign (10y - 2y, positive / negative)
- NBER recession dummy (proxied via 2-quarter GDP change negative — we'll use VIX>30 as crude proxy)

For V1 simplicity, we use *VIX level tertile* and *VIX level binary (above/below 20)*
as macro states — both are publicly available without WRDS dependency and align with
the vol/VRP pod theme.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def vix_tercile_state(vix_series: pd.Series, lookback: int = 252) -> pd.Series:
    """Classify each date into VIX tercile based on rolling lookback distribution.

    Returns Series with values 'low', 'med', 'high' indexed by date.
    """
    s = vix_series.dropna().copy()
    q33 = s.rolling(lookback, min_periods=lookback // 2).quantile(0.333)
    q67 = s.rolling(lookback, min_periods=lookback // 2).quantile(0.667)
    state = pd.Series("med", index=s.index)
    state.loc[s <= q33] = "low"
    state.loc[s >= q67] = "high"
    state.name = "vix_state"
    return state


def vix_binary_state(vix_series: pd.Series, threshold: float = 20.0) -> pd.Series:
    """Binary state: VIX above/below threshold. 20 is historical median + crisis proxy."""
    s = vix_series.dropna()
    state = pd.Series(np.where(s >= threshold, "high", "low"), index=s.index, name="vix_binary")
    return state


def attach_macro_state_to_events(
    events_index: pd.Index,
    state_series: pd.Series,
) -> pd.Series:
    """For each event date, lookup the state at that date (or last available before)."""
    state = state_series.reindex(events_index, method="ffill")
    state.name = "macro_state"
    return state
