# R2 – Data: design

Section R2 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Files (all gitignored under `data/`)
| Role | Coins | File | Scored range |
|---|---|---|---|
| Calibration | BTC (Tier A), ETH, BNB (Tier B) | `<SYM>_1h_pyr_calib.csv` (exists) | 2021-11-22 → 2026-12-22 |
| Cross-sectional hold-out | SOL, XRP, DOGE, ADA | `<SYM>_1h_harv_xs.csv` (new) | 2021-11-22 → 2026-12-22 |
| Temporal hold-out | BTC, ETH, BNB | `<SYM>_1h_pyr_holdout.csv` (exists) | 2017-11-25 (BTC, ETH) / 2018-02-14 (BNB) → 2021-11-21 |

## Download
`python -m grid_bot.tools.fetch_ohlcv <SYM> --interval 1h --quote-volume --out data/<SYM>_1h_harv_xs.csv` with a start of 2021-08-14 (a `--start/--end` option is added if the tool only takes `--days`). Source `data-api.binance.vision` / `data.binance.vision`.

## Exchange filters snapshot
`python -m grid_bot.tools.harvester_data filters` reads `https://data-api.binance.vision/api/v3/exchangeInfo?symbols=[...]` (public, no keys) and writes `grid_bot/strategy/harvester/filters.json` with stepSize, minQty, tickSize, minNotional (from `NOTIONAL`, else `MIN_NOTIONAL`) and the fetch time. Today's filters are used for all history (as in v1).

## Disclosure
- The calibration span 2021-11 → 2026-12 was used heavily by the current-engine and Pyramid studies (BTC, ETH, BNB). It is a calibration set, not clean data.
- The temporal hold-out files were split in Pyramid R2 and never scored by any study; their 100 warm-up days and the R2 data check were seen.
- SOL, XRP, DOGE, ADA have never been loaded in this repo.
- Tier B is a fixed list chosen in 2026 (survivorship bias: these coins survived to be top 10).
