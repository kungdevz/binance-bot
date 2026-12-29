# pyramid-v1-no-hedge variant B: calibration study 3 (manual-aligned)

Selection set: Tier-1 validation and the stitched walk-forward OOS are calibration results, not live estimates. Only the single-shot hold-out (final 20%) is unbiased; it is not run by this tool.

Splits: in-sample 2021-11-22 → 2024-12-09, validation 2024-12-16 → 2025-12-15, hold-out 2025-12-22 → 2026-12-22. Walk-forward on 2021-11-22 → 2025-12-15: 21 windows. Settings: 216 per coin (W × k × K × c × ADX lock).

## Decision per coin

| coin | GO | Tier-1 config | OOS auto-rejects | WFE ≥ 50% | stability ±15% | regime 40/20/20 | 1.5× cost |
|---|---|---|---|---|---|---|---|
| BTCUSDT | NO-GO | none | BTCUSDT: profit factor 1.28 < 1.5 | 33% FAIL | FAIL | pass | FAIL |
| ETHUSDT | NO-GO | none | ETHUSDT: equity MDD 53.4% > 30% | -2% FAIL | FAIL | pass | FAIL |
| BNBUSDT | NO-GO | none | BNBUSDT: DDR 3.97 > 3.5 | 26% FAIL | pass | pass | FAIL |

Hold-out: NOT run (no coin passed every gate).

## Run checks

runs 14391 (expected 14391), errors 0, max |cashflow_gap| 5.12e-12 USDT, warm-up bars scored 0 → PASS

## Walk-forward (stitched OOS of the per-window picks)

| coin | return | CAGR | eqMDD | DDR | PF | fee drag | wk yield | % pos wk | Sharpe (W / −15% / +15%) | flat windows | hold X return / eqMDD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 84.0% | 21.7% | 29.7% | 1.77 | 1.28 | 13% | 0.109% | 31% | 0.90 / 0.72 / 0.90 | 4/21 | 72.7% / 31.8% |
| ETHUSDT | -5.3% | -1.7% | 53.4% | 2.72 | 1.89 | 9% | 0.254% | 26% | 0.12 / 0.25 / 0.19 | 8/21 | 31.8% / 37.4% |
| BNBUSDT | 63.6% | 17.2% | 27.0% | 3.97 | 1.77 | 11% | 0.158% | 28% | 0.70 / 0.73 / 0.67 | 6/21 | 53.5% / 31.4% |

| coin | regime weeks (sideways / bull / bear) | WFE | IS ann. / OOS ann. |
|---|---|---|---|
| BTCUSDT | 44% / 30% / 27% (179 wk) | 33% | 66.3% / 21.7% |
| ETHUSDT | 47% / 25% / 28% (179 wk) | -2% | 78.9% / -1.7% |
| BNBUSDT | 50% / 26% / 23% (179 wk) | 26% | 67.3% / 17.2% |

## Tier 1 (60% in-sample → 20% validation)

| coin | best per W on IS | final (validation) | validation return / eqMDD / PF | 1.5× cost PF / wk yield |
|---|---|---|---|---|
| BTCUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
| ETHUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
| BNBUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
