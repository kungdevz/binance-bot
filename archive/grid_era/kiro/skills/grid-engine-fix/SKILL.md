---
name: grid-engine-fix
description: Current engine only (BaseGridStrategy). Fix a bug or add an opt-in option in grid_bot/base_strategy.py, backtest_strategy.py, live_strategy.py with a design entry, regression test and before/after evidence. Use when changing strategy logic, hedge handling, recenter paths, accounting, or the I/O contract of the current engine. For grid_bot/strategy/pyramid/ use the pyramid-grid skill.
---

# Grid engine fix

## Order of work
1. **Design first.** Add the fix to `.kiro/specs/stabilize-and-deploy/design.md` (engine bugs: next F-number, status table §0 + a section with cause, measured impact, fix, alternatives) or `.kiro/specs/strategy-research/design.md` (new strategy options). Add tasks in the matching `tasks.md`.
2. **Regression test** in `tests/` with the fakes in `tests/fakes.py` (no DB, no network). The test must fail on the old code and pass on the new code. Check it: `git stash push -q <file>`, run the test, `git stash pop -q`.
3. **Fix** at the narrowest layer.
4. **Full suite:** `uv run --offline --no-project --python 3.12 --with-requirements requirements.txt --with pytest python -m pytest -q -p no:cacheprovider tests`
5. **Evidence:** rerun the affected backtest variants (skill `grid-backtest-study`) and report before/after per variant. When two fixes interact, measure the first one alone.
6. **Document:** `CHANGELOG.md` `[Unreleased]` (what, why, files, verification, before/after numbers), design status → Done, tasks checked, steering if behavior or commands changed.

## Engine rules
- Strategy logic in `BaseGridStrategy`; exchange/mock side effects only in `_io_*` of `BacktestGridStrategy` / `LiveGridStrategy`.
- I/O contract: `_io_place_spot_*` return the order record (`{}` = no fill); `_io_open_hedge_short` returns a price or `{"price","qty"}`; `_io_close_hedge` returns the close price or `None` (failure → keep the hedge). All spot sells go through `_execute_spot_sell`.
- Hedge prices go through `_hedge_price()`; never compute hedge PnL from the spot price.
- Budget fields (`available_capital`, `realized_grid_profit`, `futures_available_margin`) are tracked from fills in all modes; live clamps at use time. Never overwrite the budget with a balance refresh.
- New options are opt-in with the old behavior as default; add the attribute to `FakeStrategy`; accept extra `on_bar` keywords in test stubs. Changing a default needs explicit user approval.
- Hedge exits that drop `pending_recenter` must leave a grid at the current price (F19). A hedge must never stay open with no spot (F18).
- Live orders are MARKET orders; `BINANCE_ENV=testnet` by default; never set `ALLOW_MAINNET=true`.

## Editing `base_strategy.py`
The editor sometimes fails to save this file right after a script edited it. For larger edits use a Python patch script that asserts each `old` string matches exactly once before replacing, then run the tests. Keep existing Thai comments; write new code and comments in English.
