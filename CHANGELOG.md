# Change log

All notable changes to this project. Newest first. IDs (F1, D1, …) refer to
`.kiro/specs/stabilize-and-deploy/design.md`.

Format per entry: what changed, why, files, verification.

---
## [Unreleased] - 2026-12-30 - channel_v1 forensic audit and permanent closure of spot range research
- What: `docs/BACKTEST_RESULTS.md` section 3.6 (exit-reason R table, breakdown vs stop-hunt split, integrity checks); `.kiro/steering/product.md` Status block marks `channel_v1` Closed NO-GO and all spot range / dip-buying lines closed.
- Why: read-only re-run of the Attempt 2 sessions (no parameter change) showed that 7 of 9 (`1D_PURE`) and 13 of 17 (`HYBRID_1D_4H`) P2 + P3 losing trades broke down through SMA120 after exit (76-78%), and that signals, stops, targets, fees and sizing match an independent recomputation for all 83 trades and 22 signal sets. No implementation defect.
- Behavior change: none. `trend_v1`, `trend_v1_paper.py` and the 20 config hashes are untouched. `channel_v1` stays unmerged on `feature/channel-v1-study`.
- Files: `docs/BACKTEST_RESULTS.md`, `.kiro/steering/product.md`, `CHANGELOG.md`.
- Verification: full suite 336 passed; 20 hashes equal; temporary forensic scripts deleted (nothing committed).

---
## [Unreleased] - 2026-12-30 - channel_v1 closed NO-GO (tag v2.2-channel-v1-closed-nogo)
- What: `channel_v1` is closed. Status block of `.kiro/steering/product.md` updated (also: the `trend_v1` paper runner entry now says live since 2026-12-30, merged to `main` at `43ca9e1`, graduation 90 days and 8 closed positions per profile).
- Why: Attempt 1 produced 0 trades (midline R:R algebra capped at 2 against a 1.80 hurdle; RSI < 35 almost never co-occurs with the bull-range regime). Attempt 2 produced trades but failed C1 in both modes (`1D_PURE` P2 PF 1.05 / 1.00; `HYBRID_1D_4H` P1 PF 1.08, median win 3.3%), P3 negative, and the 70/30 split lowered CAGR (P1 13.3% to 10.1%, P2 4.2% to 3.0%); the `1D_PURE` C4 pass was a low-exposure artifact. Decision: no Attempt 3; scaling `trend_v1` risk on forward data (`trend_v1_r20`) is preferred over a mean-reversion sleeve.
- Behavior change: none. `trend_v1`, `trend_v1_paper.py` and the 20 config hashes are untouched.
- Files: `.kiro/steering/product.md`, `CHANGELOG.md`.
- Verification: full suite 336 passed; 20 hashes equal; `git diff 43ca9e1` on the protected paths empty.

---
## [Unreleased] - 2026-12-30 - channel_v1 Attempt 2 (in place): unlock of the Attempt 1 deadlock, NO-GO
- What: Attempt 1 (0 trades, algebraic R:R cap and RSI/regime conflict) archived as `reports/channel-v1-study/*_attempt1_deadlock.*`. Attempt 2 edits in place: regime `close <= H20_prev`, ER <= 0.30, ADX < 28, W_half 0.035-0.180; KC 1.75 ATR; RSI < 42; sweep-low stop clamped 0.80-1.50 ATR; blended R:R 1.40; midline return >= 2.5%; C3 >= 3.5%. Files: `grid_bot/strategy/channel_v1/{config,indicators,sizing}.py`, `grid_bot/tools/channel_v1_report.py`, `tests/test_channel_v1*.py`, `docs/TREND_CHANNEL_V1_SPEC.md`, `.kiro/specs/channel-v1-study/`, `docs/BACKTEST_RESULTS.md` section 3.
- Why: user decision to unlock the deadlock; parameters were chosen after a daily-table diagnostic on BTCUSDT and SOLUSDT, disclosed as not out-of-sample.
- Result: trades appear (`1D_PURE` 13 in P2, `HYBRID_1D_4H` 40) but C1 fails in both modes (`1D_PURE` P2 PF 1.05 vs 1.35); verdict NO-GO.
- Behavior change: none to `trend_v1` or `trend_v1_paper.py`; 20 hashes equal.
- Verification: 336 passed; PLAN `c4f156c0` committed before the run; single forced run, 12 runs, 0 errors.

