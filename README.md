# paper-state

State of the trend_v1 paper / shadow runner (`.github/workflows/paper_runner.yml` on `main`). Do not edit or push here by hand:
every successful hourly run replaces this branch's single commit (force push).

- `trend_store.db`: SQLite store (`grid_bot/db/trend_store.py`, schema 2, `mode = 'PAPER'`), profiles `trend_v1_r10` and `trend_v1_r20`.
- `dashboard.txt`: output of `python -m grid_bot.tools.trend_v1_paper status` after the last run.

Local copy: `sh scripts/fetch_paper_state.sh` on `main` (writes `data/paper-state/`).
