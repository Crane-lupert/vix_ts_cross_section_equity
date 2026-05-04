# Phase 0 Entry — V1 vix_ts_cross_section_equity (2026-05-04)

**Status**: Phase 0 (Day 1-3) entry, autopilot+overnight start
**Branch / commit base**: main / `4dc50cf` (V1 bootstrap)

## Bootstrap state

| Step | Status | Evidence |
|---|---|---|
| 1. dir + git + uv | ✅ | `D:\vscode\vix_ts_cross_section_equity\.git`, `pyproject.toml`, `.venv` (uv 20 packages) |
| 2. CLAUDE.md (≤200 lines) | ✅ | 112 lines, 18 강제 규칙 + 4-cat triggers |
| 3. `.claude/settings.json` | ✅ | WRDS courier read 허용 + Bash whitelist |
| 4. `.gitignore` | ✅ | data/raw/ + data/cache/ + *.parquet excluded |
| 5. WRDS courier sanity | ✅ (after data-validity issue resolution) | 자세한 내용 §1 |
| 6. skills (entry) | ✅ this audit | §2 declarations |

## §1 — Data-validity issue resolution (Phase 0 Day 0)

**Initial finding (audit_check 1)**: CLAUDE.md spec 의 source 3건 부재:
1. `comp_na_daily_all.secd` — 1.4GB daily price (실제 probe 34.6GB, *queued not blocked*)
2. `comp.security` + `comp.company.gsector` — `comp` 단독 schema 부재
3. `crsp_a_ccm.*` — USAGE permission BLOCKED

**Resolution (audit_check 2 — corrected)**:
- `comp.company.gsector` modern WRDS 명명 = `comp_na_daily_all.company` (probe 28.9MB/57K rows, BLOCKED 아님 *queued*)
- 사용자 데이터 수집 레포에 priority 최상위 요청 → **3 table dump 완료**:
  - `comp_na_daily_all.company` 57,397 rows ✅ (with `gsector` column verified)
  - `comp_na_daily_all.names` 47,122 rows ✅ (gvkey ↔ tic ↔ cusip mapping)
  - `comp_na_daily_all.namesd` 65,166 rows ✅ (point-in-time names)
- `crsp_a_ccm` BLOCKED 우회: CUSIP 8-digit linking via `crsp_a_stock.dsenames.cusip` ↔ `comp_na_daily_all.names.cusip` (overlap 30,063 → 21,158 unique PERMNO→GVKEY→GSECTOR)
- `comp_na_daily_all.secd` (34.6GB) — V1 에 불필요. CRSP `dsf` (2.13GB dumped) 가 substitute.

