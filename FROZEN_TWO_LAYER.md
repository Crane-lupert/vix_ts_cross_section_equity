# FROZEN-TWO-LAYER — V1 vix_ts_cross_section_equity (2026-05-05)

**Status**: 🟡 **6th frozen-two-layer instance** in portfolio (post β2 / F1 / X1 / X2 / informed_flow)
**Sub-mode**: *mechanism PASS + tradability FAIL via Gate L lookahead detection*

## 1. Verdict

| Layer | Result | Detail |
|---|---|---|
| **Layer A** (mechanism) | ✅ PASS | 32 / 66 cells PASS strict Bonferroni-66 (\|t\| ≥ 3.37); ~9.7× null rate. Defensive rotation cleanly identified. |
| **Layer D** (tradability, in-sample) | nominally PASS | Δ Sharpe = +1.18 (5d, FF5+Mom resid), +0.74 (21d). |
| **Gate L** (lookahead shift sweep) | ❌ **FAIL** | Sharpe(shift=1) = 3.67 → Sharpe(shift=10) = -0.45; **decay ratio = -0.12** (<< 0.5). Sign flips at shift=7. **Sector-ranking using event-day CAR is lookahead-contaminated** — same pitfall as informed_flow_crypto_perp Pitfall 2. |
| **Gate K** (sub-period) | ❌ FAIL marginal | 2008-2019 Sharpe 3.48 / 2020-2026 Sharpe 7.13; **ratio 0.488** < 0.5 (sign agreement True). Sub-period structure marginally unstable. |
| **Gate M** (cost) | ✅ PASS | gross 4.40, cost drag 1.39%/yr (~13.9 events/yr × 5bp × 2 sides), net 4.33. Cost is not the binding constraint here. |

**Per CLAUDE.md rule #9, Gate L FAIL invalidates the in-sample Layer D — this is mechanism-PASS-tradability-FAIL territory, not a Layer A LOCKED.**

## 2. Why Layer D failed via lookahead

Current `build_event_daily_pnl` ranks sectors by *event-day* CAR_h then holds the
top/bottom-K for the same forward window (t+1, t+h). The ranking step uses
information from days t..t+h to choose positions held during t..t+h — selecting
on outcome.

### Honest-shift Day 11 confirmation (data/manifest_day11_honest_shift.json)

