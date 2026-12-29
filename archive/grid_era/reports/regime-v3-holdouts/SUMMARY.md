# Regime v3.0 one-shot hold-out SUMMARY (R5)

Plan commit `a2f7df35ee5bc7fc6254506c5d826dcf52d4fa91` · run-set hash `0430f3f0327d918e2ae0be05849a9cdd260c74626d297fcccb71b6105c3f0c8d` · run at 2026-12-29T13:52:30+00:00 UTC · errors: 0 · forced rerun: True.

**Line verdict: NO-GO** (line GO = cohorts 1, 2 and 3 all GO; the D5 row never counts). Cohorts GO: 0/3.

| Cohort | Verdict | Coins GO | Rule |
|---|---|---|---|
| c1 | **NO-GO** | 1/3 | all 3 coins GO and the equal-weight rollup passes the five hard gates |
| c2 | **NO-GO** | 0/3 | all 3 coins GO and the equal-weight rollup passes the five hard gates |
| c3 | **NO-GO** | 0/8 | all 8 coins GO |
| d5 | **INFO** | 0/3 | information only (no decision power) |

## Cohort 1: 2017-08 to 2021-11 temporal hold-out (BTC, ETH, BNB; alpha off, BNB tick 0.0001)

| Coin | Core MDD | Combined MDD | I_op min / end | Yield 3.5% Earn | Yield 0% Earn | 1.5x yield (3.5%) | Positive months | WAIT / HARVEST / FREEZE / BEAR | Unlocks | Bear cash-outs | Alpha trades / +3R sweeps | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 21.5% | 21.5% | 0.776 / 0.869 | 4.87% | 3.65% | 4.67% | 100% | 25% / 61% / 13% / 1% | 17 | 3 | 0 / 0 | NO-GO (fails G2_integrity, G3_yield, G5_stress) |
| ETH | 14.0% | 14.0% | 0.864 / 1.043 | 7.16% | 4.95% | 7.27% | 100% | 23% / 58% / 18% / 1% | 14 | 1 | 0 / 0 | GO (all pass) |
| BNB | 16.5% | 16.5% | 0.770 / 1.062 | 11.94% | 9.92% | 12.08% | 100% | 30% / 59% / 9% / 1% | 18 | 2 | 0 / 0 | NO-GO (fails G2_integrity) |

| Coin | 1.5x core MDD | Scored span | Hours | Estimated funding rows | max book gap | max coin gap | recon gap |
|---|---|---|---|---|---|---|---|
| BTC | 21.9% | 2017-12-17 00:00:00 → 2021-11-21 23:00:00 | 34343 | 0 | 7.28e-12 | 1.65e-15 | 1.82e-12 |
| ETH | 14.0% | 2017-12-17 00:00:00 → 2021-11-21 23:00:00 | 34343 | 0 | 5.46e-12 | 5.09e-14 | 1.82e-12 |
| BNB | 16.4% | 2018-03-12 00:00:00 → 2021-11-21 23:00:00 | 32337 | 0 | 1.64e-11 | 3.49e-12 | 1.27e-11 |

Equal-weight BTC+ETH+BNB rollup (shared hours 2018-03-12 00:00:00 → 2021-11-21 23:00:00, 32337 h): core MDD 11.2%, combined MDD 11.2%, I_op min / end 0.850 / 0.991, yield 7.42% (0% Earn 5.59%), 1.5x yield 7.44%, 1.5x MDD 10.9%, positive months 100%, alpha trades / sweeps 0 / 0: fails G2_integrity.

Cohort verdict: **NO-GO**; coins GO: 1/3 (ETH).

## Cohort 2: 2025-12-22 to 2026-12-22 (BTC, ETH, BNB; perp + funding, alpha on)

| Coin | Core MDD | Combined MDD | I_op min / end | Yield 3.5% Earn | Yield 0% Earn | 1.5x yield (3.5%) | Positive months | WAIT / HARVEST / FREEZE / BEAR | Unlocks | Bear cash-outs | Alpha trades / +3R sweeps | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 4.5% | 4.5% | 0.945 / 0.949 | 3.83% | 2.74% | 3.76% | 100% | 40% / 50% / 5% / 6% | 8 | 3 | 0 / 0 | NO-GO (fails G2_integrity, G3_yield, G5_stress) |
| ETH | 14.0% | 14.0% | 0.821 / 0.827 | 4.80% | 3.78% | 4.69% | 100% | 32% / 51% / 13% / 3% | 3 | 3 | 0 / 0 | NO-GO (fails G2_integrity, G3_yield, G5_stress) |
| BNB | 10.3% | 10.3% | 0.883 / 0.903 | 3.36% | 2.35% | 3.34% | 100% | 36% / 51% / 7% / 6% | 4 | 2 | 0 / 0 | NO-GO (fails G2_integrity, G3_yield, G5_stress) |

