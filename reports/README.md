# Backtest study (2026-12-22)

All runs use the real `BacktestGridStrategy` against DynamoDB Local, 1,000 USDT start, 1h candles, 0.1% fee on buys **and** sells.
Data is public Binance market data (spot `data-api.binance.vision`, USDT-M perpetual klines and funding from `data.binance.vision`).
Tool: `python -m grid_bot.tools.backtest_report` (see its docstring). Raw numbers are in each folder's `results.json` / `results.md`.

## Datasets
`data/windows/` (gitignored): for BNB, BTC and ETH, the strongest **up**, strongest **down** and flattest **sideways** 1,500-bar window (+100 warm-up bars) in 2024-12 → 2026-12:

| Symbol | Up | Down | Sideways |
|---|---|---|---|
| BNB | 2025-08-06 → 10-08, +69.0% | 2026-10-04 → 12-06, −44.8% | 2026-06-16 → 08-18, −0.5% |
| BTC | 2025-04-08 → 06-10, +42.5% | 2026-10-04 → 12-06, −48.9% | 2026-06-17 → 08-19, +0.1% |
| ETH | 2025-06-22 → 08-24, +118.0% | 2026-10-04 → 12-06, −48.5% | 2026-08-21 → 10-23, −0.1% |

Funding for December 2026 is not published yet; those slots use the mean of the last 90 published rates (`Estimated=True` in the funding CSV).

## Folders
| Folder | What |
|---|---|
| `bnb-1h-baseline/` | original BNB dataset (2026-10-25 → 12-22), default params, spot-priced hedge |
| `bnb-1h-{liquidate,carry,carry_all}-perp/` | same dataset, three recenter modes, perp-priced hedge + funding |
| `regimes-baseline/` | 9 windows, default params |
| `param-sweep/` | 9 windows × ATR {1, 1.5, 2, 3} × levels {5, 10} × reserve {0.2, 0.3} = 144 runs, spot-priced hedge |
| `option-a-perp/` | 9 windows × ATR {1, 2} × reserve {0.2, 0.3} × levels 10 × mode {liquidate, carry, carry_all} = 108 runs, perp-priced hedge + funding |

## Findings

### 1. Losses come from forced spot sells on recenter; the hedge does not offset them (`param-sweep/`)
| Market | Profitable runs | Best | Avg grid TP | Avg forced exits | Avg hedge |
|---|---|---|---|---|---|
| Down | 0 / 48 | −5.94% | +30.2 | −136.8 | +3.3 |
| Sideways | 16 / 48 | +2.06% | +25.4 | −33.8 | +0.9 |
| Up | 32 / 48 | +4.58% | +38.3 | −23.0 | −1.6 |

In down markets the hedge covered 2.4% of forced-exit losses. Hedge closes across all runs: RECENTER 630 (first bar with PnL > 0), MAX_LOSS 363, TP 161.

### 2. Perpetual prices and funding do not change the result (`option-a-perp/` vs `param-sweep/`, liquidate mode, 36 pairs)
- Return difference perp-priced − spot-priced hedge: mean −0.02 pp, max 0.43 pp.
- Funding PnL: mean +0.015 USDT per run.
- Reason: the hedge is small (30–100% of a spot position that is ≤ 40% of capital) and short-lived, so basis (BNB mean +0.02%, BTC/ETH −0.045%) and funding (≈ 0.0005–0.004% per 8h) barely matter.

### 3. Option A – recenter without selling spot at a loss (`option-a-perp/`, mean of 3 symbols × 4 param sets)
| Market | Mode | Return | Max DD | Grid TP | Forced exits | Hedge | Open positions at end | Profitable |
|---|---|---|---|---|---|---|---|---|
| Down | liquidate | −12.16% | −13.10% | +30.3 | −136.3 | −2.0 | 3.7 | 0/12 |
| Down | carry | −13.97% | −15.22% | +25.5 | −149.7 | +3.9 | 5.2 | 0/12 |
| Down | carry_all | −21.75% | −23.00% | +6.4 | −14.5 | +2.5 | 25.8 | 0/12 |
| Sideways | liquidate | −0.05% | −2.49% | +24.4 | −16.4 | −0.3 | 3.5 | 8/12 |
| Sideways | carry | +0.30% | −2.43% | +23.5 | −11.9 | −0.7 | 3.5 | 8/12 |
| Sideways | carry_all | +1.09% | −2.76% | +20.2 | +4.8 | −0.8 | 6.2 | 10/12 |
| Up | liquidate | +1.86% | −2.17% | +37.0 | −12.3 | −0.9 | 0.3 | 8/12 |
| Up | carry | +2.84% | −2.26% | +36.1 | −1.6 | −1.0 | 0.3 | 12/12 |
| Up | carry_all | +3.55% | −2.28% | +35.6 | +6.2 | −2.5 | 0.9 | 12/12 |

All-regime mean return: liquidate −3.45%, carry −3.61%, carry_all −5.70% (worst −30.16%).

- **carry** (full recenter keeps losing positions, downtrend half-sell kept): better in sideways and up (12/12 up runs profitable), worse in down; overall about the same as liquidate.
- **carry_all** (also no downtrend half-sell): best in sideways and up, but in down markets the losses move from realized to unrealized and grow (≈ 26 carried positions, −21.75% average, −30% worst) because nothing protects the carried spot.
- Option A alone does not make the strategy profitable overall. It removes the sideways/up losses only if something else limits the downside — that is Option B (a hedge that actually protects).

### Limits
Fills at candle close, no slippage, no liquidation model for the short (margin use stayed far below the futures wallet), one 62-day window per regime and symbol.
