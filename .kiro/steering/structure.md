---
inclusion: manual
---
# Project structure

```
grid_bot/
  core/                       shared primitives (no strategy logic)
    filters.py                spot exchange filters: Filters(step, min_qty, tick, min_notional), parse_exchange_info, get(symbol, period)
    spot_filters.json         public exchangeInfo snapshot: BTC, ETH, BNB, SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI (+ BNB 2017-2021 tick override)
    indicators.py             Wilder smoothing, true range, ATR, 1h -> 4h / 1d UTC resampling
  strategy/trend_v1/          trend_v1 (backtest): config (+ run hash, CSV guard), indicators, sizing, position, ledger, session, metrics
  db/                         SQLite persistence: trend_store.py (vault_snapshots, positions, signal_snapshots, orders_log)
  tools/fetch_ohlcv.py        public klines (+ QuoteVolume); --futures: perp klines + funding
  tools/trend_v1_report.py    plan | run | summarize for the one-shot study (reports/trend-v1-study/)
tests/                        test_trend_v1_r01..r04.py, test_trend_db.py (default `pytest` runs only these)
docs/
  TREND_FOLLOWING_V1_SPEC.md  locked math of trend_v1
  BACKTEST_RESULTS.md         active results: executive table of archived grid studies + trend studies (section 1 = trend_v1)
  ARCHITECTURE_DB_AND_INFRA.md  Binance TH rules, database, execution architecture
reports/trend-v1-study/       PLAN.md, runs.json, results.json, SUMMARY.md of the trend_v1 study
archive/grid_era/             closed Grid Trading era (code/, tests/, specs/, docs/, reports/); never imported, never run
  README.md                   index and how to reproduce (check out tag archive/grid-era-final)
data/                         downloaded CSVs and the SQLite file (gitignored)
.kiro/specs/trend-following-v1/   spec README + r01..r04 folders
.kiro/steering/               product.md, structure.md, tech.md
.kiro/agents/                 trend-engineer, trend-researcher, trend-reviewer
.kiro/skills/                 trend-engine, trend-study, trading-research-principles (+ .agents/skills: python-testing-patterns, backtesting-frameworks)
requirements*.txt            numpy, pandas, requests (+ pinned deps), pytest
CHANGELOG.md                  change log (what, why, files, verification)
```

Tags: `archive/grid-era-final` (full repository before the archive move), `archive/cashflow-harvester`, `archive/refactor-base-strategy-modes` (old unmerged branch tips), `v3.0-research-complete`, `v3.0-grid-research-closed`, `v1.0-trend-study-complete`.
