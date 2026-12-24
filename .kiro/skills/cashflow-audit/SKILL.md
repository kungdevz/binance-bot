---
name: cashflow-audit
description: Reconcile a grid bot backtest's cash flow (equity change vs grid take-profit, forced exits, closed and open hedge, funding, fees, unrealized spot) and trace any gap to its cause. Use when results look wrong, when the PnL parts do not add up, or after changing accounting, hedge or recenter code. Current engine; the Pyramid grid's identity (with the wallet) is in the pyramid-grid skill.
---

# Cash-flow audit

## Identity that must hold for every run
```
final_equity − initial_capital
  = realized_grid_profit            (grid_tp_pnl + forced_exit_pnl, after sell fees)
  + hedge_pnl                       (closed shorts)
  + hedge_open_pnl                  (open short at the last bar, priced via _hedge_price)
  + funding_pnl
  − buy_fees
  + unrealized                      (open spot at the last close)
```
`backtest_report` stores the difference as `cashflow_gap`. Expect |gap| ≤ 0.05 USDT (rounding).

## Steps
1. Load `reports/<name>/results.json`; list runs with |`cashflow_gap`| > 0.05 and runs with `hedge_naked_bars` > 0.
2. Group by variant and dataset. A gap present only in hedged variants points to the futures wallet; a gap in all variants points to spot accounting.
3. Re-run one failing block with the engine captured (wrap `backtest_report._metrics` to keep `bt` and the log lines). Print `bt.hedge_position`, `bt.futures_available_margin`, `bt._hedge_locked_margin()`, `bt.available_capital`, `bt.reserve_capital`, and the `[HEDGE]`, `[RECENTER_DOWN]`, `[GRID]`, `Grid BUY/SELL` lines around the first anomaly.
4. Name the mechanism (which code path, which bar), measure how many blocks/bars it affects across the whole block set, then hand over to the `grid-engine-fix` skill.

## Known causes (fixed)
- **F18** naked hedge: spot sold out while a short stayed open; `_process_hedge` returned before the exits. Close reason now `NO_SPOT`.
- **F19** repeated downtrend half-sell: a hedge exit dropped `pending_recenter` and left the old grid.
- **F20** the report counted only closed hedges; `hedge_open_pnl` added.

## Capital split (for per-capital comparisons)
Default: spot grid 40% (`1 − 2 × reserve_ratio`), reserve 30%, futures wallet 30%. Spot-only (`hedge_enabled=false`): grid `1 − reserve_ratio`. To compare at equal spot capital use `--reserve 0.6` with `hedge=off`.
