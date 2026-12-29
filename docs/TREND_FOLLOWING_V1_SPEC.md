# Pure Trend-Following Bot v1 (`Long-Only Spot Asymmetric Donchian + Chandelier ATR + USDT Earn`)

Locked specification, written before any code and before any real price row is read. Backtest only. Code: `grid_bot/strategy/trend_v1/`. Spec folder: `.kiro/specs/trend-following-v1/` (sections T1 to T4 = `r01` to `r04`). Branch `trend-following-v1`, worktree `.worktrees/trend-following-v1`.

Changing any constant below needs a user decision recorded first in the spec README (decisions log). No parameter sweep, grid search or calibration is allowed. Every value comes from first principles.

## 0. Rules

1. Archived packages (`grid_bot/strategy/harvester/`, `pyramid/`, `regime_v3/`) are never edited. Pure helpers may be imported (`pyramid.indicators.atr_series`, `resample_ohlcv`, `harvester.filters`).
2. T1 to T3 use synthetic data only. No real market CSV is opened before an approved `reports/trend-v1-study/PLAN.md` exists, is tracked in git and is clean (T4). `config.guard_path` enforces this.
3. Zero sweeps. One configuration per item (`r_earn = 0.0`) at `cost_mult = 1.0` (gate baseline) and `cost_mult = 1.5` (stress). No Earn variant exists in the study.
4. Long-only spot. Idle cash stays in `C_op` and earns nothing (`r_earn = 0.0`): the live venue is Binance TH (`api.binance.th`), where staking / Flexible Earn is not permitted under Thai SEC rules. The Earn engine (section 5) is kept as an option (`r_earn = 0.035`, tests only) and is not part of the study or the gates. No futures, no shorting, no limit-buy averaging down. Market orders at the hourly open only (plus stop fills, section 4).

## 1. Universe and modes

| Mode | Symbols | `C_0` | `w_max` per coin |
|---|---|---|---|
| `single` | one USDT pair | 10,000 USDT | 0.95 |
| `portfolio` | `BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT` (4 coins) or a 3-coin ordered subset, one shared cash pool; entry order = this order | 10,000 USDT per coin (40,000 / 30,000) | 0.25 |

Time base: hourly bars (`Time` = bar open, naive UTC). A UTC day counts only if all 24 hourly bars exist. Days with fewer bars are absent from the daily table: no indicator row, no signal, no stop ratchet. Daily windows run over the complete days that exist (gaps are bridged, the same convention as `regime_v3`).

Costs (spot, Binance TH Crypto/USDT, 0.10% VAT-inclusive): taker fee `f_taker = 0.001 * cost_mult` (0.0010 at 1.0x, 0.0015 at 1.5x); slippage per side `s = 0.0002 * cost_mult` (a fixed 2 bps, applied as `* (1 + s)` on buys and `* (1 - s)` on sells). This is simpler than the Harvester 3-term taker model and is locked. `cost_mult` in `{1.0, 1.5}`.

Exchange filters: committed snapshot `grid_bot/strategy/harvester/filters.json` (`stepSize`, `minQty`, `tickSize`, `minNotional`). `period = "standard"` uses the snapshot; `period = "temporal"` applies its history override (`BNBUSDT tickSize = 0.0001`).

## 2. Daily indicators (T1)

All values of day `d` are known at the close of its `23:00 UTC` bar. `d` indexes complete days.

- `H_20d_prev(d) = max(High_{d-20..d-1})` (20 complete days, day `d` excluded).
- `L_10d_prev(d) = min(Low_{d-10..d-1})` (10 complete days, day `d` excluded).
- `SMA_120d(d) = mean(Close_{d-119..d})`.
- `ER_14d(d) = |Close_d - Close_{d-14}| / sum_{j=0..13} |Close_{d-j} - Close_{d-j-1}|` in [0, 1]; 0 when the denominator is 0.
- `ATR_14d(d)`: Wilder smoothing (period 14) of the true range of daily bars, seeded with the mean of the first 14 true ranges (first usable value on the 15th complete day). Includes day `d`.
- `entry_signal(d) = (Close_d > H_20d_prev) and (Close_d > SMA_120d) and (ER_14d > 0.30)`; false when any input is NaN.
- Execution: a signal at `d 23:00` close is queued for the `00:00 UTC` open of day `d+1` (`Open_{t+1}`).

## 3. Entry and sizing (T2)

