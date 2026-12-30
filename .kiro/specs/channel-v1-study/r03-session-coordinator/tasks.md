Spec index: [README](../README.md). Design: [design.md](design.md).

# R3 Tasks
- [x] `session.py`: `ChannelV1Session.run(frames, signals, daily, blocks, trade_from)` returning `RunResult` compatible with `trend_v1.metrics.run_metrics`.
- [x] `coordinator.py`: `ScaledTrendConfig`, `trend_blocks`, `run_combined`, `concurrent_same_symbol_bars`.
- [x] Tests: cap of 2, ranking, mutex block, preempt handoff price and ledger crediting, zero overlap on a synthetic series where trend and channel both want the same coin, combined cash isolation.
