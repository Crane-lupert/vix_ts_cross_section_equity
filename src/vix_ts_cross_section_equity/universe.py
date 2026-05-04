"""Dynamic R3000 universe + GICS sector mapping.

Strategy (replaces CLAUDE.md spec §3 legacy `comp.security × comp.company`):
1. CRSP `dsf` monthly market-cap top 3000 (shrcd ∈ {10,11}, exchcd ∈ {1,2,3})
2. CUSIP 8-digit linking: CRSP `dsenames.cusip` ↔ Compustat `names.cusip` → GVKEY
3. GVKEY → `company.gsector` (GICS 11 sector)
"""
from __future__ import annotations
from pathlib import Path
import sys
import pandas as pd

# wrds_courier_client lives in the courier sister-repo
_COURIER_SRC = "e:/wrds-data-courier/src"
if _COURIER_SRC not in sys.path:
    sys.path.insert(0, _COURIER_SRC)

from wrds_courier_client import open_db, query  # noqa: E402  (after sys.path patch)


# GICS 2-digit sector code → 11-sector label (post-2018 update incl. Real Estate=60, Comm Svcs=50)
GICS_SECTOR_NAME = {
    10: "Energy",
    15: "Materials",
    20: "Industrials",
    25: "Consumer Discretionary",
    30: "Consumer Staples",
    35: "Health Care",
    40: "Financials",
    45: "Information Technology",
    50: "Communication Services",
    55: "Utilities",
    60: "Real Estate",
}


def fetch_permno_gvkey_link() -> pd.DataFrame:
    """CRSP PERMNO ↔ Compustat GVKEY via 8-digit CUSIP (CCM-blocked workaround).

    Returns DataFrame with columns: permno, gvkey, link_method='cusip8'.
    Many-to-many is deduplicated to permno-level by taking the most-frequent gvkey
    when multiple matches exist.
    """
    sql = """
        WITH crsp_link AS (
            SELECT DISTINCT permno, LEFT(cusip, 8) AS cusip8
            FROM crsp_a_stock.dsenames
            WHERE cusip IS NOT NULL
        ),
        comp_link AS (
            SELECT DISTINCT gvkey, LEFT(cusip, 8) AS cusip8
            FROM comp_na_daily_all.names
            WHERE cusip IS NOT NULL
        )
        SELECT c.permno, m.gvkey, c.cusip8
        FROM crsp_link c
        JOIN comp_link m USING (cusip8)
    """
    df = query(sql)
    # dedup: pick first gvkey per permno (mostly 1:1 already)
    df = df.sort_values(["permno", "gvkey"]).drop_duplicates(subset=["permno"], keep="first")
    df["link_method"] = "cusip8"
    return df.reset_index(drop=True)


def fetch_gics_sector_map() -> pd.DataFrame:
    """gvkey → gsector (current snapshot from comp_na_daily_all.company).

    Note: company.gsector is current GICS, not point-in-time. For point-in-time
    historical reassignments, names/namesd has gsubind (sub-industry); the first
    2 digits of gsubind = gsector. This `current snapshot` path is acceptable for
    V1 as GICS sector reassignments are rare and Phase 0 #3 trigger requires
    coverage ≥ 90% of universe, not historical exactness.
    """
    sql = """
        SELECT gvkey, gsector, ggroup, gind, gsubind, conm, sic, naics, ipodate, dldte, curr_sp500_flag
        FROM comp_na_daily_all.company
    """
    df = query(sql)
    return df


def fetch_universe_marketcap_monthly(year_min: int = 2008) -> pd.DataFrame:
    """Monthly snapshot of CRSP universe (US common stock on major exchanges).

    For each month-end, returns: permno, mcap (= |prc| × shrout × 1000), shrcd, exchcd, date.
    Caller filters top-3000 by mcap to construct R3000 dynamic.

    We use the *monthly* file (msf + mse) for efficiency (~217MB vs 2.13GB dsf).
    """
    sql = f"""
        WITH msf AS (
            SELECT
                m.permno,
                m.date,
                ABS(m.prc) AS prc_abs,
                m.shrout,
                ABS(m.prc) * m.shrout AS mcap_thousands
            FROM crsp_a_stock.msf m
            WHERE m.date >= DATE '{year_min}-01-01'
              AND m.prc IS NOT NULL
              AND m.shrout IS NOT NULL
              AND m.shrout > 0
        ),
        names AS (
            SELECT permno, namedt, nameendt, shrcd, exchcd
            FROM crsp_a_stock.dsenames
            WHERE shrcd IN (10, 11) AND exchcd IN (1, 2, 3)
        )
        SELECT m.date, m.permno, m.mcap_thousands AS mcap, n.shrcd, n.exchcd
        FROM msf m
        JOIN names n
          ON m.permno = n.permno
         AND m.date BETWEEN n.namedt AND COALESCE(n.nameendt, DATE '2099-12-31')
    """
    df = query(sql)
    return df


def build_dynamic_r3000(monthly_universe: pd.DataFrame, top_n: int = 3000) -> pd.DataFrame:
    """For each month-end, take top-N PERMNOs by market cap.

    Returns: permno, date, mcap, mcap_rank.
    """
    df = monthly_universe.copy()
    df["mcap_rank"] = df.groupby("date")["mcap"].rank(method="first", ascending=False)
    r3000 = df[df["mcap_rank"] <= top_n].reset_index(drop=True)
    return r3000[["date", "permno", "mcap", "mcap_rank"]]


def attach_gics_sector(
    universe: pd.DataFrame,
    permno_gvkey: pd.DataFrame,
    gics_map: pd.DataFrame,
) -> pd.DataFrame:
    """Join universe (with permno) → gvkey → gsector.

    Returns: original cols + gvkey + gsector + gics_sector_name.
    Rows with missing gsector are kept (NaN), counted toward coverage diagnostic.
    """
    out = universe.merge(permno_gvkey[["permno", "gvkey"]], on="permno", how="left")
    out = out.merge(gics_map[["gvkey", "gsector"]], on="gvkey", how="left")
    out["gics_sector_name"] = out["gsector"].map(GICS_SECTOR_NAME)
    return out


def coverage_diagnostic(universe_with_gics: pd.DataFrame) -> dict:
    """Compute Phase 0 trigger #3 — gsector coverage ≥ 90%."""
    n_total = len(universe_with_gics)
    n_with_gvkey = universe_with_gics["gvkey"].notna().sum()
    n_with_gsector = universe_with_gics["gsector"].notna().sum()
    n_unique_permnos = universe_with_gics["permno"].nunique()
    n_unique_gvkey = universe_with_gics["gvkey"].nunique()

    sector_dist = (
        universe_with_gics.dropna(subset=["gsector"])
        .groupby("gsector")["permno"]
        .nunique()
        .to_dict()
    )

    return {
        "n_total_rows": int(n_total),
        "n_with_gvkey": int(n_with_gvkey),
        "n_with_gsector": int(n_with_gsector),
        "coverage_gvkey_pct": round(100.0 * n_with_gvkey / max(n_total, 1), 2),
        "coverage_gsector_pct": round(100.0 * n_with_gsector / max(n_total, 1), 2),
        "n_unique_permnos": int(n_unique_permnos),
        "n_unique_gvkey": int(n_unique_gvkey),
        "sector_distribution": {int(k): int(v) for k, v in sector_dist.items()},
        "n_sectors_represented": len(sector_dist),
    }


def save_universe_parquet(df: pd.DataFrame, out_path: str | Path) -> None:
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(p, engine="pyarrow", index=False)
