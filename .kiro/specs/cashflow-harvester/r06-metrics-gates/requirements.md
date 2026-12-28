# R6 – Metrics and hard gates: requirements

Section R6 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. All metrics SHALL use one continuous run per coin and period (no resets between windows) on combined equity.
2. Gates per coin SHALL be: (1) combined equity MDD ≤ 25% (≤ 20% reported as stretch); (2) annualized realized cash yield = wallet inflows / 10,000 / years ≥ 8.0%; (3) final combined equity / 10,000 ≥ 1.00; (4) wallet inflow > 0 in ≥ 75% of active calendar months; (5) under 1.5× fees and slippage with exchange rounding: yield ≥ 6.0% and MDD ≤ 25%.
3. Reported, not gated: CAGR, Sharpe, Sortino (× √365), time in WAIT, gap-fill losses, lots held at the end and their unrealized loss, monthly inflow table, hours below the floor.
