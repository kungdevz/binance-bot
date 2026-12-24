# R8 – Base position and resets: tasks (Task 8)

Section R8 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] S0 base build, S4 upper / lower resets, sub-grid, merge, counters
- [x] Tests: S0 timeout starts the grid; target excludes the wallet; empty wallet at a lower reset; no flapping at D (return needs D × (1 + M)); sub-grid follows its own lock state; base builds only on qualifying bars; upper reset does not sell; lower reset never sells the main inventory; sub-grid spends wallet money only; merge keeps the cost basis; `cashflow_gap` 0 across resets
- [x] Demo: continuous 2021–2026 run per coin, state timeline counts, gap 0.00, run time < 5 s per coin
- [x] `CHANGELOG.md` entry
- [x] Amendment: −2.2 entry zone, STATE 4 perp short hedge (tests `tests/test_pyramid_r08_hedge.py`)
