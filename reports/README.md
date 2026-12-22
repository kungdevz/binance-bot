# Backtest study (2026-12-22)

All runs use the real `BacktestGridStrategy` against DynamoDB Local, 1,000 USDT start, 1h candles, 0.1% fee on buys **and** sells.
Data is public Binance market data (spot `data-api.binance.vision`, USDT-M perpetual klines and funding from `data.binance.vision`).
Tool: `python -m grid_bot.tools.backtest_report` (see its docstring). Raw numbers are in each folder's `results.json` / `results.md`.

## Datasets
`data/windows/` (gitignored): for BNB, BTC and ETH, the strongest **up**, strongest **down** and flattest **sideways** 1,500-bar window (+100 warm-up bars) in 2024-12 → 2026-12:

| Symbol | Up | Down | Sideways |
|---|---|---|---|
| BNB | 2025-08-06 → 10-08, +69.0% | 2026-10-04 → 12-06, −44.8% | 2026-06-16 → 08-18, −0.5% |
| BTC | 2025-04-08 → 06-10, +42.5% | 2026-10-04 → 12-06, −48.9% | 2026-06-17 → 08-19, +0.1% |
| ETH | 2025-06-22 → 08-24, +118.0% | 2026-10-04 → 12-06, −48.5% | 2026-08-21 → 10-23, −0.1% |

Funding for December 2026 is not published yet; those slots use the mean of the last 90 published rates (`Estimated=True` in the funding CSV).

## Folders
| Folder | What |
|---|---|
| `bnb-1h-baseline/` | original BNB dataset (2026-10-25 → 12-22), default params, spot-priced hedge |
| `bnb-1h-{liquidate,carry,carry_all}-perp/` | same dataset, three recenter modes, perp-priced hedge + funding |
| `regimes-baseline/` | 9 windows, default params |
| `param-sweep/` | 9 windows × ATR {1, 1.5, 2, 3} × levels {5, 10} × reserve {0.2, 0.3} = 144 runs, spot-priced hedge |
| `option-a-perp/` | 9 windows × ATR {1, 2} × reserve {0.2, 0.3} × levels 10 × mode {liquidate, carry, carry_all} = 108 runs, perp-priced hedge + funding |
| `tiles-30d-perp/` | 72 non-overlapping 30-day blocks (3 symbols × 24) labeled by fixed thresholds × 3 modes = 216 runs, default params, perp-priced hedge + funding |
| `order-flow-gate/` | 69 non-overlapping 30-day blocks (720 warm-up bars) × {liquidate, carry_all} × order-flow gate {off, buy, exit} = 414 runs |

## Findings

### 1. Losses come from forced spot sells on recenter; the hedge does not offset them (`param-sweep/`)
| Market | Profitable runs | Best | Avg grid TP | Avg forced exits | Avg hedge |
|---|---|---|---|---|---|
| Down | 0 / 48 | −5.94% | +30.2 | −136.8 | +3.3 |
| Sideways | 16 / 48 | +2.06% | +25.4 | −33.8 | +0.9 |
| Up | 32 / 48 | +4.58% | +38.3 | −23.0 | −1.6 |

In down markets the hedge covered 2.4% of forced-exit losses. Hedge closes across all runs: RECENTER 630 (first bar with PnL > 0), MAX_LOSS 363, TP 161.

### 2. Perpetual prices and funding do not change the result (`option-a-perp/` vs `param-sweep/`, liquidate mode, 36 pairs)
- Return difference perp-priced − spot-priced hedge: mean −0.02 pp, max 0.43 pp.
- Funding PnL: mean +0.015 USDT per run.
- Reason: the hedge is small (30–100% of a spot position that is ≤ 40% of capital) and short-lived, so basis (BNB mean +0.02%, BTC/ETH −0.045%) and funding (≈ 0.0005–0.004% per 8h) barely matter.

