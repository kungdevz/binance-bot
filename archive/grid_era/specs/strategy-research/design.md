# Design: Strategy research (backtest study)

Requirements: #[[file:.kiro/specs/strategy-research/requirements.md]] · Tasks: #[[file:.kiro/specs/strategy-research/tasks.md]] · Results: #[[file:reports/README.md]]

Status 2026-12-23: R1–R6 and R8–R10 done; engine fixes F18/F19 (stabilize-and-deploy §2.7a) applied and the hedged studies rerun (§3.10); R11 (next step, D16) open. Numbers in §3.1–§3.9 are pre-fix unless marked. Branch `feat/dynamodb-phase1-fixes`.

## 1. Tooling

| Piece | File | Purpose |
|---|---|---|
| Data fetch | `grid_bot/tools/fetch_ohlcv.py` | Spot 1h klines from `data-api.binance.vision` (incl. `TakerBuyVolume`); `--futures`: USDT-M perpetual klines + funding from `data.binance.vision` archive files (monthly, else daily) |
| Backtest runner | `grid_bot/tools/backtest_report.py run` | One run with per-bar equity curve → `summary.json`, `equity.svg` |
| Extreme windows | `... windows` | Strongest up / down / flattest 1,500-bar window per symbol (first study only; biased, see §3.5) |
| Non-overlapping blocks | `... tile` | Back-to-back blocks, fixed labels, EMA-rule share per block → `tiles.json` |
| Sweep | `... sweep` | Parallel grid over params / `--modes` / `--gates` / `--futures` / `--warmup`; each run uses a unique `backtest_<id>_` table prefix and drops it after |
| Summary | `... summarize` | Per label × variant stats, paired deltas vs `liquidate`, per-date table → `summary.md` |
| Footprint | `grid_bot/tools/footprint.py download|build|merge` | aggTrades zips → per-candle `fp_*` features → merged into the spot CSV (`*_fp.csv`) |

Run time: ~7–18 s per run against DynamoDB Local; sweeps use 4 worker processes.

Data on disk (gitignored, recreate with `fetch_ohlcv`):
- `data/<SYM>_1h_730d.csv` (spot, 2024-12-22 → 2026-12-22, BNB/BTC/ETH)
- `data/<SYM>_PERP_1h_730d.csv`, `data/<SYM>_FUNDING_730d.csv`
- `data/windows/` (extreme windows), `data/tiles/` (720 + 100 warm-up), `data/tiles_of/` (720 + 720 warm-up)
- `data/aggtrades/` (BNBUSDT aggTrades zips, 4.3 GB), `data/BNBUSDT_FOOTPRINT_1h.csv`, `data/BNBUSDT_1h_730d_fp.csv`, `data/tiles_fp/`, `data/tiles_fp_shift{168,336,504}/` (placebo)

## 2. Strategy changes (all opt-in; defaults unchanged)

