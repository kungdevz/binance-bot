# R6 – Metrics and hard gates: design

Section R6 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Definitions
- Combined equity (hourly) = operating cash + wallet + coin × close. MDD = max peak-to-trough on it.
- Years = scored hours / (24 × 365).
- Wallet inflows = Σ 0.8 × realized of profitable closes (not capped, never withdrawn).
- Active calendar month (user decision 3): a UTC month with at least 168 hours (7 days, 42 4h bars) in ACTIVE. Other months are WAIT / transitional, excluded from gate 4 and counted separately.
- Thresholds were lowered from 10% / 7% to 8% / 6% by the user before any run (0%-yield USDT buffer).
- Gate 5 reruns the same config with `cost_mult = 1.5` (fees and slippage) and the same rounding.
