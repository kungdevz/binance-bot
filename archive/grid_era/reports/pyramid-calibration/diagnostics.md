# Pyramid calibration follow-up: diagnostics for a revised PLAN

Calibration data only (selection set). No setting was chosen and nothing here is a live estimate. Reference settings: W720_k2.5_K0.2 (best mean OOS return) and W168_k2.0_K0.2 (typical). Stitched OOS windows of the R11 study (27 windows), 1,000 USDT per window.

## Q1. Max drawdown: where and what caused it

Price effect = coin held at the previous close × price change (split: base position vs grid lots); trading = realized spread, fees, slippage.

| setting | coin | max DD | peak → trough | windows | change | base price | grid price | trading | grid share of price loss | hold X DD |
|---|---|---|---|---|---|---|---|---|---|---|
| W720_k2.5_K0.2 | BTCUSDT | 45.8% | 2025-08-14 → 2026-11-21 | 19–26 | -1472 | -1328 | -66 | -78 | 5% | 31.8% (2022-05-31 → 2022-11-21) |
| W720_k2.5_K0.2 | ETHUSDT | 53.5% | 2025-08-24 → 2026-11-21 | 19–26 | -1053 | -895 | -68 | -90 | 7% | 40.9% (2025-10-07 → 2026-06-06) |
| W720_k2.5_K0.2 | BNBUSDT | 43.0% | 2025-10-13 → 2026-11-21 | 20–26 | -775 | -609 | -116 | -50 | 16% | 37.3% (2025-10-13 → 2026-06-25) |
| W168_k2.0_K0.2 | BTCUSDT | 52.6% | 2025-08-14 → 2026-11-21 | 19–26 | -1089 | -995 | -49 | -44 | 5% | 31.8% (2022-05-31 → 2022-11-21) |
| W168_k2.0_K0.2 | ETHUSDT | 59.1% | 2024-12-16 → 2026-11-21 | 15–26 | -904 | -830 | 25 | -99 | -3% | 40.9% (2025-10-07 → 2026-06-06) |
| W168_k2.0_K0.2 | BNBUSDT | 39.6% | 2022-11-08 → 2022-12-17 | 2–3 | -422 | -362 | -65 | 5 | 15% | 37.3% (2025-10-13 → 2026-06-25) |

## Q2. Why ETH and BNB lagged hold X

Excess = strategy end − hold X end. Exposure effect = (coin held − hold X coin) × price change, split by falling and rising bars. Market drawdown bars = close more than 15% below its 30-day high.

| setting | coin | strategy end | hold X end | excess | exposure in down bars | exposure in up bars | other (trading, fees) | coin share of equity in down bars (strategy / hold X) | grid inventory held in market-drawdown bars |
|---|---|---|---|---|---|---|---|---|---|
| W720_k2.5_K0.2 | BTCUSDT | 1860 | 1584 | 275 | -7860 | 8317 | -181 | 56% / 61% | 52% |
| W720_k2.5_K0.2 | ETHUSDT | 986 | 1114 | -128 | -8273 | 8290 | -145 | 57% / 54% | 59% |
| W720_k2.5_K0.2 | BNBUSDT | 1089 | 1320 | -232 | -3818 | 3735 | -148 | 55% / 46% | 55% |
| W168_k2.0_K0.2 | BTCUSDT | 1057 | 1584 | -528 | -2412 | 1925 | -40 | 53% / 48% | 64% |
| W168_k2.0_K0.2 | ETHUSDT | 675 | 1114 | -439 | -5866 | 5495 | -68 | 56% / 48% | 46% |
| W168_k2.0_K0.2 | BNBUSDT | 1153 | 1320 | -167 | -6307 | 6376 | -235 | 59% / 44% | 60% |

## Q3. Lower X versus trend exit (same windows, same settings)

Trend exit: at a buy lock (ADX_4h ≥ 25 rising with −DI > +DI, or D_ATR < −2.5) sell the grid lots (`grid`) or lots and base (`all`) at the close with taker fee and bulk slippage, stay flat, re-enter when the lock ends (S0 rebuilds the base). Targets: equity MDD < 30% and DDR < 3.5 (n/a counts as pass).

### W720_k2.5_K0.2

