---
inclusion: fileMatch
fileMatchPattern: "**/*.py"
---
# Tech stack and commands

## Stack
- Python 3.12, pandas, numpy, `sqlite3` (standard library) for persistence, `requests` for public data downloads. No exchange client library yet (not needed until live code exists).
- Platform: Windows / PowerShell development computer. No database server, no container needed for backtests or the SQLite store.
- Hosting for a live bot is undecided (`docs/ARCHITECTURE_DB_AND_INFRA.md`, section 4).

## Commands (PowerShell, repo root)
```powershell
# unit tests: default `pytest` runs only tests/ (pyproject norecursedirs skips archive/, reports/, data/, .worktrees/)
uv run --no-project --python 3.12 --with pandas --with numpy --with pytest --with requests python -m pytest -q -p no:cacheprovider > $env:TEMP\tests.log 2>&1
Get-Content $env:TEMP\tests.log -Tail 25

# public data (spot klines with QuoteVolume; perp klines + funding)
$env:PYTHONPATH = "."
uv run --no-project --python 3.12 --with pandas --with requests python -m grid_bot.tools.fetch_ohlcv BTCUSDT --interval 1h --quote-volume --start 2021-08-14 --end 2026-12-22 --out data/BTCUSDT_1h.csv
```
- Run `pytest` as its own tool call, redirected to a temp log, then read the tail. Prefix read-only commands with `rtk` (`~/.kiro/steering/rtk.md`).
- Shell: PowerShell 7. Line continuation is a backtick; set env vars with `$env:NAME = "value"`; commands starting with `$var = ...` may lose their output in the agent shell, so start such calls with another statement.
- CSVs live in `./data/` (gitignored). Spot: `Time,Open,High,Low,Close,Volume,TakerBuyVolume,QuoteVolume`; perp: `Time,Open,High,Low,Close,Volume`; funding: `Time,Rate,Estimated` (epoch ms).

## Research rules
- Data sources: public market data only (`api.binance.th`, `data-api.binance.vision`, `data.binance.vision`). Never call account or order endpoints without the user's explicit approval.
- A one-shot study runs once, with a `PLAN.md` and `runs.json` (run-set hash over every config hash, CSV SHA-256, span, filters, code fingerprint) committed and clean before the run; a marker file blocks a second run (`trend_v1_report.py` is the model).
- Zero parameter sweeps. No retuning on spent spans. Costs: 0.10% taker per side plus 2 bps slippage, stress at 1.5x.
- Cash-flow audit before any verdict: book and coin gaps ≤ 1e-9 per bar.
- Check derived data against a source of truth before using it.
- Each result set goes to `reports/<name>/` and is summarized in `docs/BACKTEST_RESULTS.md` and `CHANGELOG.md`.

## Coding conventions
- Active code never imports from `archive/`. Shared helpers go to `grid_bot/core/`.
- SQLite: parameterized queries only; UTC ISO-8601 timestamps via `utc_iso()`; idempotent writes keyed by `client_order_id`; no secrets in the DB.
- Each bug fix gets a regression test in `tests/` that fails on the old code. One test file per spec section.
- Backtest decisions use only data known at the bar close and execute at the next open (no look-ahead).
- New code and docs in English.