| Coin | 1.5x core MDD | Scored span | Hours | Estimated funding rows | max book gap | max coin gap | recon gap |
|---|---|---|---|---|---|---|---|
| BTC | 4.6% | 2025-12-22 00:00:00 → 2026-12-21 23:00:00 | 8760 | 63 | 5.46e-12 | 8.33e-17 | 1.82e-12 |
| ETH | 14.4% | 2025-12-22 00:00:00 → 2026-12-21 23:00:00 | 8760 | 63 | 1.82e-12 | 2.66e-15 | 1.82e-12 |
| BNB | 10.4% | 2025-12-22 00:00:00 → 2026-12-21 23:00:00 | 8760 | 63 | 5.46e-12 | 9.99e-15 | 1.82e-12 |

Equal-weight BTC+ETH+BNB rollup (shared hours 2025-12-22 00:00:00 → 2026-12-21 23:00:00, 8760 h): core MDD 8.0%, combined MDD 7.9%, I_op min / end 0.888 / 0.893, yield 4.00% (0% Earn 2.95%), 1.5x yield 3.93%, 1.5x MDD 8.2%, positive months 100%, alpha trades / sweeps 0 / 0: fails G2_integrity, G3_yield, G5_stress.

Cohort verdict: **NO-GO**; coins GO: 0/3 (none).

## Cohort 3: unseen Tier B (8 coins; alpha off)

| Coin | Core MDD | Combined MDD | I_op min / end | Yield 3.5% Earn | Yield 0% Earn | 1.5x yield (3.5%) | Positive months | WAIT / HARVEST / FREEZE / BEAR | Unlocks | Bear cash-outs | Alpha trades / +3R sweeps | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SOL | 49.2% | 49.2% | 0.485 / 0.618 | 5.17% | 4.28% | 5.04% | 100% | 20% / 63% / 17% / 1% | 28 | 5 | 0 / 0 | NO-GO (fails G1_mdd, G2_integrity, G3_yield, G5_stress) |
| XRP | 20.2% | 20.2% | 0.799 / 0.868 | 11.29% | 9.53% | 10.89% | 100% | 23% / 62% / 15% / 0% | 44 | 1 | 0 / 0 | NO-GO (fails G2_integrity) |
| LINK | 32.4% | 32.4% | 0.670 / 0.870 | 5.53% | 4.33% | 5.48% | 100% | 5% / 73% / 21% / 0% | 8 | 1 | 0 / 0 | NO-GO (fails G1_mdd, G2_integrity, G3_yield, G5_stress) |
| UNI | 39.2% | 39.2% | 0.473 / 0.616 | 3.59% | 2.74% | 3.49% | 100% | 14% / 69% / 17% / 1% | 20 | 3 | 0 / 0 | NO-GO (fails G1_mdd, G2_integrity, G3_yield, G5_stress) |
| AVAX | 34.8% | 34.8% | 0.512 / 0.518 | 4.63% | 3.82% | 4.70% | 100% | 12% / 66% / 21% / 1% | 15 | 4 | 0 / 0 | NO-GO (fails G1_mdd, G2_integrity, G3_yield, G5_stress) |
| NEAR | 29.4% | 29.4% | 0.664 / 0.805 | 8.19% | 6.62% | 7.95% | 100% | 9% / 67% / 24% / 0% | 11 | 2 | 0 / 0 | NO-GO (fails G1_mdd, G2_integrity, G5_stress) |
| AAVE | 33.3% | 33.3% | 0.660 / 0.828 | 10.78% | 9.04% | 10.46% | 100% | 17% / 64% / 19% / 0% | 31 | 2 | 0 / 0 | NO-GO (fails G1_mdd, G2_integrity, G5_stress) |
| SUI | 28.0% | 28.0% | 0.616 / 0.624 | 12.81% | 11.08% | 12.46% | 100% | 22% / 61% / 16% / 1% | 20 | 3 | 0 / 0 | NO-GO (fails G1_mdd, G2_integrity, G5_stress) |

