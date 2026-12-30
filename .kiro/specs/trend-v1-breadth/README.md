# Spec: trend_v1 breadth (slot-capped multi-coin portfolio)
Study plan: `reports/trend-v1-breadth/PLAN.md` (single source of the design, gates and run set). Branch `feature/trend-v1-breadth`.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | Engine: breadth mode, slot cap, open-heat cap, thin-coin cap, slippage overlay | `r01-engine/` | done, `tests/test_trend_v1_breadth.py` |
| R2 | Study tool: run set, guard, validation suite V1-V3, verdict | `r02-study-tool/` | done, `tests/test_trend_v1_breadth_tool.py` |

## Out of scope
Any change of the signal, stop, exit, fee or slippage constants; sideways or grid logic; new coins beyond the PLAN; live or paper deployment.

## Next session
Read `reports/trend-v1-breadth/SUMMARY.md` after the single run and add a section to `docs/BACKTEST_RESULTS.md`. ADVANCE needs its own paper-profile spec; NO-GO closes the line.
