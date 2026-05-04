# vix_ts_cross_section_equity (V1)

VIX term structure slope (VIX3M − VIX) daily 2σ shock × 11 GICS sector cross-section forward CAR (1d/5d/21d) event-study + sector-stratified Layer A/D. Pod: cross-section + volatility/variance risk QR (Two Sigma vol / Bridgewater systematic vol / AQR VRP / Squarepoint / Man AHL trend / Citadel options surface). Portfolio first volatility pod entry. Path α (신규 pod) — informed_flow_crypto_perp 5th frozen-two-layer 후속.

## 1. 강제 규칙

1. **VIX-TS slope 정의 lock** — primary = VIX3M − VIX (Johnson 2017 JFQA spec). 변경 시 audit 의무.
2. **Event 정의 lock** — \|Δslope_t\| > 2 × σ_252 (rolling 252d std). 변경 시 audit 의무.
3. **Universe lock** — R3000 mapped to GICS 11 sectors via Compustat secd × comp.security × comp.company. 변경 시 audit 의무.
4. **Forward horizons lock** — {1d, 5d, 21d}. Bonferroni-K = 11 sectors × 2 signs × 3 horizons = **66**.
5. **F1-1 minority-class n_min** — per (sector × sign × horizon) cell n_with_CAR ≥ 20. 미달 cell 은 Bonferroni-66 PASS 자격 없음 (lock-safe inheritance).
6. **F6 escape mechanism 4 의무** — event-study CAR ✓ / sector pre-strat ✓ / minority n ≥ 20 ✓ / baseline-외 component ✓. 4-of-4 명시 의무.
7. **Strict baseline (Layer D) lock** — FF5 + Mom + IVOL + market_beta_to_VIX. Day 5 commit hash 안 박힘 — 변경 시 audit 의무.
8. **Layer A vs Layer D 분리 보고** — F1-6 inheritance. mechanism PASS / tradability FAIL 가 valid portfolio slot.
9. **Gate L lookahead shift sweep 의무** — shift = 1 → 2×forward_horizon, Sharpe ratio decay ≥ 0.5 PASS. < 0.5 시 honest shift(forward_horizon+1) 재산출.
10. **Gate K multi-year sub-period reproduction** — robust spec (PC1) 가용 2014-2026 안 sub-period (2014-2019 vs 2020-2026) Sharpe ratio ≥ 0.5 의무.
11. **Gate M net-of-cost** — 5bp round-trip × ~52 events/yr × 2 sides = ~10.4%/yr cost (5d hold). net-Sharpe ≥ 0 의무 publish-grade.
12. **LLM 사용 minimal** — scoop re-check (Day 1 + Day 7) 만. cap=$5 (project="vix_ts_cross_section_equity"). Numeric 위주.
13. **Karpathy 4원칙** — Think Before Coding / Simplicity First / Surgical Changes / Goal-Driven Execution.
14. **Drift-watchdog 매 phase invoke** + **abandon-criteria 매 phase invoke** + **karpathy-guidelines 신규 task 시 invoke**.
15. **Tests 의무** — 모듈마다 unit test, total ≥ 30 tests Day 14 까지. uv-pytest.
16. **Tool 선택 자유** — daemon-free default 단 useful 시 SEC daemon 또는 LLM 호출 가능 (Gate F LIFTED 2026-04-28). 단 LLM 사용 시 multi-vendor ensemble 의무 X (single-API call OK if not core component).
17. **Resume harness** — atomic_write + manifest checkpoint 매 step.
18. **WRDS courier read-only** — `sys.path.insert(0, "e:/wrds-data-courier/src")` + `from wrds_courier_client import open_db, query`. 추가 dump 요청 outbox via `request_data(...)`.

## 2. 데이터 sources

- **VIX/VIX3M**: FRED (`VIXCLS`, `VXVCLS`) — primary slope.
- **VIX9D/VIX6M**: Cboe public CSV — robust slope (PC1).
- **Compustat secd** (WRDS courier): `comp_na_daily_all.secd` 1.4GB, GVKEY+IID.
- **GICS mapping** (WRDS courier): `comp.company.gsector` (11 sectors).
- **R3000 universe**: iShares IWB/IWN/IWM public CSV + ticker → GVKEY via `comp.security`.
- **FF5 + Mom**: Ken French data library public CSV.
- **IVOL**: 자체 계산 (60d rolling residual std on FF5).
- **market_beta_to_VIX**: 자체 계산 (60d rolling β to ΔVIX).

## 3. Project type / Pod

- **Project type**: discovery (alpha-research, novel signal extraction). Gate G v1.2 §0.5 lock.
- **Pod**: cross-section + volatility/VRP. Two Sigma / Bridgewater / AQR / Squarepoint / Man AHL / Citadel.
- **Daemon-free**: default ✓ (Gate F LIFTED, no SEC daemon needed for VIX-TS).
- **Sample-window**: multi-year primary spec 2008-2026 (~4,650 trading days) + Phase 0 Day 2 sub-period robustness lock.

