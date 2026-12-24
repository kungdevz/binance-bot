# R2 – Data: design

Section R2 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Files (all gitignored under `data/`)
| Role | Coins | File | Scored range |
|---|---|---|---|
| Calibration | BTC (Tier A), ETH, BNB (Tier B) | `<SYM>_1h_pyr_calib.csv` (exists) | 2021-11-22 → 2026-12-22 |
| Cross-sectional hold-out | SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI | `<SYM>_1h_harv_xs.csv` (new) | 2021-11-22 → 2026-12-22 (SUI: listing + 100 days → 2026-12-22) |
| Temporal hold-out | BTC, ETH, BNB | `<SYM>_1h_pyr_holdout.csv` (exists) | 2017-11-25 (BTC, ETH) / 2018-02-14 (BNB) → 2021-11-21 |

## Download
`python -m grid_bot.tools.fetch_ohlcv <SYM> --interval 1h --quote-volume --out data/<SYM>_1h_harv_xs.csv` with a start of 2021-08-14 (a `--start/--end` option is added if the tool only takes `--days`). Source `data-api.binance.vision` / `data.binance.vision`.

## Exchange filters snapshot
`python -m grid_bot.tools.harvester_data filters` reads `https://data-api.binance.vision/api/v3/exchangeInfo?symbols=[...]` (public, no keys) and writes `grid_bot/strategy/harvester/filters.json` with stepSize, minQty, tickSize, minNotional (from `NOTIONAL`, else `MIN_NOTIONAL`) and the fetch time. Today's filters are used for all history (as in v1).

### Snapshot result (2026-12-24) and one open point
| Symbol | stepSize | minQty | tickSize | minNotional |
|---|---|---|---|---|
| BTC | 0.00001 | 0.00001 | 0.01 | 5 |
| ETH | 0.0001 | 0.0001 | 0.01 | 5 |
| BNB | 0.001 | 0.001 | **0.1** | 5 |
| SOL | 0.001 | 0.001 | 0.01 | 5 |
| XRP | 0.1 | 0.1 | 0.0001 | 5 |
(LINK, UNI, AVAX, NEAR, AAVE, SUI: see `filters.json`.)
**Open point:** BNB's tick is now 0.1. In the 2017–2021 temporal hold-out BNB traded at about 1.5–40 USDT, where a 0.1 tick is 0.25–7% of price and would distort every rung (Pyramid R4 used 0.0001 for that reason). Proposal: for the temporal hold-out only, use BNB tick 0.0001 (stepSize and minNotional from the snapshot), recorded as a history override in `filters.json`. Approved by the user (2026-12-24) and applied: `history_overrides.temporal.BNBUSDT.tickSize = 0.0001`.

## Disclosure
- The calibration span 2021-11 → 2026-12 was used heavily by the current-engine and Pyramid studies (BTC, ETH, BNB). It is a calibration set, not clean data.
- The temporal hold-out files were split in Pyramid R2 and never scored by any study; their 100 warm-up days and the R2 data check were seen.
- SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI have never been loaded in this repo.
- Tier B is a fixed list chosen in 2026 (survivorship bias: these coins survived to be top 10).


## Data check result (2026-12-24, `harvester_data check`: all OK)
| Symbol | Role | Rows | Scored | Gaps | Violations | Min price | tick / min price |
|---|---|---|---|---|---|---|---|
| BTC | calibration | 46,941 | 2021-11-22 → 2026-12-22 | 2 (3 h) | 0 | 15,476 | 0.0001% |
| ETH | calibration | 46,941 | same | 2 (3 h) | 0 | 881.56 | 0.0011% |
| BNB | calibration | 46,941 | same | 2 (3 h) | 0 | 183.40 | 0.055% |
| SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE | cross-sectional | 46,941 each | same | 2 (3 h) | 0 | | max 0.125% (SOL), 0.119% (NEAR) |
| SUI | cross-sectional | 31,884 | 2023-08-11 → 2026-12-22 | 0 | 0 | 0.362 | 0.028% |
| BTC | temporal | 37,261 | 2017-11-25 → 2021-11-22 | 27 (127 h) | 0 | 3,156 | 0.0003% |
| ETH | temporal | 37,261 | same | 27 (127 h) | 0 | 81.79 | 0.012% |
| BNB | temporal | 35,324 | 2018-02-14 → 2021-11-22 | 26 (121 h) | 0 | 4.12 | **2.43%** |
BNB's current 0.1 tick is 2.4% of its lowest 2018–2021 price (rung spacing is 5.61%), which confirms the open point above. All other ticks stay ≤ 0.125% of the lowest price. The step size is always worth ≤ 0.19 USDT, far below a 200 USDT order.
