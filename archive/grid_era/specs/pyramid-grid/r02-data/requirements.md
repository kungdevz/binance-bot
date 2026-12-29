# R2 – Data: requirements

Section R2 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. 1h spot klines SHALL include the USDT quote volume (kline field 7).
2. Only public market data SHALL be downloaded (`data-api.binance.vision`, `data.binance.vision`).
3. Calibration data SHALL cover 2021-11-22 → 2026-12, including the crash set 2022-05 → 2022-12.
4. Hold-out data SHALL cover 2017-08-17 (BTC, ETH) / 2017-11-06 (BNB) → 2021-11-22.
5. A data check SHALL confirm that each bar's QuoteVolume / Volume lies within [low, high], and SHALL report gaps.


## Amendment 2026-12-24: manual alignment (user decision)
6. The hold-out SHALL be the final 20% of the calibration span (2025-12-22 → 2026-12-22); perp klines and funding SHALL cover the scored span.
