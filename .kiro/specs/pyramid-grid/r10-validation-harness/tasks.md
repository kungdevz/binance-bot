# R10 – Validation harness: tasks (Task 10)

Section R10 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [ ] Window generator, embargo, warm-up, stitching, WFE, adaptive variant
- [ ] `pyramid_report walkforward|holdout|stress`; hold-out guard
- [ ] Tests: window dates from the calendar-month rule; WFE on a known pair of curves (and n/a when train ≤ 0); guard rejects a config-hash mismatch; OOS windows don't overlap; embargo respected; warm-up never scored; guard refuses untracked / modified plan and a second run
- [ ] Demo: dry-run window table
- [ ] `CHANGELOG.md` entry
