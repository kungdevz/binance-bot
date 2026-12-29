Rules (net change over the traded bars of each block): down ≤ -10.0%, up ≥ +10.0%, sideways within ±3.0%, otherwise drift.
| Label | Blocks | Distinct dates | Avg price Δ | Avg EMA-down share | Mode | Mean return | Median | Profitable | Worst | Mean max DD |
|---|---|---|---|---|---|---|---|---|---|---|
| down | 24 | 12 | -21.6% | 38% | liquidate | **-4.67%** | -4.74% | 0/24 | -9.73% | -5.82% |
| down | 24 | 12 | -21.6% | 38% | liquidate+gate:buy+tp2 | **-2.76%** | -2.65% | 0/24 | -8.10% | -3.71% |
| down | 24 | 12 | -21.6% | 38% | carry_all+gate:buy+tp2 | **-5.32%** | -5.33% | 0/24 | -11.06% | -7.13% |
| down | 24 | 12 | -21.6% | 38% | carry_all+tp2 | **-7.00%** | -6.47% | 0/24 | -14.76% | -9.14% |
| drift | 30 | 23 | -0.5% | 22% | liquidate | **-1.91%** | -1.90% | 2/30 | -5.52% | -2.93% |
| drift | 30 | 23 | -0.5% | 22% | liquidate+gate:buy+tp2 | **-1.14%** | -1.21% | 7/30 | -4.18% | -2.33% |
| drift | 30 | 23 | -0.5% | 22% | carry_all+gate:buy+tp2 | **-0.60%** | -0.04% | 14/30 | -7.02% | -3.23% |
| drift | 30 | 23 | -0.5% | 22% | carry_all+tp2 | **-0.47%** | +0.12% | 15/30 | -6.04% | -3.67% |
| sideways | 21 | 16 | -0.9% | 20% | liquidate | **-1.16%** | -1.11% | 1/21 | -3.52% | -2.43% |
| sideways | 21 | 16 | -0.9% | 20% | liquidate+gate:buy+tp2 | **-0.67%** | -0.45% | 7/21 | -3.42% | -2.11% |
| sideways | 21 | 16 | -0.9% | 20% | carry_all+gate:buy+tp2 | **-0.43%** | -0.18% | 9/21 | -3.10% | -2.98% |
| sideways | 21 | 16 | -0.9% | 20% | carry_all+tp2 | **-0.56%** | -0.26% | 9/21 | -5.62% | -3.58% |
| up | 33 | 16 | +25.4% | 10% | liquidate | **+0.16%** | +0.16% | 18/33 | -5.08% | -1.60% |
| up | 33 | 16 | +25.4% | 10% | liquidate+gate:buy+tp2 | **+0.14%** | +0.22% | 20/33 | -5.54% | -1.55% |
| up | 33 | 16 | +25.4% | 10% | carry_all+gate:buy+tp2 | **+1.26%** | +1.09% | 32/33 | -0.07% | -1.77% |
| up | 33 | 16 | +25.4% | 10% | carry_all+tp2 | **+1.91%** | +1.85% | 33/33 | +0.20% | -1.87% |

Paired difference vs `liquidate` (same block):

| Label | Mode | Mean Δ return | Blocks better | Blocks worse |
|---|---|---|---|---|
| down | liquidate+gate:buy+tp2 | +1.91 pp | 20 | 4 |
| down | carry_all+gate:buy+tp2 | -0.65 pp | 9 | 15 |
| down | carry_all+tp2 | -2.34 pp | 6 | 18 |
| drift | liquidate+gate:buy+tp2 | +0.77 pp | 23 | 6 |
| drift | carry_all+gate:buy+tp2 | +1.31 pp | 24 | 6 |
| drift | carry_all+tp2 | +1.44 pp | 26 | 4 |
| sideways | liquidate+gate:buy+tp2 | +0.49 pp | 14 | 7 |
| sideways | carry_all+gate:buy+tp2 | +0.73 pp | 16 | 5 |
| sideways | carry_all+tp2 | +0.60 pp | 16 | 5 |
| up | liquidate+gate:buy+tp2 | -0.02 pp | 12 | 20 |
| up | carry_all+gate:buy+tp2 | +1.10 pp | 22 | 10 |
| up | carry_all+tp2 | +1.75 pp | 32 | 1 |

All blocks:

| Mode | Mean return | Median | Profitable | Worst | Best |
|---|---|---|---|---|---|
| liquidate | **-1.74%** | -1.19% | 21/108 | -9.73% | +2.68% |
| liquidate+gate:buy+tp2 | **-1.02%** | -0.68% | 34/108 | -8.10% | +2.50% |
| carry_all+gate:buy+tp2 | **-1.05%** | +0.10% | 55/108 | -11.06% | +3.56% |
| carry_all+tp2 | **-1.21%** | +0.28% | 57/108 | -14.76% | +4.25% |

Per date block (mean over the 3 symbols):