| Option | Values | Where | Notes |
|---|---|---|---|
| Paper sell fee | always on | `_execute_spot_sell` | `spot_fee_rate` (0.1%) on paper sells; live uses real fees |
| `recenter_mode` (D12) | `liquidate` (default) / `carry` / `carry_all` | `BaseGridStrategy` → backtest, live, `RECENTER_MODE` | `carry`: full recenter keeps positions with `price ≤ entry`; `carry_all`: also `target_sl_qty = 0` in `_recenter_downtrend` |
| Hedge price hook | `_hedge_price(spot)` | base returns spot; backtest returns perp close of `_bar_ts` | used by hedge sizing, orders, PnL guard checks, equity |
| Futures data | `futures_file`, `funding_file` | `BacktestGridStrategy`, `FUTURES_OHLCV_FILE`, `FUNDING_FILE` | funding events with `ts ≤ bar open` settle before the bar trades |
| `of_gate` | `off` (default) / `buy` / `exit` | `grid_bot/strategy/order_flow.py`, base, `OF_GATE` | reading per bar in `_on_bar`; buy gate at top of `_process_buy_grid`; `_of_exit` before buys/sells |
| Taker volume | `on_bar(..., taker_buy_volume=None)` | base, backtest (`TakerBuyVolume` column), live runner (kline `V`) | |
| Footprint gate | `of_gate=fp_buy` / `fp_exit`, `on_bar(..., bar_features=None)` | `_fp_update` in base; backtest passes `fp_*` columns | backtest only (live raises) |
| `hedge_enabled` | `true` (default) / `false` | base, backtest, live, `HEDGE_ENABLED` | `false`: `futures_available_margin = 0` (spot gets 70% instead of 40%), `_process_hedge` / `_ensure_hedge_ratio` return early; downtrend recenter → `_rebuild_grid` |
| `spacing_mode` | `atr` (default) / `vp` | `_init_lower_grid` → `_vp_grid_levels`, `_vp_moved`, `SPACING_MODE` | `vp` uses the `OrderFlowGate` reading even with `of_gate=off`; no ATR soft re-spacing |
| `tp_spacings` | `1` (default) / any > 0 | `_process_buy_grid` target, `TP_SPACINGS` | |
| Sweep variants | `--variants mode:gate[:spacing[:hedge on\|off[:tp]]]` | `backtest_report.parse_variant`, `variant_name` | e.g. `carry_all:buy:vp:off:2` |
| Warm-up bars | `BACKTEST_WARMUP_BARS` (default 100) | backtest `_run` | warm-up rows also feed the order-flow gate |

Order-flow gate details (`OrderFlowGate`):
- Volume Profile over the last 336 bars (14 days), 50 bins, each candle's volume spread evenly over [low, high]; POC = densest bin; value area grows from the POC until it holds 70% of volume → VAL, VAH.
- Pressure = (2 × taker buy − volume) / volume summed over the last 6 bars.
- States: `balanced` (VAL ≤ price ≤ VAH and |p| ≤ 0.10), `breakdown` (price < VAL and p ≤ −0.10), `breakout` (price > VAH and p ≥ 0.10), `outside`, `warmup`. Without taker data the pressure is 0 (range-only gate).

## 3. Experiments and results

All: 1,000 USDT, 10 levels, ATR × 1.0, reserve 0.3 unless stated; 1h candles; fills at close; 0.1% fees both sides (from R1 on).

### 3.1 Baseline (R1, R2) – `reports/bnb-1h-baseline/`
BNB 2026-10-25 → 12-22 (−40.5%): −10.17% with sell fees (−9.66% before), max DD −10.39%. Grid TP +25.89, forced exits −121.46, hedge −0.13.

### 3.2 Extreme windows + parameter sweep (R2) – `reports/regimes-baseline/`, `reports/param-sweep/` (144 runs)
Down 0/48 profitable, sideways 16/48, up 32/48. Forced exits dominate (−136.8 avg in down). Hedge covered 2.4% of forced-exit losses; hedge closes: RECENTER 630, MAX_LOSS 363, TP 161.

### 3.3 Futures data (R3) – `reports/option-a-perp/` vs `param-sweep/`
Perp-priced hedge + funding vs spot-priced: −0.02 pp mean, max 0.43 pp; funding +0.015 USDT per run. A premium-index funding estimate over-estimated Nov-2026 BNB ~4× and was dropped; unpublished months use the mean of the last 90 published rates (`Estimated=True`).

### 3.4 Option A on extreme windows (R4) – `reports/option-a-perp/` (108 runs)
All-regime mean: liquidate −3.45%, carry −3.61%, carry_all −5.70% (worst −30.16%). `carry`/`carry_all` help sideways/up, hurt down (carried positions are never cut).

### 3.5 Unbiased blocks (R5) – `reports/tiles-30d-perp/` (216 runs, 72 blocks)
The extreme-window study was biased: all three "down" windows were the same crash (2026-10-04 → 12-06). On 72 labeled 30-day blocks: liquidate −2.25%, carry −1.90%, carry_all −1.79% (29/72 profitable, worst −10.93%). `carry_all` better than liquidate in 19/23 drift, 12/17 sideways, 9/12 up blocks; worse in 13/20 down (−1.42 pp). Down blocks come from 9 distinct dates. In blocks that fell ≥ 10%, the strategy's EMA rule flags only 39% of bars as down (late signal). Caveat: blocks start flat, so long-drawdown risk of carrying is understated.

