# Spec: Pure Trend-Following Bot v1 (long-only spot, asymmetric Donchian + Chandelier ATR, USDT Earn)
Source: [docs/TREND_FOLLOWING_V1_SPEC.md](../../../docs/TREND_FOLLOWING_V1_SPEC.md) (locked math, T1 to T4). Branch `trend-following-v1`, worktree `.worktrees/trend-following-v1`, from `main` after the grid research was archived (NO-GO lines in `docs/BACKTEST_RESULTS.md` §11 to §14).

## Next session (handoff)
**Status (2026-12-30): T1 to T3 done, T4 step 1 done.** `grid_bot/tools/trend_v1_report.py` (`plan` / `run` / `summarize`) and `tests/test_trend_v1_r04.py` are committed; 123 synthetic tests green (r01 28, r02 35, r03 43, r04 17). No real CSV was opened.
- **Step 2 (next):** `python -m grid_bot.tools.trend_v1_report plan` writes `reports/trend-v1-study/PLAN.md` and `runs.json` (20 runs: items P1, P2, P3, S1 x3 coins, S2 x4 coins, each at cost 1.0x and 1.5x, `r_earn` 0.0) from file names, `data/SHA256SUMS.txt` and git. Show the user PLAN.md and the run-set hash and WAIT for `approved`.
- **Step 3 (only after `approved`):** commit PLAN.md and runs.json (nothing else under `grid_bot/` may change), run `python -m grid_bot.tools.trend_v1_report run` once in the FOREGROUND as a single blocking command with output redirected to a log file, then read only the tail (user rule 2026-12-30: background jobs get killed on this machine; this overrides the tech.md fire-and-forget rule), then `summarize`, `docs/BACKTEST_RESULTS.md` section 15, CHANGELOG, root README and `product.md` status. A rerun needs `--force --reason`.
- Test (per section): `uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_trend_v1_r0N.py > <temp>\log 2>&1` as its own tool call, then read the log.
## Introduction
Daily trend entries (20-day Donchian breakout above SMA120 with ER14d > 0.30), 1% risk volatility sizing, initial 3 ATR stop that only ratchets up (Chandelier 3 ATR or 10-day low), idle cash in USDT Earn, two-vault ledger with a profit sweep to a cash-flow wallet. Single-coin (10,000 USDT) and 4-coin shared-cash portfolio (40,000 USDT) modes. Backtest only.

| Section | Title | Folder | Status |
|---|---|---|---|
| T1 | [Config, daily indicators and CSV guard](r01-config-indicators/requirements.md) | `r01-config-indicators/` | Done (2026-12-30) |
| T2 | [Volatility sizing and asymmetric trailing exit](r02-sizing-trailing-engine/requirements.md) | `r02-sizing-trailing-engine/` | Done (2026-12-30) |
| T3 | [Two-vault ledger, session and metrics](r03-ledger-session-metrics/requirements.md) | `r03-ledger-session-metrics/` | Done (2026-12-30) |
| T4 | [One-shot study: PLAN.md, run and verdict](r04-one-shot-study/requirements.md) | `r04-one-shot-study/` | Step 1 done; PLAN pending approval |

## Rules for all sections
- Zero parameter sweeps; every constant is locked in the spec. A change needs a user decision logged below first.
- T1 to T3: synthetic data only. T4: real CSVs only after `reports/trend-v1-study/PLAN.md` is committed and clean (`config.guard_path`).
- Archived packages (`harvester/`, `pyramid/`, `regime_v3/`) are never edited; pure helpers may be imported.
- One test file per section (`tests/test_trend_v1_r0N.py`); run only that file when the section is done.
- Git identity in this repo: `kungdevz` / `kungdevz@users.noreply.github.com`.

## Decisions log
- **T1-A1 (slippage), confirmed by user 2026-12-30:** fixed 2 bps per side times `cost_mult`, not the Harvester 3-term model. Taker fee 0.1% times `cost_mult`.
- **T1-A2 (gaps), confirmed 2026-12-30:** a UTC day needs all 24 hourly bars; incomplete days are absent and daily windows bridge the gap (same as `regime_v3`).
- **T1-A3 (ATR seed), confirmed 2026-12-30:** Wilder ATR seeded with the mean of the first 14 true ranges (first value on the 15th complete day), via `pyramid.indicators.atr_series`.
- **T1-A4 (guard scope), confirmed 2026-12-30:** every `.csv` path is refused unless a tracked, clean `reports/trend-v1-study/PLAN.md` is passed.
- **T2-A5 (stops), confirmed by user 2026-12-30:** not rounded to `tickSize`; `bars_held` counts entry and exit bars; a 23:00 ratchet applies from the next bar; `rtk test` replaced by plain `pytest -q` with output redirected to a log file (user, 2026-12-30).
- **T3 (user instructions 2026-12-30):** month-end Earn: `W_cf += min(0.70 * I_month, E_pre - C_0)` when `E_pre > C_0`, else all to `C_op`; +3R sweep `min(0.50 * Pi_net, E_op - C_0)`; gate 3 also needs CAGR >= 12% at 1.5x; portfolio may hold 3 coins (`C_0` 30,000) or 4 (40,000), `w_max` 0.25.
- **T3-A1 to A7, confirmed by user 2026-12-30 (also: 3-coin `w_max` stays 0.25; `Position` split into phases so intra-bar stop proceeds never fund same-open entries):** see `r03-ledger-session-metrics/design.md` (pending Earn outside `E_op`; marks at open then close; `Position` split into `fill` / `gap_check` / `intrabar_check` with unchanged `enter` / `on_bar`; 3-coin `w_max` stays 0.25; gate 2 judged on the base run only, gate 5 on both; metrics span and start-equity rules).
- **T4 (user answers 2026-12-30):** 3-coin `w_max` 0.25; `score_from` = day after the first 120 complete days (P3: 2025-12-22 with warm indicators, flat start); cohorts P1 (3-coin, `*_pyr_holdout.csv`) and P2 (4-coin, calib + SOL xs, to 2026-12-22) decisive, P3, S1, S2 informational; 4 variants each; GO iff P1 and P2 pass all 5 gates and the whole run set has 0 errors. Folder renamed `r04-precommitted-verification` to `r04-one-shot-study`.
- **T4-A1 (as built):** each session starts one flat unscored day before `score_from` (no queued entry, so the first possible entry is at `score_from`); daily indicators come from the full aligned history; the plan takes file hashes from `data/SHA256SUMS.txt` and the run verifies each CSV again.
- **T4-A2 (Binance TH, user 2026-12-30):** live venue is Binance TH (`api.binance.th`): no staking / Earn (Thai SEC), so the study and the gates use `r_earn = 0.0` only (2 runs per item: 1.0x base, 1.5x stress; 20 runs). `config.R_EARN` is 0.0 and the config default; `R_EARN_ALT` 0.035 stays as an engine option for tests. Taker fee 0.10% VAT-inclusive. The PLAN discloses that the P1 files, `SOLUSDT_1h_harv_xs.csv` and the `*_pyr_calib.csv` files were loaded in the archived `regime-v3` hold-out run. Confirmed by the user: P2 and P3 share config hashes (windows and run ids differ); rule-based date spans; P3 starts flat one unscored day earlier.
