# R4 – Grid math: design

Section R4 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Formulas
- R = k / 2 × NATR_w; T = P_mid / (1 − R); D = P_mid × (1 − R).
- M = max(M_min, c × ATR_4h / P_mid), M_min = 0.8%, c = 0.65.
- N_buy = floor(ln(D / P0) / ln(1 − M)); N_sell = floor(ln(P0 / T) / ln(1 − M)). A side with N < 1 gets no layers.
- Sell side: Base_Qty_sell = Q_inventory / (N_sell + K × N_sell(N_sell + 1) / 2); Q_sell(i) = Base_Qty_sell × (1 + K·i), i = 1..N_sell.
- Buy side: buy prices B_j = P0 × (1 − M)^j; Base_Qty_buy = C_cash / Σ_j [(1 + K·j) × B_j]; Q_buy(j) = Base_Qty_buy × (1 + K·j).

## Exchange rounding (backtest constants, per symbol)
| Symbol | stepSize | tickSize | minNotional |
|---|---|---|---|
| BTCUSDT | 0.00001 | 0.01 | 5 USDT |
| ETHUSDT | 0.0001 | 0.01 | 5 USDT |
| BNBUSDT | 0.001 | 0.0001 | 5 USDT |
- Historical Binance filters changed over time and are not reproduced bar by bar. The constants above keep one tick ≤ 0.01% of price across 2017–2026 (BNB traded at $1–10 in 2017–2019, hence 0.0001), so rounding never dominates M.
- Quantities floor to stepSize (never up). Prices round to tickSize.
- Minimum notional (manual §3.4): if layer 1 of either side is below minNotional, widen M by ×1.25 and recompute N and the schedules, up to 4 times; if still too small, that side gets no layers (counted). Single later orders below minNotional (after caps) are skipped and counted.
- Totals: after flooring, each side's schedule sums to at most the available coin or cash; the leftover (less than one step per layer) stays in coin or cash.

## Manual Case 2 check (computed 2026-12-23)
- N = 5 per side; T = 2,717.39, D = 2,300.00 (matches).
- Sell schedule 0.030 / 0.035 / 0.040 / 0.045 / 0.050 ETH = 0.200 (matches).
- Buy denominator 18,983.39 (manual 18,983.40), Base_Qty_buy 0.02634, total 0.2107 ETH (match).
- Layer 1 = 77.75 USDT (manual 77.74); layer 5 = 121.49 USDT (manual 121.54). Rounding differences in the manual; the formulas win (requirement R4.6). Tests use the formula values.
- Implementation: buy prices floor and sell prices ceil to tick (so rounded buy cost ≤ cash); quantities floor to step with a 1e-9-step float guard.
