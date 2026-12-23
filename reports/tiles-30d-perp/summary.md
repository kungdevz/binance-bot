Rules (net change over 720 traded bars): down ≤ -10.0%, up ≥ +10.0%, sideways within ±3.0%, otherwise drift.
| Label | Blocks | Distinct dates | Avg price Δ | Avg EMA-down share | Mode | Mean return | Median | Profitable | Worst | Mean max DD |
|---|---|---|---|---|---|---|---|---|---|---|
| down | 20 | 9 | -22.2% | 39% | liquidate | **-4.63%** | -4.68% | 0/20 | -9.15% | -5.44% |
| down | 20 | 9 | -22.2% | 39% | carry | **-4.76%** | -4.87% | 0/20 | -8.35% | -6.04% |
| down | 20 | 9 | -22.2% | 39% | carry_all | **-6.05%** | -5.90% | 0/20 | -10.93% | -8.18% |
| drift | 23 | 16 | +2.7% | 19% | liquidate | **-2.02%** | -0.85% | 5/23 | -6.70% | -3.09% |
| drift | 23 | 16 | +2.7% | 19% | carry | **-1.28%** | -0.63% | 9/23 | -5.80% | -2.98% |
| drift | 23 | 16 | +2.7% | 19% | carry_all | **-0.54%** | +0.02% | 12/23 | -5.29% | -3.16% |
| sideways | 17 | 11 | -0.3% | 19% | liquidate | **-1.38%** | -0.92% | 0/17 | -5.22% | -2.25% |
| sideways | 17 | 11 | -0.3% | 19% | carry | **-1.21%** | -0.74% | 1/17 | -5.20% | -2.51% |
| sideways | 17 | 11 | -0.3% | 19% | carry_all | **-0.54%** | -0.41% | 5/17 | -3.61% | -2.65% |
| up | 12 | 6 | +22.6% | 6% | liquidate | **+0.05%** | -0.05% | 5/12 | -1.68% | -1.38% |
| up | 12 | 6 | +22.6% | 6% | carry | **+0.70%** | +0.48% | 10/12 | -0.91% | -1.45% |
| up | 12 | 6 | +22.6% | 6% | carry_all | **+1.18%** | +1.00% | 12/12 | +0.18% | -1.51% |

Paired difference vs `liquidate` (same block):

| Label | Mode | Mean Δ return | Blocks better | Blocks worse |
|---|---|---|---|---|
| down | carry | -0.13 pp | 9 | 11 |
| down | carry_all | -1.42 pp | 7 | 13 |
| drift | carry | +0.73 pp | 16 | 4 |
| drift | carry_all | +1.47 pp | 19 | 2 |
| sideways | carry | +0.17 pp | 11 | 6 |
| sideways | carry_all | +0.83 pp | 12 | 5 |
| up | carry | +0.65 pp | 9 | 0 |
| up | carry_all | +1.13 pp | 9 | 0 |

All 72 blocks:

| Mode | Mean return | Median | Profitable | Worst | Best |
|---|---|---|---|---|---|
| liquidate | **-2.25%** | -1.44% | 10/72 | -9.15% | +1.91% |
| carry | **-1.90%** | -0.99% | 20/72 | -8.35% | +2.45% |
| carry_all | **-1.79%** | -0.53% | 29/72 | -10.93% | +2.63% |

Per date block (mean over the 3 symbols):

| Block | Start | Labels (BNB/BTC/ETH) | Avg price Δ | liquidate | carry | carry_all |
|---|---|---|---|---|---|---|
| 00 | 2024-12-26 | sideways/drift/sideways | +2.9% | -0.72% | -1.01% | -0.20% |
| 01 | 2025-01-25 | drift/down/down | -13.0% | -4.51% | -2.94% | -2.77% |
| 02 | 2025-02-24 | sideways/drift/down | -11.5% | -4.56% | -4.04% | -1.14% |
| 03 | 2025-03-26 | sideways/drift/down | -1.0% | -2.12% | -1.90% | -0.19% |
| 04 | 2025-04-25 | drift/up/up | +20.8% | +0.62% | +1.43% | +1.43% |
| 05 | 2025-05-25 | drift/sideways/drift | -3.1% | -3.86% | -3.16% | -1.67% |
| 06 | 2025-06-24 | up/up/up | +29.3% | +1.07% | +1.26% | +1.26% |
| 07 | 2025-07-24 | up/drift/up | +12.5% | -0.61% | +0.31% | +1.34% |
| 08 | 2025-08-23 | up/sideways/down | -1.1% | -0.80% | -1.08% | -1.11% |
| 09 | 2025-09-22 | drift/drift/drift | -1.0% | -4.00% | -3.23% | -3.50% |
| 10 | 2025-10-22 | down/down/down | -23.7% | -5.60% | -4.84% | -8.01% |
| 11 | 2025-11-21 | drift/drift/drift | +5.6% | -1.86% | -0.44% | -0.16% |
| 12 | 2025-12-21 | drift/sideways/sideways | +1.8% | -0.41% | -0.27% | -0.38% |
| 13 | 2026-01-20 | down/down/down | -31.0% | -6.22% | -6.91% | -9.20% |
| 14 | 2026-02-19 | drift/drift/up | +7.3% | -1.37% | -0.87% | +0.65% |
| 15 | 2026-03-21 | sideways/drift/drift | +5.1% | -0.54% | +0.49% | +1.20% |
| 16 | 2026-04-20 | sideways/sideways/drift | -1.4% | -1.10% | -1.21% | -0.66% |
| 17 | 2026-05-20 | down/down/down | -16.7% | -4.18% | -4.85% | -4.72% |
| 18 | 2026-06-19 | sideways/sideways/drift | +3.2% | -0.60% | +0.22% | +1.11% |
| 19 | 2026-07-19 | drift/sideways/sideways | +3.2% | -0.64% | -0.48% | +0.05% |
| 20 | 2026-08-18 | up/up/up | +22.5% | -0.15% | +0.09% | +0.43% |
| 21 | 2026-09-17 | sideways/drift/sideways | +0.9% | -1.50% | -1.79% | -2.34% |
| 22 | 2026-10-17 | down/down/down | -20.9% | -3.66% | -5.57% | -7.03% |
| 23 | 2026-11-16 | down/down/down | -29.4% | -6.58% | -4.79% | -7.21% |
