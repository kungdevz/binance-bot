# Hold-out test plan (frozen 2026-12-23, before any hold-out run)

Purpose: requirement R7.6 (`.kiro/specs/strategy-research/requirements.md`). Every study so far (59 parameter sets) used the same 2024-12-22 → 2026-12-22 data. This test runs a few frozen candidates **once** on older data that no study has used.

## Data
- Public klines from `data-api.binance.vision` (spot, with `TakerBuyVolume`) and `data.binance.vision` (USDT-M perp klines + funding), BNBUSDT / BTCUSDT / ETHUSDT, fetched with `fetch_ohlcv --days 1857`.
- Hold-out period: rows with `Time < 2024-12-22 17:00:00` (the first bar of the in-sample files). Earliest ≈ 2021-11-22.
- Blocks: `backtest_report tile --bars 720 --warmup 720` (same as `data/tiles_of/`). Labels from the same fixed rules (down ≤ −10%, up ≥ +10%, sideways ±3%, else drift).

## Candidates (frozen; engine as of the commit that adds this file, plus any bug fixes made before the run and recorded in CHANGELOG)
| Variant spec | Name | Why it is a candidate |
|---|---|---|
| `liquidate:off` | liquidate | default, baseline for paired differences |
| `liquidate:buy:atr:on:2` | liquidate+gate:buy+tp2 | lowest risk in-sample (live-capable) |
| `carry_all:off:atr:on:2` | carry_all+tp2 | best median / most profitable blocks in-sample |
| `carry_all:buy:atr:on:2` | carry_all+gate:buy+tp2 | best mean in-sample after F18/F19 |

All other parameters at defaults: 1,000 USDT, 10 levels, ATR × 1.0, reserve 0.3, hedge on, perp-priced hedge + funding (`--futures on`).

## Rules fixed in advance
- Run once. No parameter change, no added variant, no re-labeling after seeing results. A bug found during the run is fixed through the normal flow and the whole set is rerun, with the reason recorded.
- Checks before reading results: run count, 0 errors, |`cashflow_gap`| ≤ 0.05, `hedge_naked_bars` = 0.
- Report per candidate, in-sample (`reports/hedge-tp2-fixed/`) vs hold-out side by side: mean, median, worst block, profitable blocks, per label, paired Δ vs default (mean pp, blocks better).
- A candidate's in-sample advantage over the default **holds** if its hold-out paired Δ vs default is > 0 and better in more than half of the hold-out blocks. Otherwise it is treated as fitted to the in-sample data.
- Absolute profitability is reported but is not the pass rule.
