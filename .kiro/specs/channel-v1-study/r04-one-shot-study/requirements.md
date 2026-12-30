Spec index: [README](../README.md). Source: `docs/TREND_CHANNEL_V1_SPEC.md` section 7.

# R4 Requirements: one-shot study

1. `grid_bot/tools/channel_v1_report.py` has `plan` (no price row read), `run` (guarded, once), `summarize`. No strategy parameter on the command line.
2. `plan` writes `reports/channel-v1-study/runs.json` and `PLAN.md`; `run` refuses unless both are tracked and clean, the run-set hash matches, and no `.study_ran` marker exists.
3. Cohorts and data files are the `trend_v1` study cohorts P1, P2, P3 (same files, SHA-256, windows, warm-up, pre-roll). Modes: `1D_PURE`, `HYBRID_1D_4H`. Costs 1.0x and 1.5x. Per cohort, mode and cost: standalone channel, combined 70/30, standalone trend baseline.
4. Gates C1-C6 as in spec section 7 with the locked measurements below. A mode is GO iff all six pass. Study verdict GO iff at least one mode is GO; if both are GO the chosen mode is `1D_PURE`.
5. Results are written to `results.json`, `SUMMARY.md`, and a section of `docs/BACKTEST_RESULTS.md`. A NO-GO is reported as NO-GO.
