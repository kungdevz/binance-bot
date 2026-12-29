# B2 – Continuous Sleeve A runner, synchronized aggregator, foreground verification report: design

Section B2 of [barbell-portfolio](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- Aggregator is pure post-processing of the sleeves' hourly equity and wallet series; it never re-runs or tunes an engine.
- Sleeve ledgers are time-aligned on the common hourly index; start = first bar where all sleeves have complete indicators.
- D-B1..D-B4 are recorded in the spec README. Code: `PyramidConfig.profit_to_wallet`, `run_backtest()["wallet"]` (hourly cumulative wallet), `grid_bot/tools/barbell_report.py`, tests `tests/test_barbell_r02.py`.
- Gates (unified): combined equity MDD <= 25%; operating equity / 100,000 >= 0.75 at every bar and final (operating + wallet) / 100,000 >= 1.00; wallet yield >= 6.0% at both earn_apr; >= 80% of active UTC months (any component >= 168 active bars) with net wallet inflow > 0; 1.5x costs: yield >= 4.5% and MDD <= 25%.
- Earn base (primary) = tier buffer x capital per Sleeve B coin (A 11,000, B 12,000 + 12,000 = 35,000 USDT); the sweep happens at each UTC month end; unswept interest counts in combined equity, not in operating equity.
- Data: calibration CSVs only, cut at `Time < 2025-12-15` at load (the files also hold later rows, dropped before any computation); `*holdout*` and `*harv_xs*` paths are refused by the loader. Worktree runs set `BARBELL_DATA=../../data`.
