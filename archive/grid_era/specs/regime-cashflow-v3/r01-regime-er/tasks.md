# R1 – Daily indicators, Kaufman ER and 3-state regime machine: tasks (Task 1)

Section R1 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 1.0 Record decisions D1–D8 in the README and the manual; update requirements and design (D4, D8).
- [x] 1.1 Write `config.py` (constants, `RegimeV3Config`, hold-out guard) and `regime.py`: daily frame, VWAP7d / 28d, ATR1d / 1w, SMA120d, μ, ER14d, Donchian.
- [x] 1.2 Write `MacroRegimeController` with the transition table, priority, neutral band, bear counter and 23:00 → 00:00 queue.
- [x] 1.3 Test file `tests/test_regime_v3_r01.py` (synthetic data only): ER known values, VWAP / ATR formulas, weekly visibility, gap rule, each transition and boundary, neutral band hold, priority, 2-day bear counter, 23:00 → 00:00 timing, no look-ahead (truncate and perturb), hold-out guard, config values, import isolation.
- [x] 1.4 Run only that test file (69 passed); update README status and CHANGELOG.
