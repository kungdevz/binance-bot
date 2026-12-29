# R9 – Metrics and benchmarks: requirements

Section R9 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Metrics SHALL follow manual §8.2 on a 365-day year: weekly cash-flow yield and % positive weeks; profit factor, net CAGR and fee drag; equity and balance drawdown and DDR; Sharpe, Sortino and Calmar; days underwater; cycles per week, lock count, % time active and resets per month.
2. The 100-point rubric SHALL apply, with auto-rejects: equity drawdown > 30%, DDR > 3.5 (only when realized drawdown is at least 1% of capital), profit factor < 1.5, fee drag > 30%. Scoring rules (per coin, averaged, min-max across settings) are fixed in the design.
4. Each report SHALL include the asset screening figures of manual Category 1 that exchange data allows (volatility, listing age, quote volume).
3. Benchmarks: hold X in coin plus cash (main); buy-and-hold of the full capital; the current engine (default `liquidate`, and `liquidate + gate:buy + tp2`).
