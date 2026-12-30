#!/bin/sh
# Copy trend_store.db and dashboard.txt from origin/paper-state into data/paper-state/ (gitignored) and print the dashboard.
# Read-only for the remote: never push to paper-state by hand; the hourly workflow force-pushes it.
# Usage (repo root): sh scripts/fetch_paper_state.sh
set -eu
cd "$(git rev-parse --show-toplevel)"
git fetch -q origin +paper-state:refs/remotes/origin/paper-state
mkdir -p data/paper-state
git show origin/paper-state:trend_store.db > data/paper-state/trend_store.db
git show origin/paper-state:dashboard.txt > data/paper-state/dashboard.txt
echo "state commit: $(git log -1 --format='%h %s' origin/paper-state)"
echo "copied to data/paper-state/ (status: PYTHONPATH=. python -m grid_bot.tools.trend_v1_paper status --db data/paper-state/trend_store.db)"
echo
cat data/paper-state/dashboard.txt
