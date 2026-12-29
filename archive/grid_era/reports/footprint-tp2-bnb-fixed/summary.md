Rules (net change over the traded bars of each block): down ≤ -10.0%, up ≥ +10.0%, sideways within ±3.0%, otherwise drift.
| Label | Blocks | Distinct dates | Avg price Δ | Avg EMA-down share | Mode | Mean return | Median | Profitable | Worst | Mean max DD |
|---|---|---|---|---|---|---|---|---|---|---|
| down | 4 | 4 | -23.0% | 40% | liquidate | **-4.57%** | -4.43% | 0/4 | -7.38% | -5.55% |
| down | 4 | 4 | -23.0% | 40% | liquidate+gate:fp_buy | **-1.88%** | -1.71% | 0/4 | -2.95% | -2.25% |
| down | 4 | 4 | -23.0% | 40% | liquidate+gate:fp_buy+tp2 | **-1.74%** | -1.64% | 0/4 | -2.95% | -2.25% |
| down | 4 | 4 | -23.0% | 40% | liquidate+tp2 | **-4.68%** | -4.76% | 0/4 | -7.15% | -5.76% |
| down | 4 | 4 | -23.0% | 40% | carry_all+gate:fp_buy+tp2 | **-4.88%** | -4.00% | 0/4 | -10.76% | -5.58% |
| drift | 12 | 12 | -0.8% | 20% | liquidate | **-2.09%** | -1.65% | 3/12 | -5.48% | -3.44% |
| drift | 12 | 12 | -0.8% | 20% | liquidate+gate:fp_buy | **-0.69%** | -0.57% | 3/12 | -2.54% | -1.14% |
| drift | 12 | 12 | -0.8% | 20% | liquidate+gate:fp_buy+tp2 | **-0.61%** | -0.52% | 3/12 | -2.50% | -1.15% |
| drift | 12 | 12 | -0.8% | 20% | liquidate+tp2 | **-1.81%** | -1.17% | 3/12 | -4.90% | -3.46% |
| drift | 12 | 12 | -0.8% | 20% | carry_all+gate:fp_buy+tp2 | **-0.08%** | +0.15% | 7/12 | -1.27% | -1.84% |
| sideways | 1 | 1 | -2.8% | 18% | liquidate | **-0.74%** | -0.74% | 0/1 | -0.74% | -1.30% |
| sideways | 1 | 1 | -2.8% | 18% | liquidate+gate:fp_buy | **-0.37%** | -0.37% | 0/1 | -0.37% | -1.07% |
| sideways | 1 | 1 | -2.8% | 18% | liquidate+gate:fp_buy+tp2 | **-0.32%** | -0.32% | 0/1 | -0.32% | -1.13% |
| sideways | 1 | 1 | -2.8% | 18% | liquidate+tp2 | **-0.54%** | -0.54% | 0/1 | -0.54% | -1.37% |
| sideways | 1 | 1 | -2.8% | 18% | carry_all+gate:fp_buy+tp2 | **-0.32%** | -0.32% | 0/1 | -0.32% | -1.13% |
| up | 6 | 6 | +14.9% | 8% | liquidate | **+0.27%** | +0.21% | 4/6 | -0.19% | -1.14% |
| up | 6 | 6 | +14.9% | 8% | liquidate+gate:fp_buy | **-0.04%** | +0.11% | 4/6 | -0.67% | -0.57% |
| up | 6 | 6 | +14.9% | 8% | liquidate+gate:fp_buy+tp2 | **+0.05%** | +0.18% | 4/6 | -0.67% | -0.57% |
| up | 6 | 6 | +14.9% | 8% | liquidate+tp2 | **+0.66%** | +0.62% | 6/6 | +0.28% | -1.14% |
| up | 6 | 6 | +14.9% | 8% | carry_all+gate:fp_buy+tp2 | **+0.11%** | +0.18% | 5/6 | -0.67% | -0.57% |

Paired difference vs `liquidate` (same block):

| Label | Mode | Mean Δ return | Blocks better | Blocks worse |
|---|---|---|---|---|
| down | liquidate+gate:fp_buy | +2.69 pp | 3 | 1 |
| down | liquidate+gate:fp_buy+tp2 | +2.82 pp | 3 | 1 |
| down | liquidate+tp2 | -0.12 pp | 2 | 2 |
| down | carry_all+gate:fp_buy+tp2 | -0.31 pp | 2 | 2 |
| drift | liquidate+gate:fp_buy | +1.40 pp | 8 | 4 |
| drift | liquidate+gate:fp_buy+tp2 | +1.49 pp | 8 | 4 |
| drift | liquidate+tp2 | +0.28 pp | 10 | 2 |
| drift | carry_all+gate:fp_buy+tp2 | +2.01 pp | 9 | 3 |
| sideways | liquidate+gate:fp_buy | +0.37 pp | 1 | 0 |
| sideways | liquidate+gate:fp_buy+tp2 | +0.42 pp | 1 | 0 |
| sideways | liquidate+tp2 | +0.20 pp | 1 | 0 |
| sideways | carry_all+gate:fp_buy+tp2 | +0.42 pp | 1 | 0 |
| up | liquidate+gate:fp_buy | -0.31 pp | 1 | 5 |
| up | liquidate+gate:fp_buy+tp2 | -0.22 pp | 2 | 4 |
| up | liquidate+tp2 | +0.39 pp | 6 | 0 |
| up | carry_all+gate:fp_buy+tp2 | -0.16 pp | 3 | 3 |

