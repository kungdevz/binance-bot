# R4 – House-money alpha futures pod: design

Section R4 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: done (2026-12-28). Code in `grid_bot/strategy/regime_v3/alpha_pod.py` (D8).

## Pure rules
`signal(row, regime)`, `size(v, p, atr_4h, fee, flt)`, `initial_stop`, `ratchet`, `liq_price` (loss leaves only the maintenance margin), `sweep_amount(net, r_unit)`. Constants in `config.py` (`ALPHA_*`, `PERP_TAKER_FEE`, `PERP_MAINT_MARGIN`).

## AlphaPod
- `prepare(time, perp, funding)`: perp klines reindexed to the session's hourly bars (missing bars NaN); ATR_1h and ATR_4h computed on the perp rows (Pyramid `atr_series`, `resample_ohlcv("4h")`, complete 4h bars only) and forward-filled; `is_4h_close` marks the 03:00 … 23:00 bars that complete a 4h bar; funding summed per timestamp, 0 elsewhere.
- Hooks (called by `RegimeV3Session.step` before user hooks): `on_open` (funding, gap liquidation / gap stop, queued entry), `on_intra` (intra-bar stop or liquidation, then the peak / trough update), `on_close` (4h ratchet, 23:00 signal).
- Money: every fee, funding payment and PnL goes through `ledger.alpha_pnl` (V_alpha only) via `_book`, which floors V_alpha at 0 and records `absorbed`. Sweeps through `ledger.sweep_alpha`. Position margin stays inside V_alpha (V_alpha is the sub-account wallet); `equity()` = V_alpha + unrealized (≥ −margin).
- `stats()`: trades, win rate, net PnL, swept, liquidations, signals, blocked entries, skipped sizes, absorbed.

## Session and metrics
- `RegimeV3Session(cfg, flt, hooks, perp_flt)`; `run(df_1h, score_from, perp, funding)`. Telemetry adds `alpha_equity`, `combined_equity`, `alpha_open`.
- `run_metrics(tel, c0, pod=None)` adds `combined_mdd`, `combined_equity_end`, `v_alpha_end` and the pod stats.

## Notes
- Signals use the spot daily frame (the same indicators as the regime); execution, stops and valuation use perp klines.
- Perp exchange filters are passed in (`PerpFilters`); R5 must commit a public snapshot of the USD-M filters before the hold-out run (no exchange call from the dev Mac).
