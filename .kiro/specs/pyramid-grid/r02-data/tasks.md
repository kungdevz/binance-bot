# R2 – Data: tasks (Task 2)

Section R2 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] `fetch_ohlcv`: opt-in `--quote-volume` + `--start/--end`; parsing in `klines_to_frame`, `date_window_ms`
- [x] `pyramid_data.py split` and `check`
- [x] Tests (`tests/test_pyramid_r02_data.py`, 9 passed): calibration and hold-out scored ranges do not overlap; kline parsing from a fake response (field 7), date filter, check flags a crafted bad bar, gap report
- [x] Fetch BTC / ETH / BNB full history; split; check shows 0 violations (results in design.md)
- [x] `CHANGELOG.md` entry
