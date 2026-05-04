"""Fama-French 5 factors + Momentum (Ken French data library)."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pandas as pd

from .vix_ts_fetch import _http_get

KEN_URLS = {
    "FF5_daily": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
    "Mom_daily": "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_daily_CSV.zip",
}


def _read_french_csv_from_zip(content: bytes, expected_cols: list[str]) -> pd.DataFrame:
    z = zipfile.ZipFile(io.BytesIO(content))
    names = [n for n in z.namelist() if n.lower().endswith(".csv") or n.lower().endswith(".txt")]
    if not names:
        raise ValueError("No CSV inside Ken French zip")
    fname = names[0]
    raw = z.read(fname).decode("latin-1", errors="replace")
    # Skip lines until the first line that looks like 'YYYYMMDD' followed by floats
    lines = raw.splitlines()
    start = None
    for i, ln in enumerate(lines):
        parts = [p.strip() for p in ln.split(",")]
        if not parts or not parts[0]:
            continue
        if parts[0].isdigit() and len(parts[0]) == 8 and len(parts) >= 2:
            start = i
            break
    if start is None:
        raise ValueError(f"Could not locate data block in {fname}")
    # Header row (above data): comma-separated factor names
    header_line = None
    for i in range(start - 1, max(start - 10, -1), -1):
        if "," in lines[i] and any(c.isalpha() for c in lines[i]):
            header_line = lines[i]
            break
    cols = [c.strip() for c in header_line.split(",")] if header_line else []
    # Take all data rows that start with 8-digit YYYYMMDD
    data_lines = []
    for ln in lines[start:]:
        parts = [p.strip() for p in ln.split(",")]
        if not parts or not parts[0]:
            continue
        if parts[0].isdigit() and len(parts[0]) == 8:
            data_lines.append(ln)
        else:
            # Hit annual block or end-of-data
            break
    df = pd.read_csv(io.StringIO("\n".join([",".join(["date"] + cols[1:])] + data_lines)),
                     parse_dates=["date"], date_format="%Y%m%d")
    df = df.set_index("date")
    # Convert percents to decimals
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce") / 100.0
    keep = [c for c in df.columns if c in expected_cols]
    if keep:
        df = df[keep]
    return df


def fetch_ff5_mom() -> pd.DataFrame:
    """Returns DataFrame with columns [Mkt-RF, SMB, HML, RMW, CMA, RF, Mom] (decimals)."""
    raw5 = _http_get(KEN_URLS["FF5_daily"], timeout=180)
    ff5 = _read_french_csv_from_zip(raw5, ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"])
    rawm = _http_get(KEN_URLS["Mom_daily"], timeout=180)
    mom = _read_french_csv_from_zip(rawm, ["Mom   ", "Mom"])
    # Normalize Mom column name
    if mom.shape[1] >= 1:
        mom.columns = ["Mom"]
    out = ff5.join(mom, how="left")
    return out


def save_factors_parquet(df: pd.DataFrame, out_path: str | Path) -> None:
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(p, engine="pyarrow")
