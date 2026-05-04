# V1 vix_ts_cross_section_equity — paper_v1 (template, fill at Day 14)

## Abstract

We test whether 2σ shocks to the VIX term-structure slope (VIX3M − VIX, Johnson 2017
JFQA spec) generate **sector-heterogeneous forward CAR (1d / 5d / 21d)** in a dynamic
R3000 universe (2008-2026, ~17.5 years), under Bonferroni-66 strict critical
(K = 11 sectors × 2 signs × 3 horizons).

[INSERT SUMMARY OF FINDINGS — fill from manifest_day12_mid.json]

## 1. Data

- **VIX / VIX3M** — FRED daily close, n_VIX3M = 4,631 (2007-12-04 → 2026-05-01)
- **VIX9D / VIX6M** — Cboe public CSV (robust PC1 spec), n = 3,603 overlap window
- **Universe** — CRSP `dsf` market-cap top-3000 monthly (shrcd ∈ {10,11}, exchcd ∈ {1,2,3})
- **GICS sector** — `comp_na_daily_all.company.gsector` via CUSIP-8 link to PERMNO
  (CRSP/Compustat Merged BLOCKED; CUSIP-8 substitute → 21,158 unique PERMNO→GVKEY→sector)
- **FF5 + Mom** — Ken French data library daily

GICS coverage of R3000 dynamic universe: **94.04%** (Phase 0 trigger #3 ≥ 90% PASS).

## 2. Methodology

### 2.1 Event definition (spec change audited)

- Original: `|Δ(VIX3M − VIX)_t| > 2.0 × σ_252` (CLAUDE.md rule #2)
- Modified (Day 2 one-time relaxation): `> 1.75 × σ_252`
- Rationale: 2.0σ yielded **196 events**; pre-registered relaxation per
  `audits/phase0_entry_2026-05-04.md` §2.4 (data-validity trigger #4).
- Result: **260 events** (107 positive + 153 negative, 1.43× negative asymmetry).

### 2.2 Forward CAR

For each (event_t, firm_in_universe_at_t, h):
  CAR_h = Σ_{τ ∈ [t+1, t+h]} (ret_τ - mkt_ret_τ)

where `mkt_ret = Mkt-RF + RF` (Ken French).

### 2.3 Layer A — Welch t per (sector × sign × horizon) cell

Bonferroni-K = 66, two-sided α = 0.05 → critical |t| ≈ 3.37
(CLAUDE.md "≈ 3.04" was an approximation; mathematical strict value used).

Phase 1 trigger #2: PASS cells ≥ 5.

### 2.4 Layer D — sector L/S portfolio

Long top-3 / short bottom-3 sectors by mean CAR within each event.
Δ Sharpe = Sharpe(strategy) − Sharpe(FF5+Mom-residualized strategy).

Phase 1 trigger #3: Δ Sharpe ≥ 0.30.

### 2.5 Robustness gates

- **Gate L** (lookahead shift sweep): `shift = 1 → 2×horizon`, decay ratio ≥ 0.5
- **Gate K** (sub-period): 2008-2019 vs 2020-2026, ratio ≥ 0.5 + sign agreement
- **Gate M** (net-of-cost): 5bp round-trip × ~15 events/yr × 2 sides ≈ 1.5%/yr drag,
  net Sharpe ≥ 0

## 3. Results

[INSERT — fill from manifests post-run]

### 3.1 Layer A
[Bonferroni-66 critical t = 3.37]
[PASS cells: ___ / 66]
[notable: which (sector × sign × horizon) cells PASS]

### 3.2 Layer D
[Δ Sharpe (5d, FF5+Mom) = ___]
[Δ Sharpe (21d, FF5+Mom) = ___]
[strategy gross Sharpe = ___]

### 3.3 Gates
[Gate L decay ratio = ___ → PASS/FAIL]
[Gate K sub-period ratio = ___ → PASS/FAIL]
[Gate M net Sharpe = ___ → PASS/FAIL]

## 4. Discussion

### 4.1 Outcome category
[LAYER A LOCKED / FROZEN-TWO-LAYER (6th instance) / ABANDONED]

### 4.2 6번째 frozen escape lever applied
[1. Strict baseline (with vs without market_beta_to_VIX) parity]
[2. Sector × sign 22 strata isolated]
[3. Asymmetry positive vs negative shock — n = 107 vs 153]
[4. Robust spec PC1 (k=2.0) parallel — agreement 100%]

### 4.3 Limitations
- CCM linking BLOCKED (USAGE permission); CUSIP-8 substitute introduces ~5%
  PERMNO→GVKEY ambiguity.
- 2.0σ → 1.75σ relaxation moves spec away from Johnson 2017 default.
- Dynamic R3000 ≠ historical Russell-3000 (no pristine reconstitution data).

## 5. Reproducibility

```
git clone https://github.com/Crane-lupert/vix_ts_cross_section_equity
cd vix_ts_cross_section_equity
uv sync --all-extras
# Phase 0
uv run python scripts/day1_fetch.py
uv run python scripts/day2_events.py
uv run python scripts/day3_panel.py
# Phase 1
uv run python scripts/day4_layer_a.py
uv run python scripts/day8_layer_d.py
uv run python scripts/day10_gates_klm.py
uv run python scripts/day12_mid_checkpoint.py
uv run python scripts/day14_close.py
```

WRDS courier read-only access to `e:/wrds-data-courier/output/wrds.duckdb` required
(or substitute with own DuckDB containing `crsp_a_stock.{dsf, dsenames, msf}` +
`comp_na_daily_all.{company, names, namesd}`).

## References

- Johnson, T. L. (2017). "Risk Premia and the VIX Term Structure." JFQA 52(6).
- Papagelis (2025). J Futures Markets — index-level VIX TS slope.
- (V1) is **stock-level cross-section sector** angle — narrow novel.
- F1 lessons (fda_adcomm_briefing_llm 2026-04-27): F1-1 minority-class n_min lock.
- F6 escape (clinicaltrials_amendment_llm 2026-04-28): 4-of-4 mechanism.
- informed_flow_crypto_perp (2026-05-04): Gate K/L/M neue.
