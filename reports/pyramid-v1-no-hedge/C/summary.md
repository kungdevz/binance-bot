# pyramid-v1-no-hedge variant C: calibration study 3 (manual-aligned)

Selection set: Tier-1 validation and the stitched walk-forward OOS are calibration results, not live estimates. Only the single-shot hold-out (final 20%) is unbiased; it is not run by this tool.

Splits: in-sample 2021-11-22 → 2024-12-09, validation 2024-12-16 → 2025-12-15, hold-out 2025-12-22 → 2026-12-22. Walk-forward on 2021-11-22 → 2025-12-15: 21 windows. Settings: 216 per coin (W × k × K × c × ADX lock).

## Decision per coin

| coin | GO | Tier-1 config | OOS auto-rejects | WFE ≥ 50% | stability ±15% | regime 40/20/20 | 1.5× cost |
|---|---|---|---|---|---|---|---|
| BTCUSDT | NO-GO | none | pass | 56% pass | pass | pass | FAIL |
| ETHUSDT | NO-GO | none | ETHUSDT: equity MDD 30.9% > 30% | 6% FAIL | FAIL | pass | FAIL |
| BNBUSDT | NO-GO | none | pass | 13% FAIL | pass | pass | FAIL |

Hold-out: NOT run (no coin passed every gate).

## Run checks

runs 14394 (expected 14394), errors 0, max |cashflow_gap| 4.21e-12 USDT, warm-up bars scored 0 → PASS

## Walk-forward (stitched OOS of the per-window picks)

| coin | return | CAGR | eqMDD | DDR | PF | fee drag | wk yield | % pos wk | Sharpe (W / −15% / +15%) | flat windows | hold X return / eqMDD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 138.5% | 32.3% | 24.2% | 2.80 | 1.92 | 12% | 0.212% | 35% | 1.50 / 1.52 / 1.35 | 4/21 | 43.3% / 20.2% |
| ETHUSDT | 10.0% | 3.1% | 30.9% | 1.97 | 2.16 | 9% | 0.211% | 30% | 0.25 / 0.28 / 0.37 | 7/21 | 22.6% / 24.2% |
| BNBUSDT | 25.5% | 7.6% | 25.9% | 3.02 | 1.72 | 10% | 0.098% | 22% | 0.45 / 0.48 / 0.41 | 6/21 | 32.5% / 20.2% |

| coin | regime weeks (sideways / bull / bear) | WFE | IS ann. / OOS ann. |
|---|---|---|---|
| BTCUSDT | 44% / 30% / 27% (179 wk) | 56% | 58.3% / 32.3% |
| ETHUSDT | 47% / 25% / 28% (179 wk) | 6% | 49.6% / 3.1% |
| BNBUSDT | 50% / 26% / 23% (179 wk) | 13% | 60.4% / 7.6% |

## Tier 1 (60% in-sample → 20% validation)

| coin | best per W on IS | final (validation) | validation return / eqMDD / PF | 1.5× cost PF / wk yield |
|---|---|---|---|---|
| BTCUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
| ETHUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
| BNBUSDT | W80: none, W168: none, W336: none, W720: none | none | - | - |
