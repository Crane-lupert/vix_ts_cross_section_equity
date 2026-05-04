"""FRED VIX/VIX3M fetch + Cboe public CSV VIX9D/VIX6M.

Uses stdlib urllib (FRED blocks some `requests` UAs). Browser-like UA helps
both FRED and Cboe CSV endpoints.
"""
from __future__ import annotations

import http.client
import io
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

FRED_URLS = {
    "VIX": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS",
    "VIX3M": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=VXVCLS",
}

CBOE_URLS = {
    "VIX9D": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX9D_History.csv",
    "VIX6M": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX6M_History.csv",
}

UA = "curl/8.0"


_RETRY_EXC = (
    urllib.error.URLError,
    TimeoutError,
    http.client.RemoteDisconnected,
    http.client.IncompleteRead,
    http.client.BadStatusLine,
    socket.timeout,
    ConnectionResetError,
    ConnectionAbortedError,
    OSError,  # broad catch-all for transient socket failures
)


def _http_get(url: str, timeout: int = 60, retries: int = 5, backoff: float = 2.0) -> bytes:
    """HTTP GET with retries.

    Tries Python urllib first (fast in-process), then falls back to curl
    subprocess (more reliable on flaky Windows networks where Python
    SSL/socket sometimes hangs but curl succeeds).
    """
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except _RETRY_EXC as e:
            last_err = e
            if attempt < retries - 1:
                time.sleep(backoff * (attempt + 1))
    # urllib failed → curl fallback
    try:
        import subprocess
        result = subprocess.run(
            ["curl", "-sSL", "--max-time", str(timeout), "-A", UA, url],
            check=True,
            capture_output=True,
            timeout=timeout * 2,
        )
        return result.stdout
    except Exception as e:
        raise RuntimeError(
            f"HTTP fetch failed for {url} after {retries} urllib retries + curl fallback: "
            f"urllib_err={last_err} curl_err={e}"
        ) from e


def _fetch_fred_one(name: str, url: str) -> pd.Series:
    raw = _http_get(url)
    df = pd.read_csv(io.BytesIO(raw))
    date_col = next((c for c in df.columns if c.upper() == "DATE" or c == "observation_date"), None)
    if date_col is None:
        date_col = df.columns[0]
    val_col = next(c for c in df.columns if c != date_col)
    df[date_col] = pd.to_datetime(df[date_col])
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    s = df.set_index(date_col)[val_col].dropna()
    s.name = name
    return s


def fetch_fred_vix() -> pd.DataFrame:
    """Returns DataFrame with columns [VIX, VIX3M] indexed by trading date."""
    series = {}
    for nm in ("VIX", "VIX3M"):
        series[nm] = _fetch_fred_one(nm, FRED_URLS[nm])
    df = pd.concat(series.values(), axis=1, keys=series.keys()).sort_index()
    return df


def _fetch_cboe_one(name: str, url: str) -> pd.Series:
    raw = _http_get(url)
    text = raw.decode("utf-8", errors="replace")
    df = pd.read_csv(io.StringIO(text))
    date_col_idx = None
    for i, c in enumerate(df.columns):
        if "DATE" in str(c).upper():
            date_col_idx = i
            break
    if date_col_idx is None:
        df = pd.read_csv(io.StringIO(text), skiprows=1)
        for i, c in enumerate(df.columns):
            if "DATE" in str(c).upper():
                date_col_idx = i
                break
    if date_col_idx is None:
        raise ValueError(f"No DATE column in Cboe CSV for {name}")
    date_col = df.columns[date_col_idx]
    close_candidates = [c for c in df.columns if str(c).upper() in ("CLOSE", "CLOSING VALUE")]
    if not close_candidates:
        close_candidates = [df.columns[-1]]
    close_col = close_candidates[0]
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df[close_col] = pd.to_numeric(df[close_col], errors="coerce")
    s = df.dropna(subset=[date_col, close_col]).set_index(date_col)[close_col]
    s.name = name
    return s.sort_index()


def fetch_cboe_vix9d_vix6m() -> pd.DataFrame:
    """Returns DataFrame [VIX9D, VIX6M]. Failed series → empty Series, not raised."""
    out = {}
    for nm, url in CBOE_URLS.items():
        try:
            out[nm] = _fetch_cboe_one(nm, url)
        except Exception as e:
            out[nm] = pd.Series(dtype=float, name=nm)
            print(f"[WARN] Cboe {nm} fetch failed: {e}")
    df = pd.concat(out.values(), axis=1, keys=out.keys()).sort_index()
    return df


def save_vix_parquet(df: pd.DataFrame, out_path: str | Path) -> None:
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(p, engine="pyarrow")
