# Trend v2 Spec: Weekly Dual-Momentum Rotation (long-only spot, Binance TH)

Locked math for `grid_bot/strategy/trend_v2/`. Sessions: M1 (config, indicators, allocator), M2 (session, stops, ledger, metrics), M3 (one-shot study). Zero parameter sweeps. A change of any constant needs a user decision logged in `.kiro/specs/trend-v2-dual-momentum/README.md` first. Backtest only.

## 1. Friction and run settings
- Venue: Binance TH spot, `Crypto/USDT` pairs, long-only, no Futures / Margin / Earn: `r_earn = 0.0`.
- `f_taker = 0.0010 * cost_mult`, `slippage = 0.0002 * cost_mult` per side. `cost_mult` is 1.0 (base) or 1.5 (stress).
- `C_0 = CAPITAL = 10,000` USDT is the total shared starting capital across the universe (confirmed).
- Universe, in tie-break order: BTC, ETH, BNB, SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI (all `...USDT`). Spot `stepSize`, `minQty`, `minNotional` from `grid_bot/core/spot_filters.json` (`temporal` period applies the BNB tick override).
- Decisions use data known at a bar close and execute at the next open. No look-ahead.

## 2. Daily indicators
A UTC day counts only with all 24 hourly bars. An incomplete day has no row, no signal and no error; windows bridge it ("d-30" is 30 complete days back). Values of day d are known at the close of its 23:00 UTC bar.
- `r_d = C_d / C_{d-1} - 1`; `R_30d = C_d / C_{d-30} - 1`; `R_90d = C_d / C_{d-90} - 1`.
- `sigma_30d = std(r_{d-29..d})`, `sigma_90d = std(r_{d-89..d})`, both `ddof = 1`. `sigma_ann_d = sigma_30d * sqrt(365)`.
- `Z_30d = R_30d / (sigma_30d * sqrt(30))`, `Z_90d = R_90d / (sigma_90d * sqrt(90))`, `M_d = 0.50 Z_30d + 0.50 Z_90d`.
- `SMA_100d` over 100 complete days. `ATR_14d` Wilder, seeded by the simple mean of the first 14 true ranges.
- `warm_ready` iff `M_d`, `SMA_100d`, `sigma_ann_d`, `ATR_14d` are finite and `sigma_30d > 0` and `sigma_90d > 0`.

## 3. Weekly rebalance (M1)
Evaluated on complete UTC Sundays (`weekday == 6`) at the 23:00 UTC close. Orders queue for Monday 00:00 UTC open.
1. Absolute gate: `warm_ready` and `M_{i,d} > 0` and `Close_{i,d} > SMA_100d_{i,d}`. Zero coins pass: 100% stays in USDT.
2. Cross-sectional selection: rank passing coins by `M_{i,d}` descending (tie: config symbol order), keep up to `K_max = 2`.
3. Sizing: `sigma_target = 0.30`, vol budget per slot `0.15`, `w_slot_max = 0.48`. `w_target_i = min(0.48, 0.15 / sigma_ann_{i,d})` for selected coins, 0 otherwise. Total at most 0.96; 4% is the fee and slippage cushion.
4. Churn band `rebal_band = 0.10`: a held coin that stays selected is resized (`TOP_UP` / `TRIM`) only if `|w_target - w_current| > 0.10`, else `HOLD`. A held coin that is no longer selected gets `FULL_EXIT`. A selected flat coin gets `ENTER`.
5. Quantities are floored to `stepSize` and must satisfy `minQty` and `minNotional`; otherwise the action is flagged not executable (reason `below_min_qty` / `below_min_notional`). Reference price in M1 is the Sunday close; M2 re-sizes at the Monday open fill. Values are rounded to 12 decimals before `stepSize` flooring and the band test; a gap of exactly 0.10 is `HOLD` (confirmed). A selected coin with non-positive or non-finite `sigma_ann` gets weight 0 and is dropped (confirmed).
6. Action order: sells (`FULL_EXIT`, `TRIM`) before buys (`ENTER`, `TOP_UP`).

## 4. Intra-week stop (M2, locked now)
Hourly emergency Chandelier stop: `P_peak_since_entry - 3.0 * ATR_14d`, ratcheted (never lowered) daily at 23:00 UTC. A mid-week stop-out stays in USDT until the next Sunday evaluation.

## 5. Two-vault ledger (M2, locked now)
`C_op` (operating) and `W_cf` (cash-flow wallet). On any full position close (`FULL_EXIT` or stop-out) with realized cycle net profit `pi_pos > 0` and post-close `E_op > C_0`: sweep `min(0.20 * pi_pos, E_op - C_0)` to `W_cf`; 80% compounds in `C_op`.

## 6. Alignment (M2)
Dynamic union of timestamps. A later-listed coin (for example SUI) joins the rotation once `warm_ready`.

## 7. Hard gates (M3, `r_earn = 0.0`)
| Gate | Base 1.0x | Stress 1.5x |
|---|---|---|
| Core MDD | <= 20.0% | <= 22.0% |
| `I_op_min` / `I_op_end` | >= 0.80 / >= 1.00 | same |
| Total net CAGR | >= 15.0% | >= 12.0% |
| Calmar | >= 1.00 | |
| Profit factor | >= 1.50 | >= 1.35 |
| Conservation gap | <= 1e-9 | <= 1e-9 |

Tested in M3 (section 2 of `docs/BACKTEST_RESULTS.md`) on the unseen cohort U1 (XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI) alongside core and combined cohorts. No `.csv` price file is opened before M3's `reports/trend-v2-study/PLAN.md` is committed and clean (`config.guard_path`).

## 8. M2 as built (bar order and metrics)
Per hourly bar of the union index: (1) gap stops `Open <= P_stop` sell at `Open (1 - s)` and cancel that coin's pending order; (2) queued FULL_EXIT then TRIM at the open, before any buy; (3) queued TOP_UP then ENTER at the open, outlay `min(add (1 + f), C_op)`, floored to `stepSize`, `minQty` and `minNotional` checked; (4) `Low <= P_stop` sells at `P_stop (1 - s)` (cancels pending), survivors update the peak with `High`; (5) Close marks, 23:00 UTC ratchet (effective next bar), Sunday 23:00 evaluation replaces all pending orders. Missing bar: last Close carried for marks, no stop check, pending order waits. Sweep on every full close: `min(0.20 pi_cycle, E_op - C_0)`.
Metrics: `years = (last - first + 1h) / (365 x 86400)`; `E_start` = `E_total` before `score_from` (`C_0` if none); CAGR on `E_total`; core MDD on `E_total`; `I_op = E_op / C_0`; profit factor over cycles closed in the scored span; gaps `<= 1e-9`. Gates: G1 MDD, G2 `I_op` (base), G3 CAGR, G4 Calmar and PF, G5 conservation and 0 errors (both runs). Implemented in `grid_bot/strategy/trend_v2/{position,ledger,session,metrics}.py`.

## 9. M3 study design
Ten runs, `r_earn = 0.0`, 1.0x and 1.5x: U1 (XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI; decisive), C1 (BTC, ETH, BNB 2017-2021, temporal filters; decisive), C2 (BTC, ETH, BNB + SOL 2021-2026; decisive), A1 (all 11; informational), F1 (all 11, scored from 2025-12-22; informational). `C_0 = 10,000` per cohort. `score_from` = 00:00 UTC after the 100th complete day of the earliest-listed coin; no order fills before it (`trade_from`). GO iff U1, C1, C2 pass G1 to G5 with 0 errors. Details: `.kiro/specs/trend-v2-dual-momentum/r03-one-shot-study/`.
