# R2 – Concentrated 9-rung ladder, ATR profit step, inventory skew: tasks (Task 2)

Section R2 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 2.0 Requirements and design updated with D2 and the R2 scope (unlock trigger and vault settlement moved to R3).
- [x] 2.1 Write `ladder.py` and `skew.py` (pure functions, known numbers).
- [x] 2.2 Write `cycle.py`: start with D2 upside lots, fills, LIFO sells, skew re-quote, cancel / re-arm, sell-out, taker exit.
- [x] 2.3 Test file `tests/test_regime_v3_r02.py` (synthetic only): geometric levels and weights, δ_base floor, D2 lot prices / rounding / exemption, coin conservation 1e-9, q = 0.50 boundary, buy widening and ordering, compression and 1.0% floor, filters and minNotional, freeze cancel / keep sells / re-arm, no same-bar round trip, sell-out while frozen → WAIT, taker exit.
- [x] 2.4 Run `tests/test_regime_v3_r01.py` and `tests/test_regime_v3_r02.py`; update README handoff and CHANGELOG.
