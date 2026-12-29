# R1 – Daily indicators, Kaufman ER and 3-state regime machine: requirements

Section R1 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: not started (spec only). Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`.

1. The module SHALL compute, per UTC day d on hourly bars, at the close of the 23:00 UTC bar: SMA120d of daily closes, ER14d (manual §2.1 item 4), D_ATR_1d = (Close − VWAP7d) / ATR1d (Wilder 14), D_ATR_1w (VWAP28d, ATR1w), Mayer μ (0.50 if Close > 1.50 × SMA120d, else 1.00), Donchian H20 / L20 over days d−20 … d−1.
2. ER14d SHALL equal |C_d − C_{d−14}| / Σ_{j=0..13} |C_{d−j} − C_{d−j−1}|, in [0, 1]; 0 when the denominator is 0.
3. The controller SHALL implement exactly the transition table of manual §2.2 with priority BEAR_CASH_OUT > DEFENSIVE_FREEZE > SIDEWAYS_HARVEST:
   - any → BEAR_CASH_OUT: C_d < 0.92 × SMA120d and D_ATR_1w < −1.20 on 2 consecutive daily closes;
   - WAIT → SIDEWAYS_HARVEST (new ACTIVE cycle): (C_d ≥ SMA120d or D_ATR_1w ≥ −0.80) and ER14d ≤ 0.30 and −2.0 ≤ D_ATR_1d ≤ 0;
   - SIDEWAYS_HARVEST → DEFENSIVE_FREEZE: ER14d > 0.45 or D_ATR_1d < −2.20, bear rule false;
   - DEFENSIVE_FREEZE → SIDEWAYS_HARVEST: ER14d ≤ 0.35 and D_ATR_1d ≥ −1.80, bear rule false.
4. Neutral band 0.30 < ER14d ≤ 0.45: WAIT stays WAIT; ACTIVE SIDEWAYS_HARVEST stays and keeps quoting.
5. Decisions made at the 23:00 UTC close SHALL be queued and executed at the 00:00 UTC open of day d+1; no other hour changes the regime.
6. Days with missing hourly bars (Binance outage gaps) SHALL be handled by a documented rule (design), identical in all runs.
7. Indicators SHALL be NaN until warmed up (≥ 120 complete days); no regime action before that.

Common rules (all sections):
- Backtest only, spot plus an isolated simulated futures pod; no exchange calls from the dev Mac.
- Zero parameter sweeps: every constant is fixed by `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`. A change needs a user decision recorded in the README before code.
- No hold-out CSV is opened before R5: `*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, and rows with `Time >= 2025-12-15` in any calibration file. Loaders refuse these names (test).
- Harvester v2.0 / v2.1, Pyramid and Barbell results and config hashes stay unchanged.
- All signals are computed at bar close and executed at the next open (no look-ahead, test).