| variant | BTCUSDT return / MDD / DDR | ETHUSDT return / MDD / DDR | BNBUSDT return / MDD / DDR | coins MDD<30% | coins DDR<3.5 | mean return | hold X MDD (same x) |
|---|---|---|---|---|---|---|---|
| x0.5 (calibrated) | 86% / 46% / 3.9 | -1% / 53% / 14.8 | 9% / 43% / 11.3 | 0/3 | 0/3 | 31.1% | 32% / 41% / 37% |
| x0.3 | 62% / 38% / 8.8 | -16% / 50% / 15.6 | -3% / 43% / 16.6 | 0/3 | 0/3 | 14.6% | 20% / 26% / 24% |
| x0.2 | 25% / 43% / 16.3 | -31% / 50% / 24.4 | -15% / 34% / 8.7 | 0/3 | 0/3 | -6.9% | 14% / 18% / 17% |
| x0.1 | -2% / 34% / 21.9 | -23% / 47% / 23.6 | -14% / 28% / 10.4 | 1/3 | 0/3 | -13.0% | 7% / 9% / 9% |
| x0.0 | -6% / 41% / 23.2 | -49% / 59% / 35.0 | -32% / 45% / 24.1 | 0/3 | 0/3 | -28.9% | 0% / 0% / 0% |
| exit grid, x0.5 | 69% / 38% / 3.8 | -5% / 49% / 1.8 | 29% / 41% / 5.1 | 0/3 | 1/3 | 31.0% | 32% / 41% / 37% |
| exit all, x0.5 | 58% / 29% / 0.7 | 7% / 42% / 0.5 | -21% / 45% / 1.1 | 1/3 | 3/3 | 14.7% | 32% / 41% / 37% |
| exit grid, x0.3 | 61% / 29% / 4.9 | -12% / 42% / 2.5 | 13% / 32% / 3.4 | 1/3 | 2/3 | 20.8% | 20% / 26% / 24% |
| exit all, x0.3 | 53% / 19% / 0.9 | 15% / 29% / 0.6 | -11% / 40% / 1.5 | 2/3 | 3/3 | 18.8% | 20% / 26% / 24% |

### W168_k2.0_K0.2

| variant | BTCUSDT return / MDD / DDR | ETHUSDT return / MDD / DDR | BNBUSDT return / MDD / DDR | coins MDD<30% | coins DDR<3.5 | mean return | hold X MDD (same x) |
|---|---|---|---|---|---|---|---|
| x0.5 (calibrated) | 6% / 53% / 13.1 | -33% / 59% / 9.3 | 15% / 40% / 4.9 | 0/3 | 0/3 | -3.8% | 32% / 41% / 37% |
| x0.3 | 10% / 46% / 18.4 | -25% / 57% / 11.7 | 18% / 40% / 11.5 | 0/3 | 0/3 | 1.0% | 20% / 26% / 24% |
| x0.2 | 9% / 47% / 41.6 | -19% / 53% / 18.4 | -11% / 38% / 10.0 | 0/3 | 0/3 | -7.1% | 14% / 18% / 17% |
| x0.1 | 39% / 37% / 26.6 | 1% / 44% / 13.2 | -23% / 37% / 7.5 | 0/3 | 0/3 | 5.6% | 7% / 9% / 9% |
| x0.0 | 4% / 40% / 20.2 | -42% / 61% / 22.1 | -13% / 47% / 4.7 | 0/3 | 0/3 | -16.9% | 0% / 0% / 0% |
| exit grid, x0.5 | -10% / 44% / 2.9 | -7% / 44% / 1.2 | 35% / 42% / 2.9 | 0/3 | 3/3 | 6.0% | 32% / 41% / 37% |
| exit all, x0.5 | -8% / 34% / 0.8 | -16% / 36% / 0.4 | -6% / 43% / 1.1 | 0/3 | 3/3 | -9.6% | 32% / 41% / 37% |
| exit grid, x0.3 | -7% / 34% / 3.2 | 20% / 26% / 1.0 | 15% / 41% / 4.0 | 1/3 | 2/3 | 9.1% | 20% / 26% / 24% |
| exit all, x0.3 | 1% / 23% / 0.8 | 1% / 23% / 0.4 | -4% / 40% / 1.4 | 2/3 | 3/3 | -0.6% | 20% / 26% / 24% |

