# R4 – Cycle end: sell-out, sinking-fund unlock, compounding: tasks (Task 4)

Section R4 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] Sell-out with recycler lots; sinking-fund decision and execution; telemetry counters
- [x] Tests (`tests/test_harvester21_r04_cycle_end.py`): organic sell-out needs recycler lots sold, trigger boundaries (4 vs 5 lots, D_ATR sign, 1.10 margin exactly), taker execution at the next open, wallet untouched, orders purged, reserve covers deficit, C_op,next identity, L = 0 does nothing, conservation, cycle resumes to WAIT
- [x] `CHANGELOG.md` entry
