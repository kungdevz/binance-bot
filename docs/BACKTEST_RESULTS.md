# Backtest Results: Binance Grid Bot

All backtest results of this project in one place, with charts. Status: 2026-12-25 (current engine after fixes F18–F25; Pyramid §11, harvester §12 and barbell portfolio §13 closed).

Figures are built from the result files in `reports/` by `grid_bot/tools/results_charts.py` (see [How to reproduce](#9-how-to-reproduce)). Detailed per-study notes stay in [`reports/README.md`](../reports/README.md); the study plan and decisions are in `.kiro/specs/strategy-research/`.

## Contents

- [1. Summary](#1-summary)
- [2. How the tests work](#2-how-the-tests-work)
- [3. Current results (fixed engine)](#3-current-results-fixed-engine)
- [4. What each change does](#4-what-each-change-does)
- [5. Order flow: tick footprint and the placebo test](#5-order-flow-tick-footprint-and-the-placebo-test)
- [6. Continuous five-year runs (illustration)](#6-continuous-five-year-runs-illustration)
- [7. Engine fixes and how they changed the results](#7-engine-fixes-and-how-they-changed-the-results)
- [8. Study history](#8-study-history)
- [9. How to reproduce](#9-how-to-reproduce)
- [10. Limits](#10-limits)
- [11. Pyramid VWAP-ATR-ADX grid (research closed, NO-GO)](#11-pyramid-vwap-atr-adx-grid-research-closed-no-go)
- [12. Pure cash-flow harvester v2.0 and v2.1 (research closed, NO-GO)](#12-pure-cash-flow-harvester-v20-and-v21-research-closed-no-go)
- [13. Barbell portfolio: continuous verification (closed, NO-GO)](#13-barbell-portfolio-continuous-verification-closed-no-go)
- [14. Regime-Adaptive Concentrated LIFO v3.0: one-shot hold-outs (closed, NO-GO)](#14-regime-adaptive-concentrated-lifo-v30-one-shot-hold-outs-closed-no-go)
- [15. Pure Trend-Following trend_v1 (Binance TH, r_earn = 0.0): one-shot study (closed, NO-GO)](#15-pure-trend-following-trend_v1-binance-th-r_earn--00-one-shot-study-closed-no-go)

---

## 1. Summary

- **No tested variant makes money on average.** Over 177 non-overlapping 30-day blocks (69 in 2024-12 → 2026-12, 108 in 2021-12 → 2024-12; BNB, BTC, ETH) every variant has a negative mean return per block.
- **The grid itself earns.** The default takes about **14–16 USDT per month (≈ 3.4–3.7 USDT per week) on 1,000 USDT** from grid take-profits. Forced sells when the grid recenters cost about twice that, so the default loses about 17–22 USDT per month.
- **Down markets decide the result.** Up blocks are roughly break-even or positive; blocks where the price falls 10% or more lose 3–7%.
- **Three candidates beat the default in both periods** by 0.5–0.8 percentage points per block, also on older data that no study had used before (out-of-sample test). The improvements are real but are loss reductions, not profits.
  - `liquidate + gate:buy + tp2` is the **lowest-risk** choice: hold-out mean −1.02% vs −1.74% for the default, smallest losses in down blocks, worst block −8.1%. Works in live mode.
  - The `carry_all` variants **win more blocks** (about half are profitable) but have the **deepest losses** (worst block −11% to −15%).
- **Run continuously for five years (2021-12 → 2026-12), every variant loses 19–37%.** For BNB and BTC that is worse than simply holding the coin; for ETH (−63%) it is better. See §6.
- **The Pyramid VWAP-ATR-ADX grid (second strategy, from the manual) is closed as NO-GO** after three pre-registered studies: no coin passes the manual's gates; ETH and BNB lose to holding coin out-of-sample, BTC beats holding but fails profit factor, WFE and stability. See §11.
- **The pure spot cash-flow harvester (third strategy, v2.0 and v2.1) is closed as NO-GO** after two pre-registered calibration studies: no candidate reaches the cash-yield gate. v2.1 halved BTC drawdown (≈ 34% → ≈ 17%) but earned 2.9–3.5%/yr against a 5% gate. See §12.
- **The barbell portfolio (Pyramid sleeve 40% + Harvester v2.1 sleeve 60%, 100,000 USDT, continuous) is closed as NO-GO** after one post-hoc verification: yield 2.1–3.4%/yr vs 6%, MDD 31% vs 25%, minimum operating ratio 0.674 vs 0.75. The Pyramid sleeve caused the failure; the Harvester sleeves scaled cleanly. See §13.
- **Pure trend-following `trend_v1` (long-only spot, Donchian 20d / 10d + Chandelier 3 ATR, 1% risk, Binance TH without Earn) is closed as NO-GO** after one pre-registered one-shot study: drawdowns stay at 2.7–7.6% against 60–96% for buy-and-hold, but CAGR is 13.3%/yr (2018–2021) and 4.2%/yr (2021–2026) against a 15% gate. See §15.
- Most of the improvement comes from **trading less** (half as many buys means half as many forced sells), not from better timing. A placebo test with time-shifted signals gets most of the same gain.

## 2. How the tests work

| Item | Setting |
|---|---|
| Capital | 1,000 USDT: 40% spot grid, 30% reserve, 30% futures wallet for the hedge (spot-only mode: 70% grid) |
| Grid | 10 buy levels below the price, spacing = ATR14 × 1.0; each buy sells at entry + 1 spacing (`tp2`: 2 spacings) |
| Hedge | short USDT-M perpetual, priced from perp candles, funding settled every 8 hours |
| Costs | 0.1% fee on every spot buy and sell |
| Fills | at the 1h candle close (no slippage; see [Limits](#10-limits)) |
| Blocks | back-to-back 30-day blocks (720 hourly bars + 720 warm-up bars); each block starts with cash only |
| Labels | fixed before any run, from the price change over the block: **down** ≤ −10%, **up** ≥ +10%, **sideways** within ±3%, otherwise **drift** |
| Periods | **in-sample** 2024-12-22 → 2026-12-22 (69 blocks, used by every study); **hold-out** 2021-12-22 → 2024-12-06 (108 blocks, used once) |
| Checks per run | 0 errors; cash flow reconciles (`cashflow_gap` ≈ 0: equity change = grid take-profits + forced sells + hedge + funding − fees + open spot); no hedge open without spot |
| Comparison | paired: the same block with and without a change |

**Variant names.** `liquidate` = default recenter (sell losing spot when the grid moves). `carry_all` = keep losing spot and its sell targets when the grid moves. `gate:buy` = buy only while the price is inside the 14-day Volume Profile value area and taker buy/sell pressure is balanced. `tp2` = take profit at 2 spacings. `nohedge` = never open a short. `vp` = spacing from the value area instead of ATR. `fp_buy` = tick-footprint gate (BNB only, backtest only).

## 3. Current results (fixed engine)

### 3.1 Mean return per block

![Mean return per block](../reports/overview/fig2_mean_returns.png)

| Variant | Period | Mean | Median | Worst block | Profitable blocks | Mean max drawdown | vs default, same blocks |
|---|---|---|---|---|---|---|---|
| Default (`liquidate`) | in-sample | −2.24% | −1.53% | −10.69% | 13/69 | −3.43% | – |
| | hold-out | −1.74% | −1.19% | −9.73% | 21/108 | −3.07% | – |
| `liquidate + gate:buy + tp2` | in-sample | −1.48% | −1.12% | −9.43% | 16/69 | −2.57% | +0.76 pp, 47/69 better |
| | hold-out | **−1.02%** | −0.68% | **−8.10%** | 34/108 | **−2.36%** | +0.73 pp, 69/108 better |
| `carry_all + tp2` | in-sample | −1.56% | +0.10% | −16.03% | 36/69 | −4.24% | +0.68 pp, 51/69 better |
| | hold-out | −1.21% | +0.28% | −14.76% | **57/108** | −4.32% | +0.53 pp, 80/108 better |
| `carry_all + gate:buy + tp2` | in-sample | −1.43% | −0.58% | −15.97% | 30/69 | −3.45% | +0.81 pp, 54/69 better |
| | hold-out | −1.05% | +0.10% | −11.06% | 55/108 | −3.60% | +0.70 pp, 71/108 better |

Sources: `reports/hedge-tp2-fixed/`, `reports/holdout-2022-2024/` (plan frozen before the run in `PLAN.md`).

### 3.2 Where the money goes

![Where the money goes](../reports/overview/fig1_money_flow.png)

Each bar splits the average result of one 30-day block into its parts. Green is what the grid earns from take-profit sells. Red is the loss from forced sells when the grid recenters. Purple is the loss still open at the end of the block (positions bought and not yet sold). The black diamond is the net result.

**Grid income per week and per month** (USDT on 1,000 USDT capital, after sell fees):

| Variant | Period | Grid income / month | Grid income / week | Take-profit sells / month | Buys / month | Forced sells / month | Net / month | Net / week |
|---|---|---|---|---|---|---|---|---|
| Default | in-sample | 14.5 | 3.4 | 42 | 74 | −33.3 | −22.4 | −5.2 |
| | hold-out | 16.0 | 3.7 | 38 | 65 | −30.1 | −17.4 | −4.1 |
| `liquidate + gate:buy + tp2` | in-sample | 8.4 | 2.0 | 15 | 36 | −20.0 | −14.8 | −3.5 |
| | hold-out | 10.0 | 2.3 | 14 | 33 | −16.5 | −10.2 | −2.4 |
| `carry_all + tp2` | in-sample | 9.0 | 2.1 | 23 | 55 | +1.3 | −15.6 | −3.6 |
| | hold-out | 11.2 | 2.6 | 21 | 50 | +3.0 | −12.1 | −2.8 |
| `carry_all + gate:buy + tp2` | in-sample | 6.7 | 1.6 | 16 | 35 | +1.7 | −14.3 | −3.3 |
| | hold-out | 8.2 | 1.9 | 14 | 33 | +2.5 | −10.5 | −2.5 |

"Month" = one 30-day block; "week" = month × 7/30.

- With `liquidate` the loss is **realized** as forced sells. With `carry_all` the same loss stays **open** (purple): the positions are carried with their sell targets, which helps when the price comes back and hurts when it keeps falling.
- The hedge adds almost nothing (±1 USDT per block): it is small and closes early.
- Fees are small (1–3 USDT per block). They are not the problem.

### 3.3 By market type

![Return by market type](../reports/overview/fig3_by_market.png)

- **Down blocks** cost 3–7% per block in both periods. `liquidate + gate:buy + tp2` loses least (−2.8% hold-out); `carry_all + tp2` loses most (−7.0%).
- **Up blocks**: `carry_all` variants gain +0.9% to +1.9%; `liquidate` variants stay near 0, because their forced sells give back the gains.
- **Drift and sideways** blocks lose a little for every variant. A pure grid should profit in sideways markets; it does not here, because spacing at ATR × 1 with 0.1% fees leaves a small margin per trade, and the grid also recenters in sideways markets.

### 3.4 Spread of results and tail risk

![Distribution of block returns, hold-out](../reports/overview/fig4_distribution.png)

Each dot is one hold-out block, colored by market type. The box holds the middle half of the blocks. The `carry_all` boxes reach higher (more profitable blocks) but also much lower: their eight worst blocks are all down markets. The worst are ETH months: −14.8% for `carry_all + tp2` when ETH fell 36%, −11.1% for `carry_all + gate:buy + tp2` when ETH fell 46%.

### 3.5 Block by block against the default

![Paired difference vs default, hold-out](../reports/overview/fig5_paired_vs_default.png)

Each bar is one hold-out block: the candidate's return minus the default's return on the same block. Green = the candidate lost less. `liquidate + gate:buy + tp2` rarely loses much against the default (worst −2.8 pp); `carry_all + tp2` wins most often (80/108) but its losses, when they happen, are large (down to −10.7 pp).

## 4. What each change does

![Effect of each change](../reports/overview/fig6_effect_of_each_change.png)

Each row compares one change with the default on the same blocks. The dot is the mean difference per block; the bar is a 90% bootstrap interval; the text gives how many blocks were better. Grey = in-sample, blue = hold-out (only the three final candidates were run on the hold-out).

| Change | Effect per block | Reading |
|---|---|---|
| Take profit at 2 spacings (`tp2`) | +0.25 pp, 60/69 better | Small but very consistent. Fewer round trips, so fewer fees and forced sells. Does nothing in down blocks. |
| Buy gate (`gate:buy`) | +0.60 pp | Stops buying while the price is outside the value area. Mostly a risk filter: it buys about 40% less. |
| Buy gate + tp2 | +0.76 pp in-sample, **+0.73 pp hold-out** | The two add up. Lowest risk. |
| `carry_all` | +0.48 pp | Avoids realizing losses on recenter; deeper tails. |
| `carry_all` + tp2 / + buy gate + tp2 | +0.53 to +0.81 pp | Best medians; deepest tails. |
| No hedge, same 400 USDT grid | +0.22 pp | At equal spot capital the hedge adds nothing measurable. |
| No hedge + value-area spacing | **−0.63 pp** | Value-area moves trigger extra recenters and forced sells. Worse than ATR spacing. |
| Tick-footprint buy gate (BNB) | +1.14 pp (23 blocks) | Largest effect, but see the placebo test below. |

Not shown (tested earlier, pre-fix engine, all worse than the default): candle-based order-flow exits (`gate:exit`, −0.4 to −1.2 pp; they sell near local lows), footprint exits (`fp_exit`), wider ATR spacing and 5 levels (param sweep).

## 5. Order flow: tick footprint and the placebo test

![Footprint gate vs placebo](../reports/overview/fig7_footprint_placebo.png)

The footprint gate is built from 4.3 GB of BNB trades (every trade, 2024-12 → 2026-12): it turns the grid on after "absorption" near the value-area low and off on "stacked imbalances" near the edges. It is off on about 81% of the hours.

To check whether the signal timing matters, the same signals were shifted by 7, 14 and 21 days (same number of on/off switches, wrong timing). The shifted versions get most of the gain: −0.81% to −1.03% vs −0.62% for the real signals and −1.85% for the default. The real timing adds about **+0.3 pp per block** (13 of 23 blocks), which is within noise at this sample size. Most of the benefit is from being out of the market.

The footprint gate needs a trade stream that the live bot does not have yet, so it is backtest-only.

## 6. Continuous five-year runs (illustration)

![Continuous equity curves](../reports/overview/fig9_equity_curves.png)

One run per symbol over the whole five years (2021-12 → 2026-12), without restarting each month. This is closer to how the bot would run, but positions and drawdowns carry from month to month, so it is one path rather than a statistic. The shaded part is the hold-out period. Light grey lines are buy-and-hold of the whole capital and of the 40% spot share.

| Symbol | Price change | Buy and hold 1,000 | Buy and hold 40% share | Default (`liquidate`) | `liquidate + gate:buy + tp2` | `carry_all + tp2` |
|---|---|---|---|---|---|---|
| BNBUSDT | -17.1% | -17.1% | -6.8% | -36.7% (max DD -36.8%) | -31.5% (max DD -31.8%) | -20.6% (max DD -28.4%) |
| BTCUSDT | -8.0% | -8.0% | -3.2% | -37.1% (max DD -37.2%) | -31.2% (max DD -31.6%) | -18.8% (max DD -27.9%) |
| ETHUSDT | -63.1% | -63.1% | -25.3% | -37.4% (max DD -37.6%) | -36.3% (max DD -36.8%) | -25.1% (max DD -29.1%) |

All 9 runs: 0 errors, cash flow reconciles. Source: `reports/overview/curves.json`.

- **Over five years every variant loses 19–37%.** The default loses about 37% on all three coins, almost regardless of the price path (BTC −8%, BNB −17%, ETH −63%): it bleeds steadily, about 0.75% a month, and its maximum drawdown is almost its final loss.
- **For BNB and BTC, simply holding the coin did better than every grid variant.** Even holding only 40% of the capital in the coin and the rest in cash (the same split the grid uses) beat all three variants on BNB and BTC.
- **For ETH, which fell 63%, every variant did better than holding ETH.** `carry_all + tp2` ended level with holding a 40% ETH share (−25.1% vs −25.3%).
- `carry_all + tp2` loses least (−19% to −25%) but follows the market up and down; the `liquidate` variants are flatter and decline steadily.
- **Continuous runs lose less per month than the block averages.** The default loses about 0.8% a month here, against −1.7% to −2.2% per 30-day block. The block numbers describe a bot started fresh with a full grid every month; a bot left running trades with a smaller budget after losses. The exact cause has not been analyzed yet.

## 7. Engine fixes and how they changed the results

A cash-flow check of every run (equity change must equal the sum of the parts) found two engine bugs in December 2026. Both were fixed before the results above (design: `.kiro/specs/stabilize-and-deploy/design.md` §2.7a–b).

- **F18, naked hedge:** after grid take-profits sold the last spot, an open short had no exit rule. In the default this was 75% of the hours a hedge was open. The short is now closed when the spot is gone.
- **F19, repeated half-sell:** when the hedge closed early or never opened, the old grid stayed, and the next hour sold half of the remaining spot again. The grid is now rebuilt at the current price.

![Engine fix effect](../reports/overview/fig8_engine_fix_effect.png)

Means barely moved (−2.25% → −2.24% for the default). Worst blocks got 2–4 points worse: the bug had acted as an accidental "stop buying after a crash", because the frozen grid sat above the price. Later fixes (F21–F25) changed live-mode behavior and tests only; a 12-run check showed identical backtest results.

**All numbers in studies before 2026-12-23 (table below, marked "pre-fix") were produced with the old engine.** Their direction is still informative; their exact values are not.

## 8. Study history

3,877 block runs plus 4 single runs, in the order they were done. "Pre-fix" = before F18/F19.

| # | Study | Folder | Runs | Engine | Main result |
|---|---|---|---|---|---|
| 1 | Baseline: one BNB run, 2026-10 → 12 (BNB −40.5%) | `bnb-1h-baseline/` | 1 | pre-fix | −10.2% (buy-and-hold −40.5%, buy-and-hold of the spot share −16.2%). Grid take-profits +25.9, forced sells −121.5 USDT. |
| 2 | Extreme windows + parameter sweep | `regimes-baseline/`, `param-sweep/` | 153 | pre-fix | Down windows 0/48 profitable, sideways 16/48, up 32/48. The hedge covered 2.4% of forced-sell losses. (Window choice was biased; replaced by blocks.) |
| 3 | Perp prices + funding for the hedge | `option-a-perp/` vs `param-sweep/` | 108 | pre-fix | −0.02 pp: not material at this hedge size. |
| 4 | Recenter modes on 72 non-overlapping blocks | `tiles-30d-perp/` | 216 | pre-fix | liquidate −2.25%, carry −1.90%, carry_all −1.79%. |
| 5 | Candle order-flow gate | `order-flow-gate/` | 414 | pre-fix | `liquidate + gate:buy` −1.75% (worst −6.4%); exit gates lose. |
| 6 | Tick footprint, BNB + placebo | `footprint-gate-bnb/`, `footprint-placebo-*` | 299 | pre-fix | `liquidate + fp_buy` −0.82% (worst −2.5%); placebo gets most of it. |
| 7 | Spot-only, value-area spacing, wider take profit | `spot-vp-grid/` | 621 | spot-only runs valid; hedged rows pre-fix | Best spot-only −2.30% (worst −24.4%, 70% in spot). Value-area spacing ≈ ATR with carry_all, much worse with liquidate. |
| 8 | Hedge on + tp2 | `hedge-tp2/`, `footprint-tp2-*` | 667 | pre-fix | tp2 +0.18 to +0.24 pp per block, most blocks better. |
| 9 | Rerun after F18/F19 | `hedge-tp2-fixed/`, `footprint-tp2-*-fixed/`, `fix-f18-only/` | 736 | **fixed** | §3 and §7 above. |
| 10 | Spot-only at the same 400 USDT grid | `spot-only-400/` | 207 | **fixed** (spot-only) | No hedge −2.02% vs default −2.24%: the hedge adds nothing measurable at equal capital. |
| 11 | Out-of-sample test, 2021–2024 | `holdout-2022-2024/` | 432 | **fixed** | All three candidates beat the default by the same margin as in-sample. |
| 12 | Engine equivalence checks | `equiv-check/`, `equiv-check-head/` | 24 | **fixed** | F21–F25 leave backtest results unchanged. |

## 9. How to reproduce

DynamoDB Local must run (`podman-compose up -d dynamodb`); see `.kiro/steering/tech.md` for the environment variables.

```bash
UV="uv run --offline --no-project --python 3.12 --with-requirements requirements.txt"
# block results (example: the hold-out run)
$UV python -m grid_bot.tools.backtest_report sweep data/tiles_holdout/*_t*.csv --name holdout-2022-2024 \
    --futures on --warmup 720 --workers 4 \
    --variants liquidate:off liquidate:buy:atr:on:2 carry_all:off:atr:on:2 carry_all:buy:atr:on:2
# continuous equity curves (slow) and all figures (needs matplotlib, see requirements-dev.txt)
$UV python -m grid_bot.tools.results_charts curves --workers 4
$UV --with matplotlib python -m grid_bot.tools.results_charts charts
```

Data comes from public Binance archives only (`data-api.binance.vision`, `data.binance.vision`); it is not committed (`data/` is ignored). `grid_bot/tools/fetch_ohlcv.py` downloads it.

## 10. Limits

- **Fills at the candle close, no slippage.** A real limit-order grid would also catch price moves inside the hour, so grid income is probably understated; market orders in live mode would pay some slippage. A next-bar-open / slippage check has not been run yet.
- **Three correlated coins.** BNB, BTC and ETH move together, so the 177 blocks are not 177 independent tests; down blocks come from 21 distinct dates. The coins are also survivors; results may not carry to other coins.
- **Each block starts flat.** Block results understate the risk of carrying positions for longer than 30 days; §6 shows one continuous path.
- **One parameter set.** Levels (10), ATR multiplier (1.0) and capital split (40/30/30) were not re-tuned after the fixes; the hold-out test only confirms the four frozen candidates.
- **No liquidation model** for the short (its margin use stayed far below the futures wallet).

## 11. Pyramid VWAP-ATR-ADX grid (research closed, NO-GO)

Second strategy, built from `docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md` and `docs/CEX_Grid_Mathematical_Specification_EN.md` in `grid_bot/strategy/pyramid/` (spec `.kiro/specs/pyramid-grid/`, R1–R12). Backtest only; it holds coin from the start (X = 0.5), so it is compared with **hold X** (X of capital in coin, rest in USDT). Status 2026-12-24: **closed after three studies, each pre-registered with a committed PLAN.md; no hold-out was run.** All numbers are calibration results (a selection set), not estimates of live performance.

### 11.1 What was built
Indicators (rolling VWAP from quote volume, Wilder ATR 1h/4h/1d, ADX/DI on 4h, NATR_w, D_ATR), grid math (range R, spacing M with fee floor, log layer counts, pyramid sizing, exchange rounding), trailing triggers, fills (maker with 0.03% penetration, gap at open, 3-term slippage, buy fee in coin), the 5-state machine (S0 base build inside −2.2 ≤ D_ATR ≤ 0, S1 grid, S2/S3 locks with hysteresis and skipped-order queues, S4 resets), the segregated Cash-Flow Wallet, a perpetual short hedge below the bottom (50% of coin, 2× isolated, 15% margin reserve, 8 h funding, opened on −DI > +DI, closed on a new base or a reclaim stop), metrics and the 100-point rubric (§8.2–8.3), walk-forward with embargo and warm-up, 60/20/20 split, and a hold-out guard. 243 unit tests; every run reconciles cash to < 0.01 USDT.

### 11.2 Studies
| Study | Design | Result |
|---|---|---|
| 1 `reports/pyramid-calibration/` | 24 settings (W × k × K), X 0.5, sub-grid below D, 27 walk-forward windows | NO-GO: all rejected, stitched OOS equity MDD 40–71% (limit 30%). Best mean OOS return W720_k2.5_K0.2 +31.1%; hold X +58% / +11% / +32% (BTC/ETH/BNB). |
| 2 `reports/pyramid-calibration-2/` | X 0.3 + VWAP trend exit (not in the manual) | Superseded before reading when the strategy was realigned with the manual; outputs kept unread. |
| 3 `reports/pyramid-calibration-3/` | Manual-aligned: 216 settings per coin (W, k, K, c, ADX lock), hedge below D, 60/20/20 Tier 1 + 21-window walk-forward with per-window per-coin picks, hard gates (auto-rejects, WFE ≥ 50%, Sharpe stability ±15%, regime 40/20/20, 1.5× cost) | NO-GO on all three coins. |

### 11.3 Study 3 in numbers
Walk-forward stitched OOS (2021-11 → 2025-12, 1,000 USDT per window, chained):

| Coin | Return | Equity MDD | DDR | PF | WFE | Hold X return / MDD | Failed gates |
|---|---|---|---|---|---|---|---|
| BTC | +97.7% | 23.4% | 2.12 | 1.31 | 43% | +72.7% / 31.8% | PF, WFE, stability (Sharpe −19% at W × 0.85), 1.5× cost, no Tier-1 config |
| ETH | −0.6% | 45.9% | 3.24 | 1.90 | ≈ 0% | +31.8% / 37.4% | equity MDD, WFE, stability, no Tier-1 config |
| BNB | −3.9% | 30.1% | 1.75 | 0.72 | −2% | +53.5% / 31.4% | equity MDD, PF, WFE, stability, no Tier-1 config |

- **Tier 1 (in-sample 2021-11 → 2024-12):** none of the 216 settings passes on any coin. Equity MDD > 30% fails 216/216/214 settings (BTC/ETH/BNB) and PF < 1.5 fails 216/211/216; DDR and fee drag almost never fail. Hold X in the same structure (42.5% coin) draws down 31.6–36.8% there, so the 30% limit is about what passive holding loses in the 2022 bear market.
- **BTC split:** spot grid sales PF 1.47 (548 sales, +203 USDT), perp hedge PF 0.58 (19 trades, −38 USDT: 9 new-base closes all won +54, 10 reclaim stops all lost −92). The hedge lowers PF, but the spot grid alone is also below 1.5. At 1.5× costs: +92.2%, PF 1.30, fail.
- Run checks for every study: expected run counts, 0 errors, max cash gap ≤ 4e-12 USDT, no warm-up bar scored. Review: `grid-reviewer` found no blocking issues and supported these conclusions (2026-12-24).

### 11.4 What we learned
1. Holding X = 0.5 of coin means a drawdown close to the coin's own; with a never-sell-at-the-bottom design the grid adds drawdown rather than removing it. Lowering X alone did not fix it in the diagnostics.
2. The grid's turnover earns (BTC: 639 USDT swept to the wallet over 4 years of OOS windows), but realized losses on sold inventory leave PF below the manual's 1.5.
3. The hedge's reclaim stop is a structural loser (every reclaim closed at a loss); the new-base close works but is rarer.
4. Selection: about 300 configurations were evaluated on the same 2021–2026 data. Any later design built on these results is more selected; the clean test is data after 2026-12.

### 11.5 Not done (closed with the line)
Hold-out run (no GO), Pyramid charts in `results_charts`, the current engine on 2019-09 → 2021-11, and the 7 non-blocking review findings (not received in full).

## 12. Pure cash-flow harvester v2.0 and v2.1 (research closed, NO-GO)

Third strategy: a spot-only LIFO grid that turns price swings into USDT. Each filled rung sells its own lot at P_buy × (1 + step_pct); 80% of each profitable close goes to a segregated Cash-Flow Wallet, 20% to an operating reserve. No futures, no hedge. Code `grid_bot/strategy/harvester/` (one package, `HarvesterConfig.version` "2.0" / "2.1"); specs `.kiro/specs/cashflow-harvester/` (v2.0, R1–R10) and `.kiro/specs/harvester-v2-1/` (v2.1, R1–R7, from `docs/Harvester_v2_1_Mathematical_Specification_EN.md`). Backtest only, 10,000 USDT per coin, 1h bars. Status 2026-12-25: **closed after two calibration studies, each pre-registered with a committed PLAN.md (18 config hashes, gates and selection rule); no candidate was eligible, nothing was frozen, and the hold-outs (2017–2021 BTC/ETH/BNB; SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI) were never loaded.** All numbers are calibration results on 2021-11-22 → 2026-12-21, a span earlier studies also used.

### 12.1 Design of the two versions
| | v2.0 | v2.1 |
|---|---|---|
| Entry | −2.2 ≤ D_ATR ≤ 0 (ATR_1d), base bought as taker at the next open | same; VWAP_7d weighted by quote turnover |
| Tier A (BTC): base / main grid / recycler / buffer | 15% / 45% in 15 rungs to −35% / – / 40% | 10% (5 lots) / 25% in 25 rungs to −60% / 10% in 8 slots / 55% |
| Tier B (ETH, BNB): base / main grid / recycler / buffer | 10% / 30% in 12 rungs to −50% / – / 60% | 8% (4 lots) / 22% in 22 rungs to −70% / 10% in 8 slots / 60% |
| Main-rung size (K = 0) | 300 USDT (A), 250 USDT (B) | 100 USDT (A and B) |
| Below the floor | idle | elastic recycler: 8 slots below min(P_floor, VWAP_7d), spaced 3% (A) / 4% (B) |
| Bag disposal | wait for the price to return | sinking-fund unlock: D_ATR > 0, 1–4 lots left, reserve ≥ 1.10 × estimated loss; taker sale at the next open, loss paid from the reserve only |
| Yield gate / stress yield gate | 8% / 6% | 5% / 4% (lowered after the v2.0 result was seen; disclosed in the v2.1 PLAN) |
| Other gates (both) | MDD ≤ 25%, integrity ≥ 1.00, ≥ 75% of active months with inflow, 1.5× costs | same |

### 12.2 Results side by side (6 candidates per tier: step_pct × K ∈ {0, 0.5}; ranges over the candidates)
| Coin | Version | Cash yield /yr | MDD | Integrity | Months with inflow | Stress yield | Bars below floor | Lots held at end | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| BTC | v2.0 | 5.1–5.9% | 32.5–34.7% | 0.997–1.09 | 63–65% | 4.8–5.7% | 42–45% | 17–19 | NO-GO (yield, MDD, months, stress) |
| BTC | v2.1 | 3.0–3.2% | 16.5–17.9% | 1.05–1.08 | 97–100% | 2.7–3.0% | 11–14% | 26–30 | NO-GO (yield, stress) |
| ETH | v2.0 | 4.2–4.7% | 20.6–23.4% | 1.10–1.13 | 65% | 4.1–4.6% | 44–45% | 13–14 | NO-GO (yield, months, stress) |
| ETH | v2.1 | 3.3–3.5% | 16.4–17.2% | 1.07–1.09 | 97–100% | 3.2–3.5% | 4% | 24 | NO-GO (yield, stress) |
| BNB | v2.0 | 4.7–5.1% | 13.0–15.6% | 1.11–1.17 | 76–85% | 4.6–5.0% | 27–28% | 13–15 | NO-GO (yield, stress) |
| BNB | v2.1 | 2.9–3.1% | 9.1–9.8% | 1.06–1.07 | 95–98% | 2.7–3.1% | 0% | 23 | NO-GO (yield, stress) |

Benchmarks over the same bars (informational, never gates): buy-and-hold −22.6% (BTC), −64.9% (ETH), −23.5% (BNB); every v2.1 run ended above its capital (integrity ≥ 1.05 at 1× costs); one v2.0 BTC run ended slightly below (0.997). Run checks for both studies: 36 runs each, 0 errors, max |cash-flow gap| ≤ 9e-11 USDT, no entry before scoring. Reports: `reports/harvester-calibration{,-A,-B}/` (v2.0), `reports/harvester-v2-1-calibration{,-A,-B}/` (v2.1).

### 12.3 What v2.1 fixed
- **Drawdown:** BTC MDD fell from about 34% to about 17%, ETH from 21–23% to 16–17%, BNB from 13–16% to about 9.5%. All v2.1 runs pass the 25% gate, also under 1.5× costs. This matches the analytic bound (22.8% / 23.3% worst case, valid down to −75.7% / −83.8% from the anchor).
- **Consistency:** months with wallet inflow rose from 63–85% to 95–100%.
- **Time below the floor:** from 42–45% (BTC, ETH) and 27–28% (BNB) of the bars to 11–14%, 4% and 0%.
- **Recycler:** active 4.4k–5.7k h on BTC and 1.1k–1.5k h on ETH, 26–71 closes per run, 126–180 USDT realized, 6–9% of wallet inflow. BNB never fell below its −70% floor, so its recycler never traded.
- **Sinking fund:** 5–21 unlocks per run, 11–94 USDT paid from the reserve, no deficit left uncovered; the wallet was never touched.

### 12.4 What it did not fix: capital-density dilution
- **Yield fell by about 2 pp** in every coin (BTC 5.1–5.9% → 3.0–3.2%, ETH 4.2–4.7% → 3.3–3.5%, BNB 4.7–5.1% → 2.9–3.1%), so v2.1 misses the lowered 5% gate by 1.5–2.1 pp and the 4% stress gate on every run.
- **Mechanism (interpretation, consistent with the data):** income per swing scales with the size of the rung that trades. Spreading the main grid over −60% / −70% cut each rung to 100 USDT, a third (BTC) or 40% (ETH, BNB) of the v2.0 size. Most swings happen near the anchor, where only a few small rungs are live, and the 55–60% buffer earns nothing. The recycler adds 6–9% of inflow and the extra cycles do not make up the difference. On total capital, a pure spot swing harvester with this partition produced 2.9–3.5%/yr on this data.
- **Cost of the deeper grid:** 23–30 lots are still held at the end (main grid filled in the 2022 bear market), and integrity is slightly lower than v2.0 for ETH and BNB (1.06–1.09 vs 1.10–1.17).
- **Trade-off:** v2.0 and v2.1 sit on the two sides of the gates. Denser capital near the anchor (v2.0) earned more but drew down 33–35% on BTC; spreading it out (v2.1) bounded the drawdown and lost the yield. No tested point met both.

### 12.5 Selection and what stays clean
- v2.1 was designed and its yield gates lowered after the v2.0 result was seen on the same data; its calibration was biased toward passing and still failed.
- 36 harvester candidate-coin configurations (18 per version) were evaluated on 2021–2026 BTC/ETH/BNB. The hold-out sets were never loaded and stay clean for any future design, together with data after 2026-12.
- Not done (closed with the line): hold-out runs (no tier was GO), harvester charts in `results_charts`, a `grid-reviewer` review of the v2.1 code and results.

## 13. Barbell portfolio: continuous verification (closed, NO-GO)

One post-hoc run on the seen span 2021-11-22 → 2025-12-15 (end exclusive), plan committed before the run (`reports/barbell-portfolio-v1/PLAN.md`, 704d95a). No parameter was searched and no hold-out file was opened. Numbers: `reports/barbell-portfolio-v1/SUMMARY.md`. Spec: `.kiro/specs/barbell-portfolio/`.

### 13.1 Setup
- 100,000 USDT in two sub-accounts, continuous, no capital resets. **Sleeve A (40,000, BTCUSDT):** Pyramid v1, X 0.30, 15% idle USDT, `hedge_enabled=False`, W168 k2.0 K0.2 c0.65, ADX 25/22, 80% of sale profit swept to the wallet (`profit_to_wallet` 0.80). **Sleeve B (3 × 20,000):** Harvester v2.1, K 0.5, `step_pct` 0.025 (BTC, Tier A), 0.040 (ETH, BNB, Tier B), 80% sweep.
- Earn overlay (`earn_apr` 0.00 / 0.035): hourly accrual on the Sleeve B safety buffer (35,000 USDT), swept monthly. Costs 1.0× and 1.5×. Indicators warmed up for 100 days before the scored start.

### 13.2 Gates and result
| gate | threshold | 1.0×, earn 0.00 | 1.0×, earn 0.035 | 1.5×, earn 0.00 | 1.5×, earn 0.035 | verdict |
|---|---|---|---|---|---|---|
| combined equity MDD | ≤ 25% | 31.5% | 30.9% | 31.6% | 31.0% | FAIL |
| min operating ratio / final integrity | ≥ 0.75 / ≥ 1.00 | 0.674 / 1.219 | 0.674 / 1.269 | 0.674 / 1.214 | 0.674 / 1.264 | FAIL (ratio) |
| wallet yield | ≥ 6.0% (1.5×: ≥ 4.5%) | 2.12% | 3.35% | 2.06% | 3.28% | FAIL |
| active months with inflow | ≥ 80% | 100% (50 of 50) | 100% | 100% | 100% | PASS |
| 1.5× yield and MDD | ≥ 4.5%, ≤ 25% | | | | | FAIL |

Minimum operating ratio and the MDD trough both fall on 2022-06-18. Earn interest on the buffer adds about 5,000 USDT over the run (+1.2 pp of portfolio yield); also earning on Sleeve A's 6,000 USDT idle reserve adds about 0.2 pp more (information only). Max |cashflow_gap| 1.4e-10 USDT.

### 13.3 Sleeve A: continuous Pyramid failed
- Wallet yield 0.18%/yr, own combined MDD 60.5%, minimum operating ratio 0.398, 71 sales in four years, 3 upper and 10 lower resets, no hedge opened, 98% of hours in the grid state.
- Study 3 and the no-hedge ablation used 2-month windows with fresh capital and a non-positive-train rule that paused windows in USDT. The continuous run has neither. The divergence is large, but this run did not isolate the cause: window resets, USDT pauses and the 40,000 USDT order size changed together, so none of them is proven to be the driver.
- Result: an unhedged 30% coin share held through the 2022 BTC fall dominated the portfolio drawdown.

### 13.4 Sleeve B: Harvester v2.1 scaled cleanly
| coin | wallet yield | own MDD | min operating ratio | integrity | yield with 3.5% Earn on its buffer |
|---|---|---|---|---|---|
| BTCUSDT (Tier A) | 3.20% | 17.6% | 0.792 | 1.134 | ≈ 5.1% |
| ETHUSDT (Tier B) | 3.70% | 16.4% | 0.812 | 1.149 | ≈ 5.8% |
| BNBUSDT (Tier B) | 3.36% | 9.0% | 0.889 | 1.133 | ≈ 5.5% |

All three had positive inflow in every active month. The Earn column adds buffer × 3.5% / 20,000 (BTC 11,000, ETH and BNB 12,000 USDT buffers). At 20,000 USDT per coin the results match the 10,000 USDT calibration (yield 2.9–3.5%, MDD 9–18%).

### 13.5 Conclusion and what stays clean
- Closed as NO-GO. B3 (sub-account configs, runbook, adapter spec) is skipped. No rescue variant, no re-tuning on this span.
- Sleeve B alone passes the MDD, operating ratio, integrity and consistency gates but not the 6% yield gate without Earn. A Harvester-only portfolio was not tested and would be a new post-hoc design on seen data.
- Hold-outs (2017–2021, the 8 unseen Tier B altcoins, 2025-12-22 → 2026-12-22) were never loaded.

## 14. Regime-Adaptive Concentrated LIFO v3.0: one-shot hold-outs (closed, NO-GO)
Plan and results: `reports/regime-v3-holdouts/` (`PLAN.md`, `runs.json`, `results.json`, `SUMMARY.md`), run-set hash `0430f3f0327d918e2ae0be05849a9cdd260c74626d297fcccb71b6105c3f0c8d`. 68 runs, 0 errors, zero parameter sweeps. Gates (all at `r_earn` 0.035, 1.0x and 1.5x costs): core MDD ≤ 25%, I_op ≥ 0.80 at every bar and ≥ 1.00 at the end, wallet yield ≥ 6.5%/yr, ≥ 90% positive months, 1.5x yield ≥ 5.0% and MDD ≤ 25%.

### 14.1 Verdict
| Cohort | Span | Coins GO | Verdict |
|---|---|---|---|
| 1 | 2017-12 → 2021-11-22, spot only | 1/3 (ETH) | NO-GO |
| 2 | 2025-12-22 → 2026-12-22, perp + funding, alpha on | 0/3 | NO-GO |
| 3 | 8 unseen Tier B coins | 0/8 | NO-GO |
| Line | cohorts 1, 2, 3 all GO | 0/3 cohorts | **NO-GO** |

### 14.2 What failed
- Gate G2 (integrity) failed in 13 of 14 decisive coin rows. ETH in cohort 1 is the only coin that passes all five gates.
- Cohort 1 yields at 3.5% Earn: BTC 4.87%, ETH 7.16%, BNB 11.94%. Rollup yield 7.42%, rollup I_op min 0.850 (G2 fail).
- Cohort 2 yields 3.36–4.80% at 3.5% Earn, below the 6.5% gate; the alpha pod made 0 trades in every run.
- Cohort 3: MDD above 25% for SOL, LINK, UNI, AVAX, NEAR, AAVE, SUI (28.0–49.2%); XRP fails only G2 (I_op min 0.799).
- Seen D5 row (information only): 3.89–6.34% yield, ETH MDD 28.6%.
- Audit: max book gap 2.2e-11, max coin gap 1.2e-10 (per bar, limit 1e-9), end-to-end reconciliation gap ≤ 1.5e-11 (limit 1e-6). Every run passed.

### 14.3 Run disclosure
The first foreground run was killed after 32 of 68 runs, before `results.json` was written; no result was read. The set was rerun once with `--force --reason "process killed after 32/68 runs; no results.json written, no result read"`, same run-set hash and code. The pass counts in SUMMARY.md count cohorts 1–3 only (D5 excluded).

### 14.4 Conclusion
Closed as NO-GO. No rescue variant, no re-tuning on these spans. The hold-out data is now spent for this strategy.

## 15. Pure Trend-Following `trend_v1` (Binance TH, `r_earn = 0.0`): one-shot study (closed, NO-GO)
Plan and results: `reports/trend-v1-study/` (`PLAN.md`, `runs.json`, `results.json`, `SUMMARY.md`, `results_attempt1.json`, `.study_ran`), run-set hash `34686a63a890c4ab2966b7c585955ace616b124b279d25c0057de503d995489f`, PLAN commit `bae42f0`. Spec: `docs/TREND_FOLLOWING_V1_SPEC.md`, `.kiro/specs/trend-following-v1/`. Code: `grid_bot/strategy/trend_v1/`, `grid_bot/tools/trend_v1_report.py`.

Strategy: long-only spot. Entry at the next 00:00 UTC open when the daily close is above the prior 20-day high and SMA120 and ER14 > 0.30. Size risks 1% of operating equity at a 3 ATR14 initial stop, capped by `w_max` (0.95 single, 0.25 per coin in a shared-cash portfolio). The stop only ratchets up: max(stop, peak − 3 ATR14, prior 10-day low), checked hourly with gap and intra-bar fills. No Earn (Binance TH, Thai SEC rules), taker fee 0.10% VAT-inclusive, slippage 2 bps per side; stress 1.5x both. Two-vault ledger: a trade with net profit ≥ 3R sweeps min(50%, E_op − C_0) to the cash-flow wallet. 20 runs, 0 errors, zero parameter sweeps.

### 15.1 Verdict
| Item | Span (scored) | CAGR 1.0x / 1.5x | MDD 1.0x | Calmar | PF 1.0x / 1.5x | I_op min / end | Trades | B&H CAGR / MDD | Gates failed |
|---|---|---|---|---|---|---|---|---|---|
| P1 (decisive): BTC+ETH+BNB, 30,000 | 2018-03-10 → 2021-11-21 | 13.3% / 13.1% | 6.6% | 2.01 | 4.55 / 4.47 | 0.955 / 1.404 | 62 | 144.6% / 76.5% | G3 (CAGR) |
| P2 (decisive): BTC+ETH+BNB+SOL, 40,000 | 2021-12-13 → 2026-12-21 | 4.2% / 4.0% | 7.5% | 0.56 | 1.83 / 1.78 | 0.956 / 1.179 | 87 | −9.9% / 74.7% | G3, G4 (Calmar) |
| P3 (info): 4 coins, forward year | 2025-12-22 → 2026-12-21 | 2.5% / 2.4% | 5.2% | 0.49 | 1.72 / 1.67 | 0.983 / 1.025 | 11 | −50.5% / 59.9% | G3, G4 |
| Line | P1 and P2 pass all 5 gates | | | | | | | | **NO-GO** |

Single coin (info, 1.0x): 2018–2021 CAGR BTC 3.7%, ETH 2.9%, BNB 5.7% (MDD 2.7–4.7%, PF 3.5–4.3); 2021–2026 BTC 2.0%, ETH 0.6%, BNB 0.9%, SOL 0.7% (MDD 3.1–4.8%, PF 1.46–3.47). Every single-coin item fails G3; all except S1 BTC and S1 BNB also fail G4.

### 15.2 What the numbers say
- Risk control worked: MDD 2.7–7.6% in every run against buy-and-hold MDD 59.9–95.9%; I_op never below 0.955; 0 trades before `score_from`; book gap ≤ 5.1e-11 and coin gap ≤ 1.1e-13 (limit 1e-9).
- Returns are far below the 15% gate. The 1% risk unit at a 3 ATR stop sizes each position at a few percent of equity, so time in market is 17–39% and exposure while in the market is small. P1 earns 13.3%/yr in the 2018–2021 bull cycle; buy-and-hold earned 144.6%/yr there.
- 2021–2026 is weak: P2 PF 1.83, avg win 1.36R vs avg loss −0.49R, 40% wins. It beats buy-and-hold (−9.9%/yr) on return and drawdown, but not the gates.
- Costs matter little at this trade frequency: 1.5x costs cut P1 CAGR by 0.2 pp and P2 by 0.2 pp.
- The wallet grows only through +3R sweeps (no Earn): P1 5,479 USDT, P2 1,968 USDT at the end.

### 15.3 Run disclosure
- Attempt 1 (PLAN `42c57c5`, run-set hash `1a76afd7…`) failed on a tool bug: `score_from` was computed as the first complete day + 120 calendar days, so the pre-run check refused 18 of 20 runs. The fix (`212952a`) implements the approved rule (00:00 UTC after the 120th complete day). Attempt-1 results are kept unread in `results_attempt1.json`. Attempt 2 ran once with `--force --reason`; no strategy constant, cohort, fee or gate changed between the attempts.
- All files were loaded before in the archived `regime-v3` hold-out run, and 2021–2025 data in earlier grid studies. `trend_v1` has zero parameter sweeps, but none of its windows is unseen data.

### 15.4 Conclusion
Closed as NO-GO under the locked gates. The design is a low-drawdown, low-return trend filter, not a 15%/yr strategy. No re-tuning on these spans: any change to the risk unit, stop width or `w_max` would be a new, separately pre-registered line and these spans are spent for it.