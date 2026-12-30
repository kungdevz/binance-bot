# Spec: trend_v1 Binance TH public paper / shadow runner
Branch `feature/binance-th-paper`, from `main` `b370aa2` (tag `v2.1-trend-studies-complete`).

## Introduction
A deterministic, read-only forward paper runner for `trend_v1` on `BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT` (portfolio, shared cash). It reads only unauthenticated public REST endpoints of `https://api.binance.th` (`/api/v1/time`, `/api/v1/exchangeInfo`, `/api/v1/klines`), holds no API key, places no order, and keeps all state in the SQLite store `grid_bot/db/trend_store.py` with `mode = 'PAPER'`. Two shadow profiles run side by side in one database file, keyed by `strategy_id`:

| Profile | `strategy_id` | `risk_per_trade` | `w_max` | Role |
|---|---|---|---|---|
| `r10` | `trend_v1_r10` | 0.01 | 0.25 | Reference control: the studied `trend_v1` portfolio config (same config hash) |
| `r20` | `trend_v1_r20` | 0.02 | 0.35 | Scaled candidate, forward data only |

No historical CSV is read and nothing is tuned. The `trend_v1` study spans are spent (NO-GO, `docs/BACKTEST_RESULTS.md` section 1); `r20` is observed on forward data only and a live decision on it needs its own PLAN.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | [Optional forward risk fraction, zero hash impact](r01-risk-fraction/requirements.md) | `r01-risk-fraction/` | Done |
| R2 | [Binance TH public market-data client](r02-public-client/requirements.md) | `r02-public-client/` | Done |
| R3 | [Store schema v2: klines, paper state, nested transactions](r03-paper-store/requirements.md) | `r03-paper-store/` | Done |
| R4 | [Paper engine and CLI (`init`, `step`, `status`), docs](r04-paper-runner/requirements.md) | `r04-paper-runner/` | Done |
| R5 | [Hourly GitHub Actions runner, `paper-state` branch, e-mail reports](r05-github-actions/requirements.md) | `r05-github-actions/` | Done; first manual run OK 2026-12-30 (Binance TH answers GitHub runners) |
| R6 | [Human-readable e-mail report with a summary](r06-email-report/requirements.md) | `r06-email-report/` | Done; user check of the next e-mail pending |

## Rules for all sections
- Public GET endpoints of `api.binance.th` only. No key, no signed endpoint, no order or account endpoint, no live mode.
- No CSV, no sweep, no change of a locked `trend_v1` constant. All 20 config hashes in `reports/trend-v1-study/runs.json` stay identical.
- Tests are offline (mocked HTTP). One test file for this spec: `tests/test_trend_v1_paper.py` (user decision 2026-12-30; test names carry the section prefix `test_r01_` … `test_r04_`). `tests/test_trend_db.py` is updated for the schema bump.
- Git identity: `kungdevz` / `kungdevz@users.noreply.github.com`.

## Out of scope
Authenticated or live calls, real or simulated order-book fills, a service unit, hosting other than GitHub Actions (R5), Earn (`r_earn = 0.0`), `trend_v2` paper mode.

## Next session (handoff)
**Status (2026-12-30): R1 to R5 done and on `main`.** Default `pytest` 276 passed. First live `init` ran locally (both profiles, 40,000 USDT, 3,125 bars per symbol from 2026-08-22, last bar 2026-12-30 04:00 UTC) and was pushed as the single commit of branch `paper-state`.
- First manual run 2026-12-30: `step` succeeded on a GitHub runner (Binance TH reachable), `paper-state` updated; Gmail login failed once (`535-5.7.8`), fixed by the user with an App Password. The first e-mail was the raw console text; R6 replaces it with an HTML report.
- Code freeze 2026-12-30 (user decision): the workflow runs the code of `feature/binance-th-paper` (start tag `trend-v1-paper-v1.0`), not `main`. During the 90-day test: fixes only on that branch, each with a CHANGELOG entry and a new tag `trend-v1-paper-v1.N`; `main` is free for the next line. Edit `paper_runner.yml` on the branch first, then copy it to `main` (GitHub schedules read `main`).
- Next step (user): check the HTML e-mail; confirm the hourly `schedule` runs appear in the Actions tab.
- Decided 2026-12-30: graduation thresholds approved (at least 90 days continuous running, at least 8 closed positions per profile, user review of performance and conservation logs); deployment on GitHub Actions with state on `paper-state`.
- Found at the first live `init`: Binance TH refuses kline windows above 7 days (`-4088`); fixed in R2 with a regression test.
- Test: `uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest --with requests python -m pytest -q -p no:cacheprovider tests/test_trend_v1_paper.py tests/test_trend_db.py > /tmp/paper_tests.log 2>&1` as its own tool call, then read the tail.
- Spec deviation (user request): one test file for R1 to R4 instead of one per section; R5 is workflow configuration, verified by the first manual run.
