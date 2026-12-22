Rules (net change over the traded bars of each block): down ≤ -10.0%, up ≥ +10.0%, sideways within ±3.0%, otherwise drift.
| Label | Blocks | Distinct dates | Avg price Δ | Avg EMA-down share | Mode | Mean return | Median | Profitable | Worst | Mean max DD |
|---|---|---|---|---|---|---|---|---|---|---|
| down | 19 | 9 | -21.6% | 40% | liquidate | **-4.61%** | -4.21% | 0/19 | -8.61% | -5.72% |
| down | 19 | 9 | -21.6% | 40% | liquidate+gate:buy | **-3.53%** | -3.02% | 0/19 | -6.41% | -4.22% |
| down | 19 | 9 | -21.6% | 40% | liquidate+gate:exit | **-4.26%** | -3.36% | 0/19 | -10.01% | -4.91% |
| down | 19 | 9 | -21.6% | 40% | carry_all | **-6.57%** | -5.22% | 0/19 | -13.98% | -8.81% |
| down | 19 | 9 | -21.6% | 40% | carry_all+gate:buy | **-5.61%** | -5.35% | 0/19 | -11.81% | -7.16% |
| down | 19 | 9 | -21.6% | 40% | carry_all+gate:exit | **-5.18%** | -4.44% | 0/19 | -12.48% | -6.13% |
| drift | 25 | 15 | -0.3% | 19% | liquidate | **-2.21%** | -2.10% | 4/25 | -5.73% | -3.12% |
| drift | 25 | 15 | -0.3% | 19% | liquidate+gate:buy | **-1.64%** | -1.05% | 5/25 | -5.66% | -2.27% |
| drift | 25 | 15 | -0.3% | 19% | liquidate+gate:exit | **-2.83%** | -1.93% | 2/25 | -7.41% | -3.36% |
| drift | 25 | 15 | -0.3% | 19% | carry_all | **-0.14%** | +0.28% | 14/25 | -3.53% | -2.96% |
| drift | 25 | 15 | -0.3% | 19% | carry_all+gate:buy | **-0.73%** | -0.20% | 11/25 | -5.16% | -2.71% |
| drift | 25 | 15 | -0.3% | 19% | carry_all+gate:exit | **-2.98%** | -2.21% | 3/25 | -6.86% | -3.73% |
| sideways | 9 | 5 | -1.6% | 18% | liquidate | **-1.63%** | -1.51% | 0/9 | -5.13% | -2.44% |
| sideways | 9 | 5 | -1.6% | 18% | liquidate+gate:buy | **-1.33%** | -1.22% | 1/9 | -3.46% | -1.95% |
| sideways | 9 | 5 | -1.6% | 18% | liquidate+gate:exit | **-2.85%** | -3.09% | 0/9 | -4.54% | -3.29% |
| sideways | 9 | 5 | -1.6% | 18% | carry_all | **-0.45%** | -0.23% | 3/9 | -2.31% | -2.24% |
| sideways | 9 | 5 | -1.6% | 18% | carry_all+gate:buy | **-0.65%** | -0.40% | 2/9 | -3.06% | -2.10% |
| sideways | 9 | 5 | -1.6% | 18% | carry_all+gate:exit | **-2.90%** | -3.10% | 0/9 | -4.76% | -3.56% |
| up | 16 | 7 | +22.6% | 9% | liquidate | **+0.12%** | +0.21% | 9/16 | -0.72% | -1.27% |
| up | 16 | 7 | +22.6% | 9% | liquidate+gate:buy | **-0.04%** | +0.12% | 9/16 | -1.72% | -1.28% |
| up | 16 | 7 | +22.6% | 9% | liquidate+gate:exit | **-0.22%** | -0.18% | 6/16 | -1.72% | -1.36% |
| up | 16 | 7 | +22.6% | 9% | carry_all | **+1.07%** | +1.04% | 15/16 | -0.13% | -1.41% |
| up | 16 | 7 | +22.6% | 9% | carry_all+gate:buy | **+0.61%** | +0.71% | 13/16 | -1.08% | -1.27% |
| up | 16 | 7 | +22.6% | 9% | carry_all+gate:exit | **-0.09%** | -0.04% | 8/16 | -3.11% | -1.55% |

Paired difference vs `liquidate` (same block):

| Label | Mode | Mean Δ return | Blocks better | Blocks worse |
|---|---|---|---|---|
| down | liquidate+gate:buy | +1.08 pp | 16 | 3 |
| down | liquidate+gate:exit | +0.34 pp | 10 | 9 |
| down | carry_all | -1.96 pp | 4 | 15 |
| down | carry_all+gate:buy | -1.01 pp | 5 | 13 |
| down | carry_all+gate:exit | -0.57 pp | 7 | 12 |
| drift | liquidate+gate:buy | +0.57 pp | 15 | 9 |
| drift | liquidate+gate:exit | -0.63 pp | 10 | 15 |
| drift | carry_all | +2.06 pp | 22 | 2 |
| drift | carry_all+gate:buy | +1.48 pp | 21 | 4 |
| drift | carry_all+gate:exit | -0.77 pp | 9 | 16 |
| sideways | liquidate+gate:buy | +0.30 pp | 7 | 2 |
| sideways | liquidate+gate:exit | -1.22 pp | 3 | 6 |
| sideways | carry_all | +1.19 pp | 7 | 2 |
| sideways | carry_all+gate:buy | +0.99 pp | 9 | 0 |
| sideways | carry_all+gate:exit | -1.27 pp | 4 | 5 |
| up | liquidate+gate:buy | -0.15 pp | 6 | 10 |
| up | liquidate+gate:exit | -0.34 pp | 5 | 11 |
| up | carry_all | +0.95 pp | 13 | 1 |
| up | carry_all+gate:buy | +0.49 pp | 11 | 5 |
| up | carry_all+gate:exit | -0.20 pp | 9 | 7 |

