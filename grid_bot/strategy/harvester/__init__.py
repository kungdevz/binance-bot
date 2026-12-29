"""Strategy v2 – pure cash-flow engine (spot LIFO harvester). Spec: `.kiro/specs/cashflow-harvester/`.

Spot only, backtest only. No imports from the current engine (`grid_bot.base_strategy` & co.), the DynamoDB layer or the v1
Pyramid strategy modules; only the pure v1 helpers `pyramid.indicators`, `pyramid.fills`, `pyramid.grid_math` may be used.
"""
