Spec index: [README](../README.md). Design: [design.md](design.md).

# R1 Tasks
- [ ] `config.py`: constants, `ChannelV1Config`, `hash()`, plan guard for `reports/channel-v1-study/PLAN.md`, `load_hourly`.
- [ ] `indicators.py`: `ema_series`, `adx_series`, `rsi_series`, `daily_table`, `bars_4h`, `signal_table`.
- [ ] `tests/test_channel_v1.py` R1 block: hash stability, EMA seed, ADX/RSI known values, complete-bar rules, signal causality (no change when future bars are removed), shared columns equal `trend_v1`.
