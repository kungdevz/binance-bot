# R9 – Hold-outs: design

Section R9 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Outcome rule (user decision 2)
- One frozen config per tier; eligibility is decided **per coin**.
- **GO (paper-trading candidate)**: the coin passes all 5 gates on its hold-out.
- **CONDITIONAL GO (extreme-crash regime bounded)**, temporal hold-out only: the coin passes gates 2–5 (integrity ≥ 1.00, yield ≥ 8%/yr, consistency, 1.5× stress yield ≥ 6%) and fails gate 1 only, with MDD < 40% and below its hold-ceiling MDD over the same period, and the MDD trough lies in the 2018 collapse (2018-01-01 → 2018-12-31). The 1.5× stress MDD follows the same rule.
- Otherwise **NO-GO**. Results are documented either way. Mechanics are not changed to fit 2018.

## Guard
`grid_bot/tools/pyramid_guard.py` is reused unchanged (tracked, clean PLAN.md with `Config hash:` lines, `.holdout_ran` marker). One PLAN per hold-out set lists both tier hashes.
