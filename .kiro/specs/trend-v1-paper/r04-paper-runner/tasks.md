# R4 – Paper engine and CLI (`init`, `step`, `status`), docs: tasks
Section R4 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 4.1 `PaperPosition` with base-coin fee, floored exit and dust; `PaperEngine` with state JSON and per-hour conservation.
- [x] 4.2 `init`, `step`, `status` and the argparse CLI.
- [x] 4.3 Tests `test_r04_*`: warm-up opens nothing, repeated `step` is a no-op, entries and gap/intra-bar exits with the `+3R` sweep, base-coin fee accounting, crash mid-step and restarts give the same database as one uninterrupted run, `r10` vs `r20` isolation, `status` output.
- [x] 4.4 `docs/ARCHITECTURE_DB_AND_INFRA.md` usage and graduation checks; `CHANGELOG.md`.
