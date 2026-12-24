# Pyramid calibration follow-up: three pre-PLAN checks

Calibration data, stitched OOS windows, 2 reference settings (W720_k2.5_K0.2, W168_k2.0_K0.2). Selection set: nothing here is a live estimate. Variants run: x0.5 calibrated, exit grid, lock, x0.5, exit all, lock, x0.3; triggers lock/grid/x0.5, lock/grid/x0.3, lock/all/x0.5, lock/all/x0.3, adx_fast/grid/x0.5, adx_fast/grid/x0.3, adx_fast/all/x0.5, adx_fast/all/x0.3, vwap/grid/x0.5, vwap/grid/x0.3, vwap/all/x0.5, vwap/all/x0.3.

## 1. Where the max drawdown happens (loss split by strategy state inside the drawdown interval)

| setting | variant | coin | DD | peak → trough | state at peak | hours to first exit | loss before first exit | loss after | loss by state (S1 / S2 / S3 / EXITED / FROZEN / S0) |
|---|---|---|---|---|---|---|---|---|---|
| W720_k2.5_K0.2 | x0.5 calibrated | BTCUSDT | 46% | 2025-08-14 → 2026-11-21 | S3 | - | -1472 | 0 | -312 / -123 / -129 / 0 / -945 / 37 |
| W720_k2.5_K0.2 | x0.5 calibrated | ETHUSDT | 53% | 2025-08-24 → 2026-11-21 | S3 | - | -1053 | 0 | -232 / -273 / -211 / 0 / -352 / 15 |
| W720_k2.5_K0.2 | x0.5 calibrated | BNBUSDT | 43% | 2025-10-13 → 2026-11-21 | S1 | - | -775 | 0 | -292 / -93 / -20 / 0 / -347 / -23 |
| W720_k2.5_K0.2 | exit grid, lock, x0.5 | BTCUSDT | 38% | 2025-08-14 → 2026-11-21 | S3 | 103 | -84 | -900 | -375 / 0 / -146 / -254 / -113 / -96 |
| W720_k2.5_K0.2 | exit grid, lock, x0.5 | ETHUSDT | 49% | 2025-09-13 → 2026-11-21 | S3 | 464 | -74 | -788 | -45 / 0 / -260 / -357 / -188 / -12 |
| W720_k2.5_K0.2 | exit grid, lock, x0.5 | BNBUSDT | 41% | 2022-11-08 → 2022-12-17 | S1 | 26 | -279 | -175 | -297 / 0 / -103 / -59 / 0 / 5 |
| W720_k2.5_K0.2 | exit all, lock, x0.3 | BTCUSDT | 19% | 2025-01-06 → 2026-11-21 | S3 | 44 | -57 | -286 | -229 / 0 / -65 / -45 / 55 / -58 |
| W720_k2.5_K0.2 | exit all, lock, x0.3 | ETHUSDT | 29% | 2025-09-13 → 2026-06-06 | S3 | 464 | -38 | -378 | -41 / 0 / -61 / -10 / -273 / -32 |
| W720_k2.5_K0.2 | exit all, lock, x0.3 | BNBUSDT | 40% | 2022-11-08 → 2023-09-11 | S1 | 26 | -301 | -172 | -320 / 0 / -108 / -9 / -5 / -31 |
| W168_k2.0_K0.2 | x0.5 calibrated | BTCUSDT | 53% | 2025-08-14 → 2026-11-21 | S3 | - | -1089 | 0 | -376 / -212 / -91 / 0 / -409 / -1 |
| W168_k2.0_K0.2 | x0.5 calibrated | ETHUSDT | 59% | 2024-12-16 → 2026-11-21 | S1 | - | -904 | 0 | -503 / -443 / -140 / 0 / 173 / 8 |
| W168_k2.0_K0.2 | x0.5 calibrated | BNBUSDT | 40% | 2022-11-08 → 2022-12-17 | S1 | - | -422 | 0 | -223 / -89 / -98 / 0 / -17 / 5 |
| W168_k2.0_K0.2 | exit grid, lock, x0.5 | BTCUSDT | 44% | 2025-08-14 → 2026-11-21 | S0 | 114 | -40 | -656 | -415 / 0 / -46 / -229 / 22 / -28 |
| W168_k2.0_K0.2 | exit grid, lock, x0.5 | ETHUSDT | 44% | 2024-12-16 → 2026-11-21 | S1 | 65 | -66 | -634 | 75 / 0 / -282 / -426 / 0 / -67 |
| W168_k2.0_K0.2 | exit grid, lock, x0.5 | BNBUSDT | 42% | 2022-11-08 → 2023-10-12 | S1 | 26 | -283 | -196 | -420 / 0 / -48 / 61 / 0 / -73 |
| W168_k2.0_K0.2 | exit all, lock, x0.3 | BTCUSDT | 23% | 2025-01-06 → 2026-11-18 | S3 | 44 | -43 | -266 | -207 / 0 / -30 / -32 / 14 / -54 |
| W168_k2.0_K0.2 | exit all, lock, x0.3 | ETHUSDT | 23% | 2025-08-24 → 2026-11-21 | S3 | 929 | -31 | -268 | -41 / 0 / -108 / -18 / 0 / -131 |
| W168_k2.0_K0.2 | exit all, lock, x0.3 | BNBUSDT | 40% | 2022-11-08 → 2023-10-12 | S1 | 26 | -295 | -177 | -312 / 0 / -103 / -12 / 0 / -45 |

