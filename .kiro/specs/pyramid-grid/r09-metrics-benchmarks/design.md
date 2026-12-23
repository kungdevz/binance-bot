# R9 – Metrics and benchmarks: design

Section R9 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Metric definitions (365-day year)
- Weekly cash flow: wallet inflow per UTC week (Mon–Sun); yield = mean weekly inflow / capital. % positive weeks; longest run of weeks with no inflow.
- Profit factor: Σ positive realized / |Σ negative realized| over sell legs (fees included).
- Net CAGR from the equity curve. Fee drag = total fees and slippage / gross positive realized.
- Equity MDD: hourly equity. Balance MDD: capital + cumulative realized (no unrealized). DDR = equity MDD / balance MDD (∞ capped at 99).
- Sharpe and Sortino: daily equity returns × √365. Calmar = CAGR / equity MDD.
- Longest underwater period in days. Cycles per week = sells per week. Locks, % time in S1, resets per month.

## Rubric (100 points)
- Auto-reject: equity MDD > 30%, DDR > 3.5, profit factor < 1.5, fee drag > 30%.
- Scores are min-max normalized across the settings that are not rejected (0..1 each):
  - Safety 35: ½ Calmar + ½ (−DDR).
  - Cash flow 30: ½ weekly yield + ½ % positive weeks; this half is 0 when there are more than 3 weeks in a row without inflow.
  - Efficiency 20: ½ Sortino + ½ profit factor.
  - Stability 15: 1 − |Sharpe(W ± 15%) − Sharpe(W)| / |Sharpe(W)|, clipped to [0, 1], mean of both sides.
- If every setting is rejected, the report says so and lists the rejects; no winner.

## Benchmarks (same start bar, same capital)
- Hold X: X × capital in coin bought at the first bar's close (fee paid), rest in cash.
- Buy-and-hold of the full capital.
- Current engine (`liquidate`; `liquidate + gate:buy + tp2`) via `backtest_report` on the same period.

## Report tool
`python -m grid_bot.tools.pyramid_report run|sweep` → `reports/<name>/results.json`, `results.md`, `summary.md`; sweep uses worker processes.
