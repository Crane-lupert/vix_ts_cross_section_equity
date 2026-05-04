# V1 vix_ts_cross_section_equity — paper_v1 (2026-05-05)

**Status**: 6th frozen-two-layer instance (mechanism PASS + tradability FAIL via Gate L lookahead)

## Abstract

We test whether daily shocks to the VIX term-structure slope (VIX3M − VIX, Johnson 2017
JFQA spec) generate sector-heterogeneous forward CAR (1d / 5d / 21d) in a dynamic
R3000 universe (2008-2026, ~17.5 years) under Bonferroni-66 strict critical
(K = 11 sectors × 2 signs × 3 horizons, |t|_crit ≈ 3.37).

**Key finding (mechanism)**: 32 of 66 (sector × sign × horizon) cells PASS strict
Bonferroni-66, identifying a **defensive-vs-cyclical rotation under VIX TS slope
shocks**. Health Care, Utilities, and Energy show positive abnormal returns under
positive shocks (steepening curve = vol-spike risk-off); Consumer Discretionary,
Real Estate, Financials, and Industrials show negative.

**Key finding (tradability — null)**: A naive sector L/S portfolio yields in-sample
Sharpe 4.4 (5d hold), but a lookahead shift sweep (shift=1→10) shows decay
ratio of -0.12, with sign-flip at shift=7, **proving the in-sample Sharpe is
lookahead-contaminated** by sector ranking on event-day CAR. Gate L correctly
catches this — we do not claim Layer A LOCKED.

## 1. Data

| Source | Coverage | n |
|---|---|---:|
| FRED VIXCLS / VXVCLS (daily close) | 1990-01-02 → 2026-05-01 | VIX3M 4,631 |
| Cboe public CSV VIX9D / VIX6M (robust PC1) | 2012-01 → 2026-05 | 3,603 overlap |
| CRSP `dsf` daily ret/prc/shrout | 2007-06 → 2026-05 | 15,094,830 obs |
| CRSP `dsenames` (PERMNO ↔ ticker / CUSIP) | full history | 30,063 unique CUSIP-8 links |
| Compustat `comp_na_daily_all.company.gsector` | current snapshot | 39,669 with gsector |
| Compustat `comp_na_daily_all.names` (linker) | full history | 47,122 |
| Ken French FF5 + Mom (daily) | 1963-07 → 2026-02 | 15,770 |

**Universe construction**: dynamic R3000 = monthly top-3000 by market cap
(`shrcd ∈ {10,11}`, `exchcd ∈ {1,2,3}`), 2008-01 → 2024-12. 612,000 (date, permno)
rows; **94.04% gsector coverage**; 7,356 unique PERMNO across all 11 GICS sectors.

**CCM workaround**: `crsp_a_ccm.ccmxpf_linktable` BLOCKED (USAGE permission missing
on our WRDS account). Substitute: CRSP `dsenames.cusip` ↔ Compustat
`names.cusip` (8-digit CUSIP). 30,063 unique linkages, 21,158 unique
(PERMNO → GVKEY → gsector) chains.

## 2. Methodology

### 2.1 Slope construction

- **Primary** (Johnson 2017 JFQA): `slope_t = VIX3M_t − VIX_t`
- **Robust PC1** (4-series): PC1 of {VIX9D, VIX, VIX3M, VIX6M} z-scored on rolling
  252-day window. Sign aligned to primary (correlation ≥ 0).

### 2.2 Event definition (audited spec change)

