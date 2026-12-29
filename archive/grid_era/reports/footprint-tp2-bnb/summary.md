Rules (net change over the traded bars of each block): down ≤ -10.0%, up ≥ +10.0%, sideways within ±3.0%, otherwise drift.
| Label | Blocks | Distinct dates | Avg price Δ | Avg EMA-down share | Mode | Mean return | Median | Profitable | Worst | Mean max DD |
|---|---|---|---|---|---|---|---|---|---|---|
| down | 4 | 4 | -23.0% | 40% | liquidate | **-4.51%** | -3.92% | 0/4 | -8.15% | -5.24% |
| down | 4 | 4 | -23.0% | 40% | liquidate+gate:fp_buy | **-1.75%** | -1.67% | 0/4 | -2.50% | -2.08% |
| down | 4 | 4 | -23.0% | 40% | liquidate+gate:fp_buy+tp2 | **-1.69%** | -1.65% | 0/4 | -2.73% | -2.10% |
| down | 4 | 4 | -23.0% | 40% | liquidate+tp2 | **-4.30%** | -3.93% | 0/4 | -7.40% | -5.17% |
| down | 4 | 4 | -23.0% | 40% | carry_all+gate:fp_buy+tp2 | **-5.23%** | -4.63% | 0/4 | -10.92% | -5.95% |
| drift | 12 | 12 | -0.8% | 20% | liquidate | **-2.82%** | -3.20% | 3/12 | -5.73% | -3.80% |
| drift | 12 | 12 | -0.8% | 20% | liquidate+gate:fp_buy | **-0.95%** | -1.07% | 3/12 | -2.54% | -1.38% |
| drift | 12 | 12 | -0.8% | 20% | liquidate+gate:fp_buy+tp2 | **-0.85%** | -0.88% | 3/12 | -2.50% | -1.39% |
| drift | 12 | 12 | -0.8% | 20% | liquidate+tp2 | **-2.15%** | -2.07% | 2/12 | -4.99% | -3.43% |
| drift | 12 | 12 | -0.8% | 20% | carry_all+gate:fp_buy+tp2 | **-0.12%** | +0.32% | 7/12 | -1.34% | -2.17% |
| sideways | 1 | 1 | -2.8% | 18% | liquidate | **-0.74%** | -0.74% | 0/1 | -0.74% | -1.30% |
| sideways | 1 | 1 | -2.8% | 18% | liquidate+gate:fp_buy | **-0.37%** | -0.37% | 0/1 | -0.37% | -1.07% |
| sideways | 1 | 1 | -2.8% | 18% | liquidate+gate:fp_buy+tp2 | **-0.32%** | -0.32% | 0/1 | -0.32% | -1.13% |
| sideways | 1 | 1 | -2.8% | 18% | liquidate+tp2 | **-0.54%** | -0.54% | 0/1 | -0.54% | -1.37% |
| sideways | 1 | 1 | -2.8% | 18% | carry_all+gate:fp_buy+tp2 | **-0.32%** | -0.32% | 0/1 | -0.32% | -1.13% |
| up | 6 | 6 | +14.9% | 8% | liquidate | **+0.27%** | +0.21% | 4/6 | -0.19% | -1.14% |
| up | 6 | 6 | +14.9% | 8% | liquidate+gate:fp_buy | **-0.02%** | +0.12% | 4/6 | -0.67% | -0.56% |
| up | 6 | 6 | +14.9% | 8% | liquidate+gate:fp_buy+tp2 | **+0.08%** | +0.21% | 4/6 | -0.67% | -0.57% |
| up | 6 | 6 | +14.9% | 8% | liquidate+tp2 | **+0.66%** | +0.62% | 6/6 | +0.28% | -1.14% |
| up | 6 | 6 | +14.9% | 8% | carry_all+gate:fp_buy+tp2 | **+0.11%** | +0.21% | 5/6 | -0.67% | -0.57% |

Paired difference vs `liquidate` (same block):

| Label | Mode | Mean Δ return | Blocks better | Blocks worse |
|---|---|---|---|---|
| down | liquidate+gate:fp_buy | +2.76 pp | 4 | 0 |
| down | liquidate+gate:fp_buy+tp2 | +2.82 pp | 4 | 0 |
| down | liquidate+tp2 | +0.21 pp | 3 | 1 |
| down | carry_all+gate:fp_buy+tp2 | -0.72 pp | 2 | 2 |
| drift | liquidate+gate:fp_buy | +1.87 pp | 8 | 4 |
| drift | liquidate+gate:fp_buy+tp2 | +1.96 pp | 8 | 4 |
| drift | liquidate+tp2 | +0.67 pp | 10 | 2 |
| drift | carry_all+gate:fp_buy+tp2 | +2.70 pp | 9 | 3 |
| sideways | liquidate+gate:fp_buy | +0.37 pp | 1 | 0 |
| sideways | liquidate+gate:fp_buy+tp2 | +0.42 pp | 1 | 0 |
| sideways | liquidate+tp2 | +0.20 pp | 1 | 0 |
| sideways | carry_all+gate:fp_buy+tp2 | +0.42 pp | 1 | 0 |
| up | liquidate+gate:fp_buy | -0.29 pp | 2 | 4 |
| up | liquidate+gate:fp_buy+tp2 | -0.19 pp | 3 | 3 |
| up | liquidate+tp2 | +0.39 pp | 6 | 0 |
| up | carry_all+gate:fp_buy+tp2 | -0.16 pp | 3 | 3 |