All blocks:

| Mode | Mean return | Median | Profitable | Worst | Best |
|---|---|---|---|---|---|
| liquidate | **-1.85%** | -1.06% | 7/23 | -7.38% | +0.91% |
| liquidate+gate:fp_buy | **-0.71%** | -0.37% | 7/23 | -2.95% | +0.29% |
| liquidate+gate:fp_buy+tp2 | **-0.62%** | -0.32% | 7/23 | -2.95% | +0.51% |
| liquidate+tp2 | **-1.61%** | -0.87% | 9/23 | -7.15% | +1.31% |
| carry_all+gate:fp_buy+tp2 | **-0.87%** | +0.02% | 12/23 | -10.76% | +0.58% |

Per date block (mean over the 3 symbols):

| Block | Start | Labels (BNB/BTC/ETH) | Avg price Δ | liquidate | liquidate+gate:fp_buy | liquidate+gate:fp_buy+tp2 | liquidate+tp2 | carry_all+gate:fp_buy+tp2 |
|---|---|---|---|---|---|---|---|---|
| 00 | 2025-01-21 | drift | -6.7% | -1.69% | -1.26% | -1.10% | -1.00% | +0.58% |
| 01 | 2025-02-20 | drift | -4.3% | -5.48% | -0.80% | -0.80% | -4.90% | -0.64% |
| 02 | 2025-03-22 | drift | -4.4% | -3.29% | -1.12% | -1.12% | -3.22% | -0.48% |
| 03 | 2025-04-21 | up | +12.4% | +0.13% | +0.10% | +0.20% | +0.28% | +0.20% |
| 04 | 2025-05-21 | sideways | -2.8% | -0.74% | -0.37% | -0.32% | -0.54% | -0.32% |
| 05 | 2025-06-20 | up | +17.6% | -0.19% | -0.22% | -0.20% | +0.29% | +0.15% |
| 06 | 2025-07-20 | up | +10.7% | -0.11% | +0.12% | +0.16% | +0.84% | +0.16% |
| 07 | 2025-08-19 | up | +19.2% | +0.58% | +0.29% | +0.51% | +0.68% | +0.51% |
| 08 | 2025-09-18 | drift | +9.9% | -5.28% | +0.00% | +0.00% | -4.73% | +0.00% |
| 09 | 2025-10-18 | down | -16.0% | -2.67% | -2.95% | -2.95% | -2.61% | -5.41% |
| 10 | 2025-11-17 | drift | -6.9% | -3.77% | -2.54% | -2.50% | -3.59% | -0.97% |
| 11 | 2025-12-17 | up | +10.2% | +0.91% | +0.15% | +0.32% | +1.31% | +0.32% |
| 12 | 2026-01-16 | down | -33.5% | -7.38% | -2.13% | -2.08% | -7.15% | -10.76% |
| 13 | 2026-02-15 | drift | +9.3% | +0.54% | +0.22% | +0.37% | +1.22% | +0.37% |
| 14 | 2026-03-17 | drift | -7.0% | -1.06% | -1.49% | -1.32% | -0.87% | -1.27% |
| 15 | 2026-04-16 | drift | +4.7% | +0.10% | -0.33% | -0.23% | +0.15% | +0.29% |
| 16 | 2026-05-16 | drift | -4.3% | -3.58% | -1.16% | -1.04% | -3.74% | +0.47% |
| 17 | 2026-06-15 | drift | -7.4% | -0.74% | -0.28% | -0.23% | -0.82% | +0.02% |
| 18 | 2026-07-15 | drift | +4.7% | +0.72% | +0.26% | +0.35% | +1.07% | +0.35% |
| 19 | 2026-08-14 | up | +19.0% | +0.30% | -0.67% | -0.67% | +0.57% | -0.67% |
| 20 | 2026-09-13 | drift | +3.2% | -1.60% | +0.22% | +0.32% | -1.33% | +0.32% |
| 21 | 2026-10-13 | down | -11.4% | -2.02% | -1.15% | -0.74% | -2.06% | -0.74% |
| 22 | 2026-11-12 | down | -31.3% | -6.19% | -1.28% | -1.20% | -6.91% | -2.60% |
