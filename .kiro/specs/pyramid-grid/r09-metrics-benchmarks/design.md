# R9 – Metrics and benchmarks: design

Section R9 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Metric definitions (365-day year)
- **Weekly net cash flow** (manual §8.3 "net arbitrage profit"): Σ realized PnL of the UTC week (Mon–Sun), positive and negative, after fees and slippage. Weekly yield = mean weekly net / capital. % positive weeks = share of weeks with net > 0. Longest run of negative weeks (net < 0).
- **Profit factor**: Σ positive realized / |Σ negative realized| over all sell legs (∞ if no loss; capped at 99 for display).
- **Net CAGR** from the hourly equity curve. **Fee drag** = (fees + slippage) / Σ positive realized.
- **Equity MDD**: hourly equity, peak to trough.
- **Balance MDD**: balance = capital + cumulative realized PnL (losses included), peak to trough.
- **DDR** = equity MDD / balance MDD. If balance MDD < 1% of capital, DDR is reported as `n/a (no realized drawdown)`; the DDR auto-reject does not apply then, and the equity-MDD auto-reject governs. Reason: this design rarely realizes losses, so the ratio would be undefined, not large.
- **Sharpe, Sortino**: daily equity returns × √365. **Calmar** = CAGR / equity MDD.
- Longest underwater period (days below the previous equity peak); cycles per week (sells per week); lock activations; % time in S1; resets per month; regime mix of the scored weeks (share with mean ADX_4h < 25, rising, falling: manual §8.1.3).

## Asset screening report (manual Category 1)
Per coin and period: 365-day annualized volatility (≥ 20%), listing age (≥ 3 years at the period start; 2017–2021 starts below 3 years and is reported as such), mean 24h quote volume. Market cap is not in exchange data and is not checked.

## Rubric (100 points)
- Metrics are computed per coin per setting. **Auto-reject** a setting if any coin has equity MDD > 30%, DDR > 3.5 (when defined), profit factor < 1.5, or fee drag > 30%.
- For each non-rejected setting, average each metric over the 3 coins. Then min-max normalize each sub-metric across the non-rejected settings (0..1; 1 = best; if only one setting remains, it scores 1):
  - Safety 35: ½ Calmar + ½ (−DDR; settings with DDR n/a score 1 on this half).
  - Cash flow 30: ½ weekly yield + ½ % positive weeks; this part is 0 for a coin with more than 3 negative weeks in a row.
  - Efficiency 20: ½ Sortino + ½ profit factor.
  - Stability 15: 1 − |Sharpe(W ± 15%) − Sharpe(W)| / |Sharpe(W)|, clipped to [0, 1], mean of both sides. Needs the W ± 15% runs of every setting (R10, R11).
- If every setting is rejected, the report says so and lists each reject with its reason; there is no winner.

## Benchmarks (same start bar, same capital)
- Hold X: X × capital in coin bought at the first scored bar's close (taker fee), rest in cash.
- Buy-and-hold of the full capital.
- Current engine (`liquidate`; `liquidate + gate:buy + tp2`) via `backtest_report`, only where its perp data exists (from 2019-09-08).

## Report tool
`python -m grid_bot.tools.pyramid_report run|sweep` → `reports/<name>/results.json`, `results.md`, `summary.md`; sweep uses worker processes; every result stores its config hash.