| Block | Start | Labels (BNB/BTC/ETH) | Avg price Δ | liquidate | liquidate+gate:buy+tp2 | carry_all+gate:buy+tp2 | carry_all+tp2 |
|---|---|---|---|---|---|---|---|
| 00 | 2021-12-22 | down/down/down | -23.3% | -4.73% | -2.76% | -6.85% | -7.22% |
| 01 | 2022-01-21 | drift/sideways/drift | -4.6% | -2.58% | -1.10% | -0.15% | -0.67% |
| 02 | 2022-02-20 | drift/drift/up | +10.0% | -2.41% | +0.58% | +1.72% | +2.25% |
| 03 | 2022-03-22 | drift/sideways/sideways | +1.1% | -0.22% | -0.48% | -0.56% | +0.01% |
| 04 | 2022-04-21 | down/down/down | -31.1% | -4.20% | -2.54% | -6.88% | -11.70% |
| 05 | 2022-05-21 | down/down/down | -36.6% | -6.18% | -4.23% | -9.39% | -11.05% |
| 06 | 2022-06-20 | up/up/up | +29.8% | +0.00% | +0.55% | +2.49% | +3.27% |
| 07 | 2022-07-20 | drift/drift/up | +7.0% | -1.72% | -1.52% | +1.69% | +1.91% |
| 08 | 2022-08-19 | drift/down/down | -12.3% | -3.67% | -2.49% | -1.85% | -1.38% |
| 09 | 2022-09-18 | sideways/sideways/drift | -4.1% | -1.18% | +0.36% | +0.98% | +1.04% |
| 10 | 2022-10-18 | sideways/down/drift | -9.1% | -1.97% | -2.29% | -3.58% | -4.22% |
| 11 | 2022-11-17 | down/sideways/sideways | -5.5% | -3.43% | -1.76% | -2.64% | -3.14% |
| 12 | 2022-12-17 | up/up/up | +31.3% | +0.54% | +0.15% | +0.27% | +0.97% |
| 13 | 2023-01-16 | sideways/drift/sideways | -0.2% | -0.28% | -0.06% | +0.15% | -0.03% |
| 14 | 2023-02-15 | up/up/drift | +12.4% | -2.90% | -2.09% | +1.02% | +1.68% |
| 15 | 2023-03-17 | sideways/up/up | +13.9% | +0.49% | +0.24% | +1.07% | +1.31% |
| 16 | 2023-04-16 | drift/down/down | -10.2% | -2.36% | -2.35% | -1.77% | -1.32% |
| 17 | 2023-05-16 | down/drift/drift | -13.6% | -5.10% | -1.26% | -3.24% | -4.45% |
| 18 | 2023-06-15 | drift/up/up | +15.0% | -0.49% | +0.52% | +1.01% | +0.68% |
| 19 | 2023-07-15 | drift/sideways/drift | -3.5% | -0.42% | -0.41% | -0.28% | -0.05% |
| 20 | 2023-08-14 | down/down/down | -13.0% | -3.98% | -1.21% | -1.40% | -4.72% |
| 21 | 2023-09-13 | sideways/drift/sideways | -0.8% | -1.20% | -0.85% | -0.75% | -0.69% |
| 22 | 2023-10-13 | up/up/up | +31.1% | +0.98% | +0.84% | +0.84% | +1.38% |
| 23 | 2023-11-12 | sideways/up/drift | +7.0% | -0.52% | -0.52% | +0.81% | +1.32% |
| 24 | 2023-12-12 | up/up/up | +16.5% | +0.57% | +0.93% | +1.70% | +2.09% |
| 25 | 2024-01-11 | drift/drift/sideways | +2.3% | -1.08% | -1.27% | +0.33% | +0.37% |
| 26 | 2024-02-10 | up/up/up | +52.9% | +0.72% | +0.78% | +1.51% | +2.74% |
| 27 | 2024-03-11 | up/sideways/drift | +0.7% | -1.78% | -1.77% | -0.29% | +0.34% |
| 28 | 2024-04-10 | sideways/drift/down | -7.2% | -2.37% | -1.72% | -3.62% | -3.49% |
| 29 | 2024-05-10 | up/drift/up | +14.8% | +0.07% | -0.16% | +0.39% | +0.69% |
| 30 | 2024-06-09 | down/down/down | -19.5% | -4.03% | -4.53% | -5.29% | -6.15% |
| 31 | 2024-07-09 | drift/sideways/down | -9.2% | -5.42% | -2.02% | -4.51% | -5.97% |
| 32 | 2024-08-08 | sideways/drift/drift | -3.9% | -2.15% | -2.51% | -4.04% | -3.85% |
| 33 | 2024-09-07 | up/up/drift | +14.1% | -0.23% | -0.16% | +0.37% | +0.80% |
| 34 | 2024-10-07 | sideways/up/drift | +7.4% | -1.01% | -0.70% | +0.91% | +0.52% |
| 35 | 2024-11-06 | up/up/up | +35.6% | +1.48% | +1.19% | +2.10% | +3.09% |
