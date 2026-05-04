# vix_ts_cross_section_equity (V1)

**Status**: 🚀 Launching (2026-05-04, Phase 0 entry pending overnight start)

VIX term structure slope (VIX3M − VIX, Johnson 2017 JFQA spec) daily 2σ shock event-study × 11 GICS sector cross-section forward CAR (1d / 5d / 21d) with Bonferroni-66 strict critical and F6 escape mechanism (event-driven CAR + sector pre-stratification + minority-class n ≥ 20 + options-market-implied baseline-외 component).

Portfolio **first volatility / variance risk premium pod** entry — Two Sigma vol book / Bridgewater systematic vol / AQR VRP / Squarepoint / Man AHL trend / Citadel options surface.

Path α (신규 pod) after `informed_flow_crypto_perp` 5th frozen-two-layer close (2026-05-04). Index-level VIX-TS slope-return literature dense (Johnson 2017 JFQA / Papagelis 2025 J Futures Markets / AEA 2024 cross-asset) but **stock-level sector cross-section** publication-grade angle 직접 publish 부재 → narrow novel angle.

## Spec snapshot

- **Hypothesis**: \|Δ(VIX3M − VIX)_t\| > 2 × σ_252 → 11 GICS sector cross-section forward CAR sector-heterogeneous response
- **Bonferroni-K = 66** (11 sectors × 2 signs × 3 horizons), critical t ≈ 3.04 (two-sided α=0.05)
- **Strict baseline (Layer D)**: FF5 + Mom + IVOL + market_beta_to_VIX (with/without 두 spec 동시 측정)
- **Universe**: R3000 → GICS 11 sectors (Compustat secd × comp.security × comp.company.gsector)
- **WRDS courier integration**: `E:/wrds-data-courier/output/wrds.duckdb` (read-only sister-repo access)
- **LLM-light**: scoop re-check Day 1 + Day 7 only, cap=$5
- **14d hard cap**: Phase 0 (Day 1-3) + Phase 1 (Day 4-14)

## Bayesian prior (post-informed_flow, 2026-05-04)

- frozen-two-layer **45.5%** (5/11 portfolio instances)
- LAYER A LOCKED 9.1% (F6 만)
- V1 best ≈ 25-30% (F6 escape 4-of-4 적용)
- V1 mid (6번째 frozen-two-layer) ≈ 50%
- V1 worst (Layer A FAIL) ≈ 15%

## Repository structure (post-bootstrap)

```
vix_ts_cross_section_equity/
├── CLAUDE.md                         # 강제 규칙 18종
├── .claude/settings.json             # WRDS courier read 자동 허용
├── pyproject.toml                    # uv-managed
├── src/vix_ts_cross_section_equity/  # 10 module ≈ 1,170 LOC
├── tests/                            # ≥ 30 tests, ≈ 400 LOC
├── data/raw/                         # gitignored
├── data/cache/                       # gitignored
├── data/feature_parquet/             # gitignored
├── audits/                           # phase 0/1 audit trail
├── analysis/paper_v1.md              # Day 14 deliverable
└── dashboard/app.py                  # Streamlit MVP (Day 14)
```

## Reference

- Launch decision: `D:/vscode/meta-harness/audits/2026-05-04-launch-V1-vix-ts-cross-section-equity.md`
- V4 overnight prompt: `D:/vscode/meta-harness/audits/2026-05-04-V1-overnight-start-prompt.md`
- Portfolio research rules: `D:/vscode/meta-harness/docs/portfolio-research-rules.md` §3 + Gate K/L/M
- F6 escape mechanism: `D:/vscode/meta-harness/audits/2026-04-28-clinicaltrials-amendment-f6-layer-a-locked-reception.md`
- WRDS courier interface: `E:/wrds-data-courier/INTERFACE.md`
