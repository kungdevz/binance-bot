---
name: pyramid-grid
description: Build, test and study the Pyramid VWAP-ATR-ADX grid (new strategy in grid_bot/strategy/pyramid/, spec .kiro/specs/pyramid-grid/, source docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md). Use for any work on that package, its data, its reports, its walk-forward or hold-out, or its spec folders. Not for the current engine (BaseGridStrategy).
---

# Pyramid grid

## What it is
A spot grid from the manual `docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md` (the Thai copy has the same structure; English is the source). It holds coin from the start (share X, default 0.5), keeps one buy and one sell trigger that trail the last fill, centers on a rolling VWAP, sizes range and spacing from ATR, locks buys or sells with ADX and a price-shock rule, sweeps sell profits into a cash-flow wallet that is never reinvested, and never force-sells. Backtest only.

It is separate from the current engine. Never import from `grid_bot/base_strategy.py` or the DynamoDB repos, and never change the current engine for this work.

## Where things are
- Spec: `.kiro/specs/pyramid-grid/README.md` (index and status) and one folder per section, `r01-spec-scope/` … `r12-holdout-docs/`, each with `requirements.md`, `design.md`, `tasks.md`. Section Rn is Task n.
- Code: `grid_bot/strategy/pyramid/` (`config`, `indicators`, `grid_math`, `fills`, `engine`, `state_machine`, `metrics`).
- Tools: `grid_bot/tools/pyramid_data.py` (split, check), `grid_bot/tools/pyramid_report.py` (run, sweep, walkforward, holdout, stress).
- Tests: one file per section, `tests/test_pyramid_rNN_<slug>.py` (e.g. `test_pyramid_r02_data.py`).
- Data (gitignored): `data/<SYM>_1h_full.csv` with `QuoteVolume`; `_pyr_calib.csv` (2021-11-22 minus 100 days → 2026-12); `_pyr_holdout.csv` (2017 → 2021-11-22).

## Work order for each task
1. Read the section's `requirements.md` and `design.md`. If the design does not answer a question, write the answer into `design.md` first, then code.
2. Write the section's tests first (`tests/test_pyramid_rNN_<slug>.py`), then the code.
3. When the section is finished, run only that section's test file (user preference, 2026-12-23):
   `rtk test uv run --offline --no-project --python 3.12 --with-requirements requirements.txt --with pytest python -m pytest -q -p no:cacheprovider tests/test_pyramid_rNN_<slug>.py`
   Do not run the whole suite for a Pyramid section. Run the full suite only when a change also touches shared code (current engine, `fetch_ohlcv`, `backtest_report`, `tests/fakes.py`), and then only once, before the commit.
4. Tick the section's `tasks.md`, update the README status column, add a `CHANGELOG.md` entry.

## Build rules
- **No look-ahead.** A 4h or 1d value is used only after its bar closes. Triggers for bar t are set at the close of bar t − 1. State is decided at a bar close and applies from the next bar. Every indicator gets a test that changes future bars and checks past values stay the same.
- **Manual worked numbers are tests.** Case 1 (indicators), Case 2 (pyramid schedule) and the §4 symmetry example. Where the manual's example disagrees with its own formula, the formula wins and the difference is written in the section's `design.md` (example: Case 2 layer amounts in `r04-grid-math/design.md`).
- **In memory only.** No DynamoDB, no network calls inside the engine or tests. Runs are deterministic.
- **I/O split.** The engine emits order intents through `IPyramidIO`; only `BacktestPyramidIO` exists for now. Live comes later.
- **Fills.** Grid fills are maker fills inside the bar with the penetration buffer δ; bulk fills after an unlock are taker fills with the 3-part slippage; gaps fill at the open. The buy fee is taken in coin.
- **Cash flow.** Equity = cash + coin × close + wallet (main grid, sub-grid and wallet together). Every run reports `cashflow_gap` = equity change − (realized PnL + unrealized coin PnL); it must be ≤ 0.01 USDT. A non-zero gap is a bug: stop and find it.

## Study rules
- **Freeze before reading.** Write `reports/<name>/PLAN.md` (settings, scoring, pass rule) and commit it before any result is read.
- **Fixed settings.** Tuned: W ∈ {80, 168, 336, 720} h, k ∈ {1.6, 2.0, 2.5}, K ∈ {0, 0.2}. Everything else at the manual defaults in `r11-calibration-study/requirements.md`. Do not add values after seeing results.
- **Walk-forward** on calibration data: 6-month train, 7-day embargo, 2-month out-of-sample, step 2 months, 100-day warm-up never scored, capital reset per window. Report walk-forward efficiency.
- **Score** with the manual's 100-point rubric (definitions in `r09-metrics-benchmarks/design.md`); auto-reject equity drawdown > 30%, DDR > 3.5, profit factor < 1.5, fee drag > 30%. If everything is rejected, say so; do not relax the rules.
- **Benchmarks** in every report: hold X in coin plus cash (main), buy-and-hold of the full capital, and the current engine on the same period where data allows.
- **Hold-out runs once** (2017 → 2021-11). `pyramid_report holdout` refuses an uncommitted plan and a second run; a forced rerun needs a written reason.
- **Stress** the winner: W ± 15%, 1.5× fees and slippage, adverse fill path.
- Results go to `reports/<name>/` and are summarized in `docs/BACKTEST_RESULTS.md`, `reports/README.md` and `CHANGELOG.md`.

## Data
Public market data only: `data-api.binance.vision` (klines; field 7 is the USDT quote volume) and `data.binance.vision`. No on-chain data, no account or order endpoints. Downloads need the proxy CA bundle (`tech.md`).

## Expectations
The manual's targets (profit factor ≥ 1.8, Sharpe ≥ 1.5) are the pass bar, not a forecast. The current engine's best profit factor is about 0.4. Report a fail plainly.