| Coin | 1.5x core MDD | Scored span | Hours | Estimated funding rows | max book gap | max coin gap | recon gap |
|---|---|---|---|---|---|---|---|
| SOL | 49.3% | 2021-12-13 00:00:00 → 2026-12-21 23:00:00 | 44039 | 0 | 7.28e-12 | 9.66e-13 | 1.82e-12 |
| XRP | 20.4% | 2021-12-13 00:00:00 → 2026-12-21 23:00:00 | 44039 | 0 | 2.18e-11 | 1.21e-10 | 1.46e-11 |
| LINK | 32.4% | 2021-12-13 00:00:00 → 2026-12-21 23:00:00 | 44039 | 0 | 1.09e-11 | 1.28e-12 | 7.28e-12 |
| UNI | 40.4% | 2021-12-13 00:00:00 → 2026-12-21 23:00:00 | 44039 | 0 | 4.55e-12 | 4.21e-12 | 2.05e-12 |
| AVAX | 34.5% | 2021-12-13 00:00:00 → 2026-12-21 23:00:00 | 44039 | 0 | 1.09e-11 | 9.95e-13 | 1.09e-11 |
| NEAR | 29.7% | 2021-12-13 00:00:00 → 2026-12-21 23:00:00 | 44039 | 0 | 7.28e-12 | 4.75e-12 | 5.46e-12 |
| AAVE | 33.4% | 2021-12-13 00:00:00 → 2026-12-21 23:00:00 | 44039 | 0 | 1.09e-11 | 9.69e-13 | 9.09e-12 |
| SUI | 28.1% | 2023-09-01 00:00:00 → 2026-12-21 23:00:00 | 28992 | 0 | 1.64e-11 | 3.66e-11 | 7.28e-12 |

Cohort verdict: **NO-GO**; coins GO: 0/8 (none).

## D5 reference: seen 2021-11-22 to 2025-12-15 (BTC, ETH, BNB; perp + funding, alpha on; information only)

| Coin | Core MDD | Combined MDD | I_op min / end | Yield 3.5% Earn | Yield 0% Earn | 1.5x yield (3.5%) | Positive months | WAIT / HARVEST / FREEZE / BEAR | Unlocks | Bear cash-outs | Alpha trades / +3R sweeps | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 24.6% | 24.5% | 0.731 / 0.873 | 3.89% | 2.92% | 3.85% | 100% | 37% / 54% / 8% / 0% | 36 | 3 | 0 / 0 | NO-GO (fails G2_integrity, G3_yield, G5_stress) |
| ETH | 28.6% | 28.6% | 0.680 / 0.968 | 6.34% | 5.17% | 8.01% | 100% | 26% / 62% / 12% / 0% | 35 | 3 | 0 / 0 | NO-GO (fails G1_mdd, G2_integrity, G3_yield) |
| BNB | 15.7% | 15.7% | 0.844 / 0.944 | 5.16% | 3.97% | 4.91% | 100% | 34% / 57% / 9% / 0% | 35 | 4 | 0 / 0 | NO-GO (fails G2_integrity, G3_yield, G5_stress) |

| Coin | 1.5x core MDD | Scored span | Hours | Estimated funding rows | max book gap | max coin gap | recon gap |
|---|---|---|---|---|---|---|---|
| BTC | 24.8% | 2021-12-13 00:00:00 → 2025-12-14 23:00:00 | 35111 | 0 | 1.09e-11 | 2.15e-15 | 3.64e-12 |
| ETH | 24.9% | 2021-12-13 00:00:00 → 2025-12-14 23:00:00 | 35111 | 0 | 1.09e-11 | 4.17e-14 | 3.64e-12 |
| BNB | 15.8% | 2021-12-13 00:00:00 → 2025-12-14 23:00:00 | 35111 | 0 | 1.09e-11 | 2.13e-13 | 5.46e-12 |

Equal-weight BTC+ETH+BNB rollup (shared hours 2021-12-13 00:00:00 → 2025-12-14 23:00:00, 35111 h): core MDD 19.0%, combined MDD 18.9%, I_op min / end 0.780 / 0.928, yield 5.13% (0% Earn 4.02%), 1.5x yield 5.59%, 1.5x MDD 19.6%, positive months 100%, alpha trades / sweeps 0 / 0: fails G2_integrity, G3_yield.

Cohort verdict: **INFO**; coins GO: 0/3 (none).

