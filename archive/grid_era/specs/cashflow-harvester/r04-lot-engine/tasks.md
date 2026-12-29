# R4 – Lot engine, fills and wallet: tasks (Task 4)

Section R4 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] `engine.py`: rungs, base lots, paired sells, re-arm, 80/20 split, wallet, ledger identity
- [x] Tests (`tests/test_harvester_r04_lot_engine.py`, 16): rung cycle buy → sell → re-arm; base lot never re-bought; sells never cancelled; 80/20 split; wallet never funds orders; no same-bar round trip; gap fill at open; exposure ceiling and buffer every bar; `cashflow_gap` 0 on random walks; determinism; import ban
- [x] `CHANGELOG.md` entry