### 3.6 Order-flow gate (R6) – `reports/order-flow-gate/` (414 runs, 69 blocks, 720 warm-up)
All-block mean (worst block): liquidate −2.25% (−8.61%), **liquidate + gate:buy −1.75% (−6.41%)**, liquidate + gate:exit −2.63%, **carry_all −1.67% (−13.98%)**, carry_all + gate:buy −1.75%, carry_all + gate:exit −2.90%. The buy gate is a risk filter (down blocks +1.08 pp, 16/19 better; blocks buys on 55% of bars). Candle-level exits fire near local lows and lose. No variant is profitable on average.

### 3.7 Tick footprint gate, BNB (R8) – `reports/footprint-gate-bnb/` (161 runs) + placebo (138 runs)
Features from 4.3 GB of BNB aggTrades (0.05% levels, median 12 per 1h candle; stacked buy/sell imbalance on 4.2% / 4.5% of candles; bullish/bearish absorption 7.8% / 7.5%). `_fp_update`: on after bullish absorption within 25% of the VA width from VAL; off on stacked buy near VAH, stacked sell near VAL (breakdown), or price > 25% of width outside the VA.

23 BNB blocks (down 4, drift 12, sideways 1, up 6), mean (worst): liquidate −2.22% (−8.15%), liquidate + candle gate:buy −1.62%, **liquidate + fp_buy −0.82% (−2.54%)**, liquidate + fp_exit −1.61%, carry_all −1.28% (−13.23%), carry_all + fp_buy −1.01% (−10.95%), carry_all + fp_exit −1.69%.

Placebo (features shifted 7/14/21 days): liquidate + fp_buy −1.07% / −0.96% / −1.53%. Real minus placebo +0.37 pp (14/23 blocks) for liquidate, +0.07 pp for carry_all. The gate is off on 81% of bars; most of the gain is from trading less, the timing adds little (within noise at this sample size). `fp_exit` sells near lows and hurts.

### 3.8 Spot-only, value-area spacing, wider TP (R9) – `reports/spot-vp-grid/` (621 runs, 69 blocks)
Mean (worst), paired vs default: liquidate −2.25% (−8.61%); liquidate + nohedge −3.53% (−19.14%), −1.28 pp; liquidate + gate:buy + nohedge −2.68%; carry_all + nohedge −2.98% (−27.19%, median −0.40%, 32/69 profitable); carry_all + nohedge + tp2 −2.63%; liquidate + vp + nohedge −5.03% (4/69 profitable); carry_all + vp + nohedge −2.78%; carry_all + vp + nohedge + tp2 −2.56%; **carry_all + gate:buy + vp + nohedge + tp2 −2.30% (−24.35%), −0.04 pp, better in 46/69**.

Down blocks: −4.61% with the hedge vs −8.46% (liquidate) and −10% to −12% (carry_all) without it. The no-hedge runs also have 70% instead of 40% of capital in spot, so the hedge and capital effects are mixed. `vp` ≈ ATR with `carry_all`; with `liquidate` value-area moves cause many full recenters with forced sells. `tp2` adds +0.2 to +0.35 pp.

### 3.9 Hedge on + tp2 (R10) – `reports/hedge-tp2/` (483 runs, 69 blocks), `reports/footprint-tp2-bnb/` (115 runs) + placebo (69 runs)
Mean (worst), paired vs default: liquidate + tp2 −2.02% (−8.49%), +0.24 pp; liquidate + gate:buy + tp2 **−1.57% (−6.23%)**, +0.69 pp; carry_all + tp2 **−1.49% (−13.94%)**, +0.76 pp, 35/69 profitable; carry_all + gate:buy + tp2 −1.57% (−11.78%). tp2 vs tp1 on the same mode + gate: +0.18 to +0.24 pp, better in 54–62/69 blocks; down blocks ±0.02 pp. Buys −20%, forced exits and fees smaller, TP income slightly lower.