**spec change audit (강제 규칙 #3 modification)**:
- Original: "Universe lock — R3000 mapped to GICS 11 sectors via Compustat secd × comp.security × comp.company"
- Modified: "Universe lock — dynamic R3000 (CRSP `dsf` market-cap top 3000 monthly, shrcd∈{10,11}, exchcd∈{1,2,3}) → GICS via CUSIP→GVKEY→`company.gsector`"
- **Rationale**: legacy WRDS naming (`comp.*`) 가 modern WRDS (`comp_na_daily_all.*`) 로 migrate 됨. CCM BLOCKED 인 환경에서 CUSIP linking 이 표준. R3000 dynamic build 가 historical 정확 (iShares snapshot 보다).
- **Equivalence proof**: GICS 11 sector 의미는 보존 (gsector 2-digit code 동일). 단지 source path 표기 차이.

## §2 — Skills declarations (Phase 0 entry)

### karpathy-guidelines (think-before-coding for V1 entry)

- **Think Before Coding**: Phase 0 plan = 3 day. Day 1 = data scaffolding (no analysis), Day 2 = signal construction, Day 3 = panel. *Layer A/D 분석은 Phase 1*.
- **Simplicity First**: 자체 atomic_io (no shared_utils import), pandas/numpy/scipy 표준만, no premature optim.
- **Surgical Changes**: 모듈 단위 (vix_ts_fetch / universe / slope_construct / events / sector_panel / layer_a / layer_d / gate_l / gate_k / gate_m). 각 ≤ 200 LOC.
- **Goal-Driven Execution**: 14d hard cap + Stop conditions 11종 (overnight prompt §). Day 14 outcome = LAYER A LOCKED OR FROZEN-TWO-LAYER OR ABANDONED.

### drift-watchdog (Phase 0 entry baseline)

- **Scale drift baseline**: events ≥ 240 (multi-year 2008-2026 ~4,650 trading days × ~5% 2σ rate ≈ 230-260 events).
- **Scope drift baseline**: 11 GICS sectors × 2 signs × 3 horizons = 66 cells. *Bonferroni-K=66 lock*.
- **Metric drift baseline**: primary slope = VIX3M − VIX (Johnson 2017 JFQA). robust = PC1 of {VIX9D, VIX, VIX3M, VIX6M}. *primary vs robust majority sign agreement* Day 2 audit.
- **Rule 21 (surface assumptions)**: Phase 0 EOD 에 actual events count + per-cell n + sector distribution 사전 surface 의무.
- **Rule 24 (short-sample headline)**: Layer A LOCKED 선언은 multi-year (≥ 2 sub-period) Sharpe ratio ≥ 0.5 PASS 후만.

### abandon-criteria (4-category triggers)

#### Phase 0 (Day 1-3) triggers — 9 declared

**Data-validity (4)**
1. **WRDS courier conn fail** — courier `open_db()` raise 30분+ persistent. → ABANDONED.
2. **VIX history < 4,000 trading days** — FRED VIXCLS+VXVCLS coverage < 2008-01-01. → spec window 축소.
3. **Compustat company gsector coverage < 90%** of R3000 universe (current). → relax to gsubind first 2-digit.
4. **events count < 240** at 2σ_252 threshold (post Day 2). → relax to 1.5σ once, 재미달 시 ABANDONED.

**Mechanism (3)**
5. **per-cell n_with_CAR < 20** for any of 22 (sector × sign) cells at 5d horizon. → universe expansion 1회 (top 3000 → top 5000), 재미달 시 sector pool merge.
6. **primary vs robust slope sign disagreement > 30%** of events. → spec instability, ABANDONED.
7. **single sector dominate ≥ 70%** of events response. → ABANDONED (no cross-sector signal).

**Resource (1)**
8. **OpenRouter spend > $5** Phase 0 누적. → freeze + RESUMABLE.

**Product/Market (1)**
9. **새 prior-art paper 출현** ("VIX-TS slope cross-section equity sector" 직접) — WebSearch Day 1 + Day 7. → freeze + ABANDONED.

#### Phase 1 (Day 4-14) triggers — 10 declared

**Data-validity (1)**
1. (inherited from Phase 0 #5) — per-cell n shortfall.

**Mechanism (5)**
2. **Layer A Bonferroni-66 PASS cells < 5**. → ABANDONED (no mechanism).
3. **Layer D Δ Sharpe < 0.30** (with OR without market_beta_to_VIX both). → frozen-two-layer 6th instance writeup-only.
4. **Gate L shift sweep ratio < 0.5** (lookahead bias). → honest shift retry, 재실패 시 frozen-two-layer.
5. **Gate K sub-period ratio < 0.5** (2014-2019 vs 2020-2026 robust spec). → frozen-two-layer.
6. **Gate M net-Sharpe < 0** (cost-adjusted). → frozen-two-layer publish-grade fail.

**Resource (3)**
7. (inherited) OpenRouter spend > $5.
8. **Day 14 hard cap** wall-clock.
9. **Disk space < 5GB** (data/cache/ growth).

**Product/Market (1)**
10. (inherited) 새 prior-art paper.

### repo-autonomy-overnight

- **Mode**: overnight CRU+web allow within `D:/vscode/vix_ts_cross_section_equity/`
- **WRDS courier read**: zero-config via `sys.path.insert(0, "e:/wrds-data-courier/src"); from wrds_courier_client import open_db, query`
- **Destructive deny preserved**: rm/rmdir/git reset --hard/git push --force
- **Stop conditions**: 11종 (Overnight prompt §Stop conditions)

## §3 — Phase 0 Day 1 plan

1. `src/vix_ts_cross_section_equity/atomic_io.py` — self-contained atomic_write_json
2. `src/vix_ts_cross_section_equity/vix_ts_fetch.py` — FRED VIXCLS + VXVCLS daily close
3. `src/vix_ts_cross_section_equity/universe.py` — CRSP dsf monthly market-cap top 3000 + GICS map via CUSIP→GVKEY→gsector
4. `scripts/day1_fetch.py` — runner (writes data/raw/vix_ts.parquet + data/raw/universe.parquet + data/manifest_day1.json)
5. `tests/test_atomic_io.py` + `tests/test_vix_ts_fetch.py` + `tests/test_universe.py` (≥ 6 tests)
6. Scoop re-check via WebSearch (drift-watchdog Rule 25)
7. Commit: `Phase 0 Day 1: VIX fetch + R3000 dynamic universe + GICS map`
8. `audits/phase0_day1_2026-05-04.md` — Day 1 EOD audit

## §4 — Acceptance criteria (Day 1 EOD)

- VIX history ≥ 4,000 trading days ✅ trigger (Phase 0 #2)
- Compustat gsector coverage of R3000 ≥ 90% ✅ trigger (Phase 0 #3)
- 모든 11 GICS sector 표현 + 가장 작은 sector ≥ 50 firms (current snapshot)
- All 6+ tests PASS
- Scoop re-check 새 paper 부재 ✅ trigger (Phase 0 #9)

## §5 — Bibliography lock

- Johnson 2017 (JFQA) — VIX TS slope index-level
- Papagelis 2025 (J Futures Markets) — index-level VIX TS
- AEA 2024 — cross-asset (not stock-level cross-section)
- F6 escape mechanism (clinicaltrials_amendment_llm 2026-04-28)
- F1 lessons (fda_adcomm_briefing 2026-04-27): F1-1 minority-class n ≥ 20 lock-safe inheritance
- informed_flow_crypto_perp (2026-05-04): Gate K/L/M 신설 근거
