"""Real-CSV guard shared by the one-shot studies: no market CSV is opened unless a tracked, clean PLAN.md exists.

`plan_is_approved(plan_path, suffix)` is true iff the path ends in `suffix` (for example `reports/trend-v2-study/PLAN.md`), the file
exists, is tracked by git and has no local changes. `guard_path` is checked before a file is opened. Used by `trend_v2`; `trend_v1`
keeps its own identical copy so its code fingerprint stays unchanged.
"""
import os
import subprocess
from typing import Optional, Sequence

import pandas as pd


class CsvRefused(ValueError):
    """Raised when a real market CSV is requested without an approved, tracked, clean PLAN.md."""


def _git(args: list, cwd: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def plan_is_approved(plan_path: Optional[str], suffix: Sequence[str]) -> bool:
    if not plan_path or not os.path.isfile(plan_path):
        return False
    parts = os.path.normpath(os.path.abspath(plan_path)).split(os.sep)
    if tuple(parts[-len(suffix):]) != tuple(suffix):
        return False
    cwd, name = os.path.dirname(os.path.abspath(plan_path)), os.path.basename(plan_path)
    try:
        if _git(["ls-files", "--error-unmatch", name], cwd).returncode != 0:
            return False
        st = _git(["status", "--porcelain", "--", name], cwd)
    except OSError:
        return False
    return st.returncode == 0 and st.stdout.strip() == ""


def guard_path(path: str, plan_path: Optional[str], suffix: Sequence[str]) -> None:
    if str(path).lower().endswith(".csv") and not plan_is_approved(plan_path, suffix):
        raise CsvRefused(f"real market CSV refused (no approved tracked clean PLAN.md): {path}")


def load_hourly(path: str, plan_path: Optional[str], suffix: Sequence[str]) -> pd.DataFrame:
    """Read an hourly OHLCV CSV (Time = bar open, UTC) after the guard passes."""
    guard_path(path, plan_path, suffix)
    df = pd.read_csv(path)
    df["Time"] = pd.to_datetime(df["Time"], utc=True).dt.tz_localize(None)
    return df.sort_values("Time").reset_index(drop=True)