BNB footprint: liquidate + fp_buy + tp2 −0.73% (−2.73%) vs fp_buy −0.82%; placebo −0.85…−1.41%, real minus mean placebo +0.36 pp (13/23), unchanged by tp2.

### 3.10 Rerun after the F18/F19 engine fixes – `reports/hedge-tp2-fixed/`, `reports/footprint-tp2-bnb-fixed/` (+ placebo), `reports/spot-only-400/`
Cash flow now reconciles (max |gap| 0.00, 0 naked-hedge bars). Before → after: liquidate −2.25% → −2.24% (worst −8.61% → −10.69%, down −4.61% → −5.05%, drift −2.21% → −1.83%); liquidate + gate:buy + tp2 −1.57% → −1.48% (worst −9.43%); carry_all + tp2 −1.49% → −1.56% (worst −16.03%); **carry_all + gate:buy + tp2 −1.57% → −1.43%** (worst −15.97%). BNB liquidate + fp_buy + tp2 −0.62% (worst −2.95%), real minus placebo +0.29 pp. The bug had acted as an accidental stay-out after crashes; fixing it moves losses into the tails.

Spot-only at the default's 400 USDT grid (reserve 0.6): liquidate + nohedge −2.02% (worst −10.94%, down −4.83%) vs default −2.24% (down −5.05%), +0.22 pp, 44/69 better; carry_all + nohedge + tp2 −1.52% (worst −15.43%). At equal spot capital the hedge adds nothing measurable; §3.8's conclusion about the hedge was the capital effect.

### 3.11 Out-of-sample test (R7.6) – `reports/holdout-2022-2024/` (432 runs, 108 blocks 2021-12 → 2024-12)
Plan frozen before the run (`PLAN.md`); run once; all checks clean. Hold-out mean (worst), paired Δ vs default: liquidate −1.74% (−9.73%); liquidate + gate:buy + tp2 −1.02% (−8.10%), +0.73 pp, 69/108 better; carry_all + tp2 −1.21% (−14.76%), +0.53 pp, 80/108; carry_all + gate:buy + tp2 −1.05% (−11.06%), +0.70 pp, 71/108. **All three hold** under the pre-set rule, with the same margins as in-sample. None is profitable on average (profit factor of block returns 0.10–0.40).

## 4. Conclusions so far
1. The grid's own profit (TP at entry + 1 spacing on ≤ 40% of capital) is too small to cover fees and forced exits, even in sideways markets.
2. Losses come from forced spot sells on recenter; the hedge is too small and closes too early to offset them.
3. Carrying losers (`carry_all`) gives the best average but the worst tails; it needs real downside protection.
4. A candle-level order-flow buy gate lowers risk; candle-level exits do not work.
5. Perp basis and funding are not material at the current hedge size.
6. The tick footprint gate gives the smallest loss and worst case so far (BNB, `liquidate + fp_buy` −0.82% / −2.54%), but a placebo with shifted signals gets most of that: the benefit is mainly "trade less". Footprint exits (stacked sell imbalances) sell near lows.
7. Every gate so far reduces losses by staying out of the market; none makes the grid itself profitable. The grid's per-trade edge (TP at entry + 1 spacing, fees 0.1% each side, ≤ 40% of capital) is the binding problem.
8. Spot-only (no hedge) does not fix it: the best spot-only variant ties the default on the mean (−2.30% vs −2.25%), wins more blocks (46/69), and has about 3× the worst case (−24% vs −8.6%). Value-area spacing is not better than ATR spacing; a 2-spacing take profit helps only slightly. The hedge, small as it is, is what limits down-market losses.
10. (post-fix, §3.10) The hedge does not limit down-market losses at equal spot capital; conclusion 8's "the hedge limits down-market losses" was the 70% vs 40% spot share. The old naked-hedge / frozen-grid bug acted as an accidental stay-out after crashes. A deliberate cool-down after a downtrend recenter is a candidate opt-in option.
11. (hold-out, §3.11) The improvements over the default are real, not fitted: they repeat on 108 older blocks with the same size. They are loss reductions, not profits. `liquidate + gate:buy + tp2` is the lowest-risk live-capable choice; `carry_all` variants trade higher median for a worse tail.
9. A 2-spacing take profit is a small, consistent improvement (+0.2 pp per block, most blocks better) that works by trading less, not by earning more per trade. It does not touch down-block losses, which decide the average. Best variants now: `carry_all + tp2` (mean −1.49%) and `liquidate + gate:buy + tp2` (−1.57%, worst −6.23%, live-capable).

