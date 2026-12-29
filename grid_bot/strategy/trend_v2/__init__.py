"""Trend v2 (weekly dual-momentum rotation, long-only spot, Binance TH). Backtest only.

Spec: docs/TREND_V2_DUAL_MOMENTUM_SPEC.md. Shared helpers come from `grid_bot/core/`. No import from `archive/`, none from `trend_v1`,
no exchange, database or network imports. M1: config, daily momentum table, weekly allocator.
"""
