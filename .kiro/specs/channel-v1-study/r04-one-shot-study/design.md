Spec index: [README](../README.md). Requirements: [requirements.md](requirements.md).

# R4 Design

## Locked gate measurements (per mode; P1 and P2 decisive, P3 reported for C2 and C5)
- D26 C1: standalone channel profit factor over trades with exit at or after `score_from`: `PF(1.0x) >= 1.35` and `PF(1.5x) >= 1.20`, in P1 and in P2.
- D27 C2: standalone channel at 1.0x: `core_mdd <= 0.12` and `i_op_min >= 0.88` in P1, P2 and P3.
- D28 C3 (Attempt 2): median gross return (D17) of winning trades (`Pi_net > 0`) at 1.0x, `>= 0.035` in P1 and in P2 (Attempt 1: 0.045).
- D29 C4: combined run at cost x in {1.0, 1.5}, cohorts P1 and P2: `core_mdd(combined) <= 0.20` and (`calmar(combined) > calmar(trend baseline)` or `cagr(combined) - cagr(trend baseline) >= 0.015`, i.e. 1.5 percentage points). Trend baseline at the same cost.
- D30 C5: in every run of the mode (all cohorts, costs, standalone and combined): `concurrent_same_symbol_bars == 0` (combined runs), `max_book_gap <= 1e-9`, `max_coin_gap <= 1e-9`, `errors == 0`, 0 trades entered before `score_from`.
- D31 C6: the 20 `TrendV1Config` hashes rebuilt from current code equal `reports/trend-v1-study/runs.json`; `git diff 43ca9e1 -- grid_bot/strategy/trend_v1 grid_bot/tools/trend_v1_paper.py reports/trend-v1-study/runs.json` is empty; the full pytest log shows 0 failures and at least 275 passed.
- D32 Multiplicity disclosure: two modes are tested; the verdict does not adjust for that, the tie rule prefers `1D_PURE`.
- D33 Data disclosure: the same CSV files were loaded in earlier studies; no window is unseen. The spec's own motivation numbers come from the `trend_v1` results.

- D38 Attempt 2 runs once with `--force --reason` because the Attempt 1 `.study_ran` marker exists; the reason and PLAN commit are appended to the marker.
- D39 Attempt 1 outputs are kept read-only as `*_attempt1_deadlock.*`; results of Attempt 1 were read (0 trades) and its daily-table diagnostics were read before Attempt 2 parameters were set. This is disclosed in the PLAN, the spec and `docs/BACKTEST_RESULTS.md` section 3.
- D40 C1, C2, C4, C5, C6 thresholds and definitions are unchanged from Attempt 1.
