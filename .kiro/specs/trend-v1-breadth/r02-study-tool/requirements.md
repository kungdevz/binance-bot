# Requirements: Study tool
[Back to spec](../README.md)

`grid_bot/tools/trend_v1_breadth.py`: run set (46 entries), `plan`, `run`, `summarize`, validation V1 bootstrap, V2 slippage Monte Carlo, V3 jackknife, P2 reproduction, verdict.

Guard identical to `trend_v1_report.py` (tracked clean PLAN and runs.json, hash match, `.study_ran`). INVALID on any error, gap, pre-score trade, reproduction mismatch or incomplete Monte Carlo.
