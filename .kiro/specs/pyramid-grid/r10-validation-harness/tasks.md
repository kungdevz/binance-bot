# R10 – Validation harness: tasks (Task 10)

Section R10 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] Window generator, embargo, warm-up, stitching, WFE, adaptive variant
- [x] `pyramid_report walkforward|holdout|stress`; hold-out guard
- [x] Tests: window dates from the calendar-month rule; WFE on a known pair of curves (and n/a when train ≤ 0); guard rejects a config-hash mismatch; OOS windows don't overlap; embargo respected; warm-up never scored; guard refuses untracked / modified plan and a second run
- [x] Demo: dry-run window table
- [x] `CHANGELOG.md` entry
- [x] Amendment: 60/20/20 Tier 1, hard gates WFE / stability / regime (in `pyramid_study3`)
