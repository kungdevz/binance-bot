# T4 – One-shot study: design
Section T4 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Status: done (2026-12-30), NO-GO (`docs/BACKTEST_RESULTS.md` §15).

## Files
- `grid_bot/tools/trend_v1_report.py`: `COHORTS` (the table of requirements 1 to 4), `build_runs` / `build_runset` (deterministic, canonical JSON, SHA-256 run-set hash), `render_plan`, `make_plan`, `guard` (`.study_ran`), `run_one` / `_run_one`, `item_gates` / `verdicts`, `execute_run`, `render_summary`, `main` (`plan` / `run` / `summarize`).
- `reports/trend-v1-study/`: `PLAN.md`, `runs.json` (step 2), `results.json`, `SUMMARY.md`, `.study_ran` (step 3).
- `tests/test_trend_v1_r04.py`: synthetic CSVs in a temporary git repo; no real data.

## Decisions
- One run = one session per `(item, cost)` at `r_earn` 0.0. The run reads its CSVs (guarded), cuts at `end_exclusive`, drops duplicate `Time` rows (counted), aligns portfolio frames to common bars, computes `daily_table` per coin on the full aligned frames, then runs the session on the bars from `score_from - 1 day`. The extra day has no queued entry, so no trade can open before `score_from`; it is excluded from the metrics.
- Hashes in the plan come from `data/SHA256SUMS.txt`; the run hashes the file bytes again and refuses a mismatch.
- The run-set hash covers: code fingerprint (git ids of `trend_v1`, `harvester`, `pyramid` and the tool), gate constants, verdict rule, every run (files and hashes, config hash, filters, window rules).
- `results.json` keeps metrics, per-coin trade counts and PnL, skip counts, the first session errors, the number of bars and the last bar; no telemetry series.
- Verdict logic is a pure function of `runs.json` and `results.json` (`verdicts`).
- Open files in step 1: none. Step 2 only runs `plan`. Step 3 starts after the user says "approved" and `PLAN.md` and `runs.json` are committed.
