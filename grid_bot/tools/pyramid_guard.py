"""Pyramid grid R10 – hold-out guard: refuse a hold-out run without a committed PLAN.md that matches the config hash."""
from __future__ import annotations

import datetime as dt
import os
import re
import subprocess


class HoldoutRefused(Exception):
    pass


HASH_RE = re.compile(r"config[ _-]?hash\W+([0-9a-f]{64})", re.I)


def _git(cwd: str, *args: str) -> str:
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise HoldoutRefused(f"git {' '.join(args)} failed: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def plan_hash(plan_path: str) -> str:
    m = HASH_RE.search(open(plan_path).read())
    if not m:
        raise HoldoutRefused(f"{plan_path} has no 'Config hash: <sha256>' line")
    return m.group(1).lower()


def check_plan(plan_path: str, config_hash: str) -> str:
    """Return the HEAD commit if PLAN.md is tracked, clean and carries the run's config hash; else raise HoldoutRefused."""
    if not os.path.isfile(plan_path):
        raise HoldoutRefused(f"plan not found: {plan_path}")
    d, f = os.path.dirname(os.path.abspath(plan_path)), os.path.basename(plan_path)
    tracked = subprocess.run(["git", "-C", d, "ls-files", "--error-unmatch", f], capture_output=True, text=True)
    if tracked.returncode != 0:
        raise HoldoutRefused(f"{plan_path} is not tracked by git: commit it first")
    if _git(d, "status", "--porcelain", "--", f):
        raise HoldoutRefused(f"{plan_path} has uncommitted changes: commit it first")
    if plan_hash(plan_path) != config_hash.lower():
        raise HoldoutRefused(f"config hash mismatch: plan {plan_hash(plan_path)[:12]}…, run {config_hash[:12]}…")
    return _git(d, "rev-parse", "HEAD")


def marker_path(plan_path: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(plan_path)), ".holdout_ran")


def guard(plan_path: str, config_hash: str, force: bool = False, reason: str = "") -> dict:
    """Validate and record a hold-out run. A second run needs force=True and a reason (appended to the marker)."""
    commit = check_plan(plan_path, config_hash)
    marker = marker_path(plan_path)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    if os.path.exists(marker):
        if not force or not reason.strip():
            raise HoldoutRefused(f"hold-out already ran ({marker}); a second run needs --force --reason \"...\"")
        with open(marker, "a") as fh:
            fh.write(f"FORCED RERUN {now} commit={commit} config_hash={config_hash} reason={reason.strip()}\n")
        return {"commit": commit, "forced": True, "reason": reason.strip(), "time": now}
    with open(marker, "w") as fh:
        fh.write(f"RAN {now} commit={commit} config_hash={config_hash}\n")
    return {"commit": commit, "forced": False, "reason": "", "time": now}
