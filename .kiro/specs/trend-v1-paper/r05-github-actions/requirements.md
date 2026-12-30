# R5 – Hourly GitHub Actions runner, `paper-state` branch, e-mail reports: requirements
Section R5 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Decided by the user 2026-12-30 (free serverless, database in the repository, daily e-mail).

1. `.github/workflows/paper_runner.yml` SHALL run at minute 5 of every hour (`cron: "5 * * * *"`) and on `workflow_dispatch`.
2. It SHALL use Python 3.12, `pip install -r requirements.txt` with the pip cache, and `PYTHONPATH=. python -m grid_bot.tools.trend_v1_paper ... --db state/trend_store.db`.
3. The database `trend_store.db` and `dashboard.txt` SHALL live on branch `paper-state` (root of the branch), which holds exactly one commit, replaced (force-pushed) by each successful run. `main` never receives a database commit. The WAL is checkpointed into the file before the commit.
4. `permissions: contents: write`; `concurrency: {group: paper-runner, cancel-in-progress: false}`.
5. E-mail via `dawidd6/action-send-mail@v3` with secrets `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_TO`: the dashboard on the run that starts in the 23:00 UTC hour and on every `workflow_dispatch`; an alert with the step log on any failed run.
6. State is saved only after a successful `step`; a failed run changes nothing on `paper-state`.
7. A helper `scripts/fetch_paper_state.sh` SHALL copy `trend_store.db` and `dashboard.txt` from `origin/paper-state` to `data/paper-state/` (gitignored) and print the dashboard.
8. Only public `api.binance.th` endpoints are called; no exchange key exists in the workflow or its secrets.
