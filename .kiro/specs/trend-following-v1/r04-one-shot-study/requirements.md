# T4 – One-shot study: requirements
Section T4 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Status: step 1 (CLI and tests) in progress; step 2 (PLAN) and step 3 (run) TODO. Source: [docs/TREND_FOLLOWING_V1_SPEC.md](../../../../docs/TREND_FOLLOWING_V1_SPEC.md) section 7 and the user answers of 2026-12-30.

## Cohorts
1. **P1** (decisive): 3-coin shared pool BTCUSDT, ETHUSDT, BNBUSDT from `data/{s}_1h_pyr_holdout.csv`, `C_0` 30,000, `w_max` 0.25, `period = temporal` (BNB tick 0.0001), whole file.
2. **P2** (decisive): 4-coin shared pool, BTC / ETH / BNB from `*_1h_pyr_calib.csv` and SOLUSDT from `SOLUSDT_1h_harv_xs.csv`, aligned on common hours, cut at 2026-12-22 00:00 (exclusive), `C_0` 40,000, `w_max` 0.25.
3. **P3** (informational): same files and portfolio as P2, scored from 2025-12-22 00:00 UTC with indicators warmed on earlier bars; the session starts flat.
4. **S1** (informational): single-coin BTC, ETH, BNB on the P1 files. **S2**: single-coin BTC, ETH, BNB, SOL on the P2 files. `C_0` 10,000, `w_max` 0.95.
5. Venue: Binance TH (`api.binance.th`) spot, where staking / Flexible Earn is not permitted (Thai SEC), so `r_earn = 0.0` in every run. Every item runs 2 variants: cost 1.0x (gate baseline) and 1.5x (stress). Taker fee 0.10% VAT-inclusive (0.0010 / 0.0015). The study has 20 runs; there is no `r_earn` 0.035 variant.

## Rules
6. `score_from` for P1, P2, S1, S2 is 00:00 UTC of the day after the first 120 complete 24-bar UTC days of the common bars. No trade may happen before it (checked, counted as an error).
7. P3 needs at least 120 complete days before 2025-12-22; its session starts one day earlier (flat, unscored, no trade possible) and the daily indicators come from the full aligned history, so the first possible entry is 2025-12-22 00:00 UTC.
8. Metrics and gates come from T3 (`run_metrics` with `score_from`, `gates(base, stress)`); gates use the 1.0x run (base) and the 1.5x run (stress).
9. Strategy verdict: **GO** iff P1 and P2 each pass all 5 gates and the whole run set has 0 run errors, 0 conservation gaps above 1e-9 and 0 trades before `score_from`. Else **NO-GO**. P3, S1, S2 carry full gate flags but do not decide.
10. The report discloses that 2021 to 2025 data was seen in earlier grid studies, that the P1 files (`*_pyr_holdout.csv`), `SOLUSDT_1h_harv_xs.csv` and the `*_pyr_calib.csv` files were loaded in the archived `regime-v3` hold-out run, and that `trend_v1` is a different architecture with no parameter sweep.

## Tool (`grid_bot/tools/trend_v1_report.py`)
11. `plan` writes `runs.json` and `PLAN.md` from file names, `data/SHA256SUMS.txt` and git only (no CSV opened) and prints the run-set hash. It refuses a dirty `grid_bot/` tree.
12. `run` refuses unless: `PLAN.md` and `runs.json` are tracked and clean; `PLAN.md` holds the run-set hash; the run set rebuilt from the current code, configs and `SHA256SUMS.txt` equals `runs.json`; no `.study_ran` marker exists (a rerun needs `--force --reason`, appended to the marker). Each CSV is hashed and compared with the plan before use and read through `config.load_hourly(path, plan_path)`.
13. The CLI accepts no strategy parameter. A failed run is recorded as an error and makes the verdict NO-GO.
14. `summarize` writes `SUMMARY.md` from `results.json`.