## 4. Phase 0/1 plan (14d hard cap)

| Day | Task | Trigger / Gate |
|---|---|---|
| 1 | WRDS courier + FRED VIX/VIX3M fetch + R3000 universe + GICS map + scoop re-check | #1-#4, #9 |
| 2 | slope construct (primary + robust PC1) + event extract + count audit | #5, #6, #7 |
| 3 | sector × sign × horizon panel build + first-fetch sanity | #6 confirm |
| 4-7 | sector_panel.py + layer_a.py + Bonferroni-66 critical | Layer A setup |
| 8-9 | layer_d.py L/S portfolio + Δ Sharpe baseline | Layer D setup |
| 10 | gate_l_shift_sweep.py | Gate L |
| 11 | gate_k_subperiod.py + multi-year reproduction | Gate K |
| 12-13 | Layer A/D mid-checkpoint + outcome decision | P2 |
| 14 | status file + paper_v1 + dashboard + GitHub push | hard cap |

## 5. Abandon Triggers (4-cat 각 ≥ 1)

(Full list: `D:/vscode/meta-harness/audits/2026-05-04-launch-V1-vix-ts-cross-section-equity.md` §4)

- **Data-validity**: WRDS conn fail / VIX history < 4,000d / Compustat coverage < 95% / GICS map < 90% / events < 240 / per-cell n < 20 / slope spec instability
- **Mechanism**: Layer A Bonferroni-66 PASS cells < 5 / Layer D Δ Sharpe < 0.3 / Gate L shift sweep ratio < 0.5 / Gate K sub-period ratio < 0.5 / Gate M net-Sharpe < 0 / cross-sector single dominate ≥ 70%
- **Resource**: spend > $5 / Day 14 hard cap
- **Product-market**: 신규 paper "VIX-TS slope cross-section equity sector" 출현

## 6. Portfolio Bayesian prior (post-informed_flow, 2026-05-04)

discovery-form 11 instance:
- frozen-two-layer **45.5%** (β2/F1/X1/X2/informed_flow)
- LAYER A LOCKED 9.1% (F6)
- frozen-with-caveat 18.2% (M1/D-q2.2)
- killed/closed/terminal 각 9.1%

V1 best case (LAYER A LOCKED): ≈ 25-30% (F6 escape 4-of-4 적용 → 9.1% prior 의 3.3× 상향).
V1 mid case (frozen-two-layer 6th instance): ≈ 50%.
V1 worst case (mechanism FAIL): ≈ 15%.

## 7. 6번째 frozen 회피 lever

1. Strict baseline 두 spec (with/without market_beta_to_VIX) 동시 측정
2. Sector × sign 22 strata Δ Sharpe 동시 보고
3. Asymmetry finding (positive vs negative shock 부호별)
4. Robust spec (PC1) 동시 보고 — spec-conditional finding fallback

## 8. 강제 인프라 활용 (Gate E)

- `shared_utils.atomic_io.atomic_write_json + FileLock`
- `shared_utils.openrouter_client(project="vix_ts_cross_section_equity" cap=$5)`
- `shared_utils.rigor_checks` (DSR + BH-FDR + cluster bootstrap + Newey-West HAC)
- `shared_utils.locks_check` (locks_registry.yaml verify)
- WRDS courier `wrds_courier_client.open_db()`
- skills: karpathy-guidelines / drift-watchdog / abandon-criteria / repo-autonomy-overnight / protected-long-task

## 9. 비대상

- LLM 핵심 component 화 — V1 은 numeric pod, LLM 은 scoop re-check 만
- multi-vendor LLM ensemble 의무 — V1 manage 안 함 (single-API call OK)
- live trading bot 코드 — V1 은 *public research artifact* only
- Cross-asset (옵션 surface, FX, bond) extension — V1 scope 안 사용 (Phase 2 가능, 본 14d 안 X)

## 10. 참고 audit

- launch: `D:/vscode/meta-harness/audits/2026-05-04-launch-V1-vix-ts-cross-section-equity.md`
- overnight prompt: `D:/vscode/meta-harness/audits/2026-05-04-V1-overnight-start-prompt.md`
- settings.json template: `D:/vscode/meta-harness/audits/2026-05-04-V1-settings.json.template.md`
- portfolio prior: `D:/vscode/meta-harness/docs/portfolio-research-rules.md` §3 + Gate K/L/M
- F6 escape: `D:/vscode/meta-harness/audits/2026-04-28-clinicaltrials-amendment-f6-layer-a-locked-reception.md`
- F1 lessons: `D:/vscode/meta-harness/audits/2026-04-27-fda-adcomm-frozen-postmortem.md`
- twin freeze prior: `D:/vscode/meta-harness/audits/2026-05-03-portfolio-twin-freeze-pattern-meta-finding.md`
- WRDS courier: `E:/wrds-data-courier/INTERFACE.md`
