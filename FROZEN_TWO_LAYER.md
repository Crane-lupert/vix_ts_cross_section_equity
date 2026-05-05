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

## 5. V2 recovery — exhaustive academic measurement (Day 13-15, 2026-05-05)

We measured **16 academically-standard adaptive methods** plus mechanism robustness.
Bottom line: *all* tradability methods FAIL Δ ≥ 0.30; *both* spec Layer A PASS.

### V2 method results — 16 OOS Layer D measurements

| Method | h | gross Sharpe | resid Sharpe | Δ |
|---|:---:|---:|---:|---:|
| Walk-forward expanding | 5d | -0.241 | -0.355 | +0.114 |
| Walk-forward expanding | 21d | -0.176 | -0.174 | -0.002 |
| Split-50/50 chronological | 5d | -0.053 | -0.348 | +0.295 |
| Split-50/50 chronological | 21d | -0.499 | -0.509 | +0.010 |
| Macro-conditional (VIX tercile) | 5d | -0.204 | -0.402 | +0.198 |
| Macro-conditional (VIX tercile) | 21d | -0.019 | -0.011 | -0.008 |
| Macro-conditional (VIX>20 binary) | 5d | -0.619 | -0.852 | +0.233 |
| **Markov 2-state HMM (log-VIX)** | **21d** | **+0.329** | **+0.346** | -0.017 |
| Markov 2-state HMM | 5d | -0.355 | -0.627 | +0.272 |
| EMA-decay (1y half-life) | 5d | +0.034 | -0.111 | +0.145 |
| EMA-decay (2y half-life) | 5d | -0.433 | -0.549 | +0.116 |
| ΔVIX residualization (FF5+Mom+ΔVIX) | 5d | -0.385 | — | — |
| ΔVIX residualization | 21d | -0.179 | — | — |
| Static signs from Layer A 32 PASS cells | 5d | -0.196 | -0.288 | +0.092 |
| Static signs from Layer A 32 PASS cells | 21d | +0.086 | +0.075 | +0.011 |
| **Honest shift=6 (forward_horizon+1)** | 5d | +0.668 | +0.514 | +0.154 |

**No method passes Δ ≥ 0.30 phase 1 trigger.** Best raw gross OOS = HMM 21d at +0.329, but Gate K reveals sub-period split: 2008-2019 +0.310 / **2020-2026 -0.842** (sign reversal).

### Gate K on HMM 21d (most-promising V2 method)

| Period | n_events | gross Sharpe | resid Sharpe |
|---|---:|---:|---:|
| 2008-2019 | 167 | +0.310 | +0.282 |
| 2020-2026 | 77 | **-0.842** | -0.111 |

Sub-period ratio = 0.368 < 0.5; sign agreement FALSE. **Gate K FAIL**. Even
the best V2 method has cross-period regime breakdown.

### Mechanism robustness — strongly CONFIRMED

| Spec | n_events | Layer A PASS cells / 66 |
|---|---:|---:|
| Primary (VIX3M − VIX, k=1.75) | 244 | **32 / 66** |
| Robust PC1 of {VIX9D,VIX,VIX3M,VIX6M}, k=2.0 | 183 | **39 / 66** |

Robust spec **strengthens** Layer A (39 > 32). 6번째 frozen escape lever #4
(robust spec parallel reporting) cleanly confirmed. Mechanism is *not*
spec-conditional or sample-specific.

### Sub-period interpretation (2008-2019 vs 2020-2026 sign reversal)

The sub-period failure is itself a *publishable finding*. Possible drivers:
1. **2018 GICS reclassification**: Real Estate carved out (sector 60 added);
   Comm Services scope changed (Meta, Alphabet moved). Sector identities pre-2018
   ≠ post-2018, breaking persistence.
2. **2020 COVID-induced regime shift**: defensive sectors (HC) faced unique
   vol structure during pandemic; cyclicals (Financials) had Fed-driven recovery.
3. **2022-2024 rate-hike regime**: vol curve flattened more often than steepened,
   inverting sign distribution.
4. **Sample size**: 2020-2026 only 77 events (~30% of total) — n may be
   insufficient for stable Sharpe estimation.

Any of these is a valid V3 research direction.

## 6. V3 recovery roadmap (out of V1 14d cap)

Based on V2 exhaustive testing, the recovery path needs deeper structural changes:

1. **3-state Markov regime switching** (calm / normal / crisis) — current 2-state breaks at COVID
2. **Pre-2018 / post-2018 GICS reclassification split** as sub-period boundary
3. **Multi-signal ensemble**: VIX TS slope + curvature + level + variance risk premium → composite
4. **Cross-asset extension**: ES/NQ/VX futures or sector ETFs (XLF/XLK/XLV) — broader than R3000
5. **Bayesian regime model** with time-varying transitions
6. **Sample augmentation**: extend to 1990-2008 using primary slope only (no PC1)

### Original V2 plan — measured and resolved
1. ~~Honest Layer D with pre-registered signs~~ → static signs h=21d Δ = +0.011 FAIL
2. ~~Gate K via more events~~ → sub-period sign reversal, structural not sample-size
3. ~~market_beta_to_VIX residualization~~ → ΔVIX-augmented Sharpe -0.385/-0.179, no improvement
4. ~~Robust spec parallel~~ → CONFIRMED (39/66, even stronger than primary)
5. ~~Asymmetry sub-finding~~ → captured in static signs analysis (HC + on +1, Energy + on -1)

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