All blocks:

| Mode | Mean return | Median | Profitable | Worst | Best |
|---|---|---|---|---|---|
| liquidate | **-2.25%** | -1.63% | 13/69 | -8.61% | +0.91% |
| liquidate+gate:buy | **-1.75%** | -1.39% | 15/69 | -6.41% | +1.50% |
| liquidate+gate:exit | **-2.63%** | -1.93% | 8/69 | -10.01% | +1.50% |
| carry_all | **-1.67%** | -0.23% | 32/69 | -13.98% | +2.51% |
| carry_all+gate:buy | **-1.75%** | -0.78% | 26/69 | -11.81% | +2.12% |
| carry_all+gate:exit | **-2.90%** | -2.51% | 11/69 | -12.48% | +1.50% |

Per date block (mean over the 3 symbols):

| Block | Start | Labels (BNB/BTC/ETH) | Avg price Δ | liquidate | liquidate+gate:buy | liquidate+gate:exit | carry_all | carry_all+gate:buy | carry_all+gate:exit |
|---|---|---|---|---|---|---|---|---|---|
| 00 | 2025-01-21 | drift/drift/down | -11.3% | -4.27% | -2.08% | -2.85% | -0.71% | -1.57% | -2.88% |
| 01 | 2025-02-20 | drift/down/down | -15.3% | -6.36% | -4.78% | -6.48% | -4.08% | -4.58% | -6.41% |
| 02 | 2025-03-22 | drift/drift/down | -7.1% | -2.40% | -1.87% | -2.28% | -1.68% | -1.53% | -2.49% |
| 03 | 2025-04-21 | up/up/up | +34.0% | +0.55% | +0.35% | +0.10% | +1.48% | +1.02% | +0.77% |
| 04 | 2025-05-21 | sideways/sideways/sideways | -1.7% | -2.50% | -1.65% | -3.30% | -1.37% | -1.65% | -3.73% |
| 05 | 2025-06-20 | up/up/up | +29.9% | -0.09% | +0.32% | +0.32% | +1.08% | +0.75% | +0.75% |
| 06 | 2025-07-20 | up/drift/up | +5.9% | -0.63% | -1.19% | -1.54% | +0.16% | -0.17% | -2.06% |
| 07 | 2025-08-19 | up/drift/up | +11.1% | +0.44% | -0.39% | -1.38% | +0.87% | +0.04% | -1.92% |
| 08 | 2025-09-18 | drift/drift/down | -5.2% | -5.02% | -4.93% | -5.46% | -3.41% | -4.21% | -6.10% |
| 09 | 2025-10-18 | down/down/down | -15.8% | -2.98% | -2.83% | -4.44% | -4.71% | -5.08% | -5.40% |
| 10 | 2025-11-17 | drift/drift/drift | -6.5% | -3.31% | -2.16% | -3.80% | +0.17% | -1.27% | -3.99% |
| 11 | 2025-12-17 | up/drift/up | +11.7% | -0.12% | +0.10% | -0.10% | +0.90% | +0.76% | +0.56% |
| 12 | 2026-01-16 | down/down/down | -33.3% | -7.08% | -5.80% | -5.83% | -12.02% | -10.40% | -7.29% |
| 13 | 2026-02-15 | drift/drift/up | +11.8% | -0.89% | +0.28% | -0.86% | +1.74% | +1.50% | -1.30% |
| 14 | 2026-03-17 | drift/sideways/sideways | -2.8% | -1.29% | -1.60% | -3.91% | +0.49% | -0.39% | -3.76% |
| 15 | 2026-04-16 | drift/drift/drift | +1.1% | -0.99% | -1.05% | -2.46% | -0.16% | -0.19% | -1.88% |
| 16 | 2026-05-16 | drift/down/down | -11.3% | -3.40% | -2.45% | -2.91% | -2.52% | -2.58% | -3.09% |
| 17 | 2026-06-15 | drift/sideways/drift | -1.7% | -1.85% | -2.15% | -2.60% | +0.83% | -0.24% | -2.93% |
| 18 | 2026-07-15 | drift/sideways/sideways | -0.2% | -0.49% | -0.25% | -2.01% | -0.17% | -0.23% | -1.88% |
| 19 | 2026-08-14 | up/up/up | +25.0% | +0.19% | -0.13% | -0.25% | +0.58% | +0.27% | +0.01% |
| 20 | 2026-09-13 | drift/drift/sideways | +3.8% | -1.26% | -0.25% | -0.45% | -1.46% | -0.45% | -0.60% |
| 21 | 2026-10-13 | down/down/down | -14.9% | -2.74% | -2.20% | -3.58% | -4.14% | -3.19% | -3.83% |
| 22 | 2026-11-12 | down/down/down | -30.6% | -5.36% | -3.49% | -4.31% | -10.36% | -6.95% | -7.36% |
