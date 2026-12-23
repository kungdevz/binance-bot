# R2 – Data: design

Section R2 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Fetch
- `grid_bot/tools/fetch_ohlcv.py`: add column `QuoteVolume` (kline field 7) and options `--start YYYY-MM-DD` / `--end YYYY-MM-DD` (override `--days`). Old CSVs without the column stay readable; readers treat it as optional.
- Endpoint: `data-api.binance.vision/api/v3/klines`, 1h, BTCUSDT / ETHUSDT / BNBUSDT.
- Output: `data/<SYM>_1h_full.csv` (first listed bar → 2026-12-22).

## Split (`grid_bot/tools/pyramid_data.py split`)
| File | Rows | Use |
|---|---|---|
| `data/<SYM>_1h_pyr_holdout.csv` | Time < 2021-11-22 00:00 | final hold-out (R12) |
| `data/<SYM>_1h_pyr_calib.csv` | Time ≥ 2021-11-22 minus 100 days | calibration (R10, R11); first 100 days are warm-up only |

Warm-up rules:
- Hold-out: the first 100 days of each file are warm-up only, so the hold-out is scored from 2017-11-25 (BTC, ETH) and 2018-02-14 (BNB).
- Calibration: its 100 warm-up days (2021-08-14 → 2021-11-22) lie inside the hold-out period. They feed indicators only; no trade or score from them is used, and no hold-out result is computed before R12.
- A test checks that no scored calibration bar is earlier than 2021-11-22 and no scored hold-out bar is 2021-11-22 or later.

## Check (`pyramid_data.py check`)
- `Low ≤ QuoteVolume / Volume ≤ High` for every bar with Volume > 0 (tolerance 1e-9 relative).
- Gaps: missing hours between first and last bar; list ranges longer than 1 hour.
- Duplicate or unsorted timestamps.
- Output: one summary line per file; exit code 1 on any violation.