---
## [Unreleased] - 2026-12-30 - channel_v1 one-shot study (NO-GO)
- What: new offline package `grid_bot/strategy/channel_v1/` (config, indicators, sizing, position, ledger, session, coordinator), study tool `grid_bot/tools/channel_v1_report.py`, tests `tests/test_channel_v1.py` and `tests/test_channel_v1_r04.py`, spec `.kiro/specs/channel-v1-study/`, PLAN and results in `reports/channel-v1-study/`.
- Why: pre-registered test of the Keltner range-bounce sleeve for the idle USDT of `trend_v1` (`docs/TREND_CHANNEL_V1_SPEC.md`).
- Result: NO-GO. 0 channel trades in all 12 runs; combined 70/30 is a scaled `trend_v1` (CAGR 3.0% vs 4.2% in P2). Details in `docs/BACKTEST_RESULTS.md` section 3.
- Behavior change: none to `trend_v1` or `trend_v1_paper.py`; backtest results of existing studies unchanged (20 hashes equal, `git diff 43ca9e1` on protected paths empty).
- Files: see What; `docs/BACKTEST_RESULTS.md`, `CHANGELOG.md`.
- Verification: full suite 332 passed (279 baseline + 53 new); study run once, 12 runs, 0 errors.
## [Unreleased] - 2026-12-30 - trend_v1 paper runner code freeze (tag trend-v1-paper-v1.0)
- What: `.github/workflows/paper_runner.yml` checks out the code of branch `feature/binance-th-paper` instead of `main`; tag `trend-v1-paper-v1.0` marks the start version of the 90-day paper test. Rules in `docs/ARCHITECTURE_DB_AND_INFRA.md` section 5 and the spec README.
- Why: user decision: freeze the paper runner for its 90-day test while `main` continues with the next implementation.
- Behavior change: none to trading or reports; only which branch's code the workflow runs.
- Files: `.github/workflows/paper_runner.yml`, `docs/ARCHITECTURE_DB_AND_INFRA.md`, `.kiro/specs/trend-v1-paper/README.md`.
- Verification: workflow file identical on `main` and `feature/binance-th-paper`; first run after the change to be checked in the Actions tab.
## [Unreleased] - 2026-12-30 - trend_v1 paper: human-readable HTML e-mail report with a summary
- What: R6 of `.kiro/specs/trend-v1-paper/`. New CLI `report --html --subject-file [--run-url]` (`profile_summary`, `cmd_report` in `grid_bot/tools/trend_v1_paper.py`): plain-language summary per profile (equity, change since start and over 24 h, max drawdown, holdings, closed trades with wins, realized P&L and average R), accounts side by side, last 24 h trades, open positions (stop distance, unrealized USDT and R), entry signals (distance to the 20-day high and SMA 120, ER, breakout gap, which profile holds or buys), run health and graduation progress (days / 90, closed / 8). Inline styles only, every value escaped. Subject: `trend_v1 paper <day> | r10 <E_total> USDT (<change>%), <n> open | r20 ...`. Store helpers `positions()`, `vault_history()`. Workflow: "Report" step, `html_body` with the plain dashboard as text part, generated subject, `report.html` kept on `paper-state`, attached to failure alerts.
- Why: user feedback on the first e-mail ("not for human format and no summary results"): the fixed-width console text breaks in proportional fonts and has no summary.
- Behavior change: e-mail format only; no trading or accounting change.
- Files: `grid_bot/tools/trend_v1_paper.py`, `grid_bot/db/trend_store.py`, `.github/workflows/paper_runner.yml`, `tests/test_trend_v1_paper.py`, `docs/ARCHITECTURE_DB_AND_INFRA.md`, spec R6.
- Verification: default `pytest` 279 passed (3 new `test_r06_*`). Preview rendered from a synthetic run with 4 gap-stop exits per profile.
## [Unreleased] - 2026-12-30 - trend_v1 paper runner on GitHub Actions; Binance TH 7-day kline window fix
- What: R5 of `.kiro/specs/trend-v1-paper/`: `.github/workflows/paper_runner.yml` (hourly at minute 5 plus manual, Python 3.12, pip cache, `permissions: contents: write`, `concurrency: paper-runner`, state saved by force-pushing the single commit of branch `paper-state`, daily 23:00 UTC hour and manual e-mail report, failure alert via `dawidd6/action-send-mail@v3`); `scripts/fetch_paper_state.sh` (local copy of the state). First live `init --profile both --capital 40000` ran locally and is the first `paper-state` commit (3,125 bars per symbol, 2026-08-22 to 2026-12-30 04:00 UTC). Fix in `grid_bot/core/binance_th_public.py`: `endTime` is sent only for windows of at most 7 days, because the live `init` got HTTP 400 `{"code":-4088,"msg":"Maximum time interval is 7 days."}`. `status` columns widened to 22 characters (timestamps overflowed).
- Why: user deployment decision (free GitHub Actions, database in the repository, e-mail reports) and the bug found at the first live call.
- Behavior change: no backtest change. Paging of long kline windows now uses `startTime` only (1000 bars per page); short windows keep `endTime`. Regression test `test_r02_pagination_and_open_hour_exclusion` fails on the old code (the fake server now returns -4088 like Binance TH), new `test_r02_short_window_sends_end_time_within_7_days`.
- Files: `.github/workflows/paper_runner.yml`, `scripts/fetch_paper_state.sh`, `grid_bot/core/binance_th_public.py`, `grid_bot/tools/trend_v1_paper.py`, `tests/test_trend_v1_paper.py`, `docs/ARCHITECTURE_DB_AND_INFRA.md` (deployment and setup checklist), spec R2 and R5.
- Verification: default `pytest` 276 passed; old client fails 10 tests against the -4088 fake. Live `init` exit 0; schema check `user_version` 2, `klines_1h`, `paper_state`, three signal columns; a dry `step` on a copy exits 0. The workflow itself is unverified until the first manual run.
## [Unreleased] - 2026-12-30 - trend_v1 paper runner merged to main; graduation thresholds approved
- What: `feature/binance-th-paper` fast-forwarded into `main`. Graduation checks in `docs/ARCHITECTURE_DB_AND_INFRA.md` section 5 marked approved by the user (at least 90 days continuous running, at least 8 closed positions per profile, user review of performance and conservation logs); spec README handoff updated.
- Why: user approval 2026-12-30.
- Behavior change: none; documentation only.
- Verification: default `pytest` on `main` after the merge: 275 passed, 0 failed. Pinned env (`--with-requirements requirements.txt`) and the `sqlite3` schema check tested on a fresh store (user_version 2, both tables, three columns).
## [Unreleased] - 2026-12-30 - trend_v1 Binance TH public paper / shadow runner (branch feature/binance-th-paper)
- What: spec `.kiro/specs/trend-v1-paper/` (R1-R4). R1: `TrendV1Config.risk_per_trade` (default 0.01) and `w_max_override` (default None), hash-neutral at the defaults; `size_entry(risk_per_trade=...)`, passed by `TrendV1Session`. R2: `grid_bot/core/binance_th_public.py`, a read-only client for `GET api.binance.th` `/api/v1/time`, `/api/v1/exchangeInfo`, `/api/v1/klines` (path allow-list, no key, 10 s timeout, 3 retries on errors / 429 / 5xx, kline validation, paging by 1000, open hour excluded). R3: `TrendStore` schema 2 (`klines_1h`, `paper_state`, `signal_snapshots.channel_high/channel_low/efficiency_ratio`, in-place upgrade of a version-1 file) and `transaction()` (nested writes commit or roll back together). R4: `grid_bot/tools/trend_v1_paper.py` `init` / `step` / `status` for profiles `trend_v1_r10` (0.01, w_max 0.25) and `trend_v1_r20` (0.02, w_max 0.35) in one SQLite file, `mode = 'PAPER'`: session phase order per hour, base-coin 0.10% buy fee (`net_qty = gross x 0.999`), exits floored to `stepSize` with dust carried, `+3R` sweep, per-hour conservation check, one transaction per hour.
- Why: forward shadow test of trend_v1 on public Binance TH data with zero keys and zero historical tuning; r20 is a candidate observed on forward data only.
- Schema check: one read-only call set against `api.binance.th` on 2026-12-30: `/api/v1/klines` 12-field rows, max limit 1000; `/api/v3/klines` 404; exchangeInfo uses `MIN_NOTIONAL`; filters of the 4 symbols equal `grid_bot/core/spot_filters.json`.
- Behavior change: none for backtests. All 20 config hashes in `reports/trend-v1-study/runs.json` rebuild identical (test `test_r01_all_20_study_hashes_unchanged`); with `risk_per_trade = 0.01` `size_entry` gives the same numbers. `tests/test_trend_db.py` schema assertions updated for schema 2.
- Files: `grid_bot/strategy/trend_v1/{config,sizing,session}.py`, `grid_bot/core/binance_th_public.py`, `grid_bot/db/trend_store.py`, `grid_bot/tools/trend_v1_paper.py`, `tests/test_trend_v1_paper.py`, `tests/test_trend_db.py`, `docs/ARCHITECTURE_DB_AND_INFRA.md` (section 5: usage, graduation checks), spec files.
- Verification: default `pytest` 275 passed, 0 failed (240 before; 35 new in `tests/test_trend_v1_paper.py`). Offline tests cover paging, open-hour exclusion, retry, idempotent `step`, crash mid-hour plus restarts equal to one uninterrupted run, r10 / r20 isolation, base-coin fee and floored exits. No `init` / `step` was run against the live API.
## [Unreleased] - 2026-12-30 - trend studies consolidated into main (tag v2.1-trend-studies-complete)
- What: fast-forwarded `main` to `trend-v2-dual-momentum` (`4a9cb60`); worktree `.worktrees/trend-v2-dual-momentum` removed from git and the local branch deleted (an empty directory may remain while the IDE holds it). Root `README.md` now records both pre-committed Binance TH `r_earn = 0.0` studies. `trend_v1` (§1): NO-GO on the 15% CAGR gate (1% risk sizing leaves capital idle); positive expectancy in the portfolio cohorts (PF 1.72-4.55, MDD 5.2-7.5%); kept as the only reference engine eligible for future paper / shadow observation (needs explicit approval). `trend_v2` (§2): NO-GO, 0/3 decisive cohorts; C1 2017-2021 CAGR 37.7% / PF 2.81 / MDD 24.9%; 2021-2026 U1 and C2 PF 0.85 and 1.01, MDD 36.0% and 30.4%; closed with zero further tuning, all 2017-2026 spans spent.
- Why: leave `main` with both closed studies, their code, specs and reports.
- Behavior change: none; documentation only. No backtest was run.
- Verification: default `pytest` on `main`: 240 passed, 0 errors.
## [Unreleased] - 2026-12-30 - trend_v2 M3: one-shot study, NO-GO (line closed)
- What: ran the approved PLAN (run-set hash `9744ddb1`, PLAN commit `bbd338e`) once in the foreground (`--workers 1`): 10 runs, 0 errors, book gap at most 3.0e-10, coin gap at most 1.0e-11, 0 fills before `score_from`. Verdict NO-GO, 0/3 decisive cohorts: U1 CAGR -5.0% (1.0x) / -5.6% (1.5x), MDD 36.0%, PF 0.85; C1 CAGR 37.7% / 37.0%, MDD 24.9% / 25.0%, Calmar 1.51, PF 2.81 (fails G1 only); C2 CAGR 0.1% / -0.7%, MDD 30.4%, PF 1.01. A1 3.7% / MDD 33.8%; F1 -1.1% / MDD 18.2%. New: `reports/trend-v2-study/{results.json,SUMMARY.md,.study_ran}`, `docs/BACKTEST_RESULTS.md` section 2, `reports/README.md`, `product.md` status, spec `r03` and README status.
- Why: pre-registered test of the weekly dual-momentum rotation; the line is closed under the locked gates. No constant, cohort, fee or gate changed after reading results.
- Behavior change: none to code. `main` untouched; branch `trend-v2-dual-momentum` not merged.
- Verification: default `pytest` 240 passed, 0 errors; audit of `results.json`: 0 errors, gaps within 1e-9, 0 pre-score fills in all 10 runs.
## [Unreleased] - 2026-12-30 - trend_v2 M3 step 1: `trade_from` gate and one-shot study tool
- What: `run_session(..., trade_from)` (no fill before it; a Sunday signal fills only if the next bar is at or after `trade_from`; a fill before it is a session error). New `grid_bot/tools/trend_v2_report.py` (`plan` reads no price row, `run` guarded by tracked clean PLAN and runs.json, hash, `.study_ran`; `summarize`): 5 cohorts (U1, C1, C2 decisive; A1, F1 informational) x 1.0x / 1.5x = 10 runs, GO iff U1, C1, C2 pass G1 to G5 with 0 errors and 0 pre-score fills. `r03` requirements, design, tasks; spec section 9; M2-A1 marked confirmed.
- Why: M3 needs zero pre-score fills and a pre-registered one-shot run.
- Behavior change: none for `trade_from=None`.
- Verification: `tests/test_trend_v2_r01.py` to `r03.py`: 100 passed; default `pytest`: 240 passed, 0 errors. No CSV price row read; PLAN not yet generated.
## [Unreleased] - 2026-12-30 - trend_v2 M2: position cycle, stops, two-vault ledger, union-timestamp session, metrics and gates
- What: new `grid_bot/strategy/trend_v2/{position,ledger,session,metrics}.py`. `Position` (ENTER / TOP_UP / TRIM with proportional cost basis / FULL_EXIT / stops, `ClosedCycle`), `Ledger` (`C_op`, monotonic `W_cf`, 20% sweep capped by `E_op - C_0`), `run_session` (sorted union of hourly timestamps; five-phase bar order; Sunday 23:00 UTC evaluation replaces pending orders; missing-bar carry-forward; per-bar conservation telemetry), `compute_metrics` and `gates` (G1 to G5, exact boundaries, equal-weight benchmark). Spec section 8 and `r02` requirements, design, tasks written; M1 choices (12-decimal hygiene, `sigma_ann` guard, `C_0` = 10,000 shared) marked confirmed in the README and the spec.
- Why: second session of the weekly dual-momentum line; the study (M3) needs the engine and the gates.
- Behavior change: none to existing code. No CSV opened.
- Verification: `tests/test_trend_v2_r01.py` + `r02.py`: 76 passed; default `pytest`: 216 passed, 0 errors; conservation gaps in the random multi-coin runs at most 1e-9.
## [Unreleased] - 2026-12-30 - trend_v2 M1: dual-momentum config, daily table, weekly allocator
- What: locked spec `docs/TREND_V2_DUAL_MOMENTUM_SPEC.md` and `.kiro/specs/trend-v2-dual-momentum/` (README, r01 filled, r02 and r03 stubs). New `grid_bot/core/plan_guard.py` (shared real-CSV guard; `trend_v1` keeps its own copy). New `grid_bot/strategy/trend_v2/`: `config.py` (`TrendV2Config`, SHA-256 hash, filters for 11 symbols, CSV guard requiring tracked clean `reports/trend-v2-study/PLAN.md`), `indicators.py` (`daily_momentum_table`: R30/R90, sigma ddof=1, Z, M, SMA100, Wilder ATR14, warm_ready), `allocator.py` (`compute_rebalance_targets`: absolute gate, top 2, `min(0.48, 0.15 / sigma_ann)`, 0.10 band, ENTER / HOLD / TOP_UP / TRIM / FULL_EXIT, stepSize / minQty / minNotional flags, sells before buys). Float noise is rounded at 12 decimals before flooring and before the band test (exactly at the band is HOLD).
- Why: first session of the weekly dual-momentum line (section 2 of `docs/BACKTEST_RESULTS.md`, not yet written). Scheduler confirmed: 23:05 UTC pre-close check with zero orders; evaluation and execution at 00:00:05 UTC.
- Behavior change: none to existing code. No CSV opened.
- Verification: `tests/test_trend_v2_r01.py` 35 passed; default `pytest` 175 passed, 0 errors.
## [Unreleased] – 2026-12-30 – Remaining grid leftovers archived: agents, skills, requirements
- What: `git mv` of the grid agents and skills (`.kiro/agents/grid-*`, `.kiro/skills/{pyramid-grid,grid-engine-fix,grid-backtest-study,cashflow-audit,trading-research-principles}`) to `archive/grid_era/kiro/`. New active agents `trend-engineer`, `trend-researcher`, `trend-reviewer` and skills `trend-engine`, `trend-study`, `trading-research-principles` (trend version): `grid_bot/core/`, `grid_bot/db/trend_store.py`, `grid_bot/strategy/trend_v*`, Binance TH spot (`r_earn = 0.0`, 0.10% `/USDT` fee), pre-committed one-shot PLAN discipline; no git MCP server (the old config pointed at a corporate-Mac certificate path). Old `requirements.txt` and `requirements-dev.txt` archived to `archive/grid_era/code/`; new `requirements.txt` = numpy, pandas, requests and its pinned dependencies (certifi, charset-normalizer, idna, urllib3); `requirements-dev.txt` = `-r requirements.txt` + pytest. Removed from the active set: ccxt, boto3, python-dotenv, websockets, matplotlib, ipykernel, python-binance.
- Why: no active code imports them (scan of every `import` in `grid_bot/` and `tests/`: argparse, certifi, hashlib, json, numpy, pandas, pytest, requests, sqlite3 and standard library only).
- Not changed: `.kiro/settings/mcp.json` (user tooling with corporate-Mac paths), `.agents/skills/` (generic testing and backtesting skills), `skills-lock.json`.
- Verification: default `pytest` on the committed tree, see the next entry.
## [Unreleased] – 2026-12-30 – v2.0 clean trend foundation: grid era archived, `grid_bot/core/`, SQLite `grid_bot/db/`, Binance TH infrastructure design
- What: (1) Tag `archive/grid-era-final` at `b9ccb72` (all grid paths intact). (2) Promoted the helpers `trend_v1` imported from the grid packages into `grid_bot/core/`: `filters.py` + `spot_filters.json` (byte-identical copy of the Harvester snapshot, 11 symbols) and `indicators.py` (Wilder, true range, ATR, 1h to 4h / 1d resampling, copied unchanged from Pyramid). `trend_v1` imports updated; `trend_v1_report.CODE_PATHS` now names `grid_bot/core` instead of the harvester / pyramid trees. (3) `git mv` of all grid code (`base/backtest/live_strategy`, `exchange`, `live_runner`, `database/`, `datas/`, `interface/`, `utils/`, `strategy/{pyramid,harvester,regime_v3,order_flow,spacing_calculator,atr_calculator}`, grid tools, `app_runner.py`, `Containerfile`, `compose.yaml`, `.containerignore`, `.env.example`), tests, specs (all but `trend-following-v1`), docs, report folders (all but `trend-v1-study`) and the old README into `archive/grid_era/`. (4) `pyproject.toml`: `testpaths = ["tests"]`, `norecursedirs` skips `archive`, `reports`, `data`, `.worktrees`, `docs`, `.kiro`. (5) `docs/BACKTEST_RESULTS.md` rewritten: executive table of the archived grid studies (sections 1-14, full text in `archive/grid_era/docs/GRID_BACKTEST_RESULTS.md`) plus section 1 = `trend_v1` (was section 15). (6) New SQLite store `grid_bot/db/trend_store.py` (`vault_snapshots`, `positions` with gross / net coin quantity for the Binance TH base-coin fee, `signal_snapshots`, `orders_log` idempotent by `client_order_id`; WAL, foreign keys, UTC ISO timestamps, monotonic W_cf high-water mark) and `tests/test_trend_db.py`. (7) `docs/ARCHITECTURE_DB_AND_INFRA.md` (Binance TH rules, execution architecture, paper mode, open decisions). (8) Rewrote `README.md` and `.kiro/steering/{product,structure,tech}.md` for the trend foundation; `archive/grid_era/README.md` and `reports/README.md` added.
- Why: make `main` a clean spot trend-following foundation; keep the grid history reachable and out of the way.
- Behavior change: none. The 20 `trend_v1` config hashes and all spot filter values in `reports/trend-v1-study/runs.json` re-checked: 0 mismatches. The run-set hash of any future `trend_v1_report plan` differs from the old one because the code fingerprint paths changed; the finished study and its marker are untouched.
- Files: see the commit. Not touched: `.kiro/agents/`, `.kiro/skills/` (still describe the grid engines), `requirements*.txt` (still list ccxt / boto3); both are follow-ups.
- Verification: default `pytest` (`tests/` only) passed with 0 errors; 0 imports from `archive/` or removed packages in active code (grep); hash check above.## [Unreleased] – 2026-12-30 – trend-following-v1 merged into main, tag v1.0-trend-study-complete
- What: fast-forwarded `main` to `trend-following-v1` (`8c69fb4`); root `README.md` archive table lists `trend_v1` (§15: PF 1.83–4.55, MDD 6.6–7.5% on P1 / P2, NO-GO on the 15% CAGR gate because 1% risk at a 3-ATR stop under-allocates capital); worktree `.worktrees/trend-following-v1` removed from git; tag `v1.0-trend-study-complete`.
- Files: `README.md`, `CHANGELOG.md`.
- Verification: `tests/test_trend_v1_r01.py` to `r04` on `main`: 124 passed; documentation only.
---
## [Unreleased] – 2026-12-30 – trend-following-v1 T4: one-shot study, NO-GO (line closed)
- What: ran the approved PLAN (run-set hash `34686a63`, attempt 2, PLAN commit `bae42f0`) once in the foreground with `--force --reason` (attempt 1 tool bug): 20 runs, 0 errors, book gap ≤ 5.1e-11, coin gap ≤ 1.1e-13, 0 trades before `score_from`. Verdict NO-GO: P1 (2018–2021, 3 coins) CAGR 13.3% (1.0x) / 13.1% (1.5x), MDD 6.6%, Calmar 2.01, PF 4.55, fails G3; P2 (2021–2026, 4 coins) CAGR 4.2% / 4.0%, MDD 7.5%, Calmar 0.56, PF 1.83, fails G3 and G4. P3 and all single-coin items fail G3. New: `reports/trend-v1-study/results.json` and `SUMMARY.md`, `docs/BACKTEST_RESULTS.md` §15 (and summary bullet, contents entries for §14 and §15), spec r04 and README status, `product.md` status lines.
- Why: Task T4 of the trend-following-v1 spec. No parameter changed after reading results.
- Files: `reports/trend-v1-study/*`, `docs/BACKTEST_RESULTS.md`, `.kiro/specs/trend-following-v1/`, `.kiro/steering/product.md`, `CHANGELOG.md`.
- Verification: `tests/test_trend_v1_r01.py` to `r04`: 124 passed after the run; no strategy code changed; `main` untouched.
---
## [Unreleased] – 2026-12-30 – trend-following-v1 T4: fix score_from warm-up rule (attempt 1 tool bug)
- What: `trend_v1_report.score_from_of` computed `score_from` as the first complete UTC day + 120 calendar days. The real files have incomplete UTC days, so fewer than 120 complete days preceded that date and the tool's own pre-run check refused 18 of 20 runs (attempt 1, run-set hash `1a76afd7`; only P3 ran). Now `score_from` = 00:00 UTC of the day after the 120th complete day, exactly the approved PLAN rule. Each run also records `first_scored_bar` (the first existing bar at or after `score_from`, so a missing 00:00 bar is handled).
- Why: the code did not implement the approved rule. No strategy constant, cohort, fee, gate or verdict rule changed. The attempt-1 `results.json` was not read.
- Files: `grid_bot/tools/trend_v1_report.py`, `tests/test_trend_v1_r04.py` (incomplete-day and missing-midnight-bar cases), `CHANGELOG.md`.
- Verification: `tests/test_trend_v1_r01.py` to `r04`: 124 passed, synthetic data only.
---
## [Unreleased] – 2026-12-30 – trend-following-v1 T4: Binance TH rule (r_earn 0.0 only, 20 runs) and wider disclosure
- What: the live venue is Binance TH (`api.binance.th`), where staking / Flexible Earn is not permitted (Thai SEC). `config.R_EARN` is now 0.0 (config default and gate baseline); `R_EARN_ALT` 0.035 stays as an engine option used only by T3 tests. `metrics.gates` needs a base run with `r_earn` 0.0. `trend_v1_report.py` plans and runs only `r_earn` 0.0 at 1.0x (base) and 1.5x (stress): 20 runs instead of 40. PLAN and summary disclose that the P1 files (`*_pyr_holdout.csv`), `SOLUSDT_1h_harv_xs.csv` and the `*_pyr_calib.csv` files were loaded in the archived `regime-v3` hold-out run. Spec doc, spec README (decision T4-A2, foreground-run rule) and tests updated.
- Why: the study must match the deployment rules before PLAN.md is committed. Behavior change: default `TrendV1Config().r_earn` 0.035 to 0.0 (no results existed yet; no real data had been read).
- Files: `grid_bot/strategy/trend_v1/{config,metrics}.py`, `grid_bot/tools/trend_v1_report.py`, `docs/TREND_FOLLOWING_V1_SPEC.md`, `.kiro/specs/trend-following-v1/`, `tests/test_trend_v1_r01.py`, `r03`, `r04`, `CHANGELOG.md`.
- Verification: `tests/test_trend_v1_r01.py` to `r04`: 123 passed, synthetic data only.
---
## [Unreleased] – 2026-12-30 – trend-following-v1 T4 step 1: one-shot study CLI
- What: `grid_bot/tools/trend_v1_report.py` with `plan` (`runs.json` + `PLAN.md` from file names, `SHA256SUMS.txt` and git; no CSV opened), `run` (needs tracked clean `PLAN.md` and `runs.json`, a matching run-set hash, a run set rebuilt equal from current code and data, no `.study_ran`; each CSV re-hashed and read through `load_hourly(path, plan_path)`) and `summarize`. Cohorts P1 / P2 (decisive), P3, S1, S2 (informational), 40 runs, verdict rule GO iff P1 and P2 pass all 5 gates with 0 errors in the whole run set. T3 decisions and `w_max` 0.25 marked confirmed; spec folder renamed to `r04-one-shot-study`.
- Why: Task T4 of the trend-following-v1 spec, step 1 (tooling before any real data).
- Files: `grid_bot/tools/trend_v1_report.py`, `tests/test_trend_v1_r04.py`, `.kiro/specs/trend-following-v1/`, `CHANGELOG.md`.
- Verification: `tests/test_trend_v1_r01.py` to `r04`: 123 passed (28 + 35 + 43 + 17), synthetic CSVs in a temporary git repo; a JSON bug (numpy int in `results.json`) was found by these tests and fixed; no real CSV opened.
---
## [Unreleased] – 2026-12-30 – trend-following-v1 T3: two-vault ledger, session runner, metrics and gates
- What: `ledger.py` (`C_op` / monotonic `W_cf`, hourly Earn into a pending bucket, month-end `min(0.70 I, E_pre - C_0)` split, +3R sweep `min(0.50 Pi, E_op - C_0)`, book and coin gaps), `session.py` (causal hourly runner for one coin or a shared-cash 3 or 4 coin portfolio: gap exits, entries in config order, intra-bar stops, Earn, month-end, 23:00 ratchet and queued signals), `metrics.py` (CAGR, MDD, I_op, Calmar, PF, win/payoff, time in market, wallet, buy-and-hold, 5 hard gates). `Position` split into `fill` / `gap_check` / `intrabar_check` (`enter` and `on_bar` unchanged). `config.py`: portfolio accepts 3 or 4 coins, `C_0` = 10,000 per coin (hash inputs changed; no stored hash existed), `GATE_CAGR_STRESS` 0.12. Spec doc updated (Earn split, sweep, gates). T2-A5 marked confirmed.
- Why: Task T3 of the trend-following-v1 spec.
- Files: `grid_bot/strategy/trend_v1/{ledger,session,metrics,position,config}.py`, `tests/test_trend_v1_r03.py`, `docs/TREND_FOLLOWING_V1_SPEC.md`, `.kiro/specs/trend-following-v1/`, `CHANGELOG.md`.
- Verification: `tests/test_trend_v1_r01.py`, `r02` and `r03` together: 106 passed (28 + 35 + 43), synthetic data only; conservation gap about 1e-11 on single and 4-coin runs; no archived package edited; no CSV opened.
---
## [Unreleased] – 2026-12-30 – trend-following-v1 T2: volatility sizing and asymmetric trailing exit
- What: `grid_bot/strategy/trend_v1/sizing.py` (`floor_step`, `size_entry`: 1% risk, `w_max` and free-cash caps, step floor, clean skips) and `position.py` (`Position` FLAT_EARN / LONG_TREND, entry-bar intra-bar stop, gap and intra-bar stop fills, 23:00 ratchet `max(stop, peak - 3 ATR, L10d)`, `ClosedTrade` with exact PnL and R). T1 decisions A1 to A4 marked confirmed in the spec README.
- Why: Task T2 of the trend-following-v1 spec.
- Files: `grid_bot/strategy/trend_v1/sizing.py`, `position.py`, `tests/test_trend_v1_r02.py`, `.kiro/specs/trend-following-v1/`, `CHANGELOG.md`.
- Verification: `tests/test_trend_v1_r01.py` and `tests/test_trend_v1_r02.py`: 63 passed (28 + 35), synthetic data only; no archived package edited; no CSV opened.
---
## [Unreleased] – 2026-12-30 – trend-following-v1 T1: config, daily indicators, CSV guard
- What: new isolated package `grid_bot/strategy/trend_v1/` (`config.py`: frozen `TrendV1Config` with SHA-256 hash over config and locked constants, spot filters from the Harvester snapshot, real-CSV guard that needs a tracked clean `reports/trend-v1-study/PLAN.md`; `indicators.py`: `kaufman_er` and causal `daily_table` with H20 / L10 (day d excluded), SMA120, ER14, Wilder ATR14, `entry_signal`). New spec `docs/TREND_FOLLOWING_V1_SPEC.md` and `.kiro/specs/trend-following-v1/` (T1 to T4).
- Why: start of the trend-following research line after the grid lines closed NO-GO. Constants locked up front, no sweeps.
- Files: `grid_bot/strategy/trend_v1/*`, `tests/test_trend_v1_r01.py`, `docs/TREND_FOLLOWING_V1_SPEC.md`, `.kiro/specs/trend-following-v1/*`, `CHANGELOG.md`.
- Verification: `tests/test_trend_v1_r01.py` 28 passed (synthetic data only); no archived package edited; no real CSV opened.
---
## [Unreleased] – 2026-12-30 – Grid research line marked closed (README), tag v3.0-grid-research-closed
- What: root README states the line is closed, NO-GO, archived for reference; new tag `v3.0-grid-research-closed` on `main`. Branches `regime-cashflow-v3`, `cashflow-harvester`, `feature/refactor-base-strategy-modes` and `regime-v3-data-transfer` were already removed (history in `main` and the `archive/*` tags).
- Files: `README.md`, `CHANGELOG.md`.
- Verification: documentation only; last full run 640 passed, 1 skipped (previous entry).
## [Unreleased] – 2026-12-30 – Research archive closed (v1.0 to v3.0)
- What: root `README.md` gets a "Project Archive Status" index (results per line, links to `docs/BACKTEST_RESULTS.md`, the v3.0 manual, report and spec folders). Tags `archive/cashflow-harvester` (`44529bb`, 1 commit not in `main`) and `archive/refactor-base-strategy-modes` (`e3750e1`, 4 commits not in `main`) keep two unmerged branches reachable. Tag `v3.0-research-complete` (`4a09400`) is unchanged.
- Why: close the research; lose no commit. The refactor branch changes the current engine, so it is not merged without a user decision.
- Files: `README.md`, `CHANGELOG.md`.
- Verification: 34 test files (`test_pyramid_r*`, `test_harvester*`, `test_barbell*`, `test_regime_v3*`) 640 passed, 1 skipped, run once on `main`.
## [Unreleased] – 2026-12-29 – regime-cashflow-v3 R5: one-shot hold-outs, NO-GO (line closed)
- What: ran the frozen PLAN (run-set hash `0430f3f0`): 68 runs, 0 errors, audits passed. Cohort 1 1/3 coins GO (ETH), cohort 2 0/3, cohort 3 0/8; line NO-GO. Gate G2 (I_op >= 0.80) failed for 13 of 14 decisive coins; the alpha pod made 0 trades in cohort 2. The first run was killed after 32/68 runs before any result was written or read; rerun once with `--force --reason` (same hash, same code). `SUMMARY.md` cohort count now excludes D5 (0/3, not 0/4). New: `reports/regime-v3-holdouts/` (PLAN, runs, results, SUMMARY), `docs/BACKTEST_RESULTS.md` §14, spec R5 and README status, `product.md` status line, `tech.md` fire-and-forget rule for long jobs.
- Why: Task R5 of the v3.0 spec.
- Files: `reports/regime-v3-holdouts/*`, `grid_bot/tools/regime_v3_report.py`, `docs/BACKTEST_RESULTS.md`, `.kiro/specs/regime-cashflow-v3/`, `.kiro/steering/product.md`, `.kiro/steering/tech.md`, `CHANGELOG.md`.
- Verification: `tests/test_regime_v3_r05.py`; no strategy code changed (`harvester/`, `pyramid/`, `regime_v3/` untouched).
---
## [Unreleased] – 2026-12-29 – steering: network rule for public market data; SUMMARY.md pass counts
- What: `.kiro/steering/product.md` safety line now reads: this development computer may fetch public market data (fapi/api exchangeInfo, data.binance.vision); anything authenticated, testnet or live (bot-live, preflight, order or account endpoints) needs explicit user approval in the conversation. `regime_v3_report.py` `SUMMARY.md` now shows cohorts GO as X/3 and coins GO per cohort as X/3 and X/8 next to the strict GO / NO-GO verdicts (verdict rules unchanged).
- Why: the old rule described the previous corporate Mac; user confirmed the wording and the count display on 2026-12-29.
- Files: `.kiro/steering/product.md`, `grid_bot/tools/regime_v3_report.py`, `CHANGELOG.md`.
- Verification: `tests/test_regime_v3_r05.py` (see run in the R5 step 1 entry).
---

