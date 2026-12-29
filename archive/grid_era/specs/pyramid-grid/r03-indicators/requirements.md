# R3 – Indicators: requirements

Section R3 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. 4h and 1d bars SHALL be resampled from 1h bars (UTC-aligned, closed bars only).
2. VWAP(W) SHALL be ΣQuoteVolume / ΣVolume over the last W hours, with a typical-price fallback when quote volume is missing.
3. ATR SHALL use Wilder's method (period 14, seeded with a 14-bar mean) on 1d and 4h bars.
4. +DI, −DI and ADX SHALL be computed on 4h bars as in manual §2.3.
5. NATR_w SHALL be ATR_1d × √7 / VWAP_7d; D_ATR SHALL be (close − VWAP_7d) / ATR_1d.
6. There SHALL be no look-ahead: changing future bars never changes past values.
7. Tests SHALL reproduce the manual's Case 1 numbers.