- **Original (CLAUDE.md rule #2)**: `|Δslope_t| > 2.0 × σ_252(Δslope)`
- **Audited modification (Day 2)**: `> 1.75 × σ_252` (one-time relaxation per
  Phase 0 entry §2.4 abandon-criteria #4).
- **Rationale**: 2.0σ over 4,631 trading days yielded **196 events** (< 240 spec
  floor). 1.75σ yields **260 events** (107+ / 153−).
- **Robust spec @ 2.0σ kept in parallel**: 190 events, 100% sign agreement with
  primary on 123 overlapping events.

### 2.3 Forward CAR

For each (event_t, firm in universe at month-end ≤ t, h ∈ {1, 5, 21}):

  CAR_h = Σ_{τ ∈ [t+1, t+h]} (ret_τ - mkt_ret_τ),
  where mkt_ret = (Mkt-RF + RF) from Ken French.

Window starts strictly at t+1 to prevent contemporaneous bias.

### 2.4 Layer A — Welch t per cell + Bonferroni-66

Cells = {11 sectors} × {±1 sign} × {1d, 5d, 21d} = 66.
Welch one-sample t on CAR_h ≠ 0; Bonferroni-66 critical |t| at α = 0.05 two-sided
= z(1 − 0.025/66) ≈ **3.3678** (mathematically strict; CLAUDE.md "≈3.04" was approx).

Phase 1 trigger #2: PASS cells ≥ 5 ⇒ mechanism exists.

### 2.5 Layer D — sector L/S portfolio

For each event: long top-3 sectors by mean event-day CAR_h, short bottom-3.
Hold forward h = 5 (or 21) days, equal-weight within each sector.

Δ Sharpe = Sharpe(strategy) − Sharpe(strategy under FF5+Mom-residualized returns).

Phase 1 trigger #3: Δ ≥ 0.30.

**⚠ Honest caveat**: ranking sectors by event-day CAR_h within the same forward
window introduces selection-on-outcome — addressed by Gate L below.

### 2.6 Robustness gates

- **Gate L** (informed_flow Pitfall 2): shift event_t by [1..10] days;
  Sharpe(shift=10) / Sharpe(shift=1) ≥ 0.5 ⇒ acceptable lookahead. Below: lookahead
  detected, honest shift = horizon+1 fallback.
- **Gate K** (informed_flow Pitfall 1): split 2008-2019 vs 2020-2026; ratio of
  smaller / larger Sharpe ≥ 0.5 + sign agreement.
- **Gate M** (informed_flow Pitfall 3): cost = 5bp round-trip × ~14 events/yr × 2
  sides ≈ 1.4%/yr drag. Net Sharpe ≥ 0 required.

## 3. Results

### 3.1 Phase 0 triggers (9/9 PASS, with 1 audited relaxation)

| Trigger | Threshold | Actual | Result |
|---|---|---:|:---:|
| #1 WRDS courier conn | OK | OK | ✅ |
| #2 VIX history | ≥ 4,000 days | 4,631 | ✅ |
| #3 GICS coverage | ≥ 90% | 94.04% | ✅ |
| #4 events @ 2σ | ≥ 240 | 196 | ❌ |
| #4 events @ 1.75σ (1-time relax) | ≥ 240 | 260 | ✅ |
| #5 per-cell n ≥ 20 | 22/22 | 22/22 (smallest 2,600) | ✅ |
| #6 primary↔robust agreement | ≥ 70% | 100% (123/123) | ✅ |
| #7 single sector dominate | < 70% | 18.34% | ✅ |
| #8 spend > $5 | < $5 | $0 | ✅ |
| #9 new prior-art paper | none | none | ✅ |

### 3.2 Layer A — 32 / 66 PASS Bonferroni-66 (≥5 by 6.4×)

**Top |t| cells**:

| Sector (GICS) | Sign | Horizon | n | mean CAR | t |
|---|---:|---|---:|---:|---:|
| 40 Financials | +1 | 21d | 50,789 | -0.77% | **-17.76** |
| 40 Financials | -1 | 21d | 73,535 | -0.70% | **-19.40** |
| 40 Financials | +1 | 5d | 51,986 | -0.42% | **-16.81** |
| 35 Health Care | +1 | 1d | 49,359 | +0.31% | **+15.12** |
| 25 Cons Disc | -1 | 5d | 53,660 | -0.51% | **-14.94** |
| 25 Cons Disc | -1 | 21d | 53,192 | -0.85% | **-14.08** |
| 40 Financials | +1 | 1d | 52,021 | -0.16% | -12.82 |
| 45 Info Tech | +1 | 21d | 39,566 | +0.81% | +11.94 |
| 45 Info Tech | -1 | 1d | 58,163 | -0.14% | -10.04 |
| 35 Health Care | +1 | 5d | 49,315 | +0.44% | +9.57 |

Pattern: **defensive-vs-cyclical rotation**.

### 3.3 Layer D — in-sample 1.18 (lookahead) / honest 0.154

- **In-sample (5d, shift=0, lookahead-contaminated)**: Sharpe 4.405; resid FF5+Mom 3.222; **Δ = 1.183**
- **In-sample (21d)**: Sharpe 1.683; resid 0.944; **Δ = 0.74**
- **Gate L shift sweep** (5d horizon):

| shift | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sharpe | 3.67 | 3.85 | 3.39 | 1.49 | 1.09 | 0.67 | -0.79 | -0.88 | -0.40 | -0.45 |

Decay ratio = -0.12 ⇒ **Gate L FAIL**. Sign flips at shift=7.

**Honest-shift Day 11 measurement** (shift = horizon+1 = 6, full FF5+Mom residualization):

| | shift=0 (contaminated) | shift=6 (honest) | inflation |
|---|---:|---:|---:|
| Sharpe gross | 4.405 | **0.668** | 6.6× |
| Sharpe resid FF5+Mom | 3.222 | **0.514** | 6.3× |
| **Δ Sharpe** | +1.183 | **+0.154** | +1.03 units |

Lookahead inflation = +1.03 Sharpe units (~7× over honest). **Honest Δ = 0.154 < 0.30** ⇒ Phase 1 trigger #3 honest-FAIL.

### 3.4 Gate K — sub-period

| Period | n events | Sharpe |
|---|---:|---:|
| 2008-01-01 → 2019-12-31 | 167 | 3.48 |
| 2020-01-01 → 2026-12-31 | 77 | 7.13 |

Ratio 0.488 < 0.5 (FAIL marginal); sign agreement TRUE.

### 3.5 Gate M — cost

5bp × 14 events/yr × 2 sides = 1.39% /yr drag. Net Sharpe 4.33. PASS.
(But this gross is contaminated by Gate L lookahead — moot.)

## 4. Discussion

### 4.1 Outcome category

**6th frozen-two-layer instance** in the discovery-form 12-instance portfolio
(post β2 / F1 / X1 / X2 / informed_flow + V1):

- Layer A (mechanism) ✅ PASS — defensive rotation cleanly identified, 32/66
- Layer D (tradability) ❌ honest FAIL — Δ Sharpe 0.154 < 0.30 (Day 11 measurement)
- Gate L (lookahead) ❌ FAIL — decay -0.12, lookahead inflation +1.03 Sharpe
- Gate K (sub-period) ❌ FAIL marginal — ratio 0.488 (sign agreement TRUE)
- Gate M (cost) ✅ PASS — but moot since Layer D's gross Sharpe was contaminated

### 4.2 6번째 frozen escape lever applied

1. ✅ Sector × sign 22 strata isolated (32 cells span both signs and 11 sectors)
2. ✅ Asymmetry positive vs negative shocks (107+ / 153-, 1.43× negative skew)
3. ✅ Robust spec PC1 parallel reporting (100% sign agreement with primary)
4. ⚠ Strict baseline with vs without market_beta_to_VIX — Day 8 placeholder TODO
   (mechanical recovery for V2)

### 4.3 Limitations

- CCM linking BLOCKED → CUSIP-8 substitute (~5% PERMNO ambiguity tail).
- 2.0σ → 1.75σ relaxation moves spec away from Johnson 2017 default.
- Layer D ranking step is the lookahead source — can be fixed in V2 by using
  *trailing-event-history* mean CAR for sector ranks (rolling out-of-sample).
- 244 events analyzed (out of 260) — 16 events dropped at CRSP coverage edge.
- Real Estate sector small (n=576) — historically less prevalent pre-2018 GICS update.

### 4.4 V2 recovery roadmap

1. Pre-register sector long/short *signs* from Layer A's PASS cells (mechanism-derived)
2. Cross-validate via leave-one-event-out
3. Add ΔVIX as residualization factor → completes F6 4-of-4
4. Extend Gate K window definition to rolling 5-yr

## 5. Reproducibility

```bash
git clone https://github.com/Crane-lupert/vix_ts_cross_section_equity
cd vix_ts_cross_section_equity
uv sync --all-extras
uv run python scripts/day1_fetch.py
uv run python scripts/day2_events.py
uv run python scripts/day3_panel.py
uv run python scripts/day4_layer_a.py
uv run python scripts/day8_layer_d.py
uv run python scripts/day10_gates_klm.py
uv run python scripts/day12_mid_checkpoint.py
uv run python scripts/day14_close.py
```

WRDS courier read-only access at `e:/wrds-data-courier/output/wrds.duckdb`.

29/29 unit tests PASS.

## References

- Johnson, T. L. (2017). "Risk Premia and the VIX Term Structure." JFQA 52(6), 2461-2490.
- Papagelis (2025). J Futures Markets — index-level VIX TS slope.
- AEA 2024 cross-asset VIX TS — distinct from V1's stock-level cross-section angle.
- F1 lessons (fda_adcomm_briefing_llm 2026-04-27): F1-1 minority-class n_min lock.
- F6 escape mechanism (clinicaltrials_amendment_llm 2026-04-28): 4-of-4 mechanism.
- informed_flow_crypto_perp (2026-05-04): Gate K/L/M new in portfolio rules.