## 2. Exit triggers (lock = ADX_4h ≥ 25 rising with −DI > +DI or D_ATR < −2.5; adx_fast = ADX_4h ≥ 20 rising with −DI > +DI; vwap = D_ATR < −1)

### W720_k2.5_K0.2

| trigger / scope / X | BTCUSDT return / MDD / DDR / exits | ETHUSDT return / MDD / DDR / exits | BNBUSDT return / MDD / DDR / exits | coins MDD<30% | coins DDR<3.5 | mean return |
|---|---|---|---|---|---|---|
| lock/grid/x0.5 | 69% / 38% / 3.8 / 138 | -5% / 49% / 1.8 / 137 | 29% / 41% / 5.1 / 129 | 0/3 | 1/3 | 31% |
| lock/grid/x0.3 | 61% / 29% / 4.9 / 128 | -12% / 42% / 2.5 / 132 | 13% / 32% / 3.4 / 124 | 1/3 | 2/3 | 21% |
| lock/all/x0.5 | 58% / 29% / 0.7 / 115 | 7% / 42% / 0.5 / 105 | -21% / 45% / 1.1 / 97 | 1/3 | 3/3 | 15% |
| lock/all/x0.3 | 53% / 19% / 0.9 / 106 | 15% / 29% / 0.6 / 101 | -11% / 40% / 1.5 / 94 | 2/3 | 3/3 | 19% |
| adx_fast/grid/x0.5 | 65% / 39% / 3.1 / 179 | 25% / 43% / 1.7 / 203 | 23% / 41% / 4.9 / 175 | 0/3 | 2/3 | 38% |
| adx_fast/grid/x0.3 | 66% / 27% / 3.4 / 173 | 20% / 35% / 2.5 / 195 | 1% / 33% / 3.6 / 162 | 1/3 | 2/3 | 29% |
| adx_fast/all/x0.5 | 90% / 26% / 0.7 / 149 | 23% / 35% / 0.7 / 155 | -16% / 46% / 1.3 / 134 | 1/3 | 3/3 | 32% |
| adx_fast/all/x0.3 | 58% / 21% / 0.8 / 140 | 24% / 20% / 0.5 / 152 | -17% / 40% / 1.2 / 125 | 2/3 | 3/3 | 22% |
| vwap/grid/x0.5 | 76% / 35% / 3.1 / 149 | 19% / 42% / 4.1 / 129 | 66% / 36% / 3.5 / 138 | 0/3 | 1/3 | 54% |
| vwap/grid/x0.3 | 55% / 28% / 4.0 / 151 | 15% / 33% / 3.7 / 123 | 63% / 24% / 3.4 / 131 | 2/3 | 1/3 | 44% |
| vwap/all/x0.5 | 74% / 26% / 0.5 / 99 | 11% / 37% / 0.8 / 95 | 3% / 30% / 0.8 / 107 | 1/3 | 3/3 | 29% |
| vwap/all/x0.3 | 39% / 20% / 0.6 / 100 | 7% / 32% / 1.1 / 95 | 5% / 23% / 0.8 / 104 | 2/3 | 3/3 | 17% |

