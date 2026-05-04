"""Phase 0 Day 1 runner: VIX/VIX3M FRED fetch + R3000 dynamic universe + GICS map.

Outputs (gitignored):
- data/raw/vix_ts.parquet
- data/raw/permno_gvkey_link.parquet
- data/raw/gics_sector_map.parquet
- data/raw/universe_monthly_r3000.parquet
- data/manifest_day1.json (atomic)
"""
from __future__ import annotations
import sys
import time
from pathlib import Path

# Make src/ importable as a package
_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from vix_ts_cross_section_equity.atomic_io import atomic_write_json, sha256_of_file  # noqa: E402
from vix_ts_cross_section_equity.vix_ts_fetch import fetch_fred_vix  # noqa: E402
from vix_ts_cross_section_equity.universe import (  # noqa: E402
    attach_gics_sector,
    build_dynamic_r3000,
    coverage_diagnostic,
    fetch_gics_sector_map,
    fetch_permno_gvkey_link,
    fetch_universe_marketcap_monthly,
    save_universe_parquet,
)
from vix_ts_cross_section_equity.vix_ts_fetch import save_vix_parquet  # noqa: E402


REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
MANIFEST = REPO / "data" / "manifest_day1.json"


def main() -> dict:
    t0 = time.time()
    out: dict = {"start_ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": "phase0_day1"}

    # 1. VIX/VIX3M
    print("[1/5] Fetching FRED VIX/VIX3M ...")
    vix = fetch_fred_vix()
    vix_path = RAW / "vix_ts.parquet"
    save_vix_parquet(vix, vix_path)
    out["vix_ts"] = {
        "rows": int(len(vix)),
        "date_min": str(vix.index.min().date()),
        "date_max": str(vix.index.max().date()),
        "n_vix_nonnull": int(vix["VIX"].notna().sum()),
        "n_vix3m_nonnull": int(vix["VIX3M"].notna().sum()),
        "path": str(vix_path),
        "sha256": sha256_of_file(vix_path),
    }
    # Trigger #2: ≥ 4,000 trading days
    out["trigger_phase0_2_vix_history"] = {
        "threshold": 4000,
        "actual_n_vix3m": out["vix_ts"]["n_vix3m_nonnull"],
        "pass": out["vix_ts"]["n_vix3m_nonnull"] >= 4000,
    }
    print(f"  VIX rows: {out['vix_ts']['rows']:,}  date range: {out['vix_ts']['date_min']} → {out['vix_ts']['date_max']}")

    # 2. PERMNO ↔ GVKEY linking
    print("[2/5] Building PERMNO ↔ GVKEY link via CUSIP-8 ...")
    link = fetch_permno_gvkey_link()
    link_path = RAW / "permno_gvkey_link.parquet"
    save_universe_parquet(link, link_path)
    out["permno_gvkey"] = {
        "rows": int(len(link)),
        "n_unique_permno": int(link["permno"].nunique()),
        "n_unique_gvkey": int(link["gvkey"].nunique()),
        "path": str(link_path),
        "sha256": sha256_of_file(link_path),
    }
    print(f"  Linked PERMNO→GVKEY rows: {out['permno_gvkey']['rows']:,}")

    # 3. GICS sector map
    print("[3/5] Fetching GICS sector map (comp_na_daily_all.company) ...")
    gics = fetch_gics_sector_map()
    gics_path = RAW / "gics_sector_map.parquet"
    save_universe_parquet(gics, gics_path)
    n_with_gsector = int(gics["gsector"].notna().sum())
    out["gics_map"] = {
        "rows": int(len(gics)),
        "n_with_gsector": n_with_gsector,
        "n_unique_sectors": int(gics["gsector"].dropna().nunique()),
        "path": str(gics_path),
        "sha256": sha256_of_file(gics_path),
    }

    # 4. Monthly market-cap universe + dynamic R3000
    print("[4/5] Fetching CRSP monthly universe (msf + dsenames filter) ...")
    mu = fetch_universe_marketcap_monthly(year_min=2008)
    print(f"  monthly_universe rows: {len(mu):,}")
    r3000 = build_dynamic_r3000(mu, top_n=3000)
    print(f"  R3000 dynamic (top 3000) rows: {len(r3000):,}")

    print("[5/5] Attaching GICS sector to R3000 monthly universe ...")
    universe_with_gics = attach_gics_sector(r3000, link, gics)
    universe_path = RAW / "universe_monthly_r3000.parquet"
    save_universe_parquet(universe_with_gics, universe_path)

    cov = coverage_diagnostic(universe_with_gics)
    out["universe_r3000"] = {
        "rows": int(len(universe_with_gics)),
        "date_min": str(universe_with_gics["date"].min().date()),
        "date_max": str(universe_with_gics["date"].max().date()),
        "path": str(universe_path),
        "sha256": sha256_of_file(universe_path),
        "coverage": cov,
    }
    # Trigger #3: gsector coverage ≥ 90%
    out["trigger_phase0_3_gics_coverage"] = {
        "threshold_pct": 90.0,
        "actual_pct": cov["coverage_gsector_pct"],
        "pass": cov["coverage_gsector_pct"] >= 90.0,
    }
    out["trigger_phase0_n_sectors_11"] = {
        "expected": 11,
        "actual": cov["n_sectors_represented"],
        "pass": cov["n_sectors_represented"] == 11,
    }

    out["elapsed_sec"] = round(time.time() - t0, 1)
    out["end_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    sha = atomic_write_json(MANIFEST, out)
    print(f"\nManifest sha256: {sha}\nElapsed: {out['elapsed_sec']}s")
    return out


if __name__ == "__main__":
    main()
