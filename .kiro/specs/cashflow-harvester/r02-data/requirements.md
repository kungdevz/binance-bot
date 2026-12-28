# R2 – Data: requirements

Section R2 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. 1h spot klines with USDT quote volume SHALL be downloaded for SOLUSDT, XRPUSDT, LINKUSDT, UNIUSDT, AVAXUSDT, NEARUSDT, AAVEUSDT, SUIUSDT from 2021-08-14 (100-day warm-up; SUI from its listing) to 2026-12-22, from public Binance data only.
2. BTC, ETH, BNB SHALL reuse `data/<SYM>_1h_pyr_calib.csv` (calibration, scored from 2021-11-22) and `data/<SYM>_1h_pyr_holdout.csv` (temporal hold-out).
3. Every file SHALL pass the v1 data check (QuoteVolume / Volume within [low, high], gaps reported).
4. The LOT_SIZE (stepSize, minQty), PRICE_FILTER (tickSize) and NOTIONAL / MIN_NOTIONAL filters of all 11 symbols SHALL be fetched from public spot `exchangeInfo` and committed as `grid_bot/strategy/harvester/filters.json` before any simulation.
5. A test SHALL confirm that no scored calibration bar is before 2021-11-22 and that the temporal hold-out is scored only after its 100 warm-up days and before 2021-11-22.
