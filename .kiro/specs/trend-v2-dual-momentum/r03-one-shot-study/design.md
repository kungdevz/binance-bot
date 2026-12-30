# M3 – One-shot study: design
Section M3 of [trend-v2-dual-momentum](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
- Model: `grid_bot/tools/trend_v1_report.py`. Same guard (tracked clean PLAN, hash line, rebuilt run set equals `runs.json`, `.study_ran` marker, `--force --reason`), code fingerprint of `grid_bot/strategy/trend_v2`, `grid_bot/core` and the tool.
- Frames are loaded per coin, cut at `end_exclusive`, de-duplicated by `Time` and passed unaligned to `run_session` (union index). Every CSV is read through `config.load_hourly` (guard) after its SHA-256 matches the plan.
- `trade_from = score_from`. Metrics start at `score_from`; the pre-score book is flat at `C_0`, so `E_start = C_0`.
- A failed run is recorded as an error and fails the verdict. `pre_score_fills` counts trades before `score_from` (must be 0).
- Outputs in `reports/trend-v2-study/`: `PLAN.md`, `runs.json`, `.study_ran`, `results.json`, `SUMMARY.md`.