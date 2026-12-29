"""Harvester R2 – exchange-filter snapshot and data checks (public market data only, no keys).

    python -m grid_bot.tools.harvester_data filters        # public spot exchangeInfo -> grid_bot/strategy/harvester/filters.json
    python -m grid_bot.tools.harvester_data check          # all calibration / hold-out files: v1 data check + scored ranges
    python -m grid_bot.tools.harvester_data vwapdiff       # v2.1 vs v2.0 D_ATR on the calibration files only (no strategy run)
    # downloads: python -m grid_bot.tools.fetch_ohlcv SOLUSDT --interval 1h --quote-volume --start 2021-08-14 --end 2026-12-22 \\
    #            --out data/SOLUSDT_1h_harv_xs.csv
    # behind a TLS-intercepting proxy: EXTRA_CA_BUNDLE=/path/to/corp-ca.crt
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from typing import Any, Dict, List

import pandas as pd

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester.tiers import ALL_COINS, CALIBRATION, CROSS_SECTIONAL, TEMPORAL
from grid_bot.tools.pyramid_data import CALIB_START, WARMUP_DAYS, check_frame

DATA = "data"
EXINFO = "https://data-api.binance.vision/api/v3/exchangeInfo"
END = pd.Timestamp("2026-12-22")


def datasets() -> List[Dict[str, str]]:
    """Every file the study uses, with its role."""
    out = [{"symbol": s, "role": "calibration", "path": f"{DATA}/{s}_1h_pyr_calib.csv"} for s in CALIBRATION["A"] + CALIBRATION["B"]]
    out += [{"symbol": s, "role": "cross_sectional", "path": f"{DATA}/{s}_1h_harv_xs.csv"} for s in CROSS_SECTIONAL]
    out += [{"symbol": s, "role": "temporal", "path": f"{DATA}/{s}_1h_pyr_holdout.csv"} for s in TEMPORAL]
    return out


def scored_range(df: pd.DataFrame, role: str) -> tuple:
    """(first scored bar, end exclusive). Calibration and cross-sectional: from max(2021-11-22, first bar + 100 days) to 2026-12-22;
    temporal: first bar + 100 days to 2021-11-22."""
    first = pd.Timestamp(df["Time"].min()) + pd.Timedelta(days=WARMUP_DAYS)
    if role == "temporal":
        return first, CALIB_START
    return max(CALIB_START, first), END


def check_dataset(df: pd.DataFrame, role: str) -> Dict[str, Any]:
    if "QuoteVolume" not in df.columns:
        return {"has_quote_volume": False, "violations": -1, "gaps": [], "first_bar": str(df["Time"].min()), "last_bar": str(df["Time"].max()),
                "scored_from": "", "scored_to": "", "warmup_ok": False, "no_overlap": False}
    c = check_frame(df)
    start, end = scored_range(df, role)
    t = pd.DatetimeIndex(df["Time"])
    c.update({"first_bar": str(t.min()), "last_bar": str(t.max()), "scored_from": str(start), "scored_to": str(end),
              "has_quote_volume": "QuoteVolume" in df.columns,
              "warmup_ok": bool((t < start).sum() >= WARMUP_DAYS * 24 * 0.95),
              "no_overlap": bool(start >= CALIB_START if role != "temporal" else end <= CALIB_START)})
    return c


def cmd_filters(out_path: str = F.PATH) -> dict:
    import requests

    from grid_bot.tools.fetch_ohlcv import _verify_path
    r = requests.get(EXINFO, params={"symbols": json.dumps(list(ALL_COINS), separators=(",", ":"))}, timeout=30, verify=_verify_path())
    r.raise_for_status()
    snap = {"source": EXINFO, "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "symbols": F.parse_exchange_info(r.json(), ALL_COINS), "history_overrides": {}}
    if os.path.exists(out_path):
        snap["history_overrides"] = F.load(out_path).get("history_overrides", {})
    json.dump(snap, open(out_path, "w"), indent=2, sort_keys=True)
    return snap


def cmd_check() -> int:
    bad = 0
    for d in datasets():
        if not os.path.exists(d["path"]):
            print(f"MISSING {d['path']}")
            bad += 1
            continue
        df = pd.read_csv(d["path"], parse_dates=["Time"])
        c = check_dataset(df, d["role"])
        ok = c["violations"] == 0 and c["has_quote_volume"] and c["warmup_ok"] and c["no_overlap"]
        bad += not ok
        print(f"{'OK ' if ok else 'BAD'} {d['symbol']:9} {d['role']:15} rows {len(df):6} {c['first_bar'][:10]} → {c['last_bar'][:10]} "
              f"scored {c['scored_from'][:10]} → {c['scored_to'][:10]} gaps {len(c['gaps'])} ({sum(n for _, n in c['gaps'])} h) violations {c['violations']}")
    return bad


def vwap_diff(frames: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Data-only comparison of the v2.1 D_ATR (quote-weighted typical-price VWAP) with the v2.0 D_ATR over each coin's scored range."""
    from grid_bot.strategy.harvester.indicators21 import indicators_v21, zone_diff
    from grid_bot.strategy.pyramid.indicators import compute_indicators
    out = {}
    for s, df in frames.items():
        df = df.sort_values("Time").reset_index(drop=True)
        a, b = compute_indicators(df), indicators_v21(df)
        start, end = scored_range(df, "calibration")
        t = pd.DatetimeIndex(df["Time"])
        m = (t >= start) & (t < end)
        d = zone_diff(a["d_atr"].to_numpy(), b["d_atr"].to_numpy(), mask=m)
        d["vwap_ratio_mean"] = float((b["vwap_168"] / a["vwap_168"])[m].mean())
        out[s] = d
    return out


def cmd_vwapdiff(out_dir: str = "reports/harvester-v2-1") -> Dict[str, Any]:
    frames = {d["symbol"]: pd.read_csv(d["path"], parse_dates=["Time"]) for d in datasets() if d["role"] == "calibration"}
    res = vwap_diff(frames)
    os.makedirs(out_dir, exist_ok=True)
    json.dump(res, open(os.path.join(out_dir, "vwap_diff.json"), "w"), indent=2)
    L = ["# v2.1 vs v2.0 D_ATR (data only, calibration files, scored range; no strategy run)", "",
         "v2.1 VWAP = sum(P_typ x V_quote) / sum(V_quote); v2.0 VWAP = sum(V_quote) / sum(V_coin); both over 168 h; denominator ATR_1d.", "",
         "| coin | bars | mean abs delta D_ATR | p99 | max | VWAP ratio (mean) | in zone v2.0 | in zone v2.1 | membership changed | entered | left |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s, d in res.items():
        L.append(f"| {s} | {d['bars']} | {d['mean_abs']:.4f} | {d['p99_abs']:.4f} | {d['max_abs']:.3f} | {d['vwap_ratio_mean']:.5f} | {d['zone_old']:.2%} | "
                 f"{d['zone_new']:.2%} | {d['zone_changed']:.2%} | {d['entered']:.2%} | {d['left']:.2%} |")
    open(os.path.join(out_dir, "vwap_diff.md"), "w").write("\n".join(L) + "\n")
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=["filters", "check", "vwapdiff"])
    a = ap.parse_args()
    if a.cmd == "filters":
        snap = cmd_filters()
        for s, f in snap["symbols"].items():
            print(s, f)
        return
    if a.cmd == "vwapdiff":
        print(open(os.path.join("reports/harvester-v2-1", "vwap_diff.md")).read() if cmd_vwapdiff() else "")
        return
    sys.exit(1 if cmd_check() else 0)


if __name__ == "__main__":
    main()