From `FLAT_EARN`, at `Open_{t+1}`:

```
P_entry     = Open_{t+1} * (1 + s)
delta_stop0 = 3.0 * ATR_14d_d            (skip entry if ATR <= 0 or NaN)
R_unit      = 0.01 * E_op_t
Q_cap       = min(E_op_t * w_max, C_free_t) / (P_entry * (1 + f_taker))
Q_risk      = R_unit / delta_stop0
Q_qty       = floor_step(min(Q_cap, Q_risk), stepSize)
```

Skip (no raise) if `Q_qty < minQty` or `Q_qty * P_entry < minNotional`. `C_free_t` is the cash not yet used by another coin (portfolio mode). `E_op_t` is operating equity (`C_op` plus marked open positions, section 5). One position per symbol at a time.

## 4. Asymmetric trailing exit (T2)

- Initial stop `P_stop_0 = P_entry - 3.0 * ATR_14d_d`, active from the entry bar onward.
- `P_peak` starts at `P_entry`, updated with each bar's `High` (entry bar included).
- Hourly check while `LONG_TREND`: if `Open_t <= P_stop`, exit at `Open_t * (1 - s)` (`gap_stop`); else if `Low_t <= P_stop`, exit at `P_stop * (1 - s)` (`intrabar_stop`); else `P_peak = max(P_peak, High_t)`. On the entry bar, the open fill is the entry itself, so only the intra-bar test applies.
- Daily ratchet at each `23:00 UTC` close of a complete day while still long: `P_stop_d = max(P_stop_{d-1}, P_peak_d - 3.0 * ATR_14d_d, L_10d_prev(d))`. Never decreases.
- There is no other exit (no take profit, no time exit). The exit fee is `f_taker * gross proceeds`.
- Per trade: `Pi_net = net_proceeds - total_entry_cost`, `r_multiple = Pi_net / R_unit`.

## 5. Two-vault ledger (T3)

Vaults: operating cash `C_op` and the cash-flow wallet `W_cf` (monotonic non-decreasing, never re-invested, never debited). `E_op = C_op + mark-to-market of open positions at Close` (excludes `W_cf`). `I_op = E_op / C_0`.

- `USDT Earn` (option, off in the study): hourly accrual `C_free * r_earn / 8760` on uninvested `C_op` cash. `r_earn = 0.0` in every study run (Binance TH); the engine also accepts `0.035` for tests. With `r_earn = 0.0` no interest accrues, the month-end settlement moves nothing, and `W_cf` grows only through the +3R sweep.
- Interest accrues into a pending bucket (outside `E_op`). Month-end settlement at the `23:00 UTC` close of the last day of each UTC month: with `E_pre = E_op + pending`, if `E_pre > C_0` then `W_cf += min(0.70 * pending, E_pre - C_0)` and the rest goes to `C_op` (exact `70/30` when `E_op >= C_0`); else all of it goes to `C_op`.
- Profit sweep on trade close: if `Pi_net >= 3.0 * R_unit` and post-close `E_op > C_0`, move `min(0.50 * Pi_net, E_op - C_0)` from `C_op` to `W_cf`.
- Conservation: `C_0 + sum(Pi_net) + sum(earn) = C_op + W_cf + open cost basis` within `1e-9`.

## 6. Hard acceptance gates (T3 metrics, T4 verdict)

1. Core MDD (on `E_op + W_cf`) `<= 20.0%` at `cost_mult = 1.0`, `<= 22.0%` at `1.5`.
2. `I_op >= 0.85` on every bar and `>= 1.00` at the end (base run).
3. Total net CAGR `>= 15.0%/yr` at `cost_mult = 1.0`, `r_earn = 0.0`; `>= 12.0%/yr` at `1.5`.
4. Calmar `>= 1.00` and Profit Factor `>= 1.60` at `1.0x`; `PF >= 1.40` at `1.5x`.
5. Conservation gap `<= 1e-9` and 0 errors.

GO needs all five. Anything else is NO-GO, reported as is.

## 7. T4 discipline

`reports/trend-v1-study/PLAN.md` is committed before any real CSV is opened and fixes: data files, windows, warm-up (the first 120 complete days are not scored), configs and hashes, gates, and the one-shot rule (each run set executes once; a rerun needs `--force --reason`). Hold-out file names (`*holdout*`, `*harv_xs*`) and rows at or after the seen-end date stay refused unless the PLAN names them.