### W168_k2.0_K0.2

| trigger / scope / X | BTCUSDT return / MDD / DDR / exits | ETHUSDT return / MDD / DDR / exits | BNBUSDT return / MDD / DDR / exits | coins MDD<30% | coins DDR<3.5 | mean return |
|---|---|---|---|---|---|---|
| lock/grid/x0.5 | -10% / 44% / 2.9 / 139 | -7% / 44% / 1.2 / 144 | 35% / 42% / 2.9 / 134 | 0/3 | 3/3 | 6% |
| lock/grid/x0.3 | -7% / 34% / 3.2 / 133 | 20% / 26% / 1.0 / 141 | 15% / 41% / 4.0 / 130 | 1/3 | 2/3 | 9% |
| lock/all/x0.5 | -8% / 34% / 0.8 / 115 | -16% / 36% / 0.4 / 110 | -6% / 43% / 1.1 / 104 | 0/3 | 3/3 | -10% |
| lock/all/x0.3 | 1% / 23% / 0.8 / 108 | 1% / 23% / 0.4 / 108 | -4% / 40% / 1.4 / 99 | 2/3 | 3/3 | -1% |
| adx_fast/grid/x0.5 | -9% / 44% / 2.8 / 184 | -14% / 44% / 1.2 / 207 | 33% / 41% / 2.6 / 179 | 0/3 | 3/3 | 3% |
| adx_fast/grid/x0.3 | 7% / 29% / 2.6 / 174 | 6% / 30% / 1.2 / 200 | 16% / 39% / 3.6 / 173 | 2/3 | 2/3 | 10% |
| adx_fast/all/x0.5 | 1% / 33% / 0.8 / 149 | 6% / 26% / 0.5 / 158 | 1% / 45% / 1.2 / 139 | 1/3 | 3/3 | 3% |
| adx_fast/all/x0.3 | 14% / 18% / 0.8 / 143 | 4% / 24% / 0.6 / 153 | 2% / 39% / 1.3 / 133 | 2/3 | 3/3 | 6% |
| vwap/grid/x0.5 | 26% / 36% / 2.2 / 150 | 0% / 42% / 1.6 / 141 | 61% / 32% / 2.7 / 142 | 0/3 | 3/3 | 29% |
| vwap/grid/x0.3 | 30% / 22% / 2.1 / 148 | 19% / 27% / 2.2 / 138 | 38% / 29% / 3.9 / 139 | 3/3 | 2/3 | 29% |
| vwap/all/x0.5 | 3% / 28% / 0.7 / 103 | -6% / 35% / 0.5 / 102 | -2% / 31% / 0.8 / 110 | 1/3 | 3/3 | -2% |
| vwap/all/x0.3 | 10% / 19% / 0.8 / 104 | -5% / 21% / 0.6 / 99 | 5% / 24% / 0.9 / 104 | 3/3 | 3/3 | 3% |

## 3. Should DDR stay an auto-reject?

- Calibrated runs (72 setting-coin pairs): 72 fail equity MDD > 30%, 70 fail DDR > 3.5, 0 fail DDR while passing the other three rules. Spearman(equity MDD, DDR) = 0.19. Median DDR 7.1, median balance MDD 7.1%.
- Exit variants (72 runs with at least one exit): median DDR 1.3, median balance MDD 25.6%; 35 runs pass DDR < 3.5 while failing equity MDD < 30%.