## [Unreleased] – 2026-12-29 – regime-cashflow-v3 R5 step 1: USD-M perp filter snapshot, `regime_v3_report.py`, R5 tests (no hold-out run yet)
- What: new Windows computer set up (clone, worktree `.worktrees/regime-cashflow-v3` from `origin/regime-cashflow-v3` `b23b93a`, `core.autocrlf input`, 20 CSVs copied from the temporary data branch and checked against `data/SHA256SUMS.txt`, 0 mismatches; R1–R4 159 passed on Windows with no code change). `grid_bot/strategy/regime_v3/perp_filters.json`: public USD-M `exchangeInfo` snapshot (BTCUSDT, ETHUSDT, BNBUSDT PERPETUAL: tickSize, LOT_SIZE, MARKET_LOT_SIZE, MIN_NOTIONAL; source URL and fetch time). `grid_bot/tools/regime_v3_report.py` with `filters`, `plan`, `run`, `summarize`: 4 runs per coin (r_earn 0.035 / 0.00 x 1.0x / 1.5x), run-set hash over every config hash, CSV SHA-256, span, warm-up rule, alpha / period flag, filters and git ids of the code; `run` refuses unless PLAN.md and runs.json are tracked and clean, the rebuilt run set equals the committed one, and no `.holdout_ran` marker exists; warm-up of up to 120 days; frames cut at the run's end; equal-weight rollup on shared hours; cash-flow audit (book / coin gap ≤ 1e-9 per bar, end-to-end reconciliation ≤ 1e-6 USDT); cohort verdicts and `SUMMARY.md`.
- Why: Task R5 of the v3.0 spec (handoff `docs/HANDOFF_REGIME_V3_R5.md`, step 1). The corporate web filter that blocked `fapi.binance.com` does not exist on this computer. MARKET_LOT_SIZE and LOT_SIZE are identical for the three perps in the snapshot, so decision (b) does not change a number.
- Files: `grid_bot/strategy/regime_v3/perp_filters.json`, `grid_bot/tools/regime_v3_report.py`, `tests/test_regime_v3_r05.py`, `CHANGELOG.md`.
- Verification: `tests/test_regime_v3_r05.py` 28 passed (synthetic data only, tiny cohort set, real git repo for the guard); no hold-out CSV row was read; `harvester/` and `pyramid/` unchanged.
## [Unreleased] – 2026-12-28 – regime-cashflow-v3 handoff to a new computer (documentation only)
- What: `docs/HANDOFF_REGIME_V3_R5.md`: repo state (branch `regime-cashflow-v3`, tip `fd13822`, not yet pushed), Windows / PowerShell setup, data files to copy, the full R5 instruction as ordered steps (perp filter snapshot, `regime_v3_report.py`, PLAN.md, single foreground run, SUMMARY and §14), open decisions (cohort pass criteria, MARKET_LOT_SIZE vs LOT_SIZE), disclosures, and the memories to recreate with their content. Spec README points to it.
- Why: the work moves from the corporate Mac to a personal Windows computer; `fapi.binance.com` was blocked by the corporate web filter (HTTP 403), so the R5 snapshot step could not run here.
- Files: `docs/HANDOFF_REGIME_V3_R5.md`, `.kiro/specs/regime-cashflow-v3/README.md`, `CHANGELOG.md`.
- Data: the 20 gitignored R5 CSVs (55 MB, public market data) are on the TEMPORARY orphan branch `regime-v3-data-transfer` (`efc044b`, with SHA256SUMS). **Delete that branch after R5 testing.**
- Verification: documents only; no code, test, backtest or market CSV touched.

## [Unreleased] – 2026-12-28 – regime-cashflow-v3 R4: house-money alpha pod; O1 unlock gate fix
- What: O1 (user decision): the sinking-fund unlock gate counts held downside rungs only (1 ≤ N_downside ≤ 3); L_rem and the exit still cover all held lots (`sinkfund.py`, `session.py`). New `grid_bot/strategy/regime_v3/alpha_pod.py`: isolated USD-M breakout pod funded only by V_alpha (signals at the 23:00 close: long ER > 0.45, Close > H20, Close > SMA120; short ER > 0.45, Close < L20, BEAR_CASH_OUT), V_alpha ≥ 100, R = 0.08 V, Q = min(R / 2 ATR4h, 3 V / (P (1 + 3 f))) floored to perp step with minQty / minNotional skip, initial stop 2 ATR4h, 4h Chandelier 3 ATR4h, funding, gap and intra-bar stops, isolated liquidation, V_alpha floor 0, +3R → 50% sweep to W_cf. `RegimeV3Session` wires the pod when alpha_enabled (perp klines + `PerpFilters` required), adds `on_intra` hooks and telemetry `alpha_equity` / `combined_equity` / `alpha_open`; session price arrays are now writable copies. `metrics.run_metrics(tel, c0, pod)` adds combined MDD / equity, v_alpha_end and the pod stats. `config.py`: `ALPHA_*`, `PERP_TAKER_FEE` 0.0005, `PERP_MAINT_MARGIN` 0.004.
- Why: Task R4 of the v3.0 spec; O1 raised after R3.
- Behavior change (synthetic R3 scenario only, no real backtest exists): unlocks 7 → 0 after O1; the bear cash-out is unchanged.
- Files: `grid_bot/strategy/regime_v3/{__init__,config,sinkfund,session,metrics,alpha_pod}.py`, `tests/test_regime_v3_r03.py`, `tests/test_regime_v3_r04.py`, `.kiro/specs/regime-cashflow-v3/README.md`, `.kiro/specs/regime-cashflow-v3/r03-four-vault-ledger/{requirements,design}.md`, `.kiro/specs/regime-cashflow-v3/r04-house-money-alpha/{requirements,design,tasks}.md`, `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`, `CHANGELOG.md`.
- Verification: `tests/test_regime_v3_r01.py` … `r04` 159 passed (synthetic only). No real CSV, no hold-out, no backtest; `harvester/` and `pyramid/` unchanged.

