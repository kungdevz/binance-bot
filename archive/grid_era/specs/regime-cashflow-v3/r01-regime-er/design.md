# R1 – Daily indicators, Kaufman ER and 3-state regime machine: design

Section R1 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: done (2026-12-28). Decisions D4 (VWAP / ATR1w) and D8 (code location) apply.

## Files (D8)
- `grid_bot/strategy/regime_v3/__init__.py`: package rules (imports Harvester / Pyramid primitives, edits none; no current-engine or DynamoDB imports).
- `config.py`: all manual §2 constants, `RegimeV3Config` (symbol, capital 10,000, r_earn ∈ {0.035, 0.00}, cost_mult ∈ {1.0, 1.5}, alpha_enabled → healthy split 70/15/15 or 70/30/0; recovery 40/60/0; SHA-256 hash), `guard_path` / `load_hourly` (hold-out guard).
- `regime.py`: `kaufman_er`, `weekly_bars`, `daily_frame`, `MacroRegimeController`, `run_regime`, `hourly_state`.

## Indicators (`daily_frame(df_1h)`)
- Input columns `Time, Open, High, Low, Close, Volume, QuoteVolume` (Time = bar open, naive UTC). Output: one row per complete UTC day, index = day 00:00, every value known at the close of the day's 23:00 bar; `eval_time` = d 23:00, `exec_time` = d+1 00:00.
- VWAP7d / VWAP28d: `harvester.indicators21.vwap_typ_quote(h, 168 | 672)` read at the 23:00 hourly row (D4).
- ATR1d: Pyramid `atr_series` (Wilder 14, seeded with the mean of the first 14 true ranges) on complete daily bars (Pyramid `resample_ohlcv`, 24 bars required).
- ATR1w: same Wilder 14 on weekly bars Monday 00:00 → Sunday 23:00 UTC (Binance 1w alignment) built from complete days; a week counts only with 7 complete days; its value is visible from its Sunday 23:00 close and held until the next completed week.
- SMA120d over the last 120 complete daily closes; Mayer μ = 0.50 if Close > 1.50 × SMA120d (strict), else 1.00. ER14d per requirement 2. Donchian H20 / L20 = max High / min Low of days d−20 … d−1.
- `ready` = SMA120d, ER14d, D_ATR_1d and D_ATR_1w all defined. Takes 120 complete days (ATR1w needs 15 complete weeks ≤ 111 days).

## Gap rule (R1 design choice, identical in all runs)
A UTC day counts only if all 24 hourly bars exist. An incomplete day has no daily row: no evaluation, state and bear counter carry over, and every daily window runs over complete days only (so "2 consecutive daily closes" means 2 consecutive evaluated days). VWAP windows count hourly rows (as v2.1).

## Controller (`MacroRegimeController`)
- States `WAIT`, `SIDEWAYS_HARVEST`, `DEFENSIVE_FREEZE` (both ACTIVE), `BEAR_CASH_OUT`. Actions `START_CYCLE`, `CANCEL_BUYS`, `REARM_BUYS`, `LIQUIDATE`.
- `step(row)` on a ready day: bear counter +1 if Close < 0.92 × SMA120d and D_ATR_1w < −1.20 (both strict), else reset to 0. Then, in priority order:
  1. counter ≥ 2 and state ≠ BEAR → BEAR (`LIQUIDATE` if the state was ACTIVE; none from WAIT, nothing is held).
  2. state BEAR and today's bear condition true → stay BEAR.
  3. state BEAR and bear condition false → WAIT, then the WAIT rule below in the same evaluation (BEAR behaves as WAIT for re-entry).
  4. WAIT and entry rule → HARVEST (`START_CYCLE`). HARVEST and freeze rule → FREEZE (`CANCEL_BUYS`). FREEZE and unfreeze rule → HARVEST (`REARM_BUYS`). Otherwise hold (neutral band 0.30 < ER ≤ 0.45 holds by construction).
  "Bear rule false" in the freeze / unfreeze rows means "not confirmed" (counter < 2): a first bear day can still freeze.
- `on_bar_close(bar_time, row)`: evaluates only for the 23:00 UTC bar with a daily row; decisions with actions are queued. `due(open_time)` pops queued decisions with `exec_time ≤ open_time` (00:00 open, or the first later open if that bar is missing).
- `cycle_closed()`: organic sell-out of every held lot (HARVEST or FREEZE) → WAIT. The session (R2 / R3) calls it before the 23:00 evaluation (manual §6.2 priority: sell-out first).
- `run_regime(daily)` is a regime-only pass (no session, so no sell-outs); `hourly_state` maps decisions to hourly bars (state changes at the next 00:00 open).

## User review (2026-12-28)
Confirmed as built: complete-24h-day gap rule; Monday 00:00 → Sunday 23:00 UTC weekly bars for ATR1w; BEAR_CASH_OUT → WAIT on the first complete day with the bear condition false (same-close entry allowed); "bear rule false" = 2-day signal not yet fired, so day 1 of a crash can freeze.