## 5. Open decisions

| ID | Question | Options |
|---|---|---|
| D13 | Next strategy step | **Decided 2026-12-23: option 1 (tick footprint, BNB)** → done as R8 |
| D14 (options as offered) | Next strategy step after R8 | (1) improve the grid's own edge: wider TP (e.g. 2 spacings), more capital in the grid, maker fees / BNB fee discount, then re-test with the best gate; (2) extend the footprint test to BTC/ETH and shorter bars (15m) to see if the +0.37 pp timing edge holds; (3) Option B protective hedge; (4) adopt `liquidate + fp_buy`-like "trade less" filter or `liquidate + gate:buy` (live-capable) as default and go to Phase 3 |
| D14 | Next strategy step after R8 | **Decided 2026-12-23: option 1 (grid's own edge)**, reframed by the user as spot-only + order flow + no ATR → done as R9 |
| D15 (options as offered) | Next strategy step after R9 | (1) best gate + tp2 with the hedge on (`liquidate + gate:buy + tp2`, `liquidate + fp_buy + tp2`), equal spot capital; (2) spot-only with a 40% spot share to separate the capital effect from the hedge effect; (3) Option B protective hedge + `carry_all`; (4) footprint on BTC/ETH / 15m; (5) adopt a default and go to Phase 3 |
| D15 | Next strategy step after R9 | **Decided 2026-12-23: option 1 (hedge on + tp2 on the lowest-risk gates)** → done as R10 |
| D16 | Next strategy step after R10 (post-fix numbers §3.10; hold-out confirms candidates §3.11) | (0) opt-in cool-down after a downtrend recenter (no new buys for N bars), tested against the fixed engine; (1) adopt `liquidate + gate:buy + tp2` (live-capable, lowest risk) or `carry_all + tp2` (best mean) as default, then Phase 3; (2) protect down blocks: Option B protective hedge (larger, earlier, held longer) with `carry_all + tp2`; (3) spot-only at a 40% spot share to separate capital from hedge; (4) footprint on BTC/ETH / 15m |
| D1-repeat | Default mode: downtrend recenter repeated its half-sell | **Decided 2026-12-23: fixed as F19** (user: fix bugs before backtests) |
| D17 | Adopt ideas from `docs/Reseach-Report.md` | **Assessed 2026-12-23** (skill `trading-research-principles`): already applied: event-driven engine, fees/funding, regime blocks, regression tests + cash-flow audit, ATR spacing, ccxt. Gaps to apply: hold-out test (all 59 parameter sets used the same 2 years), multiple-testing count, parameter stability, slippage/next-bar sensitivity, profit factor / Sharpe-like block metrics, opt-in drawdown circuit breaker, cross-symbol correlation in Phase 3. Not applicable: market breadth, earnings, screeners, DeFi checks, third-party platforms/journals, fixed-fractional stops, trading MCP servers (can place orders; never install) |
| D3 | Fill model | close-only today; high/low intrabar fills needed for a limit-order range grid (guide §3) |
| – | Defaults | stay `recenter_mode=liquidate`, `of_gate=off` until the user decides |

Not testable with public history: order-book heatmap (spot has no archive; futures `bookDepth` is coarse ±% snapshots).
