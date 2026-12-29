# R3 – Ladder math and exchange precision: tasks (Task 3)

Section R3 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] `config.py` (HarvesterConfig, 6 candidates per tier, hash) and `ladder.py` (levels, notionals, base lots, rounding, validity, dust pool, worst-case bound)
- [x] Tests (`tests/test_harvester_r03_ladder.py`, 16): level and notional tables above; K weights sum to G; 2 × MIN_NOTIONAL check raises; dust never blocks a sell-out; worst-case drawdown table
- [x] Filters from the committed R2 snapshot, BNB temporal override
- [x] `CHANGELOG.md` entry
