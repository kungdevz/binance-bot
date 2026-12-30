# R3 – Store schema v2: klines, paper state, nested transactions: tasks
Section R3 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 3.1 Schema v2 with in-place upgrade of a version-1 file.
- [x] 3.2 `klines_1h` and `paper_state` helpers; signal columns.
- [x] 3.3 `transaction()` and nested use by every write method.
- [x] 3.4 Tests `test_r03_*` (v1 upgrade, klines idempotent, state round trip, rollback) and the `tests/test_trend_db.py` schema assertions.
