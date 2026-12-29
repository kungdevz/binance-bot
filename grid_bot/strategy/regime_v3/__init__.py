"""Strategy v3.0 – Regime-Adaptive Concentrated LIFO & House-Money Alpha System. Spec: `.kiro/specs/regime-cashflow-v3/`.

Backtest only. All v3.0 code lives in this package (decision D8). It imports existing primitives from
`grid_bot.strategy.harvester` and `grid_bot.strategy.pyramid` and never modifies them. No imports from the current engine
(`grid_bot.base_strategy` & co.) or the DynamoDB layer.

R1: `config` (constants, run config, hold-out path guard) and `regime` (daily indicators, Kaufman ER, MacroRegimeController).
R2: `ladder` (9-rung ladder, D2 upside targets), `skew` (inventory skew), `cycle` (GridCycle lot state, freeze / re-arm, taker exit).
R3: `ledger` (4 vaults, split, Earn, D1 exits), `sinkfund` (unlock rule), `session` (hourly pipeline), `metrics` (Step 7 gates).
R4: `alpha_pod` (isolated house-money perp breakout pod, V_alpha only, +3R sweep to W_cf).
"""
