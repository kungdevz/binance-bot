# R5 – Metrics and gates v2.1: design

Section R5 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

`metrics.py`: thresholds move into a `Gates` dataclass selected by `cfg.version` (`GATES_V20 = (0.25, 0.08, 1.00, 0.75, 0.06)`, `GATES_V21 = (0.25, 0.05, 1.00, 0.75, 0.04)`); `compute` and `evaluate` take them from the config / metrics dict; `rank_candidates` unchanged. The PDF is silent on CONDITIONAL GO and the temporal hold-out: **decided (user, 2026-12-25): the temporal hold-out is evaluated under CONDITIONAL GO, i.e. the v2 rule** (temporal only; gates 2–4 and stress yield pass at the v2.1 thresholds; only MDD breaches; MDD < 40% and below the hold-ceiling MDD on both runs).
Yield of 5% on total capital equals 11.1% (A) / 12.5% (B) on the invested share, assuming 0% on the cash buffer.

## As built (2026-12-25)
- `metrics.py`: `Gates(mdd, yield_min, integrity, consistency, stress_yield, mdd_cond)`, `GATES_V20` (0.25, 0.08, 1.00, 0.75, 0.06, 0.40), `GATES_V21` (0.25, 0.05, 1.00, 0.75, 0.04, 0.40), `gates_for(version)`. The v2.0 module constants (`YIELD_MIN` etc.) stay.
- `evaluate(base, stress, role, gates=None)`: uses `gates`, else `gates_for(base["version"])`; a metrics dict without `version` (old JSON, test fakes) is v2.0. `assess` passes `gates_for(cfg.version)`. CONDITIONAL GO uses the same thresholds (stress yield ≥ 4% in v2.1). `rank_candidates` unchanged.
- `compute` adds `version`, `rec_hours` (ACTIVE hours with Close < P_floor and at least one slot ARMED or HOLDING after the close update; counted in `session.hours["REC_ACTIVE"]`), `rec_closes`, `rec_realized`, `rec_inflow_share` (recycler wallet inflow / all wallet inflow), plus the R4 keys `sinking_unlocks`, `deficit_paid`, `unamortized_deficit`. Missing session / close attributes default to 0 via `getattr` (v2.0 test fakes).
- `report.py`: the gate header shows the version's thresholds; the hold-ceiling note names both versions.
- Not done here (R6): `grid_bot/tools/harvester_report.py sweep` still builds v2.0 candidates and hashes and prints "yield ≥ 8%"; R6 must make it version-aware before the v2.1 PLAN.
- Tests: `tests/test_harvester21_r05_gates.py` (13); harvester total 182 pass.

