---
name: trading-research-principles
description: Research principles for this Binance grid bot (adopted from a general trading-agent guide); covers out-of-sample hold-out, multiple-testing control, realistic frictions, metrics, drawdown circuit breakers and what to ignore. Use when planning a backtest study, judging whether a result is real, proposing risk controls, or when someone suggests an outside tool or indicator.
---

# Trading research principles for this project

Origin: a general guide to trading agents (equities, futures, DeFi) assessed on 2026-12-23 (decision D17 in `.kiro/specs/strategy-research/design.md`). The guide itself was later removed from `docs/`; this skill keeps the parts that fit this project and is now the reference. Written for the current engine; the Pyramid grid applies the same principles through the pyramid-grid skill.

## Apply (already done)
| Report idea | How this repo does it |
|---|---|
| Event-driven engine, no lookahead | `BaseGridStrategy.on_bar` bar by bar; indicators use history up to the bar |
| Transaction costs | 0.1% spot fee on both sides; perp prices + 8h funding for the hedge |
| Multiple regimes | 69 non-overlapping 30-day blocks labeled down / drift / sideways / up before the run |
| Silent model bugs | regression tests per fix; `cashflow-audit` skill (`cashflow_gap` ≈ 0, `hedge_naked_bars` = 0) found F18–F21 |
| Volatility-normalized spacing | ATR14 × `atr_multiplier` grid spacing |
| Execution library | ccxt (spot + USDT-M futures), MARKET orders, fills parsed from responses |
| Confirmation bias | thresholds fixed up front; placebo (time-shifted signals) for any stay-out filter |

## Apply (gaps; use them in every new study)
1. **Untouched hold-out (out-of-sample).** All studies so far (59 parameter sets) used the same 2024-12-22 → 2026-12-22 data. That is in-sample by now. Before adopting any variant as a default:
   - fetch older public klines (`fetch_ohlcv` from `data-api.binance.vision`, e.g. 2021-12 → 2024-12) as a hold-out set, cut into blocks with the same `tile` rules;
   - freeze the candidate list and all parameters first; run each candidate on the hold-out **once**; do not tune after seeing it;
   - report in-sample vs hold-out side by side. A large drop means the in-sample gain was fitted.
2. **Count the tests.** Record how many variants were compared on the same blocks. With dozens of variants the best mean is biased upward; prefer the variant chosen by a rule fixed in advance, and treat differences below ~0.3 pp per block as noise unless the hold-out confirms them.
3. **Parameter stability.** A variant only counts if neighbours (e.g. `tp_spacings` 1.5 / 2 / 2.5, `atr_multiplier` ±0.5) give similar results. Do not report a single best point.
4. **Frictions not modelled yet.** Fills are at the signal bar's close with no slippage. Live uses MARKET orders. Run a sensitivity test (fill at next bar open, or ±0.05% slippage per fill) before trusting a small edge. Related open decision: D3 (intrabar fill model).
5. **Metrics.** Besides mean / median / worst block / profitable count / PnL parts, add per variant: profit factor of block returns (gross gains / gross losses), Sharpe-like ratio of block returns (mean / stdev), max drawdown, and trades per block (fewer than ~30 round trips per block is thin evidence).
6. **Drawdown circuit breaker (risk).** The worst blocks lose 10–16% because the bot keeps buying into crashes. Candidate opt-in option: stop new buys after a drawdown from the equity high-water mark (e.g. 5%) or after a downtrend recenter, resume on a fixed rule. In live it must be a hard gate that overrides signals. This is a strategy change: design entry + user approval + placebo-style comparison (same number of stay-out bars at random times).
7. **Correlation when running several symbols.** BNB, BTC and ETH move together; three bots are not three independent risks. If Phase 3 runs more than one symbol, size the total exposure as one position.

## Do not apply (out of scope; say so if suggested)
- Market breadth (A/D line, new highs-new lows), earnings catalysts, survivorship-bias-free equity universes, corporate actions: equity concepts. The bot trades one fixed crypto pair. (Minor note: BNB/BTC/ETH are survivors; do not generalize results to other coins.)
- Asset screeners (TradingView, TradeStation RadarScreen), RSI/MACD/Bollinger signal strategies: not part of the grid; only test one as a filter with a placebo, never as a new strategy without a design entry.
- DeFi due diligence (audits, locked liquidity, rug pulls): the bot uses Binance CEX only.
- Third-party platforms and journals (QuantConnect/LEAN, NinjaTrader, TraderSync, TradeZella, RiskDesk, Coinrule): LEAN was already rejected (user chose to keep the own engine); the trade journal is DynamoDB `spot_orders` / `futures_orders` + `tools/status.py` + `reports/`.
- Fixed-fractional position sizing with per-trade stop-losses: a grid does not have one stop per trade; sizing is `ORDER_SIZE_USDT` / capital per level.
- Trading MCP servers (CCXT MCP, Perp CLI, broker MCPs): they can place orders. Never install or enable them. This Mac must not connect to Binance account or order endpoints; agents only read public market data.
