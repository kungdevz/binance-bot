# R3 – Sub-floor elastic recycler: tasks (Task 3)

Section R3 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] `recycler.py` and engine hooks
- [x] Tests (`tests/test_harvester21_r03_recycler.py`): activation (floor and zone), targets, re-quote drift, anti-stacking, buy → sell → IDLE, cancel above floor, never cancelled sells, same-bar rule, 80/20 on recycler closes, notional check, conservation, look-ahead (decisions at the close apply next bar)
- [x] `CHANGELOG.md` entry
