# M3 – One-shot study: requirements
Section M3 of [trend-v2-dual-momentum](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Spec: [docs/TREND_V2_DUAL_MOMENTUM_SPEC.md](../../../../docs/TREND_V2_DUAL_MOMENTUM_SPEC.md) sections 7 and 9.
1. `run_session(..., trade_from)`: no order fills before `trade_from`; the book is 100% USDT at `C_0` until then; a Sunday 23:00 UTC signal fills only if the next union bar is at or after `trade_from`.
2. Cohorts (10 runs, `r_earn = 0.0`, 1.0x and 1.5x each): U1 (7 unseen altcoins, `harv_xs`, standard filters, decisive), C1 (BTC, ETH, BNB `pyr_holdout`, temporal filters, decisive), C2 (BTC, ETH, BNB `pyr_calib` + SOL `harv_xs`, decisive), A1 (all 11, informational), F1 (all 11, `score_from` 2025-12-22, informational). Windows end before 2026-12-22 except C1.
3. `score_from` (U1, C1, C2, A1) = 00:00 UTC of the day after the 100th complete UTC day of the earliest-listed coin. First scored bar = first existing union bar at or after it.
4. `grid_bot/tools/trend_v2_report.py`: `plan` (reads no price row; hashes from `data/SHA256SUMS.txt`; writes `PLAN.md` and `runs.json`), `run` (refuses unless PLAN and runs.json are tracked and clean, hash matches, rebuilt run set equals `runs.json`, no `.study_ran`), `summarize`.
5. Verdict: GO iff U1, C1, C2 each pass G1 to G5 and the whole run set has 0 errors, conservation gaps at most 1e-9 and 0 fills before `score_from`. The report shows X/3.
6. PLAN discloses prior exposure of every file and zero parameter sweeps.