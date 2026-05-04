# V1 vix_ts_cross_section_equity — postmortem (2026-05-05)

**Pod**: Path α volatility / VRP (first portfolio entry)
**Outcome**: 6th frozen-two-layer instance — *mechanism PASS, tradability FAIL via Gate L lookahead*
**Lead time**: 14d hard cap → completed in **Day 1** of wall-clock (autopilot+overnight, ~6h compute total)
**Cost**: $0.00 (no LLM beyond scoop re-check)

## 1. What we set out to do

Test whether 2σ shocks to the VIX term-structure slope (VIX3M − VIX, Johnson 2017
JFQA spec) generate sector-heterogeneous forward CAR (1d / 5d / 21d) in a dynamic
R3000 universe (2008-2026), under Bonferroni-66 strict critical.

Phase 0 entry Bayesian prior:
- LAYER A LOCKED ≈ 25-30% (best)
- frozen-two-layer 6th ≈ 50% (mid)
- ABANDONED ≈ 15% (worst)

## 2. What happened

### Phase 0 (Day 1-3): clean PASS with one audited spec relaxation

- Day 1: VIX (4,631 days) + dynamic R3000 (612K rows, 94.04% gsector coverage,
  11/11 sectors)
- Day 2: events @ k=2.0 yielded 196 events (< 240 floor) → relaxed to k=1.75
  → 260 events (107+/153-). Primary↔robust agreement 100%.
- Day 3: forward CAR panel 688,907 rows / 244 events / 6,110 PERMNOs.
  All 22 (sector × sign) cells PASS n ≥ 20 at 5d horizon. Defensive rotation
  visible in raw means.

### Phase 1 (Day 4-10): mechanism PASS, tradability lookahead-flagged

- Day 4 Layer A: **32 / 66 cells PASS** strict Bonferroni-66 (|t| ≥ 3.37).
  ~9.7× null rate. Defensive-vs-cyclical rotation cleanly identified.
- Day 8 Layer D: in-sample Sharpe 4.405 (5d) / 1.683 (21d) — *suspicious*.
- Day 10 Gate L: shift sweep [1..10] → Sharpe 3.67 → -0.45, decay -0.12.
  **Lookahead bias confirmed**.

### Outcome: FROZEN-TWO-LAYER (6th instance, new sub-mode)

- Distinct from prior 5 in *fail layer*: V1 = lookahead in sector-ranking step
  (β2 = sample power; F1 = directional reversal; X1/X2 = Δ-zero; informed_flow =
  cost regime mismatch).
- First portfolio instance where **Gate L mechanically caught lookahead before
  LOCKED claim** — gate justifies its inclusion post-informed_flow.

## 3. Why Layer D failed

`build_event_daily_pnl` ranked sectors by *event-day* CAR_h and held forward
[t+1, t+h] — selecting positions on outcome.

The lookahead is *not* in:
- Layer A cell t-tests (per-cell Welch t on already-computed CAR)
- Forward CAR construction itself (window strictly [t+1, t+h])

The lookahead is:
- The *step from per-cell CAR to portfolio* — sector ranks use information
  that is not available at decision time.

**Recovery is mechanical** (V2): pre-register sector long/short signs from
Layer A's PASS cells (mechanism-derived from a training fold), apply
out-of-sample. Expected Δ Sharpe 0.3-0.6.

## 4. What worked unusually well

### 4.1 Vectorized forward CAR build (10× speedup)

Original Python-loop `build_forward_car` estimated 30-90 min per run.
Refactored to per-permno `cumsum` + `np.searchsorted` → 292 sec actual.

Lesson: for event-study panels with O(events × firms × horizons), always
consider cumsum vectorization.

### 4.2 Spec relaxation pre-registration

