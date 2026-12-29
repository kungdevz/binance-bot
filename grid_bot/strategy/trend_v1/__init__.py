"""Pure Trend-Following Bot v1 (long-only spot, asymmetric Donchian + Chandelier ATR, USDT Earn). Backtest only.

Spec: docs/TREND_FOLLOWING_V1_SPEC.md. Shared helpers (spot filters, ATR, resampling) come from `grid_bot/core/`.
No import from `archive/`, no current-engine, exchange or DynamoDB imports.
"""
