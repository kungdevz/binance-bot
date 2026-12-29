# R5 – One-shot hold-out evaluation and documentation: requirements

Section R5 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: not started (spec only). Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`.

1. A PLAN file SHALL be committed before any hold-out file is opened: config hashes, data files, spans, universe and capital (D6), gates, report layout. After that commit no constant changes.
2. Each hold-out set SHALL be run exactly once with the fixed config, at 1.0× and 1.5× costs: BTC / ETH / BNB 2017-08 → 2021-10 (`*_pyr_holdout.csv` / `*_holdout.csv`), 2025-12-22 → 2026-12-22, and the 8 unseen Tier B coins SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI (`*_harv_xs.csv`).
3. No re-run with changed code or parameters after results are seen; a bug fix forces a documented re-run of the same PLAN, with before / after numbers.
4. Results go to `reports/regime-cashflow-v3/` (SUMMARY.md, results.json) and `docs/BACKTEST_RESULTS.md` §14; verdict GO / NO-GO by the hard gates.
5. Historical tick override for old BNB data (0.0001) and the SUI data start (2023-05-03) SHALL be handled as in earlier studies.
6. A cash-flow audit (cashflow-audit skill) SHALL pass before the verdict.

Common rules (all sections):
- Backtest only, spot plus an isolated simulated futures pod; no exchange calls from the dev Mac.
- Zero parameter sweeps: every constant is fixed by `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`. A change needs a user decision recorded in the README before code.
- No hold-out CSV is opened before R5: `*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, and rows with `Time >= 2025-12-15` in any calibration file. Loaders refuse these names (test).
- Harvester v2.0 / v2.1, Pyramid and Barbell results and config hashes stay unchanged.
- All signals are computed at bar close and executed at the next open (no look-ahead, test).