All blocks:

| Mode | Mean return | Median | Profitable | Worst | Best |
|---|---|---|---|---|---|
| liquidate | **-2.22%** | -2.07% | 7/23 | -8.15% | +0.91% |
| liquidate+gate:fp_buy | **-0.82%** | -0.67% | 7/23 | -2.54% | +0.29% |
| liquidate+gate:fp_buy+tp2 | **-0.73%** | -0.67% | 7/23 | -2.73% | +0.51% |
| liquidate+tp2 | **-1.72%** | -1.70% | 8/23 | -7.40% | +1.31% |
| carry_all+gate:fp_buy+tp2 | **-0.96%** | +0.09% | 12/23 | -10.92% | +0.58% |

Per date block (mean over the 3 symbols):

| Block | Start | Labels (BNB/BTC/ETH) | Avg price Δ | liquidate | liquidate+gate:fp_buy | liquidate+gate:fp_buy+tp2 | liquidate+tp2 | carry_all+gate:fp_buy+tp2 |
|---|---|---|---|---|---|---|---|---|
| 00 | 2025-01-21 | drift | -6.7% | -5.73% | -1.14% | -0.87% | -3.90% | +0.58% |
| 01 | 2025-02-20 | drift | -4.3% | -5.51% | -1.00% | -0.89% | -4.99% | +0.52% |
| 02 | 2025-03-22 | drift | -4.4% | -4.98% | -1.60% | -1.60% | -1.74% | -0.73% |
| 03 | 2025-04-21 | up | +12.4% | +0.13% | +0.10% | +0.20% | +0.28% | +0.20% |
| 04 | 2025-05-21 | sideways | -2.8% | -0.74% | -0.37% | -0.32% | -0.54% | -0.32% |
| 05 | 2025-06-20 | up | +17.6% | -0.19% | -0.11% | -0.08% | +0.29% | +0.09% |
| 06 | 2025-07-20 | up | +10.7% | -0.11% | +0.13% | +0.21% | +0.84% | +0.21% |
| 07 | 2025-08-19 | up | +19.2% | +0.58% | +0.29% | +0.51% | +0.68% | +0.51% |
| 08 | 2025-09-18 | drift | +9.9% | -5.28% | +0.00% | +0.00% | -4.73% | +0.00% |
| 09 | 2025-10-18 | down | -16.0% | -2.56% | -1.89% | -1.89% | -2.46% | -4.68% |
| 10 | 2025-11-17 | drift | -6.9% | -3.81% | -2.54% | -2.50% | -3.57% | -0.97% |
| 11 | 2025-12-17 | up | +10.2% | +0.91% | +0.15% | +0.32% | +1.31% | +0.32% |
| 12 | 2026-01-16 | down | -33.5% | -8.15% | -1.46% | -1.41% | -7.40% | -10.92% |
| 13 | 2026-02-15 | drift | +9.3% | +0.54% | +0.22% | +0.37% | +1.22% | +0.37% |
| 14 | 2026-03-17 | drift | -7.0% | -1.06% | -1.65% | -1.49% | -0.87% | -1.27% |
| 15 | 2026-04-16 | drift | +4.7% | +0.05% | -0.33% | -0.23% | -0.02% | +0.29% |
| 16 | 2026-05-16 | drift | -4.3% | -4.05% | -1.44% | -1.36% | -4.16% | +0.46% |
| 17 | 2026-06-15 | drift | -7.4% | -2.58% | -2.37% | -2.37% | -2.40% | -1.34% |
| 18 | 2026-07-15 | drift | +4.7% | +0.72% | +0.26% | +0.35% | +1.07% | +0.35% |
| 19 | 2026-08-14 | up | +19.0% | +0.30% | -0.67% | -0.67% | +0.57% | -0.67% |
| 20 | 2026-09-13 | drift | +3.2% | -2.10% | +0.24% | +0.35% | -1.70% | +0.35% |
| 21 | 2026-10-13 | down | -11.4% | -2.07% | -1.15% | -0.74% | -1.96% | -0.74% |
| 22 | 2026-11-12 | down | -31.3% | -5.27% | -2.50% | -2.73% | -5.40% | -4.59% |
