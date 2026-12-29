---
name: grid-backtest-study
description: Current engine only (BaseGridStrategy). Run, summarize and judge its backtest studies (block sweeps, paired comparisons, placebo controls, before/after a fix). Use when asked to backtest a variant, compare strategy options, measure the effect of an engine change, or write its results to reports/. For the Pyramid grid use the pyramid-grid skill.
---

# Grid backtest study

How this repo evaluates strategy variants. Follow it exactly; the methodology rules exist because earlier studies were biased.

## Setup
```bash
export DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8000 AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local AWS_REGION=ap-southeast-1 PYTHONPATH=$PWD
UV="uv run --offline --no-project --python 3.12 --with-requirements requirements.txt"
podman ps --format '{{.Names}} {{.Status}}'   # binance-grid-bot_dynamodb_1 must be Up; never stop/restart the podman machine
```
Only public market data (`data-api.binance.vision`, `data.binance.vision`). Never call account/order endpoints; never run `bot-live` or `preflight` from this Mac.

## Block sets (already on disk, not committed)
| Set | Blocks | Use |
|---|---|---|
| `data/tiles_of/` | 69 (BNB/BTC/ETH × 23), 720 traded + 720 warm-up bars, `TakerBuyVolume` | main set for every variant |
| `data/tiles_fp/` | 23 BNB, with `fp_*` footprint columns | `fp_buy` / `fp_exit` only |
| `data/tiles_fp_shift{168,336,504}/` | same, features shifted 7/14/21 days | placebo for footprint gates |

Labels are fixed in `tiles.json` (down ≤ −10%, up ≥ +10%, sideways ±3%, else drift). Never re-label after seeing results.

## Run a sweep
```bash
$UV python -m grid_bot.tools.backtest_report sweep data/tiles_of/*_t*.csv --name <name> \
    --futures on --warmup 720 --workers 4 --variants liquidate:off liquidate:buy:atr:on:2
```
- Variant spec: `mode:gate[:spacing[:hedge on|off[:tp]]]`; names come from `variant_name` (`liquidate+gate:buy+tp2`).
- Other parameters: `--reserve`, `--atr`, `--levels` (lists).
- Start long sweeps with the background-process tool, redirect to a log, poll it. One run takes 7–18 s; 69 blocks × 7 variants ≈ 30 min with 4 workers.
- Workers import the engine at start. Do not edit `grid_bot/` while a sweep you care about is starting.

## Check every result set before reading it
1. `len(results) == blocks × variants` and `errors == 0` for every run.
2. `cashflow_gap` ≈ 0 (|gap| ≤ 0.05 USDT) for every run. A gap means the PnL split is wrong; investigate before reporting.
3. `hedge_naked_bars == 0` (a hedge open with no spot is the F18 bug).
4. An unchanged baseline variant must reproduce its earlier numbers exactly. If it does not, something else changed; find out what.

## Report
- Folder `reports/<name>/` with `results.json`, `results.md`, `summary.md` (`backtest_report summarize --results ... --tiles ...`) and a copy of the `tiles.json` used.
- Always give paired differences on the same block (mean pp, blocks better/worse), per label, worst block, profitable count, and the PnL parts (grid TP, forced exits, hedge closed/open, funding, buy fees, unrealized) per block.
- A filter that keeps the bot out of the market must be compared with a placebo (same signals shifted in time). Report "real minus placebo"; a gain the placebo also gets is "trading less".
- State thresholds before the run; never pick the best of many tried values on the same blocks.
- Summarize in `reports/README.md` (new numbered section + folder table row), `CHANGELOG.md` (`[Unreleased]` entry), and the strategy-research spec (`requirements.md` step, `design.md` §3.x + conclusions + open decision, `tasks.md`). Behavior changes need before/after numbers.

## Interpreting
- No variant has been profitable on average yet. Down blocks decide the mean.
- Grid income (take-profit sells) ≈ 14 USDT per 30 days on 1,000 USDT with defaults; forced sells on recenter are the main loss.
- Fills are at candle close only (D3); grid income is likely understated.
