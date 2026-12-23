# R10 – Validation harness: requirements

Section R10 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. The walk-forward SHALL use a 6-month train → 2-month out-of-sample window, stepped every 2 months.
2. Each window SHALL have a 100-day warm-up and a 7-day embargo with a portfolio reset. Walk-forward efficiency SHALL be reported.
3. Stress tests: VWAP window W ± 15%, 1.5× fees and slippage, and the adverse fill path.
4. The hold-out mode SHALL refuse to run without a committed `PLAN.md`, and SHALL refuse a second run unless forced with a logged reason.