### 3. Option A – recenter without selling spot at a loss (`option-a-perp/`, mean of 3 symbols × 4 param sets)
| Market | Mode | Return | Max DD | Grid TP | Forced exits | Hedge | Open positions at end | Profitable |
|---|---|---|---|---|---|---|---|---|
| Down | liquidate | −12.16% | −13.10% | +30.3 | −136.3 | −2.0 | 3.7 | 0/12 |
| Down | carry | −13.97% | −15.22% | +25.5 | −149.7 | +3.9 | 5.2 | 0/12 |
| Down | carry_all | −21.75% | −23.00% | +6.4 | −14.5 | +2.5 | 25.8 | 0/12 |
| Sideways | liquidate | −0.05% | −2.49% | +24.4 | −16.4 | −0.3 | 3.5 | 8/12 |
| Sideways | carry | +0.30% | −2.43% | +23.5 | −11.9 | −0.7 | 3.5 | 8/12 |
| Sideways | carry_all | +1.09% | −2.76% | +20.2 | +4.8 | −0.8 | 6.2 | 10/12 |
| Up | liquidate | +1.86% | −2.17% | +37.0 | −12.3 | −0.9 | 0.3 | 8/12 |
| Up | carry | +2.84% | −2.26% | +36.1 | −1.6 | −1.0 | 0.3 | 12/12 |
| Up | carry_all | +3.55% | −2.28% | +35.6 | +6.2 | −2.5 | 0.9 | 12/12 |

All-regime mean return: liquidate −3.45%, carry −3.61%, carry_all −5.70% (worst −30.16%).

- **carry** (full recenter keeps losing positions, downtrend half-sell kept): better in sideways and up (12/12 up runs profitable), worse in down; overall about the same as liquidate.
- **carry_all** (also no downtrend half-sell): best in sideways and up, but in down markets the losses move from realized to unrealized and grow (≈ 26 carried positions, −21.75% average, −30% worst) because nothing protects the carried spot.
- Option A alone does not make the strategy profitable overall. It removes the sideways/up losses only if something else limits the downside — that is Option B (a hedge that actually protects).

### 4. Re-test on 72 non-overlapping 30-day blocks with fixed labels (`tiles-30d-perp/`, 216 runs)
Why: the windows above pick the single most extreme period per symbol, and all three "down" windows were the **same** crash (2026-10-04 → 12-06). Here the 2 years are cut into back-to-back blocks (720 traded bars + 100 warm-up, traded periods do not overlap), 24 per symbol, and **every** block is labeled by its net change:
**down ≤ −10%, up ≥ +10%, sideways within ±3%, otherwise drift**. Default params (ATR 1.0, 10 levels, reserve 0.3), perp-priced hedge + funding. Block list: `tiles-30d-perp/tiles.json`; full tables: `tiles-30d-perp/summary.md`.

| Label | Blocks (distinct dates) | Avg price Δ | Strategy EMA rule says "down" | liquidate | carry | carry_all |
|---|---|---|---|---|---|---|
| Down | 20 (9) | −22.2% | 39% of bars | −4.63% (0/20) | −4.76% (0/20) | −6.05% (0/20) |
| Drift | 23 (16) | +2.7% | 19% | −2.02% (5/23) | −1.28% (9/23) | −0.54% (12/23) |
| Sideways | 17 (11) | −0.3% | 19% | −1.38% (0/17) | −1.21% (1/17) | −0.54% (5/17) |
| Up | 12 (6) | +22.6% | 6% | +0.05% (5/12) | +0.70% (10/12) | +1.18% (12/12) |
| **All 72** | | | | **−2.25%** (10/72), worst −9.15% | **−1.90%** (20/72), worst −8.35% | **−1.79%** (29/72), worst −10.93% |

Mean return per block (profitable blocks in brackets). Paired with liquidate on the same block, `carry_all` is better in 19/23 drift, 12/17 sideways and 9/12 up blocks (3 ties), and worse in 13/20 down blocks (−1.42 pp).

