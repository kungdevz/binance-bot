Rules (net change over the traded bars of each block): down ≤ -10.0%, up ≥ +10.0%, sideways within ±3.0%, otherwise drift.
| Label | Blocks | Distinct dates | Avg price Δ | Avg EMA-down share | Mode | Mean return | Median | Profitable | Worst | Mean max DD |
|---|---|---|---|---|---|---|---|---|---|---|
| down | 19 | 9 | -21.6% | 40% | liquidate+nohedge | **-4.83%** | -3.78% | 0/19 | -10.94% | -6.30% |
| down | 19 | 9 | -21.6% | 40% | liquidate+vp+nohedge | **-5.18%** | -4.82% | 0/19 | -9.01% | -6.06% |
| down | 19 | 9 | -21.6% | 40% | carry_all+nohedge+tp2 | **-7.14%** | -5.59% | 0/19 | -15.43% | -9.82% |
| drift | 25 | 15 | -0.3% | 19% | liquidate+nohedge | **-1.52%** | -1.09% | 5/25 | -5.10% | -2.71% |
| drift | 25 | 15 | -0.3% | 19% | liquidate+vp+nohedge | **-2.62%** | -2.40% | 0/25 | -5.36% | -3.31% |
| drift | 25 | 15 | -0.3% | 19% | carry_all+nohedge+tp2 | **+0.16%** | +0.35% | 14/25 | -4.05% | -3.21% |
| sideways | 9 | 5 | -1.6% | 18% | liquidate+nohedge | **-1.54%** | -0.70% | 0/9 | -5.08% | -2.41% |
| sideways | 9 | 5 | -1.6% | 18% | liquidate+vp+nohedge | **-2.99%** | -3.02% | 0/9 | -4.83% | -3.48% |
| sideways | 9 | 5 | -1.6% | 18% | carry_all+nohedge+tp2 | **+0.28%** | +0.14% | 5/9 | -0.83% | -2.19% |
| up | 16 | 7 | +22.6% | 9% | liquidate+nohedge | **+0.28%** | +0.27% | 11/16 | -0.75% | -1.24% |
| up | 16 | 7 | +22.6% | 9% | liquidate+vp+nohedge | **-0.48%** | -0.26% | 4/16 | -2.19% | -1.29% |
| up | 16 | 7 | +22.6% | 9% | carry_all+nohedge+tp2 | **+1.53%** | +1.45% | 15/16 | -0.02% | -1.53% |

Paired difference vs `liquidate` (same block):

| Label | Mode | Mean Δ return | Blocks better | Blocks worse |
|---|---|---|---|---|

All blocks:

| Mode | Mean return | Median | Profitable | Worst | Best |
|---|---|---|---|---|---|
| liquidate+nohedge | **-2.02%** | -1.46% | 16/69 | -10.94% | +1.31% |
| liquidate+vp+nohedge | **-2.88%** | -2.44% | 4/69 | -9.01% | +0.34% |
| carry_all+nohedge+tp2 | **-1.52%** | -0.02% | 34/69 | -15.43% | +3.47% |

Per date block (mean over the 3 symbols):

| Block | Start | Labels (BNB/BTC/ETH) | Avg price Δ | liquidate+nohedge | liquidate+vp+nohedge | carry_all+nohedge+tp2 |
|---|---|---|---|---|---|---|
| 00 | 2025-01-21 | drift/drift/down | -11.3% | -2.60% | -4.22% | -1.11% |
| 01 | 2025-02-20 | drift/down/down | -15.3% | -3.62% | -5.48% | -4.83% |
| 02 | 2025-03-22 | drift/drift/down | -7.1% | -1.73% | -3.28% | -1.92% |
| 03 | 2025-04-21 | up/up/up | +34.0% | +0.59% | +0.12% | +1.94% |
| 04 | 2025-05-21 | sideways/sideways/sideways | -1.7% | -2.76% | -3.66% | -0.40% |
| 05 | 2025-06-20 | up/up/up | +29.9% | +0.29% | -0.00% | +1.62% |
| 06 | 2025-07-20 | up/drift/up | +5.9% | -0.45% | -1.52% | +0.58% |
| 07 | 2025-08-19 | up/drift/up | +11.1% | +0.56% | -0.67% | +0.98% |
| 08 | 2025-09-18 | drift/drift/down | -5.2% | -4.09% | -4.02% | -3.45% |
| 09 | 2025-10-18 | down/down/down | -15.8% | -3.26% | -4.55% | -6.09% |
| 10 | 2025-11-17 | drift/drift/drift | -6.5% | -2.74% | -3.36% | -0.04% |
| 11 | 2025-12-17 | up/drift/up | +11.7% | +0.06% | -0.83% | +1.70% |
| 12 | 2026-01-16 | down/down/down | -33.3% | -7.69% | -7.84% | -13.10% |
| 13 | 2026-02-15 | drift/drift/up | +11.8% | -0.22% | -1.60% | +2.83% |
| 14 | 2026-03-17 | drift/sideways/sideways | -2.8% | -1.17% | -3.42% | +0.68% |
| 15 | 2026-04-16 | drift/drift/drift | +1.1% | -0.81% | -1.63% | +0.23% |
| 16 | 2026-05-16 | drift/down/down | -11.3% | -2.82% | -4.03% | -2.89% |
| 17 | 2026-06-15 | drift/sideways/drift | -1.7% | -1.06% | -2.27% | +0.70% |
| 18 | 2026-07-15 | drift/sideways/sideways | -0.2% | -0.31% | -2.28% | +0.55% |
| 19 | 2026-08-14 | up/up/up | +25.0% | +0.22% | -0.55% | +0.86% |
| 20 | 2026-09-13 | drift/drift/sideways | +3.8% | -0.84% | -2.13% | -0.08% |
| 21 | 2026-10-13 | down/down/down | -14.9% | -3.33% | -4.50% | -3.49% |
| 22 | 2026-11-12 | down/down/down | -30.6% | -8.66% | -4.42% | -10.17% |