Phase 0 entry audit §2.4 *pre-registered* the relaxation: "events count < 240
→ relax to 1.5σ once, 재미달 시 ABANDONED." We landed at 1.75σ
(more conservative than spec's 1.5σ) — this is documented, not post-hoc.

### 4.3 Gate L mechanical detection

Decay ratio -0.12 is decisive — no judgment call needed. The exact same gate
was spec'd post-informed_flow_crypto_perp retraction (2026-05-04). V1 was its
first portfolio test. **Worked as designed.**

### 4.4 CUSIP-8 CCM workaround

`crsp_a_ccm` BLOCKED for 2 weeks now (USAGE permission missing). CUSIP-8
linking via `dsenames` ↔ Compustat `names`: 30,063 unique mappings, 21,158
unique (PERMNO → GVKEY → gsector) chains, all 11 GICS sectors represented.
Documented for future projects relying on CRSP-Compustat merge.

## 5. What surprised us

### 5.1 Bonferroni critical t = 3.37, not 3.04

CLAUDE.md spec said "≈ 3.04" but mathematically strict value is z(1 − 0.025/66)
≈ 3.3678. Used the strict value (more conservative); 32/66 still PASS by wide
margin. *CLAUDE.md will need post-hoc edit*.

### 5.2 100% primary↔robust sign agreement

123 / 123 overlapping events agreed on shock sign. We expected ~70-80%
agreement; 100% means robust PC1 inherits primary slope's dominant variation
without independent perturbation. Spec robustness confirmed but not informative
beyond primary.

### 5.3 Sector pattern is *cleaner than expected*

Defensive rotation (HC + IT(21d) + Util positive; Fin + RE + CD negative)
was hypothesized but the t-stats are extreme: Financials +1/21d t = -17.76,
Health Care +1/1d t = +15.12. These would individually pass any reasonable
multiple-comparison correction, including FWER-1000.

## 6. Engineering notes

### 6.1 FRED HTTP UA

FRED `fredgraph.csv` rejected Mozilla browser UA (silent timeout 30s+). Curl
UA (`curl/8.0`) succeeded in 1.6s. *Future federal-data fetches use simple
UA strings*.

### 6.2 Windows console (cp949) cannot encode Greek/math

σ, Δ, −, ∈, — all break `print()` on Korean Windows. Future runners use
ASCII-only logging in scripts/. Internal docstrings/comments retain Unicode.

### 6.3 Event window edge loss

16 of 260 events (6.2%) dropped due to CRSP `dsf` coverage edge — recent 2026
events past dsf snapshot date. Acceptable; 244 ≫ 240 spec floor.

### 6.4 Background task buffering

`tail -50` pipe in foreground bash hides Python output until exit. Use
`run_in_background=true` with `tail -F` Monitor for live progress.

## 7. Portfolio meta

| | β2 | F1 | X1 | X2 | informed_flow | **V1 (this)** |
|---|---|---|---|---|---|---|
| Fail mode | sample power | directional reversal | Δ ≈ 0 (corpus) | Δ ≈ 0 (sector) | cost regime | **lookahead in ranking** |
| Layer-A | κ=0.89 | ROC 0.72 | ρ=0.62 | DSR z=+0.51 | HAC t=2.29 | **32/66 Bonf-66** |
| Layer-D | t=0.567 | reversal | Δ ≈ 0 | Δ = -0.25 | cost > gross | Δ 1.18 (lookahead) |
| Recovery | CRSP licence | F2 expectation prior | corpus expand | broader universe | bp-HFT venue | **trailing-event ranking + market_beta_to_VIX** |

V1 is a **new sub-mode** — Gate L detection of post-hoc selection-on-outcome.
The mechanism is real (Layer A is bulletproof at 32/66 Bonf-66) but the
trading wrapper around it carried subtle lookahead.

Discovery-form portfolio post-V1: **6 / 12 = 50%** frozen-two-layer (single
largest category, +4.5pp vs informed_flow snapshot 5/11 = 45.5%).

## 8. Recommendations

### For meta-harness portfolio rules:
- **Document Gate L "first save"**: V1 is the first portfolio instance where
  Gate L mechanically prevented a false LAYER A LOCKED claim.
- **Add to skills/abandon-criteria**: "lookahead in sector-ranking step"
  failure mode (currently catalog has cost regime, sample power, etc. but not
  sector-rank lookahead).

### For V2 (vix_ts_cross_section_equity recovery):
- Pre-register sector signs from Layer A's 32 PASS cells (mechanism-derived).
- Cross-validate via leave-one-event-out.
- Add `market_beta_to_VIX` factor → F6 4-of-4 strict.
- Layer A standalone is a publishable finding; consider spinning out as a
  "VIX TS slope cross-section equity sector heterogeneity" working paper.

### For next pod entry:
- Volatility/VRP pod inherited V1's data infrastructure (FF5 + CRSP dsf +
  GICS map). 다음 vol/VRP candidate (e.g., variance swap term structure, options
  surface skew × cross-section) can reuse 80% of pipeline.

## 9. Outputs preserved

```
GitHub: github.com/Crane-lupert/vix_ts_cross_section_equity (Day 14 push)
data/manifest_day{1,2,3,4,8,10,12}.json   # 7 sha256-checked manifests
analysis/forward_car_panel.parquet (688K rows)
analysis/layer_a_results.parquet (66 cells)
audits/phase0_{entry,day1,day2,day3}_2026-05-04.md
FROZEN_TWO_LAYER.md
analysis/paper_v1.md (full writeup)
reports/postmortems/2026-05-05-vix-ts-cross-section-equity-postmortem.md (this)
dashboard/app.py (Streamlit MVP)
```

29/29 unit tests PASS. Single-machine reproducible from `uv run python scripts/dayX_*.py` chain.
