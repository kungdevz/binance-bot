# R5 – Entry, sell-out and re-anchoring: tasks (Task 5)

Section R5 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] Phases WAIT / ACTIVE, base entry and retry, sell-out, re-anchor with reserve roll
- [x] Tests (`tests/test_harvester_r05_cycles.py`, 13): no entry above VWAP or below −2.2; sell-out cancels rung buys; never re-anchor lower while holding; reserve rolls only at a sell-out; allocations scale; decisions at the close apply next bar (look-ahead test)
- [x] `CHANGELOG.md` entry
