# R3 – Capital partition, 4-vault ledger, watermark split, Earn: tasks (Task 3)

Section R3 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 3.0 Requirements and design updated (D1, D3, D6, D7, unlock 6b).
- [x] 3.1 Write `ledger.py` (vaults, split, Earn, D1 exit settlement, alpha hooks) and `sinkfund.py`.
- [x] 3.2 Write `session.py` (hourly pipeline of manual §6.2, telemetry) and `metrics.py` (hard and informational gates).
- [x] 3.3 Test file `tests/test_regime_v3_r03.py` (synthetic only): conservation 1e-9 over synthetic runs, wallet one-way, splits 70/15/15, 70/30/0, 40/60/0 and the switch at I_op = 1.00, Earn accrual and month-end settlement, unlock trigger and D1 settlement, bear cash-out deficit, causal order, gate boundaries.
- [x] 3.4 Run the R1–R3 test files; update README status and CHANGELOG.
