---
name: trading-research-principles
description: Research principles for the spot trend-following bot (out-of-sample discipline, multiple-testing control, realistic frictions, metrics, what to ignore). Use when planning a study, judging whether a result is real, or when an outside tool or indicator is suggested.
---
# Trading research principles (trend line)

## Apply
1. **Untouched data decides.** Spent spans cannot be used again for tuning. Say which data an earlier study already loaded. Freeze constants and cohorts first, run once.
2. **Count the tests.** Record how many variants were compared. Prefer a rule fixed in advance over the best point of a search.
3. **Frictions.** Binance TH `Crypto/USDT`: 0.10% fee per side taken from the received coin, 2 bps slippage per side, stress at 1.5x. No Earn.
4. **Metrics.** CAGR, max drawdown, Calmar, profit factor, trades, time in market, months positive, compared with buy-and-hold on the same span.
5. **Placebo.** A filter that keeps the bot out of the market is compared with the same signals shifted in time. A gain the placebo also gets is "trading less", not signal value.
6. **Concentration.** BTC, ETH, BNB, SOL and other large caps move together; count them as one risk when sizing the total.
7. **Survivor bias.** A 2026 coin list is a survivor list. Say so.
8. **Conservation.** Every result set reconciles (book and coin gaps <= 1e-9 per bar).

## Do not apply
- Equity concepts (market breadth, earnings), DeFi due diligence, screeners as new strategies, third-party platforms.
- Trading MCP servers or any tool that can place orders. Agents read public market data only.
- Futures, margin, leverage and Earn: not available on Binance TH spot.