- **The result holds with an unbiased block set:** carrying losing positions helps in every non-down label, and hurts only in down blocks.
- **The down penalty is smaller than the 62-day test suggested** (−1.42 pp vs liquidate here; the −21.75% before came from one long crash). It grows with the length of the drawdown, because carried positions are never cut — 30-day blocks restart flat, so they **understate** that tail.
- **No mode makes money on average**, and sideways blocks — where a grid should earn most — are still negative in all modes. Over 30 days the grid take-profits (entry + 1 spacing, 40% of capital) do not cover fees and forced exits.
- **"Down" is clustered in time:** 15 of the 20 down blocks come from 5 dates where all three symbols fell together (blocks 10, 13, 17, 22, 23), so the down results are about 9 independent events, not 20.
- **The strategy's own trend rule is slow:** in blocks that fell ≥ 10%, only 39% of the bars meet `price < EMA14 < EMA50 < EMA200`, so the downtrend recenter and the strong-downtrend hedge fire late.

### 5. Order-flow gate from candles (`order-flow-gate/`, 414 runs) — step 1 of `docs/Grid-Order-Flow.md`
Candle approximation of the guide (no tick data), `grid_bot/strategy/order_flow.py`:
- **Range:** 14-day (336 bars) Volume Profile from candles; Value Area = 70% of volume around the POC → VAL / VAH.
- **Pressure:** (taker buy − taker sell) / volume over the last 6 candles, from the kline `taker_buy_volume` field.
- **Gate `buy`:** grid buys only while VAL ≤ price ≤ VAH and |pressure| ≤ 0.10 ("balanced").
- **Gate `exit`:** `buy` + sell all spot when price < VAL and pressure ≤ −0.10 ("breakdown").
- Thresholds were fixed up front (round numbers; |p| ≤ 0.10 holds on 70–78% of bars), not tuned.

Blocks: 69 non-overlapping 30-day blocks (720 traded bars after 720 warm-up bars so the profile and EMA200 are ready; labels as in §4: down 19, drift 25, sideways 9, up 16). Default params, perp-priced hedge + funding. Full tables: `order-flow-gate/summary.md`.

| Label | liquidate | liquidate + gate:buy | liquidate + gate:exit | carry_all | carry_all + gate:buy | carry_all + gate:exit |
|---|---|---|---|---|---|---|
| Down (19) | −4.61% | **−3.53%** | −4.26% | −6.57% | −5.61% | −5.18% |
| Drift (25) | −2.21% | −1.64% | −2.83% | **−0.14%** | −0.73% | −2.98% |
| Sideways (9) | −1.63% | −1.33% | −2.85% | **−0.45%** | −0.65% | −2.90% |
| Up (16) | +0.12% | −0.04% | −0.22% | **+1.07%** | +0.61% | −0.09% |
| **All 69** | −2.25% (13/69), worst −8.61% | **−1.75%** (15/69), worst **−6.41%** | −2.63% (8/69), worst −10.01% | **−1.67%** (32/69), worst −13.98% | −1.75% (26/69), worst −11.81% | −2.90% (11/69), worst −12.48% |

Mean return per block (profitable blocks, worst block). Gate activity: buys blocked on 55% of bars; `exit` fired ~3 times per block.

- **`gate:buy` is a risk filter, not a profit source.** With `liquidate` it improves down blocks by +1.08 pp (16/19 better) and the worst block from −8.61% to −6.41%, helps drift/sideways slightly, and costs a little in up markets (−0.15 pp). Buys fall from ~71 to ~45 per block.
- **With `carry_all` the gate only helps in down blocks** (+0.95 pp vs `carry_all`) and gives back more in the other labels, so overall it is flat (−1.67% → −1.75%).
- **`gate:exit` hurts almost everywhere** (overall −2.63% / −2.90%). Candle-level "breakdowns" fire near local lows and the price often returns to the value area: the exits are stop-losses at bad prices (forced-exit PnL ≈ −30 USDT per block). A candle proxy is not a substitute for the guide's tick-level stacked imbalances.
- **Still no variant is profitable on average.** Best mean: `carry_all` (−1.67%) and `liquidate + gate:buy` (−1.75%); the latter has less than half the worst-case loss (−6.41% vs −13.98%).

### Limits
Fills at candle close, no slippage, no liquidation model for the short (margin use stayed far below the futures wallet). 62-day study: one window per regime and symbol. 30-day blocks: each block starts flat (no carried positions from the previous block). Order-flow gate: candle approximation (volume spread evenly over each candle's range; aggressor split per candle, not per price level); heatmap / order-book signals are not testable with public history.
