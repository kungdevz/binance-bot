# R2 – Data: design

Section R2 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Fetch
- `grid_bot/tools/fetch_ohlcv.py` (shared with the current engine, so changes are opt-in):
  - `--quote-volume`: adds a `QuoteVolume` column (kline field 7) after `TakerBuyVolume`. Without the flag the CSV is unchanged, so current-engine files and studies stay as they are.
  - `--start YYYY-MM-DD` / `--end YYYY-MM-DD`: override `--days` (UTC; end is exclusive).
  - Parsing moves into `klines_to_frame(rows, quote_volume)` so it can be tested without the network.
- Endpoint: `data-api.binance.vision/api/v3/klines`, 1h, BTCUSDT / ETHUSDT / BNBUSDT.
- Output: `data/<SYM>_1h_full.csv` (first listed bar → 2026-12-22 00:00, exclusive). Command: `fetch_ohlcv <SYM> --quote-volume --start 2017-01-01 --end 2026-12-22 --out data/<SYM>_1h_full.csv`.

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
- Volume = 0 bars: QuoteVolume must also be 0 (otherwise a violation).
- Output: one summary line per file; exit code 1 on any violation. Gaps are reported, not violations (Binance had maintenance outages); the summary lists the longest.

## Tests (`tests/test_pyramid_r02_data.py`, run only this file when done)
- `klines_to_frame` maps field 7 to `QuoteVolume` only with the flag; without it the columns are the old ones.
- `--start/--end` date window (start inclusive, end exclusive, UTC).
- `split`: hold-out rows < 2021-11-22, calibration rows ≥ 2021-11-22 − 100 days; scored ranges do not overlap (calibration scored from 2021-11-22, hold-out scored after its first 100 days).
- `check`: flags a bar whose QuoteVolume / Volume lies outside [Low, High], a Volume 0 bar with QuoteVolume > 0, duplicates, unsorted rows; reports a gap; passes a clean file.

## Results (2026-12-24)
| File | Rows | First → last bar | Violations | Gaps (missing hours, longest) |
|---|---|---|---|---|
| BTCUSDT_1h_full | 81,804 | 2017-08-17 04:00 → 2026-12-21 23:00 | 0 | 28 (128 h, 33 h from 2018-02-08) |
| ETHUSDT_1h_full | 81,804 | 2017-08-17 04:00 → 2026-12-21 23:00 | 0 | 28 (128 h, 33 h from 2018-02-08) |
| BNBUSDT_1h_full | 79,867 | 2017-11-06 03:00 → 2026-12-21 23:00 | 0 | 27 (122 h, 33 h from 2018-02-08) |
| *_pyr_holdout | 37,261 / 37,261 / 35,324 | first bar → 2021-11-21 23:00 | 0 | 26–27 |
| *_pyr_calib | 46,941 each | 2021-08-14 00:00 → 2026-12-21 23:00 | 0 | 2 (3 h) |

- Gaps are Binance outages (the same hours on all three coins, e.g. 2018-02-08 33 h). The engine (R6) treats a gap as time passing: the next bar may open beyond a trigger and fill at its open (R5 gap rule).
- Last bar is 2026-12-21 23:00 because `--end 2026-12-22` is exclusive.


## Amendment 2026-12-24: manual alignment (user decision)
- Hold-out redefined (user, option b): the final 20% of the scored calibration span, 2025-12-22 → 2026-12-22 (after a 7-day embargo), is the single-shot hold-out; the 2017–2021 file is no longer used (no perp data before 2019–2020). Perp klines and 8 h funding (`data/<SYM>_PERP_1h_1857d.csv`, `<SYM>_FUNDING_1857d.csv`, from 2021-11-22 05:00) price the STATE 4 hedge.
- Caveat: studies 1, the diagnostics and the pre-checks already ran on windows up to 2026-11-22, so this hold-out period has been seen (see the study 3 PLAN).
