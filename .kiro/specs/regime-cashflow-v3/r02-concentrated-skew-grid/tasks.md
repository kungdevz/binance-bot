# R2 – Concentrated 9-rung ladder, ATR profit step, inventory skew: tasks (Task 2)

Section R2 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [ ] 2.1 Write `ladder.py` and `skew.py` with unit tests on known numbers.
- [ ] 2.2 Write `cycle.py`: start, fills, LIFO sells, cancel / re-arm, sell-out, unlock, liquidate.
- [ ] 2.3 Test file `tests/test_regime3_r02_grid.py`: rung prices and weights sum, δ_base floor, rounding and minNotional, skew on / off at q = 0.50, floor 1.0%, freeze cancels buys and keeps sells, re-arm, no same-bar round trip, unlock trigger, liquidation fill.
- [ ] 2.4 Run only that test file; update README status and CHANGELOG.
