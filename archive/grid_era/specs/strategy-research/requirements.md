# Requirements: Strategy research (backtest study)

Related: #[[file:.kiro/specs/strategy-research/design.md]] · #[[file:.kiro/specs/strategy-research/tasks.md]] · results #[[file:reports/README.md]] · change log #[[file:CHANGELOG.md]]
Parent plan: #[[file:.kiro/specs/stabilize-and-deploy/requirements.md]] (Phase 1–3). This spec covers the strategy questions that came up after Phase 2.

## Introduction
After Phase 1 made the backtest correct, the first result (BNB/USDT 1h, −9.66% while BNB fell −40.5%) raised the question of why the grid loses money and whether the hedge works. This spec defines how the strategy is evaluated and which changes are tested. Defaults stay unchanged until the user picks a variant.

| Step | Question | Status |
|---|---|---|
| R1 | Realistic costs | Done |
| R2 | Where do the losses come from? | Done |
| R3 | Do perpetual prices and funding change the answer? | Done |
| R4 | Option A: recenter without realizing spot losses | Done |
| R5 | Unbiased regime test | Done |
| R6 | Order-flow step 1 (candles): range + pressure gate | Done |
| R8 | Order-flow step 2 (tick footprint, BNB) | Done |
| R9 | D14 option 1: grid's own edge (spot-only, value-area spacing, wider TP) | Done |
| R10 | D15 option 1: hedge on + tp2 on the lowest-risk gates | Done |
| R11 | Next step (D16) | **Open – user decision** |

## Requirement R1 – Realistic costs
1. Paper sells SHALL pay `spot_fee_rate` like paper buys.
2. Live mode SHALL keep using the real fees from fills.

## Requirement R2 – Loss attribution
1. Each backtest SHALL report the PnL split into: grid take-profit sells, forced exits (recenter / rebalance / emergency), hedge, funding, buy fees, unrealized.
2. Results SHALL be compared with buy-and-hold of all capital and of the spot share.

## Requirement R3 – Futures data
1. WHEN perpetual candles and funding files are given THEN the backtest SHALL price hedge orders, PnL and equity at the perpetual close of the bar (spot price on gaps).
2. Funding SHALL be settled every 8h into the futures wallet while a hedge is open: a short receives `qty × mark × rate` when the rate > 0 and pays when < 0.
3. Unpublished funding months SHALL be filled with a documented, marked estimate.

## Requirement R4 – Option A: recenter modes
1. `recenter_mode=liquidate` (default) SHALL keep the old behavior.
2. `carry` SHALL sell only profitable spot on a full recenter and keep losing positions with their own targets.
3. `carry_all` SHALL also skip the downtrend half-sell (the hedge covers 100% of spot).
4. Invalid values SHALL raise an error.

## Requirement R5 – Unbiased evaluation
1. Evaluation windows SHALL NOT be chosen by picking extremes. The history SHALL be cut into back-to-back blocks whose traded periods do not overlap.
2. Every block SHALL be labeled by fixed thresholds decided before the run (down ≤ −10%, up ≥ +10%, sideways within ±3%, otherwise drift over the traded bars).
3. Reports SHALL show per-label and per-date results, paired differences on the same block, and the number of distinct dates per label (correlation across symbols).

## Requirement R6 – Order-flow gate (candles)
1. `of_gate=off` (default) SHALL keep the old behavior.
2. `buy` SHALL allow grid buys only while price is inside the Volume Profile value area and the taker pressure is balanced.
3. `exit` SHALL additionally sell all spot on a breakdown (price below VAL with selling pressure).
4. Thresholds SHALL be fixed up front, not fitted to the test data.
5. The live runner SHALL pass the kline taker buy volume so the gate can run live.

## Requirement R8 – Tick-level footprint gate (order-flow step 2)
1. Footprint features SHALL be built from public aggTrades per 1h candle with fixed rules: price levels, buy/sell volume per level from the aggressor flag, stacked imbalances, absorption.
2. The per-candle totals SHALL match the klines (volume and taker-buy volume) as a data check.
3. `of_gate=fp_buy` SHALL start the grid on bullish absorption near VAL and stop it on stacked imbalances near the range edges or when price leaves the value area; `fp_exit` SHALL also sell all spot on a breakdown.
4. Live mode SHALL reject `fp_*` modes until an aggTrade stream exists.
5. A **placebo control** SHALL be run: the same features shifted in time (same frequency, wrong timing). A signal only counts as informative if it beats the placebo.

## Requirement R9 – Grid's own edge: spot-only, value-area spacing, wider take-profit
1. `hedge_enabled=true` (default) SHALL keep the old behavior. `false` SHALL never open a short, and the futures margin share SHALL go to the spot grid.
2. `spacing_mode=atr` (default) SHALL keep the old behavior. `vp` SHALL place buy levels inside the Volume Profile value area (`VAL + k·(VAH − VAL)/levels`, below price), fall back to ATR during warm-up, and recenter when VAL or VAH moves by more than one spacing.
3. `tp_spacings` (default 1) SHALL set the take profit to `entry + tp_spacings × spacing`.
4. In spot-only mode a downtrend recenter SHALL rebuild the grid at the current price, so the half-sell does not repeat on the next bar.
5. Invalid values SHALL raise an error. The variants SHALL be tested on the same 69 blocks as R6 with paired differences against the default.

## Requirement R10 – Wider take profit with the hedge on
1. The tp value (2 spacings) SHALL be fixed before the run; no other values are tried on the same blocks.
2. Each tp2 variant SHALL be paired with the same mode + gate at tp1 on the same blocks, with results per label.
3. The footprint variant SHALL get its own placebo (shifted features) with tp2.

## Requirement R7 – Research hygiene (all steps)
1. Only public market data SHALL be downloaded (no keys, no account or order calls) from `data-api.binance.vision` / `data.binance.vision`.
2. Each tested change SHALL have regression tests with fakes; the full suite SHALL pass before commit.
3. Each result set SHALL be saved under `reports/<name>/` with its inputs (block list) and summarized in `reports/README.md` and `CHANGELOG.md`.
4. A filter that blocks trading SHALL be compared with a placebo of the same activity level, so "trades less" is not mistaken for "trades better".
5. Defaults SHALL NOT change without explicit user approval.
6. (from `docs/Reseach-Report.md`, 2026-12-23) Before a variant becomes a default it SHALL be run once, with frozen parameters, on an untouched hold-out period (older public klines) and reported side by side with the in-sample result.
7. Reports SHALL state how many variants were compared on the same blocks and SHALL show parameter stability (neighbouring values) for any recommended variant.
8. A small edge (< ~0.3 pp per block) SHALL be checked for sensitivity to fills at the next bar open or ±0.05% slippage per fill.
