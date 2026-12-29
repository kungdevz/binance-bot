"""
Pyramid grid data (spec .kiro/specs/pyramid-grid/r02-data/): split a full 1h CSV into hold-out and calibration
files, and check the data.

    python -m grid_bot.tools.pyramid_data split data/BTCUSDT_1h_full.csv
    python -m grid_bot.tools.pyramid_data check data/BTCUSDT_1h_full.csv data/ETHUSDT_1h_full.csv

Hold-out  (data/<SYM>_1h_pyr_holdout.csv): Time < 2021-11-22; its first 100 days are warm-up only.
Calibration (data/<SYM>_1h_pyr_calib.csv): Time >= 2021-11-22 minus 100 days; scored from 2021-11-22.
"""
from __future__ import annotations

import argparse
import os
import sys
from typing import Any, Dict, Tuple

import pandas as pd

CALIB_START = pd.Timestamp("2021-11-22 00:00:00")
WARMUP_DAYS = 100
REL_TOL = 1e-9


def load(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["Time"] = pd.to_datetime(df["Time"])
    return df


def split_frame(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """(hold-out rows before CALIB_START, calibration rows from CALIB_START minus the warm-up)."""
    holdout = df[df["Time"] < CALIB_START].reset_index(drop=True)
    calib = df[df["Time"] >= CALIB_START - pd.Timedelta(days=WARMUP_DAYS)].reset_index(drop=True)
    return holdout, calib


def check_frame(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Violations: average trade price QuoteVolume / Volume outside [Low, High]; Volume 0 with QuoteVolume > 0;
    duplicate or unsorted timestamps. Gaps (missing hours) are reported, not counted as violations.
    """
    t = df["Time"]
    duplicates = int(t.duplicated().sum())
    is_sorted = bool(t.is_monotonic_increasing)
    vol, qv = df["Volume"].astype(float), df["QuoteVolume"].astype(float)
    pos = vol > 0
    avg = qv[pos] / vol[pos]
    lo, hi = df.loc[pos, "Low"].astype(float), df.loc[pos, "High"].astype(float)
    bad_price = avg[(avg < lo * (1 - REL_TOL)) | (avg > hi * (1 + REL_TOL))].index.tolist()
    bad_zero = df.index[(~pos) & (qv > 0)].tolist()
    gaps = []
    if is_sorted and len(df) > 1:
        step = t.diff()
        for i in step.index[step > pd.Timedelta(hours=1)]:
            missing = int(step[i] / pd.Timedelta(hours=1)) - 1
            gaps.append((t[i - 1] + pd.Timedelta(hours=1), missing))
    violations = len(bad_price) + len(bad_zero) + duplicates + (0 if is_sorted else 1)
    return {
        "rows": len(df),
        "first": t.min(),
        "last": t.max(),
        "violations": violations,
        "bad_price_rows": bad_price,
        "bad_zero_rows": bad_zero,
        "duplicates": duplicates,
        "sorted": is_sorted,
        "gaps": gaps,
    }


def _out_paths(path: str) -> Tuple[str, str]:
    base = os.path.basename(path).split("_1h_")[0]
    d = os.path.dirname(path) or "."
    return os.path.join(d, f"{base}_1h_pyr_holdout.csv"), os.path.join(d, f"{base}_1h_pyr_calib.csv")


def cmd_split(paths) -> None:
    for path in paths:
        df = load(path)
        holdout, calib = split_frame(df)
        h_path, c_path = _out_paths(path)
        holdout.to_csv(h_path, index=False)
        calib.to_csv(c_path, index=False)
        print(f"{h_path}: {len(holdout)} rows {holdout['Time'].min()} → {holdout['Time'].max()}")
        print(f"{c_path}: {len(calib)} rows {calib['Time'].min()} → {calib['Time'].max()} (scored from {CALIB_START})")


def cmd_check(paths) -> int:
    bad = 0
    for path in paths:
        r = check_frame(load(path))
        longest = max(r["gaps"], key=lambda g: g[1]) if r["gaps"] else None
        print(
            f"{path}: rows {r['rows']} {r['first']} → {r['last']} | violations {r['violations']} "
            f"(price {len(r['bad_price_rows'])}, zero-volume {len(r['bad_zero_rows'])}, duplicates {r['duplicates']}, sorted {r['sorted']}) | "
            f"gaps {len(r['gaps'])}, missing hours {sum(g[1] for g in r['gaps'])}" + (f", longest {longest[1]} h from {longest[0]}" if longest else "")
        )
        bad += r["violations"] > 0
    return 1 if bad else 0


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("split", "check"):
        sub.add_parser(name).add_argument("csvs", nargs="+")
    a = ap.parse_args()
    if a.cmd == "split":
        cmd_split(a.csvs)
    else:
        sys.exit(cmd_check(a.csvs))


if __name__ == "__main__":
    main()
