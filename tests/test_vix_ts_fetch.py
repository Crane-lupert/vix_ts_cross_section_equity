"""Smoke tests for vix_ts_fetch — network-light (mock _http_get).

Real network fetch is exercised via scripts/day1_fetch.py.
"""
from __future__ import annotations

from unittest.mock import patch

import pandas as pd

from vix_ts_cross_section_equity import vix_ts_fetch


def test_fetch_fred_one_parses_csv():
    csv_text = b"observation_date,VIXCLS\n2020-01-02,12.47\n2020-01-03,14.02\n2020-01-06,13.85\n"
    with patch.object(vix_ts_fetch, "_http_get", return_value=csv_text):
        s = vix_ts_fetch._fetch_fred_one("VIX", "http://example")
    assert isinstance(s, pd.Series)
    assert s.name == "VIX"
    assert len(s) == 3
    assert abs(s.iloc[0] - 12.47) < 1e-6


def test_fetch_fred_one_handles_dot_as_nan():
    csv_text = b"observation_date,VXVCLS\n2020-01-02,15.30\n2020-01-03,.\n2020-01-06,16.10\n"
    with patch.object(vix_ts_fetch, "_http_get", return_value=csv_text):
        s = vix_ts_fetch._fetch_fred_one("VIX3M", "http://example")
    assert len(s) == 2  # missing row dropped


def test_fetch_fred_one_handles_DATE_uppercase():
    csv_text = b"DATE,VIXCLS\n2020-01-02,12.47\n2020-01-03,14.02\n"
    with patch.object(vix_ts_fetch, "_http_get", return_value=csv_text):
        s = vix_ts_fetch._fetch_fred_one("VIX", "http://example")
    assert len(s) == 2
