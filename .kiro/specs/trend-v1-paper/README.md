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

## Rules for all sections
- Public GET endpoints of `api.binance.th` only. No key, no signed endpoint, no order or account endpoint, no live mode.
- No CSV, no sweep, no change of a locked `trend_v1` constant. All 20 config hashes in `reports/trend-v1-study/runs.json` stay identical.
- Tests are offline (mocked HTTP). One test file for this spec: `tests/test_trend_v1_paper.py` (user decision 2026-12-30; test names carry the section prefix `test_r01_` … `test_r04_`). `tests/test_trend_db.py` is updated for the schema bump.
- Git identity: `kungdevz` / `kungdevz@users.noreply.github.com`.

## Out of scope
Authenticated or live calls, real or simulated order-book fills, a scheduler or service unit, alerts, hosting, Earn (`r_earn = 0.0`), `trend_v2` paper mode.

## Next session (handoff)
**Status (2026-12-30): R1 to R4 done on `feature/binance-th-paper`, not merged.** Default `pytest` 275 passed (35 new). The runner has not been run against the live API yet (only the one-time schema check with curl).
- Next step (user): first live `init` on a host that may reach `api.binance.th`, then hourly `step` (cron and graduation checks in `docs/ARCHITECTURE_DB_AND_INFRA.md` section 5).
- Decided 2026-12-30: graduation thresholds approved (at least 90 days continuous running, at least 8 closed positions per profile, user review of performance and conservation logs). Merge to `main` approved.
- Open decision: host for the hourly job.
- Test: `uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest --with requests python -m pytest -q -p no:cacheprovider tests/test_trend_v1_paper.py tests/test_trend_db.py > /tmp/paper_tests.log 2>&1` as its own tool call, then read the tail.
- Spec deviation (user request): one test file for all four sections instead of one per section.
