# R5 – Metrics and gates v2.1: design

Section R5 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

`metrics.py`: thresholds move into a `Gates` dataclass selected by `cfg.version` (`GATES_V20 = (0.25, 0.08, 1.00, 0.75, 0.06)`, `GATES_V21 = (0.25, 0.05, 1.00, 0.75, 0.04)`); `compute` and `evaluate` take them from the config / metrics dict; `rank_candidates` unchanged. The PDF is silent on CONDITIONAL GO and the temporal hold-out: **decided (user, 2026-12-25): the temporal hold-out is evaluated under CONDITIONAL GO, i.e. the v2 rule** (temporal only; gates 2–4 and stress yield pass at the v2.1 thresholds; only MDD breaches; MDD < 40% and below the hold-ceiling MDD on both runs).
Yield of 5% on total capital equals 11.1% (A) / 12.5% (B) on the invested share, assuming 0% on the cash buffer.
