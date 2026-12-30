# R5 – Hourly GitHub Actions runner, `paper-state` branch, e-mail reports: tasks
Section R5 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 5.1 `.github/workflows/paper_runner.yml` (schedule, dispatch, permissions, concurrency, step, status, save state, e-mails).
- [x] 5.2 `scripts/fetch_paper_state.sh`.
- [x] 5.3 Local `init --profile both --capital 40000`; orphan branch `paper-state` with `trend_store.db`, `dashboard.txt`, `README.md`; pushed.
- [ ] 5.4 User: secrets, workflow permissions, first manual run (checklist in `docs/ARCHITECTURE_DB_AND_INFRA.md` section 5); result decides whether `api.binance.th` accepts GitHub runners.
