#!/bin/sh
# Used by .github/workflows/paper_runner.yml. Run inside the `state/` checkout of branch paper-state: checkpoint the SQLite WAL,
# then replace the branch's single commit (force push). No-op when nothing changed.
set -eu
python - <<'PY'
import sqlite3
c = sqlite3.connect("trend_store.db")
c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
c.close()
PY
rm -f trend_store.db-wal trend_store.db-shm
git config user.name "kungdevz"
git config user.email "kungdevz@users.noreply.github.com"
git add -A
if git diff --cached --quiet; then
  echo "no state change"
  exit 0
fi
git commit --amend --reset-author -q -m "paper state $(date -u +%Y-%m-%dT%H:%MZ) [skip ci]"
git push --force origin HEAD:paper-state
