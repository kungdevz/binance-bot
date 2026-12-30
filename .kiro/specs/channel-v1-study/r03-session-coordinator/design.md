Spec index: [README](../README.md). Requirements: [requirements.md](requirements.md).

# R3 Design

Files: `session.py`, `coordinator.py`.

## Locked interpretations
- D20 `trend_v1` never reads channel state, so evaluating it first is equivalent to running it alone on its 70% capital and handing its trade intervals to the channel session. The coordinator does exactly that: it runs the unmodified `TrendV1Session` with a config subclass `ScaledTrendConfig` (capital property scaled by 0.70; defined in `channel_v1`, `trend_v1` is untouched) and builds, per symbol, intervals `[entry_time, exit_time]` from its closed trades.
- D21 Preemption fires at the bar whose open equals a trend entry time while the channel holds that symbol (after the channel's own gap-stop test at that open). A channel entry queued for that bar is blocked.
- D22 Signals dated before `trade_from` (score_from) are dropped. The session starts one day before `score_from` (flat pre-roll day, same as the `trend_v1` study).
- D23 Combined equity = trend `e_total` + channel `e_total` (each includes its `W_cf`). Core MDD, CAGR and Calmar come from `trend_v1.metrics.run_metrics` applied to the summed telemetry.
- D24 Concurrent same-symbol bars = number of (bar, symbol) pairs where the channel sleeve holds the symbol at the bar close and the trend sleeve holds it at the bar close (trend trade with `entry_time <= t < exit_time`).
- D25 Standalone trend baseline for C4 = unmodified `TrendV1Config(mode="portfolio", symbols=cohort symbols, cost_mult=x)` at full capital (the same configs and hashes as the closed trend study).
