# pyramid-v1-no-hedge variant S3: calibration study 3 (manual-aligned)

Selection set: Tier-1 validation and the stitched walk-forward OOS are calibration results, not live estimates. Only the single-shot hold-out (final 20%) is unbiased; it is not run by this tool.

Splits: in-sample 2021-11-22 → 2024-12-09, validation 2024-12-16 → 2025-12-15, hold-out 2025-12-22 → 2026-12-22. Walk-forward on 2021-11-22 → 2025-12-15: 21 windows. Settings: 216 per coin (W × k × K × c × ADX lock).

## Decision per coin

| coin | GO | Tier-1 config | OOS auto-rejects | WFE ≥ 50% | stability ±15% | regime 40/20/20 | 1.5× cost |
|---|---|---|---|---|---|---|---|
| BTCUSDT | NO-GO | none | BTCUSDT: profit factor 1.31 < 1.5 | 43% FAIL | FAIL | pass | FAIL |
| ETHUSDT | NO-GO | none | ETHUSDT: equity MDD 45.9% > 30% | -0% FAIL | FAIL | pass | FAIL |
| BNBUSDT | NO-GO | none | BNBUSDT: equity MDD 30.1% > 30%; BNBUSDT: profit factor 0.72 < 1.5 | -2% FAIL | FAIL | pass | FAIL |

Hold-out: NOT run (no coin passed every gate).

## Run checks

runs 14388 (expected 14388), errors 0, max |cashflow_gap| 4.21e-12 USDT, warm-up bars scored 0 → PASS

## Walk-forward (stitched OOS of the per-window picks)

| coin | return | CAGR | eqMDD | DDR | PF | fee drag | wk yield | % pos wk | Sharpe (W / −15% / +15%) | flat windows | hold X return / eqMDD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 97.7% | 24.5% | 23.4% | 2.12 | 1.31 | 12% | 0.092% | 31% | 1.13 / 0.92 / 1.15 | 4/21 | 72.7% / 31.8% |
| ETHUSDT | -0.6% | -0.2% | 45.9% | 3.24 | 1.90 | 9% | 0.186% | 24% | 0.13 / 0.16 / 0.21 | 8/21 | 31.8% / 37.4% |
| BNBUSDT | -3.9% | -1.3% | 30.1% | 1.75 | 0.72 | 13% | -0.068% | 22% | 0.08 / 0.18 / 0.07 | 7/21 | 53.5% / 31.4% |

| coin | regime weeks (sideways / bull / bear) | WFE | IS ann. / OOS ann. |
|---|---|---|---|
| BTCUSDT | 44% / 30% / 27% (179 wk) | 43% | 56.8% / 24.6% |
| ETHUSDT | 47% / 25% / 28% (179 wk) | -0% | 42.3% / -0.2% |
| BNBUSDT | 50% / 26% / 23% (179 wk) | -2% | 54.1% / -1.3% |

## Tier 1 (60% in-sample → 20% validation)

| coin | best per W on IS | final (validation) | validation return / eqMDD / PF | 1.5× cost PF / wk yield |
|---|---|---|---|---|
| BTCUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
| ETHUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
| BNBUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
