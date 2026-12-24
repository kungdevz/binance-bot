# Spec: Pyramid VWAP-ATR-ADX grid (backtest only)

Source manual #[[file:docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md]] · results #[[file:docs/BACKTEST_RESULTS.md]]


## Next session (handoff)
- Done: R1 spec, R2 data (commit 4260145), R3 indicators (12 tests), R4 grid math (`grid_math.py`, 15 tests), R5 fills (`fills.py`, 25 tests), R6 engine/ledger (`config.py`, `engine.py`, 19 tests), R7 locks (`state_machine.py`, 18 tests), R8 base and resets (`session.py`, 26 tests; `run_backtest` now lives in `session.py`), R9 metrics (`metrics.py`, `tools/pyramid_report.py`, 26 tests), R10 validation (`validation.py`, `tools/pyramid_guard.py`, 24 tests), R11 calibration (`tools/pyramid_calibrate.py`, 12 tests; NO-GO). Work branch: `strategy-concept`, worktree `.worktrees/strategy-concept` (data CSVs stay in the main checkout's `data/`). Data in `data/*_1h_pyr_{calib,holdout}.csv` (gitignored).
- Next: decision after the R11 NO-GO (`reports/pyramid-calibration/summary.md`): all 24 settings auto-rejected (equity MDD 40–71% vs limit 30%; hold X itself draws down 32–41%). R12 (hold-out) must not run on this design. Plan agreed with the user: (2) fold the follow-up diagnostics in (`reports/pyramid-calibration/diagnostics.md`, commit 6b8f344; grid-reviewer verdict on them pending, partial Part A: no blocking findings, NO-GO follows the PLAN), then (1) write a revised design as a new `reports/<name>/PLAN.md` committed before any run. Diagnostics (calibration data, 2 of 24 settings, unreviewed numbers): max drawdown is mostly the base inventory (80–95% of the price loss; caveat: lots merged into base at resets count as base); ETH/BNB shortfall vs hold X is partly exposure timing (ETH W168) and mostly trading/fee residual elsewhere; lowering X alone fails (X = 0 still draws down 41–61%); the opt-in `trend_exit` (sell at a buy lock, re-enter at unlock) brings DDR under 3.5 on 3/3 coins in 8 of 9 exit runs (partly mechanical: realized losses) and `exit all` + x 0.3 gets 2/3 coins under 30% MDD; BNB stays ≥ 40%. Before the PLAN: check why BNB stays high, try a faster exit trigger (ADX rise alone, VWAP break), decide whether DDR stays an auto-reject. Every variant tried must be listed in the PLAN; the hold-out stays untouched.
- Test: `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_pyramid_r11_*.py (the R11 file)` (offline `--with-requirements requirements.txt` fails: aiodns not in uv cache)
- Model: Auto (Effort default). Reviews with grid-reviewer: Sonnet 5.5. Per-section model: index table below.
- Open decisions: D-R11, what to do after the NO-GO (options in the Next line above). Hold-out guard needs `reports/<name>/PLAN.md` committed with `Config hash:`; `pyramid_report hash` prints it.
## Introduction
The current bot (`BaseGridStrategy`) is a 100% USDT, buy-only grid that recenters with forced sells. Forced sells are its main loss; no tested variant is profitable on average, and over 2021-12 → 2026-12 every variant loses 19–37% (`docs/BACKTEST_RESULTS.md`).

`docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md` (the manual; the Thai copy has the same structure) describes a spot design that never force-sells: it holds coin from the start, one buy and one sell trigger trail the last fill, the center is a rolling VWAP, range and spacing come from ATR, ADX drives a 5-state lock machine, and sell profits go to a cash-flow wallet.

This spec builds that design as a new opt-in strategy and validates it on data no study has used, against the right benchmark. Decisions were agreed with the user on 2026-12-23. Section Rn is implemented by Task n.

Each section has its own folder with three small files: `requirements.md`, `design.md`, `tasks.md`. Folders are numbered `r01`–`r12` so they sort in order. The Model column is the model to select in the chat picker for that task (Opus 2×, Auto 1×, Haiku 0.06× under 100K tokens).

| Section | Title | Folder | Status | Model |
|---|---|---|---|---|
| R1 | [Spec and scope](r01-spec-scope/requirements.md) | `r01-spec-scope/` | Done | Auto |
| R2 | [Data](r02-data/requirements.md) | `r02-data/` | Done | Auto |
| R3 | [Indicators](r03-indicators/requirements.md) | `r03-indicators/` | Done | Auto |
| R4 | [Grid math](r04-grid-math/requirements.md) | `r04-grid-math/` | Done | Auto |
| R5 | [Fills](r05-fills/requirements.md) | `r05-fills/` | Done | Auto |
| R6 | [Engine core and ledger](r06-engine-ledger/requirements.md) | `r06-engine-ledger/` | Done | Opus 5.5 |
| R7 | [Locks](r07-locks/requirements.md) | `r07-locks/` | Done | Opus 5.5 |
| R8 | [Base position and resets](r08-base-resets/requirements.md) | `r08-base-resets/` | Done | Opus 5.5 |
| R9 | [Metrics and benchmarks](r09-metrics-benchmarks/requirements.md) | `r09-metrics-benchmarks/` | Done | Auto |
| R10 | [Validation harness](r10-validation-harness/requirements.md) | `r10-validation-harness/` | Done | Auto |
| R11 | [Calibration study](r11-calibration-study/requirements.md) | `r11-calibration-study/` | Done (NO-GO) | Haiku 5.5 |
| R12 | [Hold-out and documentation](r12-holdout-docs/requirements.md) | `r12-holdout-docs/` | Not started | Haiku 5.5 |

## Review log
**2026-12-23, `grid-reviewer` vs the manual (16 findings, all addressed in the section files):**
- r09: balance drawdown can be ~0 for this design, which made DDR undefined; DDR is now n/a below 1% realized drawdown and its auto-reject applies only when defined. Weekly cash flow counts losses. Rubric: per coin, averaged, min-max across settings.
- r08: S0 target excludes the wallet; 14-day timeout; tranches live one bar and pay the spread; empty wallet at a lower reset; return needs D × (1 + M) (no flapping); sub-grid has its own lock state.
- r07: unlock also needs |D_ATR| ≤ 2.5; transition order, direct lock switch and shock priority; virtual crossings move B and p; bulk fill price and lot accounting defined.
- r06: lot stack (LIFO) and base inventory; wallet sweep = realized spread of the lot sold; lot sells use net coin; capped lots; config owned here; import ban, determinism and engine-level look-ahead tests.
- r10/r11: W ± 15% runs for all settings; calendar-month windows; warm-up overlap explained; stitched OOS labeled a selection set; config hash in the hold-out guard; go / no-go before the hold-out.
- r05: no buy-and-sell of the same lot inside one bar; adverse path reported for the winner.
- r03: ATR_1h added; single-step functions make Case 1 a direct test.
- r02/r04: hold-out warm-up and non-overlap test; BNB tick 0.0001; widen M when layer 1 is below the minimum notional (manual §3.4).
- r09/r11/r12: manual §8.1.3 regime mix, §8.3 cost-stress pass test and Category 1 screening reported; current engine compared on 2019-09 → 2021-11.

## Reference
The DGT paper (arXiv:2506.11921) is the reference for the reset and wallet rules, read from the paper text. No external code is copied.

## Out of scope
Live limit orders (post-only, cancel/replace, fill reconcile); a short hedge below the bottom; on-chain data (MVRV); 1m-candle fills; changes to the current engine.