## [Unreleased] – 2026-12-28 – regime-cashflow-v3 R3: four-vault ledger, watermark split, Earn, D1 exits, session, gates
- What: `grid_bot/strategy/regime_v3/ledger.py` (C_op = free cash + cycle cash, R_op, one-way W_cf, V_alpha; split by I_op 70/15/15, 70/30/0 alpha off, 40/60/0 below 1.00; hourly Earn on C_op minus armed buys, settled at the month's last 23:00 bar; D1 exit settlement with `deficit_paid` / `unamortized_deficit` / `sinking_unlocks` / `bear_cashouts`; R4 alpha PnL and sweep hooks; book identity), `sinkfund.py` (6b trigger, max 3 lots, 1.10 margin), `session.py` (`RegimeV3Session`: manual §6.2 order per hourly bar, Harvester 3-term taker slippage, telemetry with book and coin gaps), `metrics.py` (MDD, integrity, wallet yield, D7 months ≥ 672 h, active-month share, 5 hard gates + 2 informational, inclusive boundaries). `config.py`: unlock / gate constants and `RegimeV3Config.period` (filter snapshot, D6 BNB tick). `cycle.py`: optional close listener (split at each fill) and float casts of numpy inputs. R2 choices confirmed by the user and recorded.
- Why: Task R3 of the v3.0 spec.
- Files: `grid_bot/strategy/regime_v3/{config,cycle,ledger,sinkfund,session,metrics}.py`, `tests/test_regime_v3_r03.py`, `.kiro/specs/regime-cashflow-v3/README.md`, `.kiro/specs/regime-cashflow-v3/r02-concentrated-skew-grid/design.md`, `.kiro/specs/regime-cashflow-v3/r03-four-vault-ledger/{requirements,design,tasks}.md`, `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`, `CHANGELOG.md`.
- Verification: `tests/test_regime_v3_r01.py` + `r02` + `r03` 136 passed (synthetic only; book gap ≤ 3.7e-12 and coin gap ≤ 1e-14 over a 360-day synthetic run at 1.0× / 1.5×, alpha on / off). Observation O1 (spec README): fresh cycles holding only the 3 upside lots qualify for the unlock. No real CSV, no hold-out, no backtest; `harvester/` and `pyramid/` unchanged.

## [Unreleased] – 2026-12-28 – regime-cashflow-v3 R2: concentrated ladder, D2 upside lots, inventory skew, GridCycle
- What: `grid_bot/strategy/regime_v3/ladder.py` (C_alloc = μ × 0.45 × C_op,start; δ_base = max(0.022, 0.60 × ATR1d / Close); 9 geometric rungs to −18%, r = 0.82^(1/9), K = 0.5, tick / step rounding, strictly decreasing prices, minQty / minNotional checks; D2 upside targets ⌈P_entry,0 (1 + δ_base,0)^k⌉), `skew.py` (q_t clamp, buy widening γ 0.25 × (q − 0.5) × ATR1d / P_0 with strict order, sell compression max(0.010, δ_lot (1 − 0.80 (q − 0.5))), upside lots exempt), `cycle.py` (`GridCycle`: taker base buy at Open × (1 + s) split into 3 equal lots + dust, LIFO maker fills via `pyramid.fills.walk_bar`, no same-bar round trip, close-time re-quote, CANCEL_BUYS / REARM_BUYS, sell-out, taker `exit_all`, close records for the R3 split). R2 constants added to `config.py`. R1 design choices confirmed by the user and recorded. Unlock trigger and vault settlement moved to R3 (D1).
- Why: Task R2 of the v3.0 spec.
- Files: `grid_bot/strategy/regime_v3/{config,ladder,skew,cycle}.py`, `tests/test_regime_v3_r02.py`, `.kiro/specs/regime-cashflow-v3/README.md`, `.kiro/specs/regime-cashflow-v3/r01-regime-er/design.md`, `.kiro/specs/regime-cashflow-v3/r02-concentrated-skew-grid/{requirements,design,tasks}.md`, `.kiro/specs/regime-cashflow-v3/r03-four-vault-ledger/requirements.md`, `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`, `CHANGELOG.md`.
- Verification: `tests/test_regime_v3_r01.py` + `tests/test_regime_v3_r02.py` 101 passed (synthetic only; coin and cash conservation < 1e-9 over a 600-bar random walk at 1.0× and 1.5× costs). No real CSV, no hold-out, no backtest; `harvester/` and `pyramid/` unchanged.

## [Unreleased] – 2026-12-28 – regime-cashflow-v3 R1: decisions D1–D8, regime indicators and MacroRegimeController
- What: user decisions D1–D8 recorded verbatim in `.kiro/specs/regime-cashflow-v3/README.md` and the manual (settlement C_op_next = C_op_t + S_exit + R_op_t, upside lots, Earn 3.5% / 0.0%, v2.1 typical-price VWAP7d / VWAP28d, seen-span reference row, R5 universe and perp fallback, all-months consistency denominator, code location). New package `grid_bot/strategy/regime_v3/`: `config.py` (manual §2 constants, `RegimeV3Config` limited to D3 / D6 / stress values, hold-out guard refusing `*holdout*` / `*harv_xs*` names without an R5 PLAN.md and cutting rows >= 2025-12-15), `regime.py` (`kaufman_er`, `daily_frame` with VWAP7d / 28d, ATR1d, ATR1w on Monday-aligned completed weeks, D_ATR 1d / 1w, SMA120d, Mayer μ, Donchian 20d; `MacroRegimeController` with priority BEAR > FREEZE > HARVEST, neutral band, 2-day bear confirmation, 23:00 UTC evaluation and 00:00 execution queue). R1 design choices for review: complete-day gap rule, Monday weekly bars, BEAR → WAIT when the bear condition turns false.
- Why: Task R1 of the v3.0 spec; D4 / D8 needed before code.
- Files: `grid_bot/strategy/regime_v3/{__init__,config,regime}.py`, `tests/test_regime_v3_r01.py`, `.kiro/specs/regime-cashflow-v3/README.md`, `.kiro/specs/regime-cashflow-v3/r01-regime-er/{requirements,design,tasks}.md`, `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`, `CHANGELOG.md`.
- Verification: `tests/test_regime_v3_r01.py` 69 passed (synthetic data only). No real market CSV loaded, no hold-out opened, no backtest; `harvester/` and `pyramid/` unchanged, so no existing result changes.

## [Unreleased] – 2026-12-28 – regime-cashflow-v3 spec scaffold (documentation only)
- What: new spec `.kiro/specs/regime-cashflow-v3/` (README, R1 regime / ER, R2 concentrated skew grid, R3 four-vault ledger, R4 house-money alpha, R5 one-shot hold-outs; each requirements, design, tasks). Manual `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` updated with the user's resolutions: 23:00 UTC evaluation / 00:00 UTC execution, priority BEAR > FREEZE > HARVEST, neutral-band hold, freeze exit ER14d <= 0.35 and D_ATR_1d >= -1.80, hard gates MDD <= 25% and yield >= 6.5% (1.5x: >= 5.0%, MDD <= 25%), informational 20% / 8%. `docs/Next_Gen_Cashflow_Grid.md` replaced with the user's updated draft (kept as is). Open decisions D1-D8 listed in the spec README.
- Why: start the v3.0 line with requirements before code; zero sweeps; hold-outs closed until R5.
- Files: `.kiro/specs/regime-cashflow-v3/`, `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`, `docs/Next_Gen_Cashflow_Grid.md`, `CHANGELOG.md`.
- Verification: documents only; no code, test, backtest or hold-out file touched.

## [Unreleased] – 2026-12-28 – Next-gen cash-flow grid v3.0 manual (documentation only)
- What: new `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`, the 7-step specification of the Regime-Adaptive Concentrated LIFO & House-Money Alpha System v3.0 (capital partition 55/45 and 4-vault ledger with 70/15/15 / 40/60/0 watermark split; 3-state regime machine with Kaufman ER14; 9-rung concentrated ladder to -18% with inventory skew; sinking-fund unlock and hourly Earn; house-money Donchian futures pod; module reuse map and bar pipeline; gates MDD <= 20%, integrity >= 0.80 / 1.00, yield >= 8%, >= 90% positive months, 1.5x stress >= 6.5% / MDD <= 22%). Status: proposal only, with a list of open points for the future spec. Bilingual source draft `docs/Next_Gen_Cashflow_Grid.md` committed alongside. Linked from `README.md`.
- Why: record the next design after the Pyramid, Harvester and Barbell lines closed NO-GO.
- Audit (read-only, `grid_bot/tools/barbell_report.py`): Sleeve A loads data from 2021-08-14 and scores from the first bar >= 2021-11-22 with complete indicators (100-day warm-up, not cold); operating equity = Pyramid `equity` (cash + wallet + coin) minus wallet, so the wallet is subtracted once, and combined = operating + wallet + Earn accrued. No bug; no code change.
- Files: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`, `docs/Next_Gen_Cashflow_Grid.md`, `README.md`, `CHANGELOG.md`, `.kiro/specs/barbell-portfolio/README.md`.
- Verification: no backtest run, no hold-out file opened; 454 tests passed (`tests/test_pyramid_r*.py tests/test_harvester*.py tests/test_barbell_r02.py`).

## [Unreleased] – 2026-12-28 – Barbell portfolio closed as NO-GO (documentation only)
- What: user closed the line after B2. B3 (sub-account configs, runbook, adapter spec) marked skipped in its three spec files; spec README status "closed (NO-GO)"; new `docs/BACKTEST_RESULTS.md` §13 (setup, gate table, Sleeve A continuous failure, Sleeve B scaling) with contents and summary bullet; `.kiro/steering/product.md` status. No code or config change, no parameter tuned, no rerun.
- Sanity checks before writing: Sleeve A had a 100-day indicator warm-up (data from 2021-08-14, scored from 2021-11-22; indicators complete from 2021-08-28); operating equity subtracts the wallet once (`equity - wallet`, equity = cash + wallet + coin); combined = operating + wallet.
- Verification: 454 tests passed (`tests/test_pyramid_r*.py tests/test_harvester*.py tests/test_barbell_r02.py`); hold-out files never opened.

## [Unreleased] – 2026-12-28 – Barbell portfolio B2: continuous portfolio verification, NO-GO
- What: opt-in `PyramidConfig.profit_to_wallet` (default 1.0, omitted from the hash; Sleeve A 0.80), `run_backtest()["wallet"]` series, `grid_bot/tools/barbell_report.py` (continuous Sleeve A + 3 Harvester v2.1 sleeves, synchronized hourly aggregator, Earn overlay, unified gates), `tests/test_barbell_r02.py`; `reports/barbell-portfolio-v1/{PLAN,SUMMARY}.md` + `results.json`. PLAN committed (704d95a) before the run; post-hoc on seen span 2021-11-22 -> 2025-12-15; no hold-out opened.
- Why: test whether the two NO-GO engines combine into a portfolio that passes one cash-flow framework (100,000 USDT, A 40,000 + B 3 x 20,000).
- Result (1.0x, earn 0.00 / 0.035): wallet yield 2.12% / 3.35% (gate 6.0%), combined MDD 31.5% / 30.9% (gate 25%), min operating ratio 0.674 (gate 0.75, trough 2022-06-18), integrity 1.22 / 1.27, months with inflow 100%. 1.5x: yield 2.06% / 3.28%, MDD 31.6%. **NO-GO** on gates 1, 2, 3, 5. Sleeve A: wallet yield 0.18%, own MDD 60.5% (spot X 0.30 without hedge in the 2022 fall); Sleeve B coins 3.2-3.7% yield, MDD 9-18%.
- Behavior: the default engine output is unchanged (`profit_to_wallet` 1.0, hashes unchanged; 443 existing tests still pass).
- Files: `grid_bot/strategy/pyramid/{config,engine,session}.py`, `grid_bot/tools/barbell_report.py`, `tests/test_barbell_r02.py`, `.kiro/specs/barbell-portfolio/`, `reports/barbell-portfolio-v1/`.
- Verification: `tests/test_pyramid_r*.py tests/test_harvester*.py tests/test_barbell_r02.py` 454 passed; run 8 engine runs in 6 s, max |cashflow_gap| 1.4e-10 USDT.

## [Unreleased] – 2026-12-28 – Barbell portfolio B1: worktree, Harvester v2.1 merged, spec scaffold
- What: branch `barbell-portfolio` from `main` d5a6224, `harvester-v2-1` dd28df6 merged (no engine code changed); `.kiro/specs/barbell-portfolio/` with B1–B3 and open decisions D-B1..D-B5. Conflicts: CHANGELOG (both kept), Harvester v2.1 PDF (main's copy kept).
- Verification: `tests/test_pyramid_r*.py` + `tests/test_harvester*.py` 443 passed together.

## [Unreleased] – 2026-12-28 – Pyramid v1 spot-only ablation (hedge_enabled=False): NO-GO on all variants and coins
- What: opt-in `PyramidConfig.hedge_enabled` (default True, omitted from the config hash), `wallet_end` metric, `grid_bot/tools/pyramid_nohedge.py`, `tests/test_pyramid_r13_nohedge.py`; one-shot post-hoc ablation (variants A 85% spot X 0.5, B 100% spot, C 85% spot X 0.3) on the Study 3 data and gates. Why: isolate the regime logic from hedge whipsaws.
- Files: `grid_bot/strategy/pyramid/{config,session,metrics}.py`, `grid_bot/tools/pyramid_study3.py` (adds `window_wallet`), `reports/pyramid-v1-no-hedge/`.
- Result: no coin GO in any variant; Study 3 control reproduced exactly (hedged path unchanged). Best: C on BTC/BNB clears OOS auto-rejects but fails Tier 1, stress, WFE. Numbers in `reports/pyramid-v1-no-hedge/SUMMARY.md`.
- Verification: `tests/test_pyramid_r*.py` 256 passed; runs 14388-14394 per variant, 0 errors, max |cashflow_gap| 5e-12.
## [Unreleased] – 2026-12-25 – Strategy v2.1 R7: line closed (NO-GO), documentation only

- User decision: close v2.1 as NO-GO under the pre-committed gates; R7 documentation only; hold-out sets never loaded (no tier was GO at R6).
- `docs/BACKTEST_RESULTS.md`: new §12 (harvester v2.0 and v2.1 design and calibration results side by side; v2.1 halves BTC MDD ≈ 34% → ≈ 17%, BNB ≈ 9.5%, months with inflow 63–85% → 95–100%, recycler 6–9% of BTC/ETH inflow, 5–21 sinking-fund unlocks with no uncovered deficit; yield 2.9–3.5%/yr vs the 5% gate, explained by capital-density dilution: 100 USDT rungs spread to −60% / −70% and a 55–60% idle buffer); summary bullet; contents.
- `reports/README.md` index line; `.kiro/steering/product.md` status line; spec `harvester-v2-1` README (closed) and `r07-holdouts-docs/`.
- No code change; 187 harvester tests pass. grid-reviewer review not run.

## [Unreleased] – 2026-12-25 – Strategy v2.1 R6: calibration study (NO-GO both tiers)

- Code: `harvester_report run|sweep --version` (default 2.0 unchanged), `plan_table(version)`, version gate text, recycler / sinking-fund table (`8111867`; tests `tests/test_harvester21_r06_calibration.py`, 5; harvester total 187 pass).
- PLAN `reports/harvester-v2-1-calibration/PLAN.md` committed first (`0fae511`): 18 v2.1 hashes, gates 5% / 4%, disclosure that v2.1 and the lowered gates were set after the v2.0 R8 result.
- Result (calibration 2021-11-22 → 2026-12-21, 10,000 USDT per coin; 36 runs, 0 errors, max |cashflow_gap| 8.8e-11): **no candidate eligible in Tier A (BTC) or Tier B (ETH + BNB); nothing frozen; hold-outs not loaded.** All 18 runs fail gate 2 (BTC 3.0–3.2%, ETH 3.3–3.5%, BNB 2.9–3.1%) and gate 5; all pass MDD (9–18%), integrity (1.05–1.09) and months (95–100%). Versus v2.0: MDD and consistency better, yield about 2 pp lower. Recycler 6–9% of inflow (BNB never below its floor), 5–21 sinking-fund unlocks per run, 23–30 lots still held at the end.
- Reports `reports/harvester-v2-1-calibration-{A,B}/`; spec `r06-calibration/`.

## [Unreleased] – 2026-12-25 – Strategy v2.1 R5: gates by version, recycler metrics

- `metrics.py`: `Gates`, `GATES_V20` (8% / 6%), `GATES_V21` (5% / 4%; MDD 25%, integrity 1.00, months 75%, CONDITIONAL GO MDD < 40% unchanged), `gates_for(version)`; `evaluate` takes the thresholds from `gates` or the metrics' `version` (absent = v2.0); `compute` reports `version`, `rec_hours`, `rec_closes`, `rec_realized`, `rec_inflow_share`. `session.py`: counts `REC_ACTIVE` hours. `report.py`: version thresholds in the gate header.
- Why: PDF §8 gates and user decision 6. v2.0 verdicts unchanged (same thresholds; metrics without `version` are v2.0).
- Open for R6: `harvester_report sweep` is still v2.0-only.
- Files: `grid_bot/strategy/harvester/{metrics,session,report}.py`, `tests/test_harvester21_r05_gates.py`, spec `r05-metrics-gates/`.
- Verification: 182 harvester tests pass (106 v2.0 + 14 + 14 + 16 + 19 + 13). No backtest on real data was run.

## [Unreleased] – 2026-12-25 – Strategy v2.1 R4: sinking-fund unlock and cycle end

- New `sinkfund.py` (L_rem estimate, trigger D_ATR > 0, 1–4 lots, R_op ≥ 1.10 × L_rem). `engine.py`: `held_lots`, `liquidate_all` (one taker close of kind `unlock`). `session.py`: decision at the close, taker sale at the next open with slippage, then the sell-out path to WAIT; counters `sinking_unlocks`, `deficit_paid`, `unamortized_deficit`. `metrics.py`: reports the counters; unlock closes are not counted as gap fills.
- Why: PDF §3 step 7, user decisions 1–3 of R4. Organic sell-out already counted recycler lots (R3). Compounding: C_op,next = C_op,prev + R_op − L; the wallet is never touched.
- v2.0: no unlock (version check); `assess` output gains three keys (0 for v2.0); v2.0 results unchanged.
- Files: `grid_bot/strategy/harvester/{sinkfund,engine,session,metrics}.py`, `tests/test_harvester21_r04_cycle_end.py`, spec `r04-cycle-end/`.
- Verification: 169 harvester tests pass (106 v2.0 + 14 R1 + 14 R2 + 16 R3 + 19 R4). No backtest on real data was run.

## [Unreleased] – 2026-12-25 – Strategy v2.1 R3: sub-floor elastic recycler

- New `recycler.py` (slot state IDLE → ARMED_BUY → HOLDING_LOT, P_ref = min(P_floor, VWAP_7d), targets P_ref × (1 − j δ_rec), unsigned drift re-quote, anti-stacking, purge when D_ATR leaves [−2.2, 0] or Close ≥ P_floor). `engine.py`: recycler slots in `best_buy` / `best_sell`, `update_recycler`, recycler lots in `lots_held` / `coin_held` / `cost_held`, closes of kind `rec` with the 80/20 split. `session.py`: passes VWAP_7d; calls `update_recycler` at each close of an active cycle.
- Why: PDF §3 step 6, user decisions 4 and 5. v2.0 configs have no slots, so v2.0 behavior and hashes are unchanged.
- Files: `grid_bot/strategy/harvester/{recycler,engine,session}.py`, `tests/test_harvester21_r03_recycler.py`, spec `r03-recycler/`.
- Verification: 150 harvester tests pass (106 v2.0 + 14 R1 + 14 R2 + 16 R3), including random-walk runs with cash ≥ C_buf, cost held ≤ ceiling and cash-flow gap 0. No backtest on real data was run.

## [Unreleased] – 2026-12-25 – Strategy v2.1 R2: ladder partition, recycler slots, drawdown bound

- `ladder.py`: `Ladder.rec_usdt`; `buffer_usdt` now excludes the recycler budget (A 5,500 / B 6,000; v2.0 unchanged); `rec_slots`, `check_rec_slot`; `worst_case_drawdown` / `crash_for_drawdown` include the recycler (8 slots filled at 0.85 × P_floor below the floor).
- Why: PDF §3 steps 2–5 and §8 partition and bound. Result: Tier A 22.8% at −73% (25% at −75.7%), Tier B 23.3% at −82% (25% at −83.8%).
- Files: `grid_bot/strategy/harvester/ladder.py`, `tests/test_harvester21_r02_ladder.py`, spec `r02-ladder/`.
- Verification: 134 harvester tests pass (106 v2.0 + 14 R1 + 14 R2). No backtest results changed.

## [Unreleased] – 2026-12-25 – Strategy v2.1 R1: tiers, config version, indicators, VWAP diff check
- Added v2.1 tiers (`TIER_A_V21`, `TIER_B_V21`, `tier_of(symbol, version)`), `HarvesterConfig.version` (default "2.0", omitted from the hash JSON, so the 18 R8 PLAN hashes stay valid), `candidates(..., version)`.
- Added `indicators21.py` (`vwap_typ_quote`, `indicators_v21`, `indicators_for`, `zone_diff`); `session.run` and `metrics.assess` use `indicators_for` (v2.0 output identical).
- Added `harvester_data vwapdiff` (calibration files only, no strategy run): mean |ΔD_ATR| 0.021–0.027, p99 0.15–0.18, entry-zone membership shift 0.6–1.0% of bars (BTC/ETH/BNB). Report `reports/harvester-v2-1/vwap_diff.{json,md}`.
- Files: `grid_bot/strategy/harvester/{tiers,config,indicators21,session,metrics}.py`, `grid_bot/tools/harvester_data.py`, `tests/test_harvester21_r01_config.py`.
- Verification: 120 harvester tests pass (106 v2.0 + 14 new). No backtest results changed.

## [Unreleased] – 2026-12-25 – Strategy v2.1 (harvester-v2-1): spec draft from the PDF

- Branch `harvester-v2-1` (worktree `.worktrees/harvester-v2-1`) from `cashflow-harvester` `1e65bf3`; the source `docs/Harvester_v2_1_Mathematical_Specification_EN.pdf` copied in.
- New spec `.kiro/specs/harvester-v2-1/` (README + R1–R7: scope and config, ladder and drawdown bound, sub-floor elastic recycler, cycle end with sinking-fund unlock, gates v2.1, calibration, hold-outs and docs) with a PDF-step → file change map. No code, no backtests.
- Findings while reading the PDF: (1) D_ATR denominator ATR_4h in the text vs "identical baseline" (ATR_1d) in its own table, and VWAP defined with typical price vs the code's quote-volume VWAP; (2) the 8% / 6% yield gates become 5% / 4% after the v2.0 R8 result was seen on the same data; (3) the analytic worst-case MDD (21.8% / 22.7%) recomputes to 22.8% / 23.3% and holds only down to −75.7% (BTC) / −83.8% (alts) from the anchor; (4) recycler and sinking-fund rules leave gaps (drift sign, behavior when D_ATR leaves the zone, ≤ 4 lots trigger vs 13–19 lots held at the v2.0 end states).
- User decisions 1–6 (2026-12-25) recorded in the spec: ATR_1d denominator, VWAP = Σ(P_typ × V_quote) / Σ V_quote (differs from the manual's primary; a data-only difference check is in R1), accepted drawdown bounds, unsigned recycler drift and cancellation outside [−2.2, 0] or above the floor, sinking fund with 1–4 lots and R_op ≥ 1.10 × L_rem, gates 5% / 4%, temporal hold-out under CONDITIONAL GO, R9 hold-outs untouched.

## [Unreleased] – 2026-12-24 – Strategy v2 (cashflow-harvester) R8: calibration study (NO-GO both tiers)

- Code: `harvester_report sweep` now needs `--plan` (PLAN.md tracked, clean, listing every candidate config hash), covers one tier per run, writes gate flags, failure-mode columns (WAIT share, hours below the floor, lots held and unrealized PnL, gap-fill losses, cycles / sell-outs), benchmarks, run checks and the frozen config; `plan_table()`. Tests `tests/test_harvester_r08_calibration.py` (8; harvester R1–R8 together 106 pass).
- PLAN `reports/harvester-calibration/PLAN.md` committed first (`bb90066`) with the 18 config hashes, selection rule and the BTC (0.025, 0.5) smoke-run disclosure; no rule, grid or threshold changed after that glimpse.
- Result (calibration 2021-11-22 → 2026-12-21, 10,000 USDT per coin; 36 runs, 0 errors, max |cashflow_gap| 5.5e-11): **no candidate is eligible in Tier A (BTC) or Tier B (ETH + BNB); nothing frozen; the R9 hold-outs were not loaded or run.** Gate 2 (yield ≥ 8%) fails in all 18 runs (BTC 5.1–5.9%, ETH 4.2–4.7%, BNB 4.7–5.1%), gate 5 fails in all 18; BTC fails MDD (32.5–34.7%) and months (63–65%); ETH fails months (65%); BNB passes MDD (13–16%), integrity and months (76–85%). Strategy return over the period beats all three benchmarks on every coin (BTC about +9% vs hold X_init −3.4%, ceiling −13.5%, buy-and-hold −22.6%).
- Failure modes: 42–45% of the bars (BTC, ETH) and 27–28% (BNB) are spent below the floor with every rung filled, so nothing harvests; 13–19 lots are still held at the end (−1.5k to −3.3k USDT unrealized); ETH completes only 1–3 cycles.
- Reports: `reports/harvester-calibration-A/`, `reports/harvester-calibration-B/`.

## [Unreleased] – 2026-12-24 – Strategy v2 (cashflow-harvester) R7: benchmarks, report tool; CONDITIONAL GO rule update

- R6 change (user): CONDITIONAL GO no longer requires the MDD trough to lie in 2018; all other guards stay (temporal role only, gates 2–4, stress yield ≥ 6%, MDD < 40% and below the hold-ceiling MDD on both runs). Ranking keeps the 0.5 pp tie band.
- Added `grid_bot/strategy/harvester/report.py` and `grid_bot/tools/harvester_report.py` (`run`, `sweep`): informational benchmarks (hold X_init, hold ceiling, 100% buy-and-hold from the first scored close, taker fee), per-coin gate and verdict table, strategy vs benchmark table, counters and run checks, monthly inflow lines, equal-weight portfolio over the common scored window, survivorship / data-reuse disclosure, config hashes; files `results.json`, `results.md`, `summary.md`. Benchmarks never affect a verdict.
- Tests: `tests/test_harvester_r07_report.py` (11 pass; harvester R1–R7 together 98): benchmark hand calculation per tier, curve summary, record contents and run checks, verdict independent of benchmarks, portfolio (identical coins, common window and rebasing, none cases), markdown and JSON content, tool run and sweep writing files.
- Disclosure: a smoke run of BTCUSDT step 0.025 / K 0.5 on the calibration span was executed to look at the report layout and its result was seen (NO-GO: MDD 34.4%, yield 5.75%, integrity 1.088). Recorded in the R8 design; the R8 PLAN will repeat it.

## [Unreleased] – 2026-12-24 – Strategy v2 (cashflow-harvester) R6: metrics and the 5 hard gates

- Added `grid_bot/strategy/harvester/metrics.py`: metrics over the scored range only (combined-equity MDD with the ≤ 20% stretch flag, simple annualized cash yield, integrity, active-month table with the 168-bar rule, Sharpe / Sortino, % WAIT, gap-fill losses, lots held at the end, hold-ceiling MDD), the five gates (MDD ≤ 25%, yield ≥ 8%, integrity ≥ 1.00, ≥ 75% of active months with inflow and at least one active month, stress yield ≥ 6% and stress MDD ≤ 25%), the verdicts GO / CONDITIONAL GO (temporal hold-out only) / NO-GO, `assess` (1× and 1.5× runs), and `rank_candidates` (GO on every calibration coin, then highest mean yield, 0.5 pp band → lower MDD, then name).
- Reading kept from the approved R9 design: CONDITIONAL GO also needs the base-run MDD trough in 2018 (the latest instruction did not repeat it).
- Tests: `tests/test_harvester_r06_metrics_gates.py` (28 pass; harvester R1–R6 together 87): boundaries of all five gates, exact 168-bar month cutoff, zero active months fails, scored range only, annualization (not compounded), conditional rules per role, bounds (< 40%, < hold ceiling, both runs, 2018 trough), other failures block, ranking rules and determinism, an end-to-end assess on a synthetic year. No backtest results.

## [Unreleased] – 2026-12-24 – Strategy v2 (cashflow-harvester) R5: cycles, re-anchoring, reserve roll

- Added `grid_bot/strategy/harvester/session.py`: WAIT ↔ ACTIVE on 1h closes (entry −2.2 ≤ D_ATR ≤ 0 once warmed up and scored), base X_init bought as a taker at open_{t+1} with taker fee + half spread + 3-term slippage from the signal bar (P0 = fill price), ladder from P0 and the cycle's operating capital, sell-out when no base or rung lot is held (sub-minNotional dust ignored) → cancel armed buys, roll the reserve into operating cash, WAIT; never re-anchors while a lot is held. Hourly `Telemetry` for R6/R7. Engine: `coin_in` / `coin_out` counters.
- Choice: half spread 0.03% for SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI (manual mid-cap lower bound); BTC/ETH 0.015%, BNB 0.02%. Ladder orders of a new cycle fill from bar t+2 (R4 rule).
- Tests: `tests/test_harvester_r05_cycles.py` (13 pass; harvester R1–R5 together 59): warm-up and start-time gating, zone bounds, base at next open with costs, slippage terms, WAIT → ACTIVE → WAIT → ACTIVE → WAIT, reserve compounding (C_op2 = 10,000 + 20% of cycle-1 profit) and scaled allocations, telemetry identities, never re-anchoring 70% below the anchor (60% buffer untouched, MDD < 40%), dust and coin conservation across cycles on real BTC filters, 20,000-bar random walk, look-ahead, 5-year speed. No backtest results.

## [Unreleased] – 2026-12-24 – Strategy v2 (cashflow-harvester) R4: LIFO lot engine, 80/20 split, ledger

- Added `grid_bot/strategy/harvester/engine.py` (`HarvesterEngine`): independent rungs ARMED_BUY → HOLDING_LOT → ARMED_BUY with paired maker sells, 5 static base lots HOLDING_BASE → SOLD (never re-bought), orders fill only from the bar after their creation (no same-bar round trip), sells never cancelled while active, fills through `pyramid.fills.walk_bar` (highest eligible buy, lowest eligible sell; gap fills at the open as taker), buy fee in coin with dust pooled and attached in whole steps, 80% of each profitable close to the wallet and 20% to a separate reserve with exact principal back to operating cash, ledger identity `cashflow_gap`.
- Tests: `tests/test_harvester_r04_lot_engine.py` (16 pass; harvester R1–R4 together 46): rung cycle, no same-bar round trip, deep rungs bouncing while upper rungs stay underwater, gap at open, base one-shot sales, rally keeps sells, 80/20 and principal, wallet never funds orders, buffer and exposure ceiling on a 3,000-bar random walk, every maker close profitable, dust whole steps on real BTC filters, cash and coin conservation (≤ 1e-9 on short runs, ≤ 1e-6 after thousands of bars), determinism. No backtest results.

## [Unreleased] – 2026-12-24 – Strategy v2 (cashflow-harvester) R3: ladder math and exchange precision

- Added `grid_bot/strategy/harvester/config.py` (`HarvesterConfig`, frozen, SHA-256 hash, `candidates()` = 3 step_pct × 2 K per tier) and `ladder.py` (geometric rung levels to 0.65 / 0.50 × P0, normalized linear weights, paired sells at P_buy × (1 + step_pct), 5 base lots at P0 × (1 + m × step_pct), buy price floor / sell price ceil to tick, qty floor to step, ≥ 2 × minNotional and ≥ minQty or `LadderError`, base split and sell quantities with dust, `DustPool`, worst-case drawdown bound and the crash level for a given drawdown).
- `filters.json`: BNB temporal override tickSize 0.0001 (user approval); stepSize and minNotional unchanged.
- Tests: `tests/test_harvester_r03_ladder.py` (16 pass; harvester R1–R3 together 30): level and notional tables (300 / 250 USDT flat; 240–360 / 200–300 at K 0.5), rounding against real filters, every coin valid at its lowest 2021–2026 price, BNB override (0.1 tick distorts rungs > 1% at 4.12 USDT, 0.0001 < 0.01%), drawdown table (Tier A 13.2 / 12.6% at the floor, 20.4 / 19.9% at −45%; Tier B 12.8 / 12.2%, 20.9 / 20.5% at −65%), 25% reached at −51% (A) / −72% (B). No backtest results.

## [Unreleased] – 2026-12-24 – Strategy v2 (cashflow-harvester): decisions, universe, R1 skeleton, R2 data tooling

- Spec: user decisions 1–6 and the 2018 note (gate 2 ≥ 8%/yr, gate 5 ≥ 6%/yr, per-coin hold-out outcome with CONDITIONAL GO, active month = ≥ 168 h ACTIVE, base entry as taker at the next open, dust pooling, exchangeInfo snapshot). Universe and capital update: 10,000 USDT per coin; Tier A BTC, Tier B ETH, BNB, SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI (ADA, DOGE dropped).
- R1: `grid_bot/strategy/harvester/` (`__init__`, `tiers.py`); strict import ban test (current engine, DynamoDB, v1 strategy modules; only `pyramid.indicators`, `.fills`, `.grid_math` allowed). Tests `tests/test_harvester_r01_scope.py`.
- R2: `grid_bot/strategy/harvester/filters.py` and the committed snapshot `filters.json` from public spot exchangeInfo (11 symbols); `grid_bot/tools/harvester_data.py filters|check`; tests `tests/test_harvester_r02_data.py`. Finding: BNB tickSize is now 0.1 (too coarse for 2017–2021 prices); history override proposed, not applied.
- Data: spot 1h with quote volume for SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI (2021-08-14 → 2026-12-22, `data/<SYM>_1h_harv_xs.csv`, gitignored). Check: all 14 files OK (0 violations; 2 gaps of 3 h in 2021–2026, 26–27 gaps in 2017–2021). R1–R2 tests: 14 pass. No backtest results.

## [Unreleased] – 2026-12-24 – Strategy v2 (cashflow-harvester): spec draft; v1 housekeeping

- Housekeeping: merged `strategy-concept` into `main` (`ea0dca4`), kept `reports/pyramid-calibration-3/results.json` (`5081c03`), removed the `.worktrees/strategy-concept` worktree (branch kept, fully merged) and the v1 temp files in /tmp. `docs/BACKTEST_RESULTS.md` is kept: §1–10 are the only summary of the current-engine studies (referenced by steering `product.md`), §11 the only summary across Pyramid studies 1–3.
- New branch `cashflow-harvester` (worktree `.worktrees/cashflow-harvester`) from `main` `5081c03`. Spec `.kiro/specs/cashflow-harvester/` (README + R1–R10 requirements, design, tasks) for user review; no code.

## [Unreleased] – 2026-12-24 – Pyramid grid: research closed (R12 docs)

- User decision: close the Pyramid line (option 1). Added `docs/BACKTEST_RESULTS.md` §11 (what was built, studies 1–3, study 3 gates, Tier-1 reject breakdown, BTC spot vs hedge split, lessons, what was not done) and a summary bullet in §1; `reports/README.md` points to the Pyramid folders; steering `product.md` status updated; R12 tasks closed (hold-out, charts and the current-engine comparison not run).
- Review: `grid-reviewer` on studies 1–3 found no blocking issues and supported the diagnostics (Tier-1 rejects, BTC spot PF 1.47 vs hedge PF 0.58, 1.5× cost fail); NO-GO stands. Its 7 non-blocking findings were truncated in the captured output and are not recorded.
- No code or backtest result changes.

## [Unreleased] – 2026-12-24 – Pyramid grid study 3 (manual-aligned): NO-GO on all coins

- Ran `pyramid_study3` per the signed-off PLAN (`ae0b10e`): 14,388 runs (expected 14,388), 0 errors, max |cashflow_gap| 4e-12 USDT, 0 warm-up bars scored. Report `reports/pyramid-calibration-3/summary.md`.
- Result: **NO-GO for BTC, ETH and BNB; the hold-out is not run.** Tier 1: no setting of the 216 passes the auto-rejects on the 2021-11 → 2024-12 in-sample part for any W on any coin. Walk-forward stitched OOS (selection set): BTC +97.7% (CAGR 24.5%, eqMDD 23.4%, DDR 2.12, Sharpe 1.13) but PF 1.31 < 1.5, WFE 43% < 50%, Sharpe −19% at W × 0.85; ETH −0.6% with eqMDD 45.9%; BNB −3.9% with PF 0.72. Hold X on the same windows: BTC +72.7% / 31.8%, ETH +31.8% / 37.4%, BNB +53.5% / 31.4%. Regime gate passes on all coins.
- No parameter changed after reading results (PLAN rule).

## [Unreleased] – 2026-12-24 – Pyramid grid: manual alignment (entry zone, futures hedge, hard gates, calibrated c / ADX)

- Merged `main` (final manual `536c9dc`, math spec `48f48db`) into `strategy-concept`. Root `.gitignore` no longer lists `.worktrees/` (moved to `.git/info/exclude`, commit `0ba9936` on main) because Kiro turns `.gitignore` lines into file-tool deny rules.
- S0 base build only while −2.2 ≤ D_ATR ≤ 0 (`state_machine.base_ok`, `PyramidConfig.entry_zone_min`). Behavior change for every run with X > 0: fewer base tranches during falls (old study results are not comparable).
- New `grid_bot/strategy/pyramid/hedge.py` (`FuturesHedge`) and `below_d = "hedge"`: at a lower reset the main grid freezes and a perp short of 50% of the coin held opens at the next perp open (taker 0.05% + half spread), 2× isolated, capped by the futures wallet; 8 h funding; isolated liquidation at 0.4% maintenance margin; closes at the return rule. 15% of capital is the futures margin reserve; the Cash-Flow Wallet is never used. Closed hedges count as trades. Ledger identity extended (`cashflow_gap` includes the futures wallet). Default stays `subgrid`.
- New `grid_bot/tools/pyramid_study3.py`: Tier 1 60 / 20 / 20 split (IS calibrates k, c, K, θ_lock per coin and W; validation picks W; final 20% = hold-out), Tier 2 walk-forward on the first 80% (21 windows) with per-window per-coin picks and flat stand-aside, hard gates per coin (auto-rejects incl. DDR, WFE ≥ 50%, stability ±15%, regime 40/20/20, 1.5× cost). 216 settings (c {0.5, 0.65, 0.8} × θ_lock {22, 25, 28} added).
- Hedge open / close rule (user): open only with −DI_4h > +DI_4h; close on a new base (close ≤ D (1 − M) + trend exhaustion → grid reset at the new VWAP inside −2.2 ≤ D_ATR ≤ 0, else flat until it is) or on a reclaim stop (close ≥ D (1 + M)). Smoke (seen, default settings, full span): hedge PnL BTC +69, ETH +149, BNB −66 USDT (old rule −67 / −125 / −131); final equity BTC 903, ETH 719, BNB 929.
- Study 2 superseded; its outputs moved unread to `reports/pyramid-calibration-2/superseded-unread/`.
- Data-only regime check on the 21 walk-forward OOS windows: BTC 44 / 30 / 27%, ETH 47 / 25 / 28%, BNB 50 / 26 / 23% (sideways / bull / bear by DI; 179 weeks each): all meet the 40 / 20 / 20 minimums.
- Smoke run (seen; full calibration span, default settings, not part of any study): hedge mode BTC 931 vs sub-grid 731 final equity, ETH 474 vs 418, BNB 713 vs 1033; hedges lost money on all three (PnL −67 / −125 / −131 USDT before funding +36 / +20 / −3).
- Specs: amendments in `r02`, `r08`, `r10`, `r11`, `r12` design files; tasks updated. Tests: `tests/test_pyramid_r08_hedge.py`, `tests/test_pyramid_r11_study3.py` (R3–R11 together 234 pass).

## [Unreleased] – 2026-12-24 – Pyramid grid R11 follow-up: diagnostics, trend-exit experiment, pre-PLAN checks

- Added opt-in experiment `trend_exit` (`off` default / `grid` / `all`) with `exit_trigger` (`lock` = buy lock S2, `adx_fast`, `vwap`), `engine.liquidate`, session phase EXITED (sell at a close with taker fee and bulk slippage, stay flat, re-enter at unlock through S0 and recenter). Defaults unchanged: an `off` run is byte-identical to before.
- Added `run_backtest(record=True)` (coin held as base and as grid lots, state per bar), `run_window(record=True)`, `grid_bot/tools/pyramid_diagnose.py` (drawdown attribution, exposure vs hold X, lower-X vs exit variants) and `grid_bot/tools/pyramid_precheck.py` (drawdown timing by state, exit triggers, DDR analysis). Reports: `reports/pyramid-calibration/diagnostics.md|json`, `precheck.md|json`.
- Findings (calibration data, 2 of 24 settings, not a live estimate, unreviewed by grid-reviewer): max drawdown is mostly the base inventory; lowering X alone does not reach 30% (X = 0 still 41–61%); BNB's worst drawdown is the 2022-11 shock and the buy lock fires too late (26 h after the peak, about 60% of the loss already taken); a D_ATR < −1 trigger with X 0.3 keeps equity MDD under 30% on 3/3 coins for W168; DDR adds no rejection beyond equity MDD (0 of 72 pairs fail DDR alone) and exits cure it by realizing losses (median DDR 1.3 vs 7.1).
- Study 2 (approved by the user): `reports/pyramid-calibration-2/PLAN.md`; code: `score_settings(use_ddr=False)`, `pyramid_calibrate --mode exit` (48 settings: x 0.3, VWAP-break exit, scope grid / all; selection guard; exits check; weekly USDT cash flow and % time all-USDT columns). Only /USDT pairs. Hold-out untouched.
- Tests: `tests/test_pyramid_r11_diagnose.py` (attribution by hand, join bars, liquidate, exits flat and ledger-safe, trigger signals, drawdown timing; R3–R11 together 189 pass).

## [Unreleased] – 2026-12-24 – Pyramid grid R11: calibration study (NO-GO)

- Added `grid_bot/tools/pyramid_calibrate.py` (study runner, rubric on the stitched OOS result, pass rule, go / no-go, report), `validation.stitched_metrics` / `stitched_benchmark` (full §8.2 metrics of chained OOS windows; hold X over the same windows), `metrics.metrics_from_parts` (shared by single runs and stitched results; weekly net counts only weeks that contain scored bars). `validation.stitch` now scales every window by fresh capital (it kept the hold-X entry fee out before).
- Study: `reports/pyramid-calibration/PLAN.md` committed first (`f31bb64`), then run: 24 settings × 3 coins, each also at W × 0.85 / × 1.15, 27 windows. Run checks: 11,736 runs (expected 11,736), 0 errors, max |cashflow_gap| 3e-12 USDT, 0 warm-up bars scored. Report: `reports/pyramid-calibration/summary.md`, `results.json`.
- Result: **all 24 settings are auto-rejected, no winner, NO-GO; the hold-out is not run and stays unused.** Every setting breaks the equity-MDD limit on all 3 coins (stitched OOS equity MDD 39.6% to 70.8%, limit 30%), 70 of 72 setting-coin pairs also break DDR > 3.5 and 1 breaks profit factor (median PF 2.84). Best mean OOS return: W720_k2.5_K0.2 +31.1% (BTC +86.0%, ETH -1.4%, BNB +8.9%) with eqMDD 43–54%. Hold X on the same windows: BTC +58.4% (eqMDD 31.8%), ETH +11.4% (40.9%), BNB +32.0% (37.3%); buy-and-hold: +82.6%, -19.9%, +33.7%.
- Reading: the 30% equity-MDD limit is not reachable with X = 0.5 in this period (hold X itself draws down 32–41%), so any grid that keeps X = 0.5 and sells nothing at the lows fails it. The grid mostly adds a drawdown on top of hold X. Not changed after the results (PLAN rule); a revised design needs a new plan.
- Tests: `tests/test_pyramid_r11_calibration.py` (12 pass; R3–R11 together 177): grid of 24, W ± 15% rounding, all rejected, pass rule 2 of 3, cost-stress gate, run checks, a small end-to-end study, refusal without PLAN.md, stitched metrics equal single-window metrics. Not done: the `grid-reviewer` review required by the R11 design, and the current engine on the same windows (needs local DynamoDB and perp data).

## [Unreleased] – 2026-12-24 – Pyramid grid R10: validation harness

- Added `grid_bot/strategy/pyramid/validation.py`: walk-forward windows by calendar-month rule (train 6 months, 7-day embargo, OOS 2 months, step 2 months; 27 windows on the calibration data), `run_window` (fresh capital, 100-day warm-up never scored), stitching of OOS windows, per-window stats (mean, worst, share positive), walk-forward efficiency (n/a when the train return ≤ 0), the adaptive variant (best rubric setting per train window; a window where every setting is rejected stays in cash), stress configs (W ± 15%, 1.5× fees and slippage, adverse path) and the manual §8.3 pass test.
- Added `grid_bot/tools/pyramid_guard.py` and `pyramid_report` commands `walkforward` (`--dry-run`, `--limit`), `stress`, `hash`, `holdout`. The hold-out refuses to run unless PLAN.md is tracked by git, has no uncommitted changes and contains `Config hash: <sha256>` equal to the run's config hash; it writes `.holdout_ran` next to the plan, and a second run needs `--force --reason "..."` (appended to the marker and printed in the report).
- Choices: train annualized return for WFE is the mean of the per-window annualized train returns (train windows overlap by 4 months, so chaining them would count periods three times); the 3 coins are evaluated separately with their own capital; the stitched OOS and every walk-forward table carry the label "selection set (calibration), not a live estimate".
- Tests: `tests/test_pyramid_r10_validation.py` (24 pass; R3–R10 together 165): window dates and month-end clipping, OOS windows do not overlap, embargo, warm-up never scored, no leakage from bars before the warm-up or after the window end, WFE and n/a, stitching, per-window stats, adaptive picks and cash windows, stress configs, cost pass test, higher costs never help, a small end-to-end walk-forward, and the guard (untracked, modified, hash mismatch, missing hash, missing plan, second run, force without a reason, forced rerun logged). No change to current-engine results.
- Demo: `reports/pyr_wf_demo/` (27 windows, W 168, k 1.6 / 2.0, K 0.2, 3 coins, 10 s on 4 workers): stitched OOS returns range from -51.9% (ETH, k 1.6) to +15.3% (BNB, k 2.0), WFE n/a or low (-132% to 13%), worst single window -21.8% to -34.7%; the adaptive variant stayed in cash in 26 of 27 windows (every setting auto-rejected). `reports/pyr_stress_demo/` (W 168, k 2.0, K 0.2): the 1.5× cost test passes on BTC (PF 3.04) and fails on ETH and BNB; the adverse path ends within 0.9 to 5.8% of the default per coin. Small cost changes move fills, so results are path-dependent (BTC ends higher at 1.5× costs than at 1×). Smoke check on default-like settings, not the calibration study (R11).

## [Unreleased] – 2026-12-24 – Pyramid grid R9: metrics and benchmarks

- Added `grid_bot/strategy/pyramid/metrics.py`: manual §8.2 metrics on a 365-day year (weekly net cash flow with losses, % positive weeks, longest negative run, profit factor, net CAGR, fee drag, equity and balance MDD, DDR with `n/a` below 1% balance MDD, Sharpe, Sortino, Calmar, days underwater, cycles per week, lock activations, % time S1, % frozen, resets per month, ADX regime mix), asset screening (annualized volatility ≥ 20%, listing age ≥ 3 years from fixed listing dates, mean 24h quote volume), benchmarks (hold X, buy-and-hold, current-engine wrapper with injectable runner, errors reported not raised), and the 100-point rubric with the four auto-rejects, per-coin averaging, min-max across settings, DDR n/a scoring 1, zeroed cash flow for a coin with > 3 negative weeks in a row, and `stability_score`. Without the W ± 15% runs the maximum is 85 points and the report says so.
- Added `grid_bot/tools/pyramid_report.py` (`run`, `sweep` with worker processes, `--stability` for the W ± 15% runs): writes `reports/<name>/results.json`, `results.md`, `summary.md`; every result stores its config hash. Scoring starts at 2021-11-22 for calibration files (earlier bars only warm up) and after 100 days for hold-out files.
- Supporting changes: engine tracks `sales` and `fees`; session logs `(bar, realized)` per sale, fees and slippage (including S0 tranche costs), and `run_backtest(..., start_time=)` takes the scoring start (earlier R6–R8 demos scored from the warm-up start). New result keys `times` and `adx`.
- Tests: `tests/test_pyramid_r09_metrics.py` (26 pass; R3–R9 together 141): known-answer curves (drawdown, underwater, CAGR, Sharpe/Sortino), weekly net with losses and empty weeks, DDR n/a, profit factor and fee drag, screening, hold-X hand calculation, every auto-reject and its boundary, all rejected, one setting left, min-max with coin averaging, stability, a sweep and report folder on synthetic files. No change to current-engine results.
- Demo: `reports/pyr_demo/` (calibration data scored from 2021-11-22, BTC/ETH/BNB, W 168/336 × k 1.6/2.0 × K 0/0.2 with stability, 72 runs in 19 s on 4 workers, gap 0.00). All 8 settings are auto-rejected: equity MDD 60–76% on every coin (over the same period hold X draws down 43–49% and loses 11–32%; buy-and-hold loses 23–65%), ETH profit factor 0.17–0.34. No winner. Reading: the grid keeps buying down and ends nearly fully in coin, so it inherits a buy-and-hold-sized drawdown. This is a first look at default settings, not the calibration study (R11).

## [Unreleased] – 2026-12-24 – Pyramid grid R8: base position and resets

- Added `grid_bot/strategy/pyramid/session.py`: `PyramidSession` (phases S0 / GRID / FROZEN) and `run_backtest` (moved here from `engine.py`; import it from `session`). S0 builds the base in 10% maker tranches posted at a qualifying close (`base_ok`: D_ATR ≤ 0 and no strong downtrend), valid one bar, filled at price × (1 + S_spread) with the fee in coin; done at X × (cash + coin value) (wallet excluded) or after 336 bars (`s0_timeouts`); X = 0 skips S0. Upper reset (close ≥ T): no sale, recenter, S0 again if coin value is below target. Lower reset (close ≤ D): main frozen, sub-grid on the wallet (X = 0, own P0 = close, own R7 lock state), none when the wallet cannot fund one minimum order (`sub_too_small`). Return at close ≥ D × (1 + M): sub cash and profit go back to the wallet, sub lots merge into base at cost, main recenters. Ledger identity covers main + sub (`cashflow_gap`).
- `engine.py`: `recenter()` (open lots merge into base at cost, queues dropped and counted), R clamped to 0.9 (D stays positive; `r_clamped`), no skipped-order count for a sell with nothing to sell. `config.py`: `base_tranche`, `s0_timeout_bars`, `resets_enabled`. `state_machine.py`: `base_ok`.
- Choices: the upper reset applies only while T > P0 (after a recenter above the new T the grid keeps trading its buy side instead of resetting every bar); the sub-grid range is centered on the close (centered on the VWAP its buy side would be empty, since the close is below D); `PyramidConfig` has a new default-neutral field set, so config hashes changed.
- Tests: `tests/test_pyramid_r08_base_resets.py` (26 pass; R3–R8 together 115 pass; `test_pyramid_r02_data.py` needs `requests`, not installed in the offline uv env, unchanged by this task): qualifying bars, tranche fill and cancel, target excludes wallet, timeout, X = 0, upper reset without sale, empty or small wallet, main idle while frozen, sub spends wallet only, own lock state, no flapping at D, merge keeps cost and equity, gap 0 across resets on three synthetic swings, determinism, no look-ahead, speed. No change to current-engine results.
- Demo (calib file 2021-08 → 2026-12, defaults, 46,941 bars, 0.4–0.5 s per coin, gap 0.00): ETH equity 649.4 (hold X 729.2), S0 1,056 h / GRID 15,185 h / FROZEN 30,340 h, 27 upper, 16 lower, 15 returns, 16 sub-grids; BTC 919.5 (960.7), FROZEN 14,133 h, 7/6/6; BNB 984.9 (953.9), FROZEN 19,144 h, 2/5/5. Smoke check, not a verdict. Note: ETH sits frozen 65% of the time (return needs D × (1 + M) of the frozen D); a candidate for R11.

## [Unreleased] – 2026-12-24 – Pyramid grid R7: locks

- Added `grid_bot/strategy/pyramid/state_machine.py` (pure `lock_signal`, `unlock_ok`, `next_state` for S1/S2/S3, shock beats ADX, hysteresis band, NaN holds the state). Engine wiring in `engine.py`: state decided at each 1h close and applied from the next bar; a locked side crosses virtually (p and trigger move, no cash or coin), crossed levels go to `queue_buy` / `queue_sell`; after unlock (or a direct switch that frees the side) the next real trigger of that side becomes one bulk taker order = queue + current layer, with R5 slippage; buys create one lot per queued level, sells close the queued lots (LIFO by level) then base. Counters: lock activations per side, hours per state, bulk orders, bulk slippage cost, virtual crossings, re-locks within 24 h.
- Other files: `fills.py` (`Trigger.bulk/slip`: bulk price = base × (1 ± slip), taker fee), `indicators.py` (`adx_prev`, `adx_prev2` columns for "ADX falling 2 bars"), `config.py` (`locks_enabled`, default True; False = R6 behavior).
- Choices: a lot sells only when the engine is back at the lot's own level (`Lot.p`), so a lock never sells a lot below its level; bulk quantities are capped as a whole (cash or step) and shared pro rata across queued levels; sub-minNotional intents are skipped and counted. `adx_prev` ties (equal ADX) count as not rising.
- Tests: `tests/test_pyramid_r07_locks.py` (18 pass; R3–R6 files still green, 89 total): manual Case 1 gives S2, every transition, hysteresis, shock priority, unlock blocked while |D_ATR| > 2.5, virtual crossings keep cash/coin, queued quantity = skipped layers, bulk fill taker fee + slippage, direct switch frees buy side, re-lock counter, locks off = S1 only, gap 0, determinism. No change to current-engine results.
- Demo (ETH calib, start 2021-08 to 2022-06-30, defaults): locks on: 22 state changes in 2022-05/06, equity 1009.7 (May 1) → 679.8 (Jun 30), 71 fills, 36 virtual crossings, 2 bulk orders; locks off: 1158.7 → 668.9, 1160 fills; gap 0.00 in both. Over the full 5 years locks on end at 762.3 vs 1041.5 off (equity from 1000, gap 0.00). Smoke check only: no base entry or resets yet, so no verdict on the lock design (R10/R11 decide).

## [Unreleased] – 2026-12-24 – Pyramid grid R6: engine core and ledger

- Added `grid_bot/strategy/pyramid/config.py` (`PyramidConfig`, frozen, manual defaults, SHA-256 `hash()`) and `engine.py`: `PyramidGridEngine` (layer index p, trailing triggers, order sizes per layer, LIFO lot stack, base inventory with average cost, caps by cash/coin, minNotional skips counted, wallet, ledger), `IPyramidIO` + `BacktestPyramidIO` (engine intents → `fills.walk_bar`), and `run_backtest` (in memory, state forced ACTIVE).
- Choices: triggers use the closed lattice S = P0/(1-M)^(p+1), B = P0(1-M)^(1-p) (identical to trailing from the filled level, no rounding drift; a gap fill moves p by one like a normal fill). A lot sold with a remainder worth less than minNotional merges the remainder into base inventory at cost. Sells at p ≥ 0 and rebuys use the quantity actually sold at that level. Provisional base position in `run_backtest` (X share of capital bought at the start close, taker fee in coin) until R8 builds S0. Defaults chosen: W 168, k 2.0, K 0.2 (manual ranges).
- Ledger: `capital = cash + base cost`; `cashflow_gap = equity − capital − (Σ realized + coin × close − cost of remaining coin)`.
- Tests: `tests/test_pyramid_r06_engine.py` (19 pass): manual §4 symmetry (S1 2551.02, B1 2450; after a buy B 2401, S 2500), net-coin lot sell, wallet max(0, realized), wallet never funds buys, caps and partial lots, gap 0 on four random walks, no look-ahead, determinism, import ban, 5-year-size run under 5 s. No backtest result changes to the current engine.
- Demo (ETH calib, 2021-08-28 23:00 → 2021-09-28 22:00, P0 3244.48 → 2834.46, defaults): 210 buys, 199 sells, realized 134.60, wallet 154.97, cash 39.26, coin 0.2926, equity 1023.57 vs hold-X 936.81, gap 0.00. Full calib file (46,941 bars): 0.49 s. These numbers are a smoke check, not a result: no locks, resets or base entry yet.

## [Unreleased] – 2026-12-24 – Pyramid grid R5: fills

- Added `grid_bot/strategy/pyramid/fills.py`: maker test with 0.03% penetration, gap fill at open (taker fee), `walk_bar` path walk (up O-L-H-C, down O-H-L-C, adverse reverse with one fill per side), buy fee in coin, bulk taker fill with 3-part slippage (ATR_1m = ATR_1h/√60, V_1m = V_1h/60), cost multiplier on fees and slippage.
- Choices: grid fill price is the trigger price B/S (the 0.03% is only the penetration needed); a keyed trigger fills once per bar; a trigger whose `origin` was filled on the opposite side in the same bar is skipped (no same-bar round trip). The engine (R6) recomputes triggers after each fill via the `triggers(fills)` callback.
- Tests: `tests/test_pyramid_r05_fills.py` (25 pass): touch vs penetration, gap, path order, several fills per bar, round-trip block, fees, slippage growth, stress multiplier, adverse ≤ default on a fixed series. No backtest result changes.
- Demo: down bar O100 H100.2 L96.5 C97, 1% trailing buy: maker buys at 99.00, 98.01, 97.0299. ETH slippage (ATR_1h 60, close 2500, V_1h 6000): 0.0522% for Q=1, 0.0898% for Q=50.

## [Unreleased] – 2026-12-24 – Pyramid grid R4: grid math

- Added `grid_bot/strategy/pyramid/grid_math.py`: R/T/D, spacing M with fee floor, log layer counts, pyramid sell/buy schedules, floor-to-step and tick rounding, minNotional widening (×1.25, up to 4) via `build_plan`.
- Rounding choice: buy prices floor and sell prices ceil to tick, quantities floor to step, so rounded buy cost never exceeds cash and rounded sell qty never exceeds inventory.
- Tests: `tests/test_pyramid_r04_grid_math.py` (15 pass): Case 2 formula values, K=0, widening, dropped side, N<1, totals. No backtest result changes.
- Demo (Case 2, rounded): buy layer 1 2460.00 × 0.0316 = 77.74 USDT, layer 5 2306.29 × 0.0526 = 121.31; sells 0.030/0.0350/0.040/0.045/0.050.
- Repo: `.gitignore` now also ignores `.env.*` (except `.env.example`), `*.pem`, `*.key`, `.pytest_cache/`, matching `.kiroignore`; `.worktrees/` added. `.containerignore` now excludes `.worktrees` and `reports` from the image build context (Pyramid work now lives on branch `strategy-concept` in `.worktrees/strategy-concept`).

## [Unreleased] – 2026-12-24 – Pyramid grid R3: indicators

- Added `grid_bot/strategy/pyramid/indicators.py`: UTC 4h/1d resampling (closed bars only), VWAP with typical-price fallback, Wilder ATR (1h/4h/1d), +DI/−DI/ADX on 4h, ATR_4h_mean50, NATR_w, D_ATR, and single-step functions (`tr_step`, `wilder_step`, `dm_step`, `dx`).
- Why: R3 of `.kiro/specs/pyramid-grid/`. Higher-timeframe values appear on the 1h row whose close reaches the bar close (no look-ahead).
- Tests: `tests/test_pyramid_r03_indicators.py` (12 pass): manual Case 1, hand series, fallback, visibility, look-ahead. No backtest result changes.
- Demo (ETH, 2022-06-15 12:00): ADX 58.1, +DI 6.9, −DI 37.3, ATR_1d 143.2, NATR_w 27.9%, D_ATR −1.71.

## [Unreleased] – 2026-12-24 – Lower token cost: agents load only the git MCP server

### Changed
- `grid-engineer`, `grid-researcher`: `includeMcpJson: false` and the `@fetch` / `@awslabs.aws-documentation-mcp-server` tools removed. All three agents now load only their own git MCP server instead of the 8 user-level servers (agentcore alone has about 120 tools). Built-in `web` covers fetching pages.
- Source: AWS Builder Center, "Techniques to Reduce Token Consumption in Kiro and Claude Code" (2026-11).
- `.kiroignore` and `.kiro/settings/mcp.json` are protected by Kiro's permission rules (agents cannot write them); they are created by the user.

---

## [Unreleased] – 2026-12-24 – Lower token cost: lighter steering, handoff per task

### Why
Task 2 cost about 13.7 credits: a very long session re-sent on every step, about 10 repeated wait-and-check calls, and about 216 lines of project steering attached to every message.

### Changed
- `.kiro/steering/product.md` trimmed to about 30 lines (always loaded); the research summary is now a link to `docs/BACKTEST_RESULTS.md`.
- `.kiro/steering/tech.md`: loaded only when a Python file is in context (`inclusion: fileMatch`, `**/*.py`) or with `#tech`. Text unchanged.
- `.kiro/steering/structure.md`: loaded only with `#structure` (`inclusion: manual`). Text unchanged.
- `.kiro/specs/pyramid-grid/README.md`: "Next session (handoff)" section, rewritten after each task.
- User-level `~/.kiro/steering/cost-efficiency.md` (outside the repo): one task per session with a handoff, no polling, read only what is needed, small edits, short output, batched checks.

No code change.

---

## [Unreleased] – 2026-12-24 – Pyramid grid R2: data with quote volume, hold-out split, data check

### Added
- `grid_bot/tools/fetch_ohlcv.py`: opt-in `--quote-volume` (kline field 7, USDT volume) and `--start/--end` (UTC, end exclusive). Without the flag the CSV columns are unchanged, so current-engine data and studies are not affected. Parsing moved to `klines_to_frame`; `date_window_ms` added.
- `grid_bot/tools/pyramid_data.py`: `split` (hold-out < 2021-11-22; calibration from 2021-11-22 minus 100 warm-up days) and `check` (average trade price within [low, high], zero-volume bars, duplicates, order; gaps reported).
- Data (public, gitignored): `data/{BTC,ETH,BNB}USDT_1h_full.csv`, 2017-08-17 / 2017-11-06 → 2026-12-21; `_pyr_holdout.csv`, `_pyr_calib.csv`. All files: 0 violations; 27–28 gaps from Binance outages (longest 33 h, 2018-02-08).
- `tests/test_pyramid_r02_data.py`: 9 tests.
- Test rule (user preference): one test file per Pyramid section, run only that file when the section is done; full suite only when shared code changes. Recorded in `tech.md`, the `pyramid-grid` skill and `grid-engineer`.

### Verification
- R2 tests: 9 passed. Full suite once (shared `fetch_ohlcv` changed): 130 passed.

---

## [Unreleased] – 2026-12-23 – Pyramid grid spec: review fixes (Task 1 done)

### Changed
- `grid-reviewer` checked `.kiro/specs/pyramid-grid/` against the manual: 16 findings (5 high), all addressed in the section files; summary in the spec README "Review log".
- High: DDR undefined when realized drawdown ≈ 0 (r09); S0 target counted the wallet (r08); stability needed W ± 15% runs for all settings (r09–r11); unlock ignored the price shock, lock switch and queue rules undefined (r07); wallet sweep and lot sizes did not match the manual's spread profit or the coin-side fee (r06).
- Requirements refined: R4.4/R4.5 (rounding, widen M), R6.3 (realized = cost of the coin sold), R7.3 (unlock needs |D_ATR| ≤ 2.5, direct switch), R8.1/R8.3 (timeout, wallet excluded, return at D × (1 + M)), R9.2/R9.4 (DDR rule, screening), R10.3–R10.5 (stress for all, selection set, config hash).
- Task 1 (R1) done.

No code change; tests unchanged.

---

## [Unreleased] – 2026-12-23 – Pyramid grid spec, steering cleanup, agent skills

### Added
- `.kiro/specs/pyramid-grid/`: spec for the Pyramid VWAP-ATR-ADX grid from `docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md`. `README.md` (intro, index, out of scope) and 12 section folders `r01-spec-scope/` … `r12-holdout-docs/`, each with `requirements.md`, `design.md`, `tasks.md`. Manual Case 2 checked against its formulas (two layer amounts differ by rounding; noted in `r04-grid-math/design.md`).
- Skill `.kiro/skills/pyramid-grid/SKILL.md`: where the strategy lives, work order, build rules (no look-ahead, manual numbers as tests, in memory, cash flow with wallet), study rules (frozen PLAN.md, walk-forward, rubric, single hold-out, hold-X benchmark).

### Changed
- Steering cleaned (`product.md`, `structure.md`, `tech.md`): removed pre-fix research numbers, the closed D1-repeat item, deleted docs and duplicate proxy notes; added the Pyramid grid, its X exception (starting coin share, this strategy only), D19, the spec-layout rule (user preference) and current commands.
- Agents (`.kiro/agents/*.md`): all three load the `pyramid-grid` skill and the spec README, with separate Pyramid and current-engine rules.
  - `grid-engineer`: writes Pyramid code (R2–R10) with tests first; may write `requirements-dev.txt`; may not write study plans (`reports/**/PLAN.md`).
  - `grid-researcher`: runs Pyramid studies (R11–R12, frozen PLAN.md, walk-forward, single hold-out); may write `docs/BACKTEST_RESULTS.md` and `.kiro/specs/pyramid-grid/**`; may not write `grid_bot/` or `tests/`.
  - `grid-reviewer`: Pyramid checks (look-ahead, manual-number tests, PLAN.md committed before results, single hold-out); findings sorted by severity.
- Skills `grid-engine-fix`, `grid-backtest-study`, `cashflow-audit` marked current-engine only; `trading-research-principles` no longer points to the deleted `docs/Reseach-Report.md`.
- Token saving with `rtk` (installed, v1.4.0; Kiro has no RTK hook, so commands are prefixed by hand): rules in `~/.kiro/steering/rtk.md` (user level) and `tech.md`; agents may run the `rtk` forms of their already-allowed read-only commands (`rtk test uv run …`, `rtk git status|log|show`, `rtk ls|tree|log`, `rtk gain`). Measured here: `git log` −50%, `ls -la` −67%, passing pytest −18%, `git diff`/`grep` 0%; exit codes pass through.
- No MCP change and no new public skills: the git server and the shell (uv, pandas, numpy) cover the agents' needs. Indicator/math servers and the searched public skills (`technical-indicators`, `pandas`, `numpy`, `walk-forward-validation`) add nothing the spec does not already fix, and an outside indicator would not match the manual's Wilder rules.

No code change; tests unchanged.

---

## [Unreleased] – 2026-12-23 – All backtest results in one document with charts

### Added
- `docs/BACKTEST_RESULTS.md`: summary, test method, current (post-fix) results for both periods, grid income per week/month, results by market type, tail risk, effect of each change, footprint placebo, engine-fix effect, history of all 12 studies (3,877 block runs + 4 single runs; pre-fix studies marked), how to reproduce, limits.
- `grid_bot/tools/results_charts.py`: `charts` builds 9 figures in `reports/overview/` from the result files; `curves` runs one continuous backtest per symbol × variant over 2021-12 → 2026-12 (spot data cut at the last perp candle, `data/*_1h_curve.csv`).
- `reports/overview/`: `fig1`–`fig9` PNGs and `curves.json` (9 continuous runs, 0 errors, cash flow reconciles).
- `requirements-dev.txt`: `matplotlib==3.11.2` (charts only; the bot does not use it).
- Links from `README.md` and `reports/README.md`.

### Findings (new)
- Continuous 5-year runs: default −36.7% / −37.1% / −37.4% (BNB / BTC / ETH; prices −17.1% / −8.0% / −63.1%); `liquidate + gate:buy + tp2` −31.5% / −31.2% / −36.3%; `carry_all + tp2` −20.6% / −18.8% / −25.1%. Worse than holding BNB or BTC, better than holding ETH. A bot left running loses about 0.8% a month in the default, less than the per-block average (−1.7% to −2.2%); not analyzed yet.

### Corrected
- `reports/README.md` §10 (and the chat summary of the hold-out run): `carry_all + tp2`'s worst hold-out block is an ETH month at −36.0%, not the −45.6% month (that one is `carry_all + gate:buy + tp2`'s worst).

No engine change; tests unchanged.

---

## [Unreleased] – 2026-12-23 – Out-of-sample test (R7.6): candidates hold on 2021–2024 data

### Added
- `data/{BNB,BTC,ETH}USDT_1h_holdout.csv` (not committed): rows before the first in-sample bar (2021-11-22 → 2024-12-22 16:00), cut from the 1857-day downloads; `data/tiles_holdout/`: 108 blocks, same `tile` rules (720 bars + 720 warm-up).
- `reports/holdout-2022-2024/`: `PLAN.md` (frozen before the run), `results.json/md`, `summary.md`, `tiles.json`, `RESULT.md`, `analysis.py`.

### Result (432 runs, 0 errors, max |cashflow_gap| 0.00, 0 naked-hedge bars)
| Variant | In-sample mean (worst) | Hold-out mean (worst) | Hold-out Δ vs default | Verdict |
|---|---|---|---|---|
| liquidate (default) | −2.24% (−10.69%) | −1.74% (−9.73%) | – | |
| liquidate + gate:buy + tp2 | −1.48% (−9.43%) | −1.02% (−8.10%) | +0.73 pp, 69/108 | holds |
| carry_all + tp2 | −1.56% (−16.03%) | −1.21% (−14.76%) | +0.53 pp, 80/108 | holds |
| carry_all + gate:buy + tp2 | −1.43% (−15.97%) | −1.05% (−11.06%) | +0.70 pp, 71/108 | holds |

- The improvements are not fitted to 2024–2026; they repeat with the same size. None of the variants is profitable on average in either period.
- No code change; defaults unchanged.

---

## [Unreleased] – 2026-12-23 – Review follow-ups F22–F25 (documented in design §2.7b first)

### Fixed
- **F22 live `NO_SPOT`** (`_process_hedge`, new hook `_spot_confirmed_empty`, `LiveGridStrategy` override): a hedge is closed for lack of spot only when the exchange balance confirms the base asset is dust. Empty in-memory positions after a lost/unloaded state no longer close a hedge that still protects real spot; a balance error keeps the hedge. Backtest hook is `True` (unchanged).
- **F23** `_rebuild_after_dropped_pending` logs a WARN when ATR is missing or unreadable and the rebuild falls back to the prior spacing / 3% of price. Behavior unchanged.
- **F24 report counters:** `down_recenters` → `down_recenter_events`, `down_half_sells` → `down_recenter_calls`; added `down_partial_sells` (real half-sell fills) and `grid_rebuilds`. Old result files keep the old keys.
- The F19(b) rebuild after `TP` stays: it runs on the bar that opened the hedge (the F3 path only acts on a later bar). An attempt to remove it as dead code changed 6 of 12 backtest runs and was reverted; a new test pins it.

### Added
- `backtest_report futures_files` picks the shortest perp/funding file pair that covers the CSV's time range (730d first, so earlier studies resolve to the same files; longer downloads serve the hold-out blocks).
- Hold-out data (public, not committed): `data/{BNB,BTC,ETH}USDT_1h_1857d.csv` + `_PERP_1h_1857d.csv` + `_FUNDING_1857d.csv`, 2021-11-22 → 2026-12-23. `reports/holdout-2022-2024/PLAN.md` freezes candidates, rules and the pass criterion before any hold-out run (R7.6).
- 15 tests in `tests/test_cashflow_fixes.py`: every hedge exit path (MAX_LOSS, SL_REVERSAL, REVERSAL_CUT, NO_SPOT, TP on the opening bar) for rebuild and for failed close, TP without pending, `carry_all` with no hedge, recovery mode after a rebuild, spot-only, exposure bound after a rebuild (D18), F22 live ×3, F23 ×2, and a log-format contract test that feeds real engine log lines to `_metrics`.

### Verification
- 121 passed. 5 of the new tests fail on the committed engine; removing any single guard or rebuild call makes a test fail (one equivalent mutant, explained in design §2.7b).
- 12 backtest runs on the changed engine are identical to the same runs on the committed engine (`reports/equiv-check/` vs `reports/equiv-check-head/`).

### Open
- D19 live retry cap / alert for a failed hedge close (needs your decision). D18 rebuild keeps positions and resets `grid_filled`: reviewed, unchanged, bound pinned by a test.

---

## [Unreleased] – 2026-12-23 – Agent tooling setup documented

### Added
- `README.md` §6 "Agent tooling (Kiro)": what ships with the repo (project and installed skills), the one-time per-machine setup for the git MCP server (`uvx --offline mcp-server-git` needs the package in the uv cache; proxy CA bundle note), optional user-level servers (`fetch`, AWS docs), and the rule never to install trading MCP servers.

### Why
- The bot needs no MCP server. Only the agents use one (git), and because it starts with `--offline` a new machine must cache it once; without it the agents fall back to built-in file/shell tools.

Verification: `uvx --offline mcp-server-git --repository .` starts and lists 15 tools on this Mac. Docs only; tests unchanged.

---

## [Unreleased] – 2026-12-23 – Research guide assessed and added to the agents (D17)

### Added
- `docs/Grid-Order-Flow.md`, `docs/Reseach-Report.md`: the user's research notes, formatted as Markdown (text unchanged; unsourced citation numbers removed from the order-flow note).
- Skill `.kiro/skills/trading-research-principles/SKILL.md`: which ideas from `docs/Reseach-Report.md` apply to this grid bot, which are already done, which are gaps, and which do not apply. Loaded by `grid-researcher`, `grid-engineer` and `grid-reviewer`.
- strategy-research spec: R7.6–R7.8 (hold-out test, multiple-testing count, fill sensitivity), design D17, tasks.

### Why
- The report is a general guide (equities, futures, DeFi). Most of its backtesting rules are already in this repo. The main gap: all 59 parameter sets were tested on the same two years of data, so no result has been checked out of sample.
- Trading MCP servers listed in the report can place orders; they are explicitly excluded.

No code change; tests unchanged (106 passed).

---

## [Unreleased] – 2026-12-23 – Cash-flow check: naked hedge and repeated downtrend half-sell fixed (F18–F20); custom agents and skills

### Why
A cash-flow reconciliation of the research runs closed to ±0.02 USDT for spot-only runs, but hedged runs had gaps of up to −22.6 USDT. Every gap was an open short at block end. Tracing it found two engine bugs (design `.kiro/specs/stabilize-and-deploy/design.md` §2.7a). The user approved fixing them before further backtests.

### Fixed
- **F18 naked hedge** (`_process_hedge`): when grid take-profits sold the last spot while a short was open, the early return on "no positions" skipped every hedge exit rule. The short ran unmanaged and its pending recenter froze the grid. Before: 14/69 default blocks, 1,645 of 2,184 hedge-open bars (75%) with no spot, worst −37.8 USDT. Now a hedge with no spot is closed with reason `NO_SPOT`. Live impact: prevents an unmanaged short on the exchange.
- **F19 repeated downtrend half-sell** (`_maybe_recenter_grid`, `_manage_hedge_exit`, new `_rebuild_after_dropped_pending`): when no hedge opened (D1 path) or a hedge exit (MAX_LOSS/TP/SL_REVERSAL/REVERSAL_CUT/NO_SPOT) dropped the pending recenter, the old grid stayed and the next bar sold half the remaining spot again. Now a downtrend recenter always ends with a grid at the current price (`_rebuild_grid`, positions kept). Supersedes D1 "keep current grid"; the spot-only special case from R9 is now the rule for all modes.
- **F21 failed hedge close** (`_process_hedge`, `_manage_hedge_exit`; found by the `grid-reviewer` agent): in live mode a rejected close kept the hedge, but MAX_LOSS / SL_REVERSAL / REVERSAL_CUT still cleared the pending recenter (repeat half-sell possible again) and TP still sold spot against an unrealized hedge profit. Now each branch returns when the hedge is still open and retries next bar. Backtest results unchanged (backtest closes do not fail).
- **F20 report** (`backtest_report._metrics`): adds `hedge_open_pnl`, `cashflow_gap` (must be ≈ 0), `hedge_naked_bars`, `down_half_sells`, `down_rebuilds_after_hedge`. Returns were already correct (equity included the open short); only the PnL split did not add up.

### Behavior change: before → after, same 69 blocks (`reports/hedge-tp2/` → `reports/hedge-tp2-fixed/`)
| Variant | Mean | Median | Worst | Profitable | Down (19) | Drift (25) | Paired Δ |
|---|---|---|---|---|---|---|---|
| liquidate (default) | −2.25% → −2.24% | −1.63% → −1.53% | −8.61% → −10.69% | 13 → 13 | −4.61% → −5.05% | −2.21% → −1.83% | +0.01 pp (24 better / 18 worse) |
| liquidate + tp2 | −2.02% → −1.99% | −1.48% → −1.24% | −8.49% → −10.36% | 16 → 21 | −4.63% → −5.00% | −1.86% → −1.56% | +0.03 pp |
| liquidate + gate:buy | −1.75% → −1.65% | −1.39% → −1.27% | −6.41% → −9.10% | 15 → 16 | −3.53% → −3.55% | −1.64% → −1.41% | +0.10 pp (28/14) |
| liquidate + gate:buy + tp2 | −1.57% → **−1.48%** | −1.37% → −1.12% | −6.23% → −9.43% | 16 → 16 | −3.50% → −3.62% | −1.43% → −1.18% | +0.08 pp (27/15) |
| carry_all | −1.67% → −1.76% | −0.23% → −0.13% | −13.98% → −16.04% | 32 → 32 | −6.57% → −7.00% | −0.14% → −0.09% | −0.09 pp |
| carry_all + tp2 | −1.49% → −1.56% | +0.03% → +0.10% | −13.94% → −16.03% | 35 → 36 | −6.57% → −6.98% | +0.05% → +0.13% | −0.06 pp |
| carry_all + gate:buy + tp2 | −1.57% → **−1.43%** | −0.59% → −0.58% | −11.78% → −15.97% | 28 → 30 | −5.58% → −5.31% | −0.50% → −0.33% | +0.14 pp |

- F18 alone on the default (`reports/fix-f18-only/`): −2.25% → −2.31%, 55/69 blocks identical.
- Means barely move; medians and drift/sideways/up blocks improve; **worst blocks get 2–4 pp worse** in crash blocks (ETH t12 −38.9%, BTC t22 −33.3%). The old frozen grid was an accidental "stop buying after a crash"; the rebuilt grid buys again and the next trigger half-sells again (default worst block: forced exits −61 → −86 USDT).
- BNB footprint (`reports/footprint-tp2-bnb-fixed/`): `liquidate + fp_buy + tp2` −0.73% → −0.62% (worst −2.73% → −2.95%); placebo −0.81…−1.03%, real minus placebo +0.29 pp (13/23), was +0.36 pp.
- All reruns: 0 errors, max |`cashflow_gap`| 0.00 USDT, 0 naked-hedge bars.

### Added (research)
- `reports/spot-only-400/` (207 runs, spot-only at `reserve 0.6` = the same 400 USDT grid as the default; unaffected by F18/F19): `carry_all + nohedge + tp2` −1.52% (worst −15.43%), `liquidate + nohedge` −2.02% (worst −10.94%, down −4.83%) vs default −2.24% (down −5.05%). At equal spot capital the hedge adds nothing measurable; the earlier "no hedge hurts" result (§7) came from the larger spot share (70%).

### Added (agent setup)
- Custom agents `.kiro/agents/grid-engineer.md`, `grid-researcher.md`, `grid-reviewer.md` (Markdown + YAML front matter): scoped tools, permission rules (no `.env`, no `bot-live`/`preflight`, no `podman machine`, no `git push`; reviewer is read-only; researcher cannot write `grid_bot/`).
- Project skills `.kiro/skills/grid-backtest-study`, `grid-engine-fix`, `cashflow-audit` (this repo's methodology, fix workflow and the cash-flow identity).
- Installed skills (skills.sh, `wshobson/agents`, audits Safe / 0 alerts / Low): `backtesting-frameworks`, `python-testing-patterns` in `.agents/skills/`, pinned in `skills-lock.json`.
- MCP: `mcp-server-git` (official reference server) per agent, run as `uvx --offline` from the uv cache (no proxy at runtime); reviewer and researcher get read-only git tools, engineer also `git_add`. Agents also use the existing `fetch` and AWS documentation servers from the user `mcp.json`.

### Tests
- `tests/test_cashflow_fixes.py`: 8 tests (F18 ×2, F19 ×3, F21 ×2, F20 ×1); each F18/F19/F21 test fails on the previous code. Result: **106 passed**.
- Review: `grid-reviewer` agent on the F18–F20 diff: nothing blocking; F21 fixed; remaining notes are test-coverage gaps and report field naming.

---

## [Unreleased] – 2026-12-23 – Hedge on + take profit 2 spacings on the lowest-risk gates (D15 option 1)

No code change; new result sets only. Defaults unchanged.

### Added
- `reports/hedge-tp2/`: 69 blocks × 7 variants = 483 runs, 0 errors (`liquidate`, `carry_all`, `gate:buy`, each with tp 1 and 2).
- `reports/footprint-tp2-bnb/`: 23 BNB blocks × 5 variants = 115 runs (`liquidate`, `fp_buy`, each with tp 1 and 2, plus `carry_all + fp_buy + tp2`).
- `reports/footprint-tp2-placebo-shift{168,336,504}/`: `liquidate + fp_buy + tp2` with features shifted 7/14/21 days, 69 runs.
- `paired.md` in both main folders: paired differences per block and label.
- Check: the tp1 baselines reproduce the earlier runs exactly (`liquidate` −2.25%, `liquidate + gate:buy` −1.75%, `carry_all` −1.67%).

### Findings (details in `reports/README.md` §8)
- tp2 helps every hedged variant by a small, consistent amount: +0.18 to +0.24 pp per block, better in 54–62 of 69 blocks. The gain is in drift/sideways/up; down blocks are unchanged (−0.02 to +0.02 pp).
- Mechanism: about 20% fewer buys (e.g. 71 → 57 per block), so fewer fees and smaller forced exits (−32.9 → −29.7 USDT); grid TP income is slightly lower (+14.4 → +12.9).
- New best results: `carry_all + tp2` −1.49% mean (worst −13.94%, 35/69 profitable, median +0.03%); `liquidate + gate:buy + tp2` −1.57% (worst −6.23%); BNB `liquidate + fp_buy + tp2` −0.73% (worst −2.73%).
- Footprint placebo with tp2: real minus mean placebo +0.36 pp (13/23 blocks), the same as without tp2. The footprint gain is still mainly from trading less.
- No variant is profitable on average.

---

## [Unreleased] – 2026-12-23 – Spot-only grid, Volume-Profile spacing, wider take-profit (D14 option 1)

### Added
- **`hedge_enabled`** (`HEDGE_ENABLED`, default `true`; base, backtest, live, `app_runner.py`):
  - `false` = spot-only. No futures wallet: the futures margin share (30%) goes to the spot grid, so the grid gets 70% of capital instead of 40%.
  - `_process_hedge` and `_ensure_hedge_ratio` return early, so no short is ever opened.
- **`spacing_mode`** (`SPACING_MODE`, default `atr`):
  - `vp`: spacing = (VAH − VAL) / `grid_levels` from the 14-day candle Volume Profile (`OrderFlowGate`).
  - Buy levels are `VAL + k·spacing` strictly below price (`_vp_grid_levels`). ATR spacing is the fallback while the profile warms up.
  - The grid recenters when VAL or VAH moves by more than one spacing (`_vp_moved`). The ATR soft re-spacing is skipped in `vp` mode.
- **`tp_spacings`** (`TP_SPACINGS`, default `1`): take profit at `entry + tp_spacings × spacing`.
- **`_strategy_options()`** in `app_runner.py`: one place that reads `RECENTER_MODE`, `OF_GATE`, `HEDGE_ENABLED`, `SPACING_MODE`, `TP_SPACINGS` for backtest and live.
- **`backtest_report sweep --variants mode:gate[:spacing[:hedge on|off[:tp]]]`** (`parse_variant`, `variant_name`), e.g. `carry_all:buy:vp:off:2` → `carry_all+gate:buy+vp+nohedge+tp2`.
- **Report** `reports/spot-vp-grid/`: 69 blocks × 9 variants = 621 runs, 0 errors.

### Fixed (spot-only mode only)
- Downtrend recenter with no hedge: the old path (D1) keeps the current grid, so the same trigger fires again on the next bar and sells half of the remaining spot again.
- In spot-only mode the grid is now rebuilt at the current price (`_rebuild_grid`, reason `RECENTER_DOWN_NO_HEDGE`). Positions are kept.
- **Default mode is unchanged.** The same repeat can happen there when no hedge opens (no margin / notional too small). Changing it needs user approval.

### Findings (details in `reports/README.md` §7)
- No variant is profitable on average. The best spot-only variant, `carry_all + gate:buy + vp + nohedge + tp2`, has a mean of −2.30%, the same as the default (−2.25%). It wins 46/69 paired blocks but its worst block is −24.35% (default −8.61%).
- Removing the hedge hurts in down blocks: `liquidate` goes from −4.61% to −8.46%. Part of this is the larger spot share (70% vs 40%), so the hedge effect and the capital effect are mixed.
- `vp` spacing ≈ ATR spacing with `carry_all` (−2.78% vs −2.98%). It is much worse with `liquidate` (−5.03%, 4/69 profitable), because value-area moves trigger more recenters and forced sells.
- `tp2` helps slightly: +0.2 to +0.35 pp, with fewer buys.

### Tests
- `tests/test_spot_vp_grid.py`: 9 tests (capital split, no hedge ever opened, invalid options, vp levels inside the value area, warm-up ATR fallback, recenter on value-area move, `tp_spacings`, downtrend rebuild happens once, variant parse/name).
- `tests/fakes.py`: `FakeStrategy` gets `hedge_enabled`, `spacing_mode`, `tp_spacings`.
- Result: **98 passed**.

---

## [Unreleased] – 2026-12-23 – Tick-level footprint gate, BNB (step 2 of docs/Grid-Order-Flow.md)

### Added
- **`grid_bot/tools/footprint.py`:**
  - `download`: BNBUSDT spot aggTrades from `data.binance.vision`, monthly files with a daily fallback, retry with backoff on 5xx (the archive answered 503 twice). 4.3 GB in `data/aggtrades/`.
  - `build`: per-candle footprint features, all with fixed rules: buy/sell volume per 0.05% price level, longest stacked buy/sell imbalance (diagonal 3:1, ≥ 1% of volume), bullish/bearish absorption (≥ 20% of volume aggressive at the extreme 3 levels and close on the opposite half), candle POC. Output: `data/BNBUSDT_FOOTPRINT_1h.csv`.
  - `merge`: joins the features into the spot CSV.
  - Check: total volume and taker-buy volume match the klines exactly (ratio 1.0, correlation 1.0).
- **`of_gate=fp_buy|fp_exit`** (`_fp_update` state machine in `base_strategy.py`):
  - The grid turns on after bullish absorption near VAL.
  - It turns off on stacked imbalances near the range edges, or when price leaves the value area by more than 25% of its width.
  - `fp_exit` also sells all spot on a breakdown.
- **`on_bar(..., bar_features=None)`:** the backtest passes the `fp_*` columns. `LiveGridStrategy` rejects `fp_*` modes, because live has no aggTrade stream yet.
- **Reports:**
  - `reports/footprint-gate-bnb/`: 161 runs, 0 errors.
  - Placebo runs `reports/footprint-placebo-shift{168,336,504}/`: 138 runs, with the features shifted 7/14/21 days.

### Fixed
- Footprint price buckets: a price exactly on a bucket edge (e.g. 100.10 / 0.05) fell one level down because of float rounding; an epsilon was added (caught by a test).

### Findings (details in `reports/README.md` §6)
- **`liquidate + fp_buy`:** −0.82% mean, worst −2.54%. This is the best of all variants tested, against −2.22% / −8.15% for `liquidate`.
- **Placebo:** shifted signals reach −0.96% to −1.53%. Real minus placebo is +0.37 pp (14/23 blocks) for `liquidate` and +0.07 pp for `carry_all`. Most of the gain comes from trading less (the gate is off on 81% of bars), not from signal timing.
- **`fp_exit`** sells near lows and hurts.
- No variant is profitable on average.

### Tests
- `tests/test_footprint.py`: 9 tests (stacked buy/sell imbalances, absorption, volume split, gate on/off rules, NaN features, buy gate, live rejects `fp_*`).
- Result: **89 passed**.

---

## [Unreleased] – 2026-12-22 – Order-flow gate from candles (step 1 of docs/Grid-Order-Flow.md)

### Added
- **`grid_bot/strategy/order_flow.py`:**
  - `volume_profile` (VAL/POC/VAH from candles; each candle's volume is spread over its range; 70% value area).
  - `pressure` ((taker buy − taker sell) / volume).
  - `OrderFlowGate`, which returns one of the states balanced / breakdown / breakout / outside / warmup, using a 14-day profile, 6-bar pressure and thresholds of 0.10.
- **`of_gate` option** (`OF_GATE` env; base, backtest and live strategies, `app_runner.py`):
  - `off` (default, unchanged);
  - `buy`: grid buys only while balanced;
  - `exit`: same as `buy`, plus sell all spot on a breakdown (`_of_exit`).
  New counters `of_blocked_bars` and `of_exits`.
- **Taker buy volume plumbing:**
  - `on_bar(..., taker_buy_volume=None)`.
  - Backtest CSVs may carry `TakerBuyVolume`.
  - `fetch_ohlcv` now stores kline field 9.
  - The live runner forwards the kline `V` field.
  - `BACKTEST_WARMUP_BARS` (default 100); warm-up rows also feed the gate.
- **`backtest_report`:** `--gates`, `--warmup`, `--variants`; `tile --warmup`; summaries group by recenter mode + gate.
- **`reports/order-flow-gate/`:** 69 blocks × 6 variants = 414 runs, 0 errors.

### Findings (details in `reports/README.md` §5)
- **`liquidate + gate:buy`:** mean −2.25% → −1.75%, worst block −8.61% → −6.41%; down blocks +1.08 pp (16/19 better).
- **With `carry_all`:** about flat (−1.67% → −1.75%).
- **`gate:exit`:** worse overall (−2.63% / −2.90%). Candle breakdowns fire near local lows.
- No variant is profitable on average.

### Tests
- `tests/test_order_flow.py`: 9 tests (profile, pressure, gate states, range-only fallback, buy gate, gate off, exit, runner forwards `V`).
- Two test stubs accept the new `on_bar` keyword.
- Result: **80 passed**.

---

## [Unreleased] – 2026-12-22 – Backtest study: sell fees, regimes, futures data, Option A

Full write-up: `reports/README.md`.

### Behavior changes
- **Paper sells now pay `spot_fee_rate` (0.1%)**, the same as buys; before, sells were free. On the original BNB 1h dataset, return moves from −9.66% to −10.17% (−5.1 USDT). Live mode is unchanged (it uses real fees).
  Files: `grid_bot/base_strategy.py` (`_execute_spot_sell`).
- **Default behavior is otherwise unchanged:** `recenter_mode` defaults to `liquidate`, and backtests use spot prices for the hedge unless futures files are given.

### Added
- **Option A – `recenter_mode`** (`RECENTER_MODE` env; `BaseGridStrategy`, `BacktestGridStrategy`, `LiveGridStrategy`, `app_runner.py`):
  - `liquidate`: old behavior.
  - `carry`: a full recenter sells only profitable spot; losing positions are kept with their own targets.
  - `carry_all`: same as `carry`, and the downtrend recenter skips the half-sell (the hedge covers 100% of spot).
  Invalid values raise `ValueError`.
- **Hedge price hook `_hedge_price()`.** All hedge sizing, orders, PnL and equity use it. It returns the spot price in the base class; backtests with futures data return the perpetual close of the bar (spot on gaps).
- **Backtest futures data.**
  - `futures_file` / `funding_file` (env `FUTURES_OHLCV_FILE`, `FUNDING_FILE`) price the hedge from perpetual candles.
  - Funding is settled every 8h into the futures wallet: a short receives `qty × mark × rate` when the rate is > 0 and pays when it is < 0.
  - New attributes `funding_pnl` and `funding_events`.
  Files: `grid_bot/backtest_strategy.py`.
- **`grid_bot/tools/fetch_ohlcv.py`:** public spot candles (`data-api.binance.vision`); with `--futures`, USDT-M perpetual candles and funding from `data.binance.vision` archive files (monthly, else daily). Months not published yet are filled with the mean of the last 90 published rates, marked `Estimated`. A premium-index estimate was tested and over-estimated Nov-2026 BNB funding about 4×, so it is not used. `EXTRA_CA_BUNDLE` supports TLS-intercepting proxies.
- **`grid_bot/tools/backtest_report.py`:**
  - `run`: one backtest with a per-bar equity curve, written to `summary.json` + `equity.svg`.
  - `windows`: picks the strongest up, strongest down and flattest windows.
  - `sweep`: parallel parameter, mode and futures grid, written to `results.json` + `results.md`.
  Each run uses a unique `backtest_<id>_` table prefix and drops its tables afterwards.
- **`reports/`:** study results (see the README there).

### Findings (details in `reports/README.md`)
- **Losses come from forced spot sells on recenter.** Over 144 runs, no down-market run was profitable, and the hedge covered 2.4% of forced-exit losses.
- **Perpetual prices + funding change returns by −0.02 pp on average (max 0.43 pp)**, so the conclusion stands.
- **Option A:** `carry` helps sideways/up (up 12/12 profitable) and hurts down; overall it matches `liquidate`. `carry_all` is best sideways/up but −21.75% average and −30% worst in down markets. Option A only pays off with a real downside hedge (Option B).

### Added (re-test with fixed regime labels)
- **`backtest_report tile`:** back-to-back blocks whose traded periods don't overlap (default 720 bars + 100 warm-up). Every block is labeled by net change (down ≤ −10%, up ≥ +10%, sideways ±3%, otherwise drift), and the tool records the share of bars the strategy's EMA rule calls down or up.
- **`backtest_report summarize`:** per-label × per-mode statistics, paired deltas against `liquidate`, and a per-date-block table.
- **`reports/tiles-30d-perp/`:** 72 blocks × 3 modes = 216 runs (perp + funding, default params, 0 errors).
  - Mean return: liquidate −2.25%, carry −1.90%, carry_all −1.79%.
  - `carry_all` is better in non-down blocks and worse in 13/20 down blocks (−1.42 pp).
  - No mode is profitable on average.
  - The down blocks come from 9 distinct dates.

### Tests
- `tests/test_option_a_futures.py`: 8 tests (recenter modes, invalid mode, perpetual hedge price, gap fallback, funding sign and timing).
- `test_paper_sell_fee_charged`; the F9 test was updated for the sell fee.
- Result: **71 passed**.

---

## [Unreleased] – 2026-12-22 – Testnet hand-off package

The development Mac must not be used to reach the Binance testnet. The authenticated ≥ 24 h testnet run is handed off to another machine.

### Added
- `docs/TESTNET_RUNBOOK.md`: step-by-step run on another machine. It covers keys, funding, One-way futures mode, build, preflight, start, the restart and reconnect tests, how to collect results, troubleshooting by Binance error code, and safety rules. The "done" table maps to Requirement 9.7.
- `compose.yaml`, new service `bot-live`:
  - `MODE=live` with `BINANCE_ENV=testnet` and `ALLOW_MAINNET=false` fixed.
  - Keys and strategy settings come from `.env` via compose interpolation.
  - `restart: unless-stopped`, 60 s stop grace, table prefix `testnet_`, `LOG_SINK=stdout`.
- `.env.example`: template for the 4 testnet key variables and the strategy settings (no secrets).
- `grid_bot/tools/preflight.py`: read-only checks before a run; places no orders. Checks the environment guard, that keys are present, market rules, spot and futures balances against the bot budget, futures One-way mode, futures position read, and DynamoDB. Exit code 1 on any FAIL.
- `grid_bot/tools/status.py`: run summary from DynamoDB (last candle, saved positions/hedge/budget, order counts, latest balances; `STATUS_JSON=1` dumps the state).

### Changed
- `.gitignore`: `venv/` → `.venv/`.

### Verification
- `pytest`: 62 passed.
- `podman-compose config` renders `bot-live` with testnet fixed.
- `podman-compose run --rm bot-live python -m grid_bot.tools.status` works inside the rebuilt image (checked against the local backtest tables).
- Preflight logic checked against a fake exchange (no network): an underfunded futures wallet and Hedge Mode are both reported as FAIL with exit code 1.
- Not run here against the testnet, by request.

---

## [Unreleased] – 2026-12-22 – Phase 2: live readiness (code complete, testnet run pending)

Branch `feat/dynamodb-phase1-fixes`. Decisions: **D4** `ORDER_SIZE_USDT` = per-order cap (recommended, applied); **D10** live uses MARKET orders; **D11** `BINANCE_ENV=testnet|mainnet`, default testnet, mainnet needs `ALLOW_MAINNET=true`.

### Behavior changes
- **Backtest results unchanged.** Same CSV and parameters as Phase 1: 160 BUY / 171 SELL records, realized −90.3662, equity 903.4306 (engine = independent count), 0 WARN/ERROR lines.
- **Live mode is a different program than before.**
  - Orders are MARKET orders, and positions come from confirmed fills.
  - State survives restarts.
  - The bot runs a WebSocket loop instead of exiting after init.
  - It refuses mainnet unless `ALLOW_MAINNET=true`.
  - `INITIAL_CAPITAL` must be > 0.

### Added
- **L1 – Robust order parsing.** `Util._build_spot_order_data` no longer raises on a real Binance create-order response, which has no `stopPrice`/`icebergQty`/`time`/`updateTime`. It uses `transactTime` and the average fill price for MARKET orders (`price` is "0"), falls back to ccxt unified fields, and returns `fee_quote` / `fee_base` from ccxt `fees` or Binance `fills`.
  Files: `grid_bot/utils/util.py`.
- **L2 / D10 – Fill contract.** The base class creates a position only from a confirmed fill (`_spot_fill`). Live entry = average fill price; qty = executed − base-asset fee; cost = quote + quote fee. If nothing filled, the level stays open and the budget is untouched. Paper modes keep the old fee model, so backtests are unchanged.
  Files: `grid_bot/base_strategy.py`, `grid_bot/live_strategy.py`.
- **L2 / L11 – One sell executor.** `_execute_spot_sell` + `_remaining_after_sell` are used by all 6 sell paths (grid TP, recenter up/down/full, rebalance, emergency cut). A failed or unfilled sell keeps the position; a partial fill keeps the remainder; a remainder below the exchange minimum notional is dropped as dust.
  Files: `grid_bot/base_strategy.py`.
- **L3 – Exchange rules.** `ExchangeSync` rewritten:
  - Market buy by cost and market sell by quantity, rounded down with `amount_to_precision`.
  - Minimum-notional checks before sending.
  - Futures market short / reduce-only close.
  - `fetch_futures_short`, `fetch_ohlcv`.
  - `FUTURES_SYMBOL=BNB/USDT` resolves to the perpetual `BNB/USDT:USDT`. The futures client also lists the spot pair; verified on the testnet.
  - Removed the unused limit-order helpers.
  Files: `grid_bot/exchange.py`.
- **L4 – State persistence.**
  - New `strategy_state` table (`grid_bot/database/strategy_state.py`) holds one JSON snapshot per symbol: positions, hedge legs, pending recenter, recovery flag, budgets, realized PnL, grid group/spacing.
  - Live saves after every bar, fill and hedge change, and loads at start.
  - Reconcile on start: spot positions are scaled down if the account holds less base asset; a hedge is adopted, resized or dropped to match the exchange short.
  - After a grid reload, levels held by an open position are marked filled, so a restart does not re-buy them.
  Files: `grid_bot/live_strategy.py`, `grid_bot/base_strategy.py`.
- **L5 – Live runner.** New `grid_bot/live_runner.py`:
  - REST backfill of indicator history (no trading); the still-open candle is skipped.
  - Kline WebSocket with one `on_bar` per closed candle (candle open time, same as backtest/ccxt). Duplicates are ignored; gaps are backfilled before trading the new bar.
  - Reconnect with exponential backoff (max 60 s).
  - `on_bar` runs in an executor so WebSocket pings keep flowing.
  - SIGTERM/SIGINT finish the current bar, save state and exit.
  `app_runner.py` live mode now starts it. The old `connect_and_listen` / `_process_tick` code is removed.
  Files: `grid_bot/live_runner.py`, `app_runner.py`.
- **L6 / D4 – Capital.**
  - The bot tracks its own budget in all modes. In live, `_spendable_spot` / `_spendable_futures` clamp the budget to the exchange free balances, so the bot never uses the whole wallet.
  - `ORDER_SIZE_USDT` caps each order (0 = no cap); the backtest reads it too (default 0).
  Files: `grid_bot/base_strategy.py`, `grid_bot/backtest_strategy.py`, `app_runner.py`.
- **L7 – Balance throttle.** Live fetches exchange balances at most once per bar, plus again after its own fills.
  Files: `grid_bot/live_strategy.py`.
- **L8 – Real hedge fills.** `_io_open_hedge_short` may return `{"price", "qty"}` (live market fill); margin and leg records use the fill. `_io_close_hedge` returns the close price or `None`; on `None` the hedge is kept (no untracked short) and a full recenter aborts.
  Files: `grid_bot/base_strategy.py`, `grid_bot/live_strategy.py`, `grid_bot/backtest_strategy.py`, `grid_bot/interface/io_interface.py`.
- **L9 / D11 – Environment guard.** `resolve_binance_env()`: testnet default, mainnet only with `ALLOW_MAINNET=true`. `demo` is rejected because ccxt 4.4.90 has no Binance demo URLs.
  Files: `grid_bot/exchange.py`.
- **L10 – `LOG_SINK=stdout|dynamodb`.** `stdout` creates no logs table; use it on ECS (CloudWatch). Default is unchanged.
  Files: `grid_bot/database/logger.py`.

### Fixed
- `_emergency_partial_cut` called `_snapshot_account_balance` without the required `side` (TypeError). It now passes `side="SELL"`.
- Partial-sell loops (downtrend half, emergency cut) tried to sell a float residue (`2e-17`) after the target was met. They now stop at `1e-12`.

### Tests
- New `tests/test_phase2_live.py`: 25 tests with a fake exchange, fake ccxt client and fake WebSocket. They cover L1–L11, D4, D10, D11, the runner (open/duplicate/gap candles, backfill bounds, stop + save) and the logger sink.
- `FakeStrategy._io_close_hedge` returns the close price (new contract).
- Result: **62 passed**.

### Verification
- `pytest`: 62 passed.
- Backtest (host, DynamoDB Local): identical to Phase 1 (see above).
- Container backtest (rebuilt arm64 image, `podman-compose run --rm bot`): exit 0, 0 ERROR, 0 WARN, 160 buys, 12 hedge closes (same as Phase 1).
- Public Binance testnet, no API keys:
  - Markets load for spot and futures. Min notional is 5 USDT on both. Step size is 0.001 on spot and 0.01 on futures.
  - `fetch_ohlcv` returns 1h candles.
  - The kline WebSocket `wss://stream.testnet.binance.vision/ws/bnbusdt@kline_1m` delivers messages.
- **Not done yet:** an authenticated testnet run (orders, balances, futures position) and the ≥ 24 h run with a restart. Both need testnet API keys from the user.

### Notes
- On this Mac, Python HTTPS to Binance needs the corporate CA added to the certifi bundle (`REQUESTS_CA_BUNDLE` with the Krungsri bundle alone fails). Not needed on AWS.

---

## [Unreleased] – 2026-12-22 – Phase 1: engine and backtest correctness

Base commit: `5438513`. Branch `feat/dynamodb-phase1-fixes`, pushed to GitHub `origin` (not merged). D1 and D2 confirmed by the user on 2026-12-22.

### Behavior changes (backtest results are different)
Backtest numbers before and after the fixes are **not comparable**: the old engine computed indicators from stale history and mis-counted equity. Same CSV (`BNBUSDT_1h.csv`, 1400 traded bars, BNB 760 → 443), same parameters (capital 1000, 10 levels, ATR × 1.0, reserve 0.3):

| Metric | Before (HEAD engine) | After |
|---|---|---|
| Spot BUY / SELL records | 44 / 45 | 160 / 171 |
| Futures rows | 8, all left `OPEN` | 14, all `CLOSED` with PnL |
| Engine equity at end | 647.89 (futures wallet missing) | 903.43 |
| Equity counted independently (all wallets) | 945.11 | 903.43 (matches engine) |
| First equity snapshot | 699.86 (should be ≈ 1000) | 999.86 (= 1000 − 0.136 fee) |
| Spot SELL record price | entry price | sell price |
| Realized grid PnL | −45.30 | −90.37 |

Strategy profitability was not a Phase 1 goal; these numbers are a baseline for later tuning.

### Fixed
- **F1 – Backtest history never grew.** Each bar now gets a rolling window of the previous `BACKTEST_HISTORY_BARS` rows (default 250), ending at the previous bar. Before: the first 100 rows were reused for every bar.
  Files: `grid_bot/backtest_strategy.py`.
- **F2 – Live indicator history was reversed.** DB history (newest-first) is now sorted oldest-first, and a stored copy of the current bar is dropped before TR/ATR/EMA.
  Files: `grid_bot/base_strategy.py` (`_calc_atr_ema`).
- **F3 – Downtrend recenter fired on the same bar.** A pending recenter is now fulfilled only on a later bar and only with hedge PnL > 0. Before: hedge PnL was exactly 0 on the opening bar, which passed the `>= 0` check and sold all spot at the low.
  Files: `grid_bot/base_strategy.py` (`_manage_hedge_exit`).
- **F4 – Downtrend recenter repeated every bar.** `_maybe_recenter_grid` returns early while a recenter is pending. Before: it sold half of the remaining spot on every bar while the trigger held.
  Files: `grid_bot/base_strategy.py`.
- **D1 (confirmed)** – If the downtrend recenter opens no hedge, the bot keeps the current grid and sets no pending recenter. `_close_hedge` also clears any pending recenter so it cannot get stuck.
  Files: `grid_bot/base_strategy.py`.
- **F5 – Each hedge open was written twice.** `_io_open_hedge_short` (backtest and live) no longer writes the DB; the base class writes one row per leg. `create_hedge_open` retries with `order_id + 1` if two legs land in the same millisecond.
  Files: `grid_bot/backtest_strategy.py`, `grid_bot/live_strategy.py`, `grid_bot/base_strategy.py`, `grid_bot/database/future_orders.py`.
- **F6 – Hedge rows were never closed.** The hedge keeps a list of legs (`order_ids`); `_close_hedge` records the close for every leg with its own PnL before clearing state. `_io_close_hedge` no longer writes the DB with a fresh mock id and PnL 0.
  Files: `grid_bot/base_strategy.py` (`_ensure_hedge_ratio`, `_close_hedge`, `_record_hedge_close`), `grid_bot/backtest_strategy.py`, `grid_bot/live_strategy.py`.
- **F7 – Hedge PnL was counted twice in paper mode.** PnL now goes to the futures wallet only (`futures_available_margin += locked_margin + pnl`), not also to spot cash.
  Files: `grid_bot/base_strategy.py` (`_close_hedge`).
- **F8 – Equity ignored the futures wallet.** `_calc_equity` adds free margin + locked hedge margin + unrealized hedge PnL. `record_hedge_balance` uses the same equity; its `hedge_unreal` can no longer be undefined.
  Files: `grid_bot/base_strategy.py` (new `_calc_futures_wallet`, `_hedge_locked_margin`, `_hedge_unrealized`).
- **F9 – Paper rebalance sold spot without returning cash.** New `_paper_settle_sell` is used by every sell path (grid TP, recenter up/down/full, rebalance, emergency cut).
  Files: `grid_bot/base_strategy.py`.
- **F10 – Mock hedge sides were flipped.** Backtest opens with `SELL`, closes with `BUY`; a failed open returns `None`.
  Files: `grid_bot/backtest_strategy.py`.
- **F11 – Backtest read balances from shared DB rows.** Backtest `_io_refresh_balances` is a no-op; in-memory capital is the source of truth.
  Files: `grid_bot/backtest_strategy.py`.
- **F12 / D2 (confirmed) – Backtest runs polluted each other.** A backtest clears its own tables at start when `BACKTEST_RESET=true` (default), and only tables whose prefix starts with `backtest`. To keep a run for comparison, give it its own prefix (e.g. `DYNAMODB_TABLE_PREFIX=backtest_atr15_`). New `BaseDynamoRepo.delete_all_items()`.
  Files: `grid_bot/backtest_strategy.py`, `grid_bot/database/base_database.py`.
- **F13 – Backtest SELL records stored the entry price and open time.** They store the sell price and bar time.
  Files: `grid_bot/backtest_strategy.py`.
- **F14 – Live `record_hedge_balance` always failed** (missing required `side`). Passes `side="N/A"`.
  Files: `grid_bot/live_strategy.py`.
- **F15 – The `logger` argument was ignored.** `BaseGridStrategy` uses it when given.
  Files: `grid_bot/base_strategy.py`.
- **F16 – Wall-clock / local time in records.** Grid rows use the bar time (UTC); `_snapshot_account_balance` uses UTC.
  Files: `grid_bot/base_strategy.py`.
- **F17 – Backtest config was hardcoded.** `app_runner.py` reads `INITIAL_CAPITAL`, `GRID_LEVELS`, `ATR_MULTIPLIER`, `RESERVE_RATIO` (old values as defaults).
  Files: `app_runner.py`.

### Tests
- **F0 harness:** `FakeStrategy` implements `_io_refresh_balances` and has the missing attributes (`util`, `pending_recenter`, recovery and hedge settings). `FakeAccountBalance.insert_balance_with_type` accepts `side`. `FakeOhlcvData.get_recent_ohlcv` returns newest-first like the real repo. Added `tests/__init__.py`.
- **Stale tests fixed:**
  - `test_spacing_size.py` now targets `SpacingCalculator`.
  - The balance-refresh test calls `_refresh_balances_from_db_snapshot`.
  - The live sync test sets `symbol` / `symbol_future`.
  - The insufficient-capital test respects the 5 USDT minimum order.
  - The reversal-cut test uses losses below the SL/MAX_LOSS thresholds.
  - The recenter tests seed an indicator row and use a real drift trigger.
- **New `tests/test_phase1_fixes.py`:** 17 regression tests covering F1–F14 and F16, D1, and pending-clear on close. Each one fails when run against the HEAD strategy files (`base_strategy.py`, `backtest_strategy.py`, `live_strategy.py`) and passes now. The F14 test uses an autospec of the real `AccountBalance`, so it catches signature mismatches the fake would hide. F15 and F17 have no dedicated test.
- Result: **37 passed** (baseline: 20 of 20 failed).

### Verification
- `pytest`: 37 passed.
- Local backtest on the host against DynamoDB Local: no ERROR lines; equity invariants hold (table above).
- Container backtest (`podman-compose run --rm bot`) run twice: exit 0, 0 errors, 160 buys, 12 hedge closes both times. Run 2 log shows the reset of run 1's tables (e.g. `backtest_ohlcv_data: deleted 1400 items`).

### Known limitations (unchanged on purpose)
- Fills use the bar close only (D3). Spot sell fee is 0 while buy fee is 0.1%. Spacing changes do not rebuild grid prices.
- Emergency partial cut still settles paper cash even if the sell call raised (live-only impact; Phase 2).
- Live mode: all Phase 2 items (order parsing, fill tracking, precision, persistence, WebSocket runner) are still open.

---

## [Unreleased] – 2026-12-22 – Phase 0: DynamoDB and local podman stack

### Changed
- **MySQL → DynamoDB.** All repos in `grid_bot/database/` rewritten on boto3 with the same public methods and return shapes. New `BaseDynamoRepo` (shared resource, table prefix, optional auto-create, Decimal conversion, query/scan/batch helpers).
  Table keys:
  - `grid_state`: `symbol` / `grid_key` (`<group_id>#<price>`). `save_state` is now a real upsert; before, there was no unique key.
  - `ohlcv_data`: `symbol` / `timestamp`.
  - `spot_orders`: `order_id`, plus GSIs on `grid_id` and `symbol`.
  - `futures_orders`: `order_id` (N), plus a GSI on `symbol`.
  - `account_balance`: `account_key` / `record_id` (monotonic).
  - `logs`: `log_date` / `log_id`.
  New env vars: `DYNAMODB_ENDPOINT_URL`, `DYNAMODB_TABLE_PREFIX`, `DYNAMODB_AUTO_CREATE`, `AWS_REGION`. Removed: `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `DB_PORT`, `DB_POOL_SIZE`.
- **`requirements.txt`** reduced to 6 runtime packages. The old file listed every package twice, was missing the MySQL driver, and included Jupyter. Dev/notebook packages moved to `requirements-dev.txt`.
- **README:** database, env and local stack sections updated.

### Added
- `Containerfile` (python:3.12-slim, arm64, non-root uid 10001, optional `--secret id=ca` for TLS-intercepting proxies; the CA is not stored in the image).
- `compose.yaml` (DynamoDB Local with a persistent volume + bot in backtest mode, tables prefixed `backtest_`).
- `.containerignore`.
- `.kiro/steering/` (`product.md`, `tech.md`, `structure.md`) and `.kiro/specs/stabilize-and-deploy/` (`requirements.md`, `design.md`, `tasks.md`).

### Verification
- Every repo method checked against DynamoDB Local (upserts, ordering, deletes, unique `order_id`, NaN handling, logger).
- Container backtest: 1400 bars in ~20 s, exit 0, rows written to every table.
