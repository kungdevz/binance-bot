# R6 – Engine core and ledger: tasks (Task 6)

Section R6 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] `config.py`: `PyramidConfig` with all defaults and the config hash
- [x] `engine.py`: state, triggers, layer sizes, lot stack and base inventory, caps, ledger, wallet, identity check, `IPyramidIO` + `BacktestPyramidIO`
- [x] Tests: manual symmetry example (P0 2,500, M 2%: S1 2,551.02, B1 2,450; after a buy B 2,401 and S 2,500); lot sell uses the net coin of the lot; wallet gets max(0, realized) and never funds buys; `cashflow_gap` 0 on a random walk; caps never overdraw; capped partial lots
- [x] Tests: engine-level no look-ahead (change bars after t, results up to t unchanged); determinism (two runs byte-identical); import ban (no `base_strategy`, no `grid_bot.database`)
- [x] Demo: one-month ETH run, fills / wallet / equity printed, gap 0.00
- [x] `CHANGELOG.md` entry
