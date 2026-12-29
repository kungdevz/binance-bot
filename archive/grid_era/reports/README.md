# Backtest study (2026-12-22)

All runs use the real `BacktestGridStrategy` against DynamoDB Local, 1,000 USDT start, 1h candles, 0.1% fee on buys **and** sells.
Data is public Binance market data (spot `data-api.binance.vision`, USDT-M perpetual klines and funding from `data.binance.vision`).
Tool: `python -m grid_bot.tools.backtest_report` (see its docstring). Raw numbers are in each folder's `results.json` / `results.md`.


**Pyramid VWAP-ATR-ADX grid (closed, NO-GO):** `pyramid-calibration/` (study 1), `pyramid-calibration-2/` (study 2, superseded, outputs unread), `pyramid-calibration-3/` (study 3, manual-aligned, with `diagnostics.md`), demos `pyr_demo/`, `pyr_wf_demo/`, `pyr_stress_demo/`. Summary: [docs/BACKTEST_RESULTS.md §11](../docs/BACKTEST_RESULTS.md#11-pyramid-vwap-atr-adx-grid-research-closed-no-go).

**Pure cash-flow harvester (closed, NO-GO):** v2.0 `harvester-calibration/` (PLAN), `harvester-calibration-A/`, `harvester-calibration-B/`; v2.1 `harvester-v2-1-calibration/` (PLAN), `harvester-v2-1-calibration-A/`, `harvester-v2-1-calibration-B/`, indicator check `harvester-v2-1/`. Summary: [docs/BACKTEST_RESULTS.md §12](../docs/BACKTEST_RESULTS.md#12-pure-cash-flow-harvester-v20-and-v21-research-closed-no-go).

**Overview with charts of all results:** [docs/BACKTEST_RESULTS.md](../docs/BACKTEST_RESULTS.md) (figures in `overview/`).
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
| `footprint-gate-bnb/` | 23 BNB blocks × 7 variants (tick footprint gate `fp_buy` / `fp_exit` vs off / candle gate) = 161 runs; `placebo.md` |
| `footprint-placebo-shift{168,336,504}/` | placebo: footprint features shifted 7 / 14 / 21 days, 23 blocks × {liquidate, carry_all} × fp_buy = 46 runs each |
| `hedge-tp2/` | 69 blocks × {liquidate, liquidate + gate:buy, carry_all} × tp {1, 2} + carry_all + gate:buy + tp2 = 483 runs, hedge on; `paired.md` |
| `footprint-tp2-bnb/` | 23 BNB blocks × {liquidate, liquidate + fp_buy} × tp {1, 2} + carry_all + fp_buy + tp2 = 115 runs; `paired.md` |
| `footprint-tp2-placebo-shift{168,336,504}/` | placebo for `liquidate + fp_buy + tp2`, 23 runs each |
| `fix-f18-only/` | default `liquidate`, 69 blocks, after F18 only (naked-hedge fix) |
| `hedge-tp2-fixed/` | `hedge-tp2/` rerun after F18 + F19 (483 runs); `before_after.md` |
| `footprint-tp2-bnb-fixed/`, `footprint-tp2-placebo-shift{168,336,504}-fixed/` | `footprint-tp2-bnb/` + placebo rerun after F18 + F19; `before_after.md` |
| `spot-only-400/` | spot-only at reserve 0.6 (same 400 USDT grid as the default), 69 blocks × 3 variants = 207 runs |
| `overview/` | figures for `docs/BACKTEST_RESULTS.md` (`results_charts charts`) and `curves.json`: 9 continuous 2021-12 → 2026-12 runs (`results_charts curves`) |
| `holdout-2022-2024/` | out-of-sample test: 108 blocks 2021-12 → 2024-12 × 4 frozen candidates = 432 runs; `PLAN.md` (frozen before the run), `RESULT.md`, `analysis.py` |
| `spot-vp-grid/` | 69 blocks × 9 variants (spot-only `nohedge`, Volume-Profile spacing `vp`, take profit 2 spacings `tp2`, vs default) = 621 runs |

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

### 6. Tick-level footprint gate, BNB only (`footprint-gate-bnb/`, 161 runs + 138 placebo runs) — step 2 of `docs/Grid-Order-Flow.md`
Data: all BNBUSDT spot aggTrades 2024-12 → 2026-12-21 (4.3 GB, ≈ 200 M trades, `data.binance.vision`), turned into per-candle footprint features by `grid_bot/tools/footprint.py` (fixed rules, decided before the run):
- price levels of 0.05% of price (median 12 levels per 1h candle); buy/sell volume per level from the aggressor flag (check: total volume and taker-buy volume match the klines exactly);
- **stacked imbalance**: ≥ 3 consecutive levels where one side's volume ≥ 3 × the opposite side one level away (diagonal), own side ≥ 1% of candle volume (buy stacks on 4.2% of candles, sell stacks on 4.5%);
- **bullish absorption**: market selling in the lowest 3 levels ≥ 20% of candle volume and close in the upper half (7.8% of candles; bearish mirror 7.5%).

Gate (`of_gate`, BNB blocks with 720 warm-up bars: down 4, drift 12, sideways 1, up 6):
- `fp_buy`: the grid turns **on** after a bullish absorption within 25% of the value-area width from VAL; it turns **off** on stacked buy imbalances near/above VAH, stacked sell imbalances near/below VAL, or when price leaves the value area by more than 25% of its width.
- `fp_exit`: `fp_buy` + sell all spot when it turns off on stacked sell imbalances (breakdown).

| Variant (23 BNB blocks) | Mean | Worst | Profitable | Buys blocked | Down (4) | Drift (12) | Up (6) |
|---|---|---|---|---|---|---|---|
| liquidate | −2.22% | −8.15% | 7/23 | 0% | −4.51% | −2.82% | +0.27% |
| liquidate + gate:buy (candle) | −1.62% | −6.21% | 6/23 | 55% | −3.75% | −1.97% | +0.28% |
| **liquidate + gate:fp_buy** | **−0.82%** | **−2.54%** | 7/23 | 81% | −1.75% | −0.95% | −0.02% |
| liquidate + gate:fp_exit | −1.61% | −5.87% | 2/23 | 81% | −2.26% | −1.76% | −0.33% |
| carry_all | −1.28% | −13.23% | 11/23 | 0% | −7.69% | −0.39% | +0.99% |
| carry_all + gate:fp_buy | −1.01% | −10.95% | 12/23 | 81% | −5.16% | −0.20% | +0.01% |
| carry_all + gate:fp_exit | −1.69% | −5.81% | 2/23 | 81% | −2.16% | −1.95% | −0.33% |

**Placebo control** (`footprint-gate-bnb/placebo.md`): the same `fp_*` columns shifted by 7, 14 and 21 days (same signal frequency, wrong timing):

| | Real signals | Shift 7d | Shift 14d | Shift 21d |
|---|---|---|---|---|
| liquidate + fp_buy, mean | −0.82% | −1.07% | −0.96% | −1.53% |
| liquidate + fp_buy, worst | −2.54% | −3.19% | −3.41% | −7.99% |
| carry_all + fp_buy, mean | −1.01% | −1.24% | −1.02% | −0.98% |

Real minus placebo mean: **+0.37 pp per block for liquidate (better in 14/23 blocks), +0.07 pp for carry_all (11/23)**.

- **Most of the improvement comes from trading less, not from the footprint timing.** The gate keeps the grid off on 81% of bars (18 buys per block instead of 66). Shifted signals that are just as rare get most of the same benefit.
- **The real timing adds a little for `liquidate`** (+0.37 pp, 14/23 blocks, smaller worst case than every placebo); with 23 blocks of one symbol this is within noise. For `carry_all` it adds nothing.
- **`fp_exit` hurts** (2/23 profitable): exiting on stacked sell imbalances sells near lows, like the candle exit in §5.
- **Still not profitable on average.** `liquidate + fp_buy` has the smallest loss (−0.82%) and the smallest worst case (−2.54%) of everything tested, but mostly because capital sits idle.

### 7. Spot-only grid, Volume-Profile spacing, wider take-profit (`spot-vp-grid/`, 621 runs) — D14 option 1
Question: does the grid work better without the futures hedge, with spacing from the order-flow value area instead of ATR, and with a wider take-profit?

New options (all opt-in, defaults unchanged):
- `hedge_enabled=false`: no short ever; the futures share (30%) goes to the spot grid (70% of capital instead of 40%).
- `spacing_mode=vp`: spacing = (VAH − VAL) / 10 from the 14-day candle profile; buy levels `VAL + k·spacing` below price; recenter when VAL or VAH moves by more than one spacing.
- `tp_spacings=2`: take profit at entry + 2 spacings.

Same 69 blocks as §5 (`data/tiles_of/`, 720 warm-up bars, perp prices + funding where a hedge exists).

| Variant | Mean | Median | Worst | Profitable | Down (19) | Drift (25) | Sideways (9) | Up (16) | Paired vs default |
|---|---|---|---|---|---|---|---|---|---|
| liquidate (default, hedge on) | −2.25% | −1.63% | −8.61% | 13/69 | −4.61% | −2.21% | −1.63% | +0.12% | – |
| liquidate + nohedge | −3.53% | −2.56% | −19.14% | 16/69 | −8.46% | −2.66% | −2.70% | +0.48% | −1.28 pp (26/69) |
| liquidate + gate:buy + nohedge | −2.68% | −1.77% | −15.29% | 16/69 | −5.93% | −2.33% | −1.91% | +0.20% | −0.43 pp (32/69) |
| carry_all + nohedge | −2.98% | −0.40% | −27.19% | 32/69 | −12.44% | −0.13% | +0.15% | +2.04% | −0.73 pp (47/69) |
| carry_all + nohedge + tp2 | −2.63% | −0.03% | −27.13% | 34/69 | −12.42% | +0.28% | +0.49% | +2.67% | −0.38 pp (49/69) |
| liquidate + vp + nohedge | −5.03% | −4.28% | −15.77% | 4/69 | −9.06% | −4.58% | −5.24% | −0.85% | −2.78 pp (5/69) |
| carry_all + vp + nohedge | −2.78% | −0.44% | −25.74% | 32/69 | −11.26% | −0.60% | +0.37% | +2.14% | −0.52 pp (42/69) |
| carry_all + vp + nohedge + tp2 | −2.56% | −0.54% | −25.74% | 33/69 | −11.22% | −0.42% | +0.60% | +2.61% | −0.30 pp (44/69) |
| **carry_all + gate:buy + vp + nohedge + tp2** | **−2.30%** | −0.32% | −24.35% | 32/69 | −9.95% | −0.40% | +0.86% | +2.05% | −0.04 pp (46/69) |

PnL parts per block (USDT): `liquidate` grid TP +14.4, forced exits −32.9; `carry_all + nohedge + tp2` grid TP +14.8, forced exits +9.5, 11 positions carried at the end.

- **Removing the hedge makes down blocks much worse** (`liquidate` −4.61% → −8.46%, worst −8.61% → −19.14%). The spot share also rises from 40% to 70%, so this mixes "no hedge" with "more spot exposure"; the higher grid TP (+24.7 vs +14.4) shows the capital effect.
- **Spot-only + `carry_all` wins more often but loses big in down markets.** Median block ≈ 0%, about half the blocks profitable, small gains in drift/sideways/up, and −10% to −12% in down blocks (worst −24% to −27%). This is buy-and-hold-like exposure, not a grid edge.
- **Value-area spacing does not beat ATR spacing.** With `carry_all` it is within 0.2–0.4 pp of ATR. With `liquidate` it is the worst variant (−5.03%, 4/69 profitable): each value-area move triggers a full recenter with forced sells.
- **A wider TP helps a little** (+0.2 to +0.35 pp, fewer buys); it does not change the sign.
- **No variant is profitable on average.** The best spot-only variant ties the default on the mean (−2.30% vs −2.25%) with about 3× the worst-case loss.

### 8. Hedge on + take profit at 2 spacings (`hedge-tp2/`, `footprint-tp2-bnb/`, 667 runs + 69 placebo runs) — D15 option 1
Question: does a wider take profit improve the lowest-risk variants when the hedge stays on (same 40% spot share as the default)? The threshold (2 spacings) was fixed before the run; no other values were tried.

69 blocks (`data/tiles_of/`, same as §5 and §7):

| Variant | Mean | Median | Worst | Profitable | Down (19) | Drift (25) | Sideways (9) | Up (16) | Paired vs default | Buys |
|---|---|---|---|---|---|---|---|---|---|---|
| liquidate (default) | −2.25% | −1.63% | −8.61% | 13/69 | −4.61% | −2.21% | −1.63% | +0.12% | – | 71 |
| liquidate + tp2 | −2.02% | −1.48% | −8.49% | 16/69 | −4.63% | −1.86% | −1.35% | +0.46% | +0.24 pp (54/69) | 57 |
| liquidate + gate:buy | −1.75% | −1.39% | −6.41% | 15/69 | −3.53% | −1.64% | −1.33% | −0.04% | +0.51 pp (44/69) | 45 |
| **liquidate + gate:buy + tp2** | **−1.57%** | −1.37% | **−6.23%** | 16/69 | −3.50% | −1.43% | −1.12% | +0.27% | +0.69 pp (49/69) | 37 |
| carry_all | −1.67% | −0.23% | −13.98% | 32/69 | −6.57% | −0.14% | −0.45% | +1.07% | +0.58 pp (46/69) | 71 |
| **carry_all + tp2** | **−1.49%** | +0.03% | −13.94% | 35/69 | −6.57% | +0.05% | −0.29% | +1.45% | +0.76 pp (49/69) | 56 |
| carry_all + gate:buy + tp2 | −1.57% | −0.59% | −11.78% | 28/69 | −5.58% | −0.50% | −0.48% | +0.91% | +0.68 pp (49/69) | 36 |

tp2 vs tp1 on the same block: `liquidate` +0.24 pp (54/69 better), `liquidate + gate:buy` +0.18 pp (62/69), `carry_all` +0.18 pp (55/69). By label: down −0.02…+0.02 pp, drift +0.19…+0.34, sideways +0.16…+0.29, up +0.30…+0.38.

23 BNB blocks with the tick footprint gate (`data/tiles_fp/`):

| Variant | Mean | Worst | Profitable | Paired vs liquidate |
|---|---|---|---|---|
| liquidate | −2.22% | −8.15% | 7/23 | – |
| liquidate + tp2 | −1.72% | −7.40% | 8/23 | +0.49 pp (20/23) |
| liquidate + fp_buy | −0.82% | −2.54% | 7/23 | +1.40 pp (15/23) |
| **liquidate + fp_buy + tp2** | **−0.73%** | −2.73% | 7/23 | +1.48 pp (16/23) |
| carry_all + fp_buy + tp2 | −0.96% | −10.92% | 12/23 | +1.26 pp (15/23) |

Placebo for `liquidate + fp_buy + tp2` (features shifted 7/14/21 days): −1.03% / −0.85% / −1.41%; real minus mean placebo **+0.36 pp (13/23)**, the same as without tp2 (§6).

- **tp2 is a small, consistent gain.** It wins in most blocks, but only adds about 0.2 pp per 30 days. It does nothing in down blocks, where the losses are.
- **Where the gain comes from:** fewer round trips. Buys fall by about 20%, so fees and forced-exit losses shrink (`liquidate`: forced exits −32.9 → −29.7 USDT, buy fees lower). Take-profit income is slightly *lower* (+14.4 → +12.9). The wider target does not earn more per trade on net; it trades less.
- **Best so far:** mean `carry_all + tp2` −1.49% (worst −13.94%); risk `liquidate + gate:buy + tp2` −1.57% (worst −6.23%, live-capable); BNB only `liquidate + fp_buy + tp2` −0.73% (worst −2.73%, backtest only, mostly trading less).
- **Still no variant is profitable on average.** Down blocks (−3.5% to −6.6%) decide the result, and no grid setting so far changes them.

### 9. Engine fixes from the cash-flow check (F18, F19) and spot-only at equal capital — results before 2026-12-23 §1–§8 are pre-fix
The PnL parts did not add up in hedged runs (gaps up to −22.6 USDT). Two engine bugs caused it (`.kiro/specs/stabilize-and-deploy/design.md` §2.7a):
- **F18 naked hedge:** after grid take-profits sold the last spot, the open short was never managed (75% of hedge-open hours in the default had no spot). Now closed with reason `NO_SPOT`.
- **F19 repeated half-sell:** a hedge exit that dropped a pending downtrend recenter left the old grid, and the next bar sold half the spot again. Now the grid is rebuilt at the current price.

Rerun of §8 on the same 69 blocks (`hedge-tp2-fixed/`), before → after:

| Variant | Mean | Worst | Down (19) | Drift (25) | Up (16) |
|---|---|---|---|---|---|
| liquidate (default) | −2.25% → −2.24% | −8.61% → −10.69% | −4.61% → −5.05% | −2.21% → −1.83% | +0.12% → +0.16% |
| liquidate + gate:buy + tp2 | −1.57% → −1.48% | −6.23% → −9.43% | −3.50% → −3.62% | −1.43% → −1.18% | +0.27% → +0.33% |
| carry_all + tp2 | −1.49% → −1.56% | −13.94% → −16.03% | −6.57% → −6.98% | +0.05% → +0.13% | +1.45% → +1.50% |
| carry_all + gate:buy + tp2 | −1.57% → **−1.43%** | −11.78% → −15.97% | −5.58% → −5.31% | −0.50% → −0.33% | +0.91% → +0.91% |

BNB footprint: `liquidate + fp_buy + tp2` −0.73% → −0.62% (worst −2.95%); real minus placebo +0.29 pp (13/23).

- **Averages hardly change; tails get worse.** The old bug acted as an accidental "stop buying after a crash": the frozen grid sat above the price. With a rebuilt grid the bot buys into the crash and half-sells again. In the default's worst block forced exits went from −61 to −86 USDT.
- **The cash flow now reconciles:** max |gap| 0.00 USDT and 0 naked-hedge bars in all 667 reruns.

Spot-only at the same 400 USDT grid as the default (`spot-only-400/`, reserve 0.6; spot-only runs are unaffected by F18/F19):

| Variant | Mean | Worst | Profitable | Down (19) | Paired vs default (fixed) |
|---|---|---|---|---|---|
| liquidate (default, hedge on) | −2.24% | −10.69% | 13/69 | −5.05% | – |
| liquidate + nohedge | −2.02% | −10.94% | 16/69 | −4.83% | +0.22 pp (44/69) |
| liquidate + vp + nohedge | −2.88% | −9.01% | 4/69 | −5.18% | −0.63 pp (19/69) |
| carry_all + nohedge + tp2 | −1.52% | −15.43% | 34/69 | −7.14% | +0.73 pp (53/69) |

- **At equal spot capital the hedge adds nothing measurable.** §7's "removing the hedge hurts" came from the larger spot share (70% vs 40%), not from the hedge.
- **Value-area spacing is still worse than ATR** with `liquidate`.
- **Still no variant is profitable on average.**

### 10. Out-of-sample (hold-out) test, 2021-12 → 2024-12 (`holdout-2022-2024/`, 432 runs) — R7.6
Every earlier study used the same two years (2024-12 → 2026-12). This test ran 4 candidates, frozen in `PLAN.md` before the run, **once** on 108 older blocks no study had used (down 24, drift 30, sideways 21, up 33; includes the 2022 bear market). Same engine (post-F25), same rules, same labels. Checks: 0 errors, max |cashflow_gap| 0.00, 0 naked-hedge bars.

| Variant | Set | Mean | Median | Worst | Profitable | Down | Up | Paired Δ vs default | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| liquidate (default) | in-sample | −2.24% | −1.53% | −10.69% | 13/69 | −5.05% | +0.16% | – | |
| | **hold-out** | **−1.74%** | −1.19% | −9.73% | 21/108 | −4.67% | +0.16% | – | |
| liquidate + gate:buy + tp2 | in-sample | −1.48% | −1.12% | −9.43% | 16/69 | −3.62% | +0.33% | +0.76 pp (47/69) | |
| | **hold-out** | **−1.02%** | −0.68% | −8.10% | 34/108 | −2.76% | +0.14% | +0.73 pp (69/108) | holds |
| carry_all + tp2 | in-sample | −1.56% | +0.10% | −16.03% | 36/69 | −6.98% | +1.50% | +0.68 pp (51/69) | |
| | **hold-out** | **−1.21%** | +0.28% | −14.76% | 57/108 | −7.00% | +1.91% | +0.53 pp (80/108) | holds |
| carry_all + gate:buy + tp2 | in-sample | −1.43% | −0.58% | −15.97% | 30/69 | −5.31% | +0.91% | +0.81 pp (54/69) | |
| | **hold-out** | **−1.05%** | +0.10% | −11.06% | 55/108 | −5.32% | +1.26% | +0.70 pp (71/108) | holds |

- **The ranking holds out of sample.** All three candidates beat the default by about the same margin as in-sample (+0.53 to +0.73 pp per block vs +0.68 to +0.81), in 64–74% of the hold-out blocks. The in-sample advantage was not fitted to the 2024–2026 data.
- **Nothing is profitable on average, in either period.** Profit factor of block returns stays well below 1 (0.10–0.40).
- **`liquidate + gate:buy + tp2` is the safest:** smallest down-block loss (−2.76%), smallest mean drawdown (−2.36%), worst block −8.10%. It wins mostly by buying half as often (33 vs 65 buys per block), which halves the forced-exit losses (−16.5 vs −30.1 USDT). It works in live mode.
- **The `carry_all` variants win more blocks** (51–53% profitable, median ≥ 0) **but carry the tail risk:** worst block −14.76% (ETH month −36.0%) / −11.06% (ETH month −45.6%).
- The two periods give the same picture, so the remaining question is risk preference, not which variant is real.

### Limits
Fills at candle close, no slippage, no liquidation model for the short (margin use stayed far below the futures wallet). 62-day study: one window per regime and symbol. 30-day blocks: each block starts flat (no carried positions from the previous block). Order-flow gate: candle approximation (volume spread evenly over each candle's range; aggressor split per candle, not per price level); heatmap / order-book signals are not testable with public history. Footprint gate: one symbol (BNB), 23 blocks (only 4 down, 1 sideways), 1h candles (footprint signals are usually read on shorter bars).

- `barbell-portfolio-v1/`: continuous Sleeve A (Pyramid BTC, 40,000) + Sleeve B (Harvester v2.1 BTC/ETH/BNB, 3 x 20,000) portfolio, 2021-11-22 -> 2025-12-15, post-hoc. NO-GO: yield 2.1-3.4% (gate 6%), MDD 31% (gate 25%), min operating ratio 0.67.
