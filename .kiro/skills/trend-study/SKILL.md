---
name: trend-study
description: Pre-registered one-shot study discipline for the trend strategies (trend_v1, trend_v2): PLAN.md and runs.json before any CSV, single foreground run, cash-flow audit, summary, results section. Use when planning, running or reviewing a study.
---
# One-shot study discipline (trend line, Binance TH spot)

Model: `grid_bot/tools/trend_v1_report.py` and `reports/trend-v1-study/`. Section 1 of `docs/BACKTEST_RESULTS.md` is the worked example.

1. **Spec first.** Locked math and gates live in `docs/TREND_V*_SPEC.md`. Zero parameter sweeps. A new constant needs a user decision recorded in the spec README.
2. **Tool commands.** `plan` writes `reports/<study>/runs.json` (every config hash, CSV SHA-256, span, warm-up rule, spot filters from `grid_bot/core/spot_filters.json`, gates, code fingerprint) and `PLAN.md` with `Config hash: <run-set hash>`. `run` refuses unless PLAN.md and runs.json are tracked and clean, the rebuilt run set equals the committed one, and no marker file exists. `summarize` writes `SUMMARY.md`.
3. **No CSV before the PLAN.** Do not open or read price rows of any study file before PLAN.md is committed. Hashing and copying are fine. Loaders refuse the files without an approved PLAN.
4. **Friction.** `Crypto/USDT` spot, `r_earn = 0.0`, fee 0.10% per side, slippage 2 bps per side, stress at 1.5x on both.
5. **One run.** Foreground, log to a temp file, read the tail. A rerun needs `--force --reason` and a disclosure in the PLAN and the results section (see the attempt-1 tool bug in section 1.3).
6. **Audit before verdict.** 0 errors, book and coin gaps <= 1e-9 per bar, end-to-end reconciliation within the documented tolerance.
7. **Cohorts.** Say which spans were already seen by earlier studies (all `trend_v1` spans are spent). A cohort is "unseen" only if no earlier study loaded it. State survivor bias for coin lists chosen in 2026.
8. **Verdict.** Only from the pre-registered gates. No rescue variant, no retuning on spent spans; a change is a new line with its own PLAN.
9. **Record.** `SUMMARY.md`, `results.json`, a section in `docs/BACKTEST_RESULTS.md`, a `CHANGELOG.md` entry, spec README status.
