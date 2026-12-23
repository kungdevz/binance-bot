# R3 – Indicators: design

Section R3 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Resampling (UTC)
- 4h bars: open times 00, 04, 08, 12, 16, 20 UTC. 1d bars: 00:00 UTC.
- A higher bar is usable only after it closes: at the close of 1h bar t (open time t), the latest usable 4h/1d bar is the one whose close time ≤ t + 1h.
- Incomplete first/last higher bars are dropped.

## Formulas
- VWAP(W) at 1h bar t = Σ QuoteVolume[t−W+1..t] / Σ Volume[t−W+1..t]. Fallback when QuoteVolume is missing: Σ(TP × Volume) / Σ Volume, TP = (H + L + C) / 3.
- TR_t = max(H − L, |H − C_prev|, |L − C_prev|). Wilder ATR(14): first value = mean of the first 14 TR, then ATR_t = (13 × ATR_{t−1} + TR_t) / 14.
- DMI on 4h: +DM / −DM per manual §2.3; smoothed +DM, −DM with Wilder (seed = mean of first 14); +DI = 100 × sm(+DM) / ATR_4h, −DI likewise; DX = 100 × |+DI − −DI| / (+DI + −DI); ADX seed = mean of first 14 DX, then Wilder.
- ATR_1h: Wilder ATR(14) on 1h bars (used by R5 slippage: ATR_1m = ATR_1h / √60).
- ATR_4h_mean50 = simple mean of the last 50 ATR_4h values.
- Single-step functions `wilder_step(prev, x, n=14)`, `tr_step(h, l, c_prev)`, `dm_step(h, l, h_prev, l_prev)`, `dx(+di, −di)` are used by the series code and tested directly, so the manual's Case 1 (one update from given prior ATR, smoothed DM and ADX) is a unit test.
- NATR_w = ATR_1d × √7 / VWAP_168 (the 7-day VWAP, independent of the tuned W).
- D_ATR = (C − VWAP_168) / ATR_1d.
- The grid center P_mid uses the tuned W: P_mid = VWAP(W).

## Output
One DataFrame indexed by 1h open time, with the usable (closed) higher-timeframe values forward-filled. Rows before all indicators exist are NaN; the engine does not trade on them.

## Checks
- Manual Case 1: TR 130, ATR_1d 99.57, ATR_weekly 263.44, NATR_w 10.33%, +DM 0 / −DM 55, smoothed 6.04 / 14.33, +DI 15.79, −DI 37.46, DX 40.69, ADX 25.29, D_ATR −1.15.
