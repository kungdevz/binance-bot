# Pyramid v1 spot-only ablation (no perp hedge): PLAN (committed before any run of this study)

## Question
Does Strategy v1 (Pyramid VWAP-ATR-ADX grid, Study 3 `38ac222`) work on its own regime logic (ADX_4h lock/unlock, ATR_1d / ATR_4h spacing, VWAP_7d, entry zone −2.2 ≤ D_ATR ≤ 0, STATE 4 trend-exhaustion base reset) when `hedge_enabled = False`, so no perp short, no stop-whipsaw and no hedge PnL enters the walk-forward parameter selection?

## Disclosure
**Post-hoc, one-shot ablation on data already seen** (BTCUSDT, ETHUSDT, BNBUSDT, 2021-11-22 → 2025-12-15 walk-forward span; Study 3 results, diagnostics and the BTC spot vs hedge diagnostic were read before this plan). It is not a clean test. The hold-out (2025-12-22 → 2026-12-22) is **not run**. All numbers are calibration results. Variants are fixed here; no variant is added, dropped or re-tuned after results are read. Hedged Study 3 is re-run with the same code as the control (its stitched results must reproduce `reports/pyramid-calibration-3/results.json`).

## Code change (opt-in, default unchanged)
`PyramidConfig.hedge_enabled: bool = True`. With `False`, STATE 4 below D behaves as in `below_d="hedge"` (main grid freezes, no sub-grid, reclaim / new-base reset, `await_base`) but `_maybe_open_hedge` never opens a short. Default True is omitted from `to_json()`, so every existing config hash is unchanged. `metrics` gains `wallet_end` (USDT in the Cash-Flow Wallet at the end of a run). Tool: `grid_bot/tools/pyramid_nohedge.py`; test: `tests/test_pyramid_r13_nohedge.py`; all `tests/test_pyramid_r*.py` pass.

## Fixed study setup (identical to Study 3)
Data and fee / slippage model, 21 walk-forward windows (6-month train → 7-day embargo → 2-month OOS, step 2 months, 2021-11-22 → 2025-12-15), 216 settings per coin (W {80,168,336,720} × k {1.6,2.0,2.5} × K {0,0.2} × c {0.5,0.65,0.8} × θ_lock {22,25,28}, θ_unlock = θ_lock − 3), rubric 35/30/20/15 with auto-rejects, Tier 1 (60% in-sample → 20% validation, 1.5× cost stress), non-positive train rule (best train return ≤ 0 or all rejected → next OOS window flat in USDT), 1,000 USDT fresh capital per window, 100-day warm-up.

## Variants
| id | spot capital | idle USDT | X | hedge |
|---|---|---|---|---|
| S3 (control) | 85% | 15% perp margin | 0.5 | on |
| A | 85% | 15% uninvested USDT (idle) | 0.5 | off |
| B | 100% | 0 | 0.5 | off |
| C | 85% | 15% uninvested USDT (idle) | 0.3 | off |

X is the share of the spot capital bought as the starting coin. Hold X is reported at the variant's own X (S3, A, B: 0.5; C: 0.3) with the 0.5 figure next to it.

## Hard gates (Study 3, per coin; a coin is GO only if all hold)
1. Tier 1 yields a config. 2. Stitched OOS passes the auto-rejects: **equity MDD ≤ 30%**, **PF ≥ 1.50**, DDR ≤ 3.5 (when defined), fee drag ≤ 30%. 3. **WFE ≥ 50%**. 4. **Stability ±15%** (W ± 15% Sharpe, both sides). 5. Regime coverage ≥ 40/20/20 (already known to pass). 6. **1.5× cost stress** on the Tier-1 config over validation: PF > 1.5 and positive mean weekly cash flow.
DDR is reported next to equity MDD. A variant "passes" only on the coins where every gate holds; no gate is relaxed after the results.

## Reported metrics
Total return, simple annualized Cash-Flow Wallet yield = USDT swept / 1,000 / (OOS days / 365) (swept total scaled by the compounding level of each window), principal integrity = (final stitched equity − swept) / 1,000, equity MDD, DDR, PF, WFE, stability, 1.5× stress, active / paused windows. Informational only: Harvester v2.1 yield 2.9–3.5%, MDD 9.1–17.9% (different strategy and data; not a gate).

## Run checks
0 errors, max |cashflow_gap| ≤ 0.01 USDT, no warm-up bar scored, run count = expected, S3 control reproduces Study 3.

## Commands (foreground, one variant per call)
`uv run --offline --no-project --python 3.12 --with pandas --with numpy python -m grid_bot.tools.pyramid_nohedge run --variant {S3,A,B,C} --workers 4` then `... pyramid_nohedge summary` → `reports/pyramid-v1-no-hedge/SUMMARY.md`.
