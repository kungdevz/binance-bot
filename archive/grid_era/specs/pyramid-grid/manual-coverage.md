# Manual coverage: R1–R12 against `docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md`

Audit of 2026-12-24 (before calibration study 2 was read). Status: **Done** = implemented and tested; **Reported** = computed and shown, not a gate; **Deviation** = implemented differently on purpose; **Gap** = in the manual, not (or only partly) implemented.

## Category 1: asset screening (R9, R11)
| Manual item | Status | Where |
|---|---|---|
| Annualized volatility ≥ 20% (daily returns × √365) | Done, reported | `metrics.screening`, report tables |
| Market cap ≥ 70–100 M USD | Deviation | not in exchange data; coins are BTC, ETH, BNB (R9 design) |
| 24h quote volume | Reported | `screening` |
| Listing age ≥ 3 years | Done, reported | listing dates fixed in `metrics.LISTING`; hold-out starts 2017–2018 are below 3 years and are reported as such |
| Base only when D_ATR ≤ 0 | Done | `state_machine.base_ok`, S0 (R8) |

## Category 2: indicators (R3)
| Manual item | Status | Where |
|---|---|---|
| Rolling VWAP from quote volume; typical-price fallback | Done | `indicators.vwap`, tests |
| Wilder ATR (14-bar seed), ATR_1d, ATR_4h, √7 weekly projection, NATR_w with VWAP_168 | Done | `indicators.py` |
| +DM/−DM, smoothing, +DI/−DI over ATR_4h, DX, ADX; locks only at ADX ≥ 25 | Done | `indicators.py`, `state_machine.py` |
| D_ATR = (C − VWAP_168) / ATR_1d | Done | `indicators.compute_indicators` |
| Zones (equilibrium, advantageous −2.2…0, shock 2.5) | Done / Deviation | shock 2.5 drives locks; the −2.2 lower edge of the entry zone is not used (S0 uses D_ATR ≤ 0 as in the state table) |

## Category 3: grid parameters (R4)
All formulas (R, T, D, M with fee floor, N_buy/N_sell, Base_Qty and pyramid sizes, MIN_NOTIONAL widening, floor to stepSize, tickSize) are **Done**, with manual Case 2 as a test (layer 5 differs 121.49 vs 121.54: manual rounding, recorded in R4 design). The exponential-martingale variant is optional in the manual and **not implemented**. `c` (0.65) is fixed, not tuned (see Gap 5).

## Category 4: recursive triggers (R6)
Trailing S/B triggers and the §4 symmetry example (2551.02 / 2450 / 2401 / 2500): **Done**, tested.

## Category 5: state machine (R7, R8)
| Manual item | Status |
|---|---|
| S0 base build, maker tranches, no strong bear | Done (10% tranches, 14-day timeout, wallet excluded from the target) |
| S1 active grid, wallet sweep of net spread profit | Done (positive realized goes to the wallet, never reinvested) |
| S2/S3 locks, hysteresis 25 / 22 or 2 falling bars, shock priority | Done |
| Skipped queues and bulk execution after unlock with 3-term slippage | Done |
| S4 above T: no forced sell, recenter | Done |
| S4 below D: sub-grid on wallet USDT | Done |
| S4 below D: partial perpetual futures short hedge | **Not implemented** (out of scope in the README; current engine has its own hedge) |

## Category 6: worked cases
Case 1 (→ STATE 2) and Case 2 and the §4 symmetry example are tests (R3, R4, R6, R7): **Done**.

## Category 7: execution friction (R5)
Maker/taker 0.1%, penetration δ 0.03% (manual range 0.03–0.05%), buy fee in coin, 3-term slippage with ATR_1m = ATR_1h/√60, base tranches pay the spread, gap fill at the next open with taker fee: **Done**. BNB discount unmodeled, as the manual says.

## Category 8: validation and metrics (R9, R10, R11)
| Manual item | Status | Note |
|---|---|---|
| No random shuffle; 100-day warm-up; 7-day embargo with portfolio reset | Done | `validation.run_window` |
| Rolling walk-forward 6 → 2 months, step 2 | Done | 27 windows |
| Crash stress set May–Dec 2022 | Done, reported | every setting |
| Initial 3-way split 60 / 20 / 20 (train k, c, K, ADX; validation picks W; final 20% once) | **Deviation, not documented until now** | replaced by walk-forward on the calibration data plus a separate hold-out (2017-08 → 2021-11, the older period, not the final 20%). Reason: data availability and a hold-out no earlier study touched (R2). Record it as a decision. |
| Require WFE ≥ 50–60% | **Gap** | WFE is computed and reported; it is not part of the go / no-go (many windows give n/a or negative WFE) |
| Regime coverage of OOS: 40–50% sideways, 20–25% bull, 20–25% bear weeks | **Gap** | `metrics.regime_mix` splits trend weeks by ADX rising / falling, not by direction (+DI vs −DI or price change), and no check against the 40–50 / 20–25 / 20–25 thresholds is made |
| Calibrate k, c, K and ADX thresholds in-sample | **Deviation** | k, K, W are tuned; c, ADX lock/unlock, shock, fee floor, δ fixed at manual defaults (R11 requirement 2) |
| 8.2 metrics (all 18 rows) | Done | `metrics.compute_metrics`; the "Stability ±15%" row is a continuous score, not a pass/fail on ±15% Sharpe change |
| 8.2 target benchmarks (PF ≥ 1.8, Sharpe ≥ 1.5, ...) | Reported | only the rubric auto-rejects gate |
| 8.3 rubric 35 / 30 / 20 / 15, auto-rejects (eq MDD > 30%, DDR > 3.5, PF < 1.5, fee drag > 30%), ≤ 3 negative weeks | Done in study 1 | study 2 drops the DDR auto-reject (user-approved, evidence in `precheck.md`) |
| 1.5× cost stress (PF > 1.5, positive weekly cash flow) | Done | `validation.cost_pass`, in the go rule |

## Category 9: research references
Background only; nothing to implement. The paper claims (60–70% IRR, DDR 5.72× unfiltered) were not reproduced; our DDR figures (median 7.1 on calibrated runs) are in the same range as the cited unfiltered DDR.

## Gaps to decide
1. **WFE gate** (manual: require ≥ 50–60%). Currently reported only.
2. **Regime coverage check** by direction with the 40–50 / 20–25 / 20–25 thresholds. Currently ADX-based and unchecked.
3. **60 / 20 / 20 screening**: record the walk-forward + hold-out design as the chosen replacement, or add the split.
4. **Stability pass/fail** (Sharpe change ≤ ±15%) next to the continuous score.
5. **c and ADX thresholds** are not calibrated (manual says to).
6. Optional: perpetual short hedge below D; exponential martingale; −2.2 entry-zone edge.