We re-ran Layer D with `shift = forward_horizon + 1 = 6` days (per CLAUDE.md
rule #9 fallback) AND full FF5+Mom residualization at both shifts:

| | shift=0 (lookahead) | shift=6 (honest) | inflation |
|---|---:|---:|---:|
| Sharpe gross | 4.405 | **0.668** | 6.6× |
| Sharpe resid FF5+Mom | 3.222 | **0.514** | 6.3× |
| **Δ Sharpe** | +1.183 | **+0.154** | +1.03 units |
| Phase 1 trigger #3 (≥ 0.30) | PASS (illusory) | **FAIL** | — |

**Lookahead inflation = 1.03 Sharpe units (~7× over honest).** Honest
Δ = 0.154 < 0.30 mechanism-binding threshold ⇒ Phase 1 #3 honest-FAIL.

Recovery path (deferred to V2 / next overnight):
1. Use *trailing-event-history* mean CAR per (sector × sign × horizon) for
   ranking (rolling out-of-sample).
2. Cross-validation: leave-one-event-out fold for sector ranks.
3. Pre-register sector long/short *signs* from Layer A's 32 PASS cells —
   these are mechanism-derived, not selection-on-outcome.

## 3. Layer A — standalone publishable finding

The 32 / 66 Bonferroni-66 PASS cells form a coherent **defensive-vs-cyclical
rotation under VIX TS slope shocks** finding:

**Top |t| (most significant cells):**

| Sector | Sign | Horizon | n | mean CAR | t | sign of effect |
|---|---:|---|---:|---:|---:|---|
| 40 Financials | +1 | 21d | 50,789 | -0.77% | -17.76 | NEG cyclical |
| 40 Financials | -1 | 21d | 73,535 | -0.70% | -19.40 | NEG (regardless of shock direction) |
| 40 Financials | +1 | 5d | 51,986 | -0.42% | -16.81 | NEG cyclical |
| 35 Health Care | +1 | 1d | 49,359 | +0.31% | +15.12 | **POS defensive** |
| 25 Cons Disc | -1 | 5d | 53,660 | -0.51% | -14.94 | NEG cyclical |
| 25 Cons Disc | -1 | 21d | 53,192 | -0.85% | -14.08 | NEG cyclical |
| 40 Financials | +1 | 1d | 52,021 | -0.16% | -12.82 | NEG cyclical |
| 45 Info Tech | +1 | 21d | 39,566 | +0.81% | +11.94 | POS (long-horizon catch-up) |
| 45 Info Tech | -1 | 1d | 58,163 | -0.14% | -10.04 | NEG short-horizon |
| 35 Health Care | +1 | 5d | 49,315 | +0.44% | +9.57 | POS defensive |

**Pattern (mechanism-level)**:
- **Defensive winners** under positive VIX TS slope shock (steepening):
  Health Care (35), Utilities (55), Energy (10) at +1 / 5d
- **Cyclical losers** under positive shock:
  Financials (40), Consumer Discretionary (25), Real Estate (60), Industrials (20)
- **Asymmetry**: 107 positive vs 153 negative shocks (1.43× negative skew),
  consistent with vol-spike risk-off.
- Information Technology (45): bimodal — short-horizon negative, 21d positive
  (vol-shock initial sell, then risk-on rebound).

This finding is *event-driven mean CAR per cell*, **not selection-on-outcome** —
no lookahead bias at the cell level (each cell averages across firms within
sector × sign at fixed forward window).

## 4. F6 escape mechanism 4-of-4 status

| # | Item | Status |
|---|---|---|
| 1 | event-study CAR | ✅ (32 / 66 strict Bonferroni-66 PASS) |
| 2 | sector pre-stratification | ✅ (11 sectors × 2 signs × 3 horizons partition) |
| 3 | minority-class n_min ≥ 20 | ✅ (smallest cell n = 2,600 ≫ 20) |
| 4 | baseline-outside component | ⚠ partial — VIX TS slope is NOT in FF5+Mom (vol risk premium component), but we did *not* explicitly add a market_beta_to_VIX residualization (Layer D Day 8 placeholder TODO). For 4-of-4 strict, market_beta_to_VIX residualization required. |

**3.5-of-4** — with the same-spec extension (market_beta_to_VIX residualization)
this would push to 4-of-4. Recovery is mechanical (additional regression).

## 5. Recovery roadmap (V2 — not in V1 14d cap)

### Required for Layer A LOCKED:
1. **Honest Layer D**: Use mechanism-derived sector signs from Layer A's PASS
   cells (Health Care +1 long, Financials +1 short, etc.). Pre-register signs
   from Day 4 results, then test out-of-sample. Expected Δ Sharpe ~0.3-0.6
   (mechanism is real, just need lookahead-free wrapper).
2. **Gate K recovery**: Add 2-2026 events as more accumulate; sub-period ratio
   should improve. Or split differently (rolling 5y windows).
3. **market_beta_to_VIX**: Add ΔVIX as factor in residualization → completes
   F6 4-of-4.

### Optional:
4. **Robust spec parallel report**: 100% sign agreement primary↔robust already
   audited (Day 2). Robust k=2.0 spec yields 190 events; reproduce Layer A
   on robust → if 32/66 → 22/66 still PASS, that's robustness confirmation.
5. **Asymmetry sub-finding**: 107+ vs 153- shocks; report response asymmetry
   per (positive vs negative shock) explicitly — may be an independent
   publishable angle (vol-spike risk-off vs vol-fade risk-on).

## 6. Portfolio context

- Discovery-form 11-instance portfolio:
  - frozen-two-layer **5/11 = 45.5%** before V1 → **6/12 = 50%** with V1 → 단일 최대
  - LAYER A LOCKED 1/11 = 9.1% (F6 only)
  - V1 prior best case 25-30% / mid 50% / worst 15% — **mid case landed**

- V1 differs from prior frozen-two-layers in *fail layer*:
  - β2: sample power
  - F1: directional reversal (sell-the-news)
  - X1: corpus skew Δ ≈ 0
  - X2: sector heterogeneity Δ ≈ 0
  - informed_flow: cost regime mismatch (crypto)
  - **V1 (this): lookahead bias in sector-ranking step** (new sub-mode)
    - First portfolio instance where Gate L mechanically caught a non-trivial
      lookahead. Validates the gate's purpose.

## 7. Outputs

```
data/manifest_day1.json       (sha 82c5c179...)  VIX/universe/GICS
data/manifest_day2.json       (sha c13ea599...)  events @ k=1.75
data/manifest_day3.json       (sha 357b53c5...)  CAR panel 688K rows
data/manifest_day4_layer_a.json (sha 9288d3e7...) 32/66 Bonferroni-66 PASS
data/manifest_day8_layer_d.json (sha ba34013...) raw Δ 1.18 (lookahead-contaminated)
data/manifest_day10_gates.json (sha 43336be...) L FAIL / K FAIL / M PASS
data/manifest_day12_mid.json   (sha cb8d392...) script outcome FROZEN_WITH_CAVEAT (relabeled here)
analysis/forward_car_panel.parquet (sha 69d704f5...) 688,907 rows
analysis/layer_a_results.parquet (sha 033e31e2...) 66 cells × t-stats
audits/phase0_entry_2026-05-04.md
audits/phase0_day1_2026-05-04.md
audits/phase0_day2_2026-05-04.md
audits/phase0_day3_2026-05-04.md
```

## 8. Key lessons captured (carry to V2 + portfolio meta)

1. **Gate L works**: First portfolio instance to mechanically catch lookahead bias before claiming Layer A LOCKED. Decay -0.12 = decisive. *Justifies the gate's inclusion post-informed_flow.*
2. **Layer A is robust to event-day-CAR-based selection contamination**: cell-level Welch t on (sector × sign × horizon) does NOT inherit the Layer D lookahead — this is by construction.
3. **Bonferroni-66 critical |t| is 3.37 (mathematically strict), not 3.04**: CLAUDE.md "≈ 3.04" was approximate; the stricter value happens to favor lock-safe interpretation, which is what we want.
4. **Encoding gotchas (Windows cp949)**: Non-ASCII Greek/math characters (σ, Δ, −, ∈) in print() statements break Korean Windows console. *Future runners use ASCII-only logging.*
5. **FRED/HTTP UA matters**: Mozilla UA blocked by FRED (silent timeout 30s+); curl UA succeeds 1.6s. *Use simple UA strings for federal data sources.*
6. **CCM PERMNO↔GVKEY linking BLOCKED USAGE permission**: CUSIP-8 is a viable substitute (30,063 → 21,158 unique mappings, 11/11 GICS sectors all represented, 94.04% coverage). *Documented for future projects relying on CRSP/Compustat merge.*

## 9. Reproducibility

```bash
git clone https://github.com/Crane-lupert/vix_ts_cross_section_equity
cd vix_ts_cross_section_equity
uv sync --all-extras
uv run python scripts/day1_fetch.py        # ~10 sec
uv run python scripts/day2_events.py        # ~5 sec
uv run python scripts/day3_panel.py         # ~5 min (CRSP fetch + vectorized CAR)
uv run python scripts/day4_layer_a.py       # ~1 sec
uv run python scripts/day8_layer_d.py       # ~40 min (CRSP refetch + sweep)
uv run python scripts/day10_gates_klm.py    # ~55 min (3× CRSP refetch + 10× shift)
uv run python scripts/day12_mid_checkpoint.py
uv run python scripts/day14_close.py
```

29/29 unit tests PASS. WRDS courier read-only access at `e:/wrds-data-courier/output/wrds.duckdb`.
