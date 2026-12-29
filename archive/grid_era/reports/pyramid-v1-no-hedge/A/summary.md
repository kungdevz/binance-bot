# pyramid-v1-no-hedge variant A: calibration study 3 (manual-aligned)

Selection set: Tier-1 validation and the stitched walk-forward OOS are calibration results, not live estimates. Only the single-shot hold-out (final 20%) is unbiased; it is not run by this tool.

Splits: in-sample 2021-11-22 → 2024-12-09, validation 2024-12-16 → 2025-12-15, hold-out 2025-12-22 → 2026-12-22. Walk-forward on 2021-11-22 → 2025-12-15: 21 windows. Settings: 216 per coin (W × k × K × c × ADX lock).

## Decision per coin

| coin | GO | Tier-1 config | OOS auto-rejects | WFE ≥ 50% | stability ±15% | regime 40/20/20 | 1.5× cost |
|---|---|---|---|---|---|---|---|
| BTCUSDT | NO-GO | none | BTCUSDT: profit factor 1.27 < 1.5 | 56% pass | pass | pass | FAIL |
| ETHUSDT | NO-GO | none | ETHUSDT: equity MDD 49.1% > 30% | -10% FAIL | FAIL | pass | FAIL |
| BNBUSDT | NO-GO | none | BNBUSDT: equity MDD 30.6% > 30% | 20% FAIL | FAIL | pass | FAIL |

Hold-out: NOT run (no coin passed every gate).

## Run checks

runs 14391 (expected 14391), errors 0, max |cashflow_gap| 4.21e-12 USDT, warm-up bars scored 0 → PASS

## Walk-forward (stitched OOS of the per-window picks)

| coin | return | CAGR | eqMDD | DDR | PF | fee drag | wk yield | % pos wk | Sharpe (W / −15% / +15%) | flat windows | hold X return / eqMDD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 134.5% | 31.6% | 25.8% | 1.59 | 1.27 | 14% | 0.091% | 27% | 1.31 / 1.12 / 1.36 | 4/21 | 72.7% / 31.8% |
| ETHUSDT | -17.1% | -5.9% | 49.1% | 2.37 | 1.54 | 9% | 0.136% | 26% | -0.08 / 0.03 / -0.02 | 8/21 | 31.8% / 37.4% |
| BNBUSDT | 42.9% | 12.2% | 30.6% | 2.24 | 1.65 | 11% | 0.120% | 31% | 0.58 / 0.72 / 0.51 | 6/21 | 53.5% / 31.4% |

| coin | regime weeks (sideways / bull / bear) | WFE | IS ann. / OOS ann. |
|---|---|---|---|
| BTCUSDT | 44% / 30% / 27% (179 wk) | 56% | 56.7% / 31.6% |
| ETHUSDT | 47% / 25% / 28% (179 wk) | -10% | 58.8% / -5.9% |
| BNBUSDT | 50% / 26% / 23% (179 wk) | 20% | 59.7% / 12.2% |

## Tier 1 (60% in-sample → 20% validation)

| coin | best per W on IS | final (validation) | validation return / eqMDD / PF | 1.5× cost PF / wk yield |
|---|---|---|---|---|
| BTCUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
| ETHUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
| BNBUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
