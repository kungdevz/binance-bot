"""
Tick-level footprint features per 1h candle from Binance public aggTrades (order-flow step 2).

    python -m grid_bot.tools.footprint download BNBUSDT --start 2024-12 --end 2026-12   # zips → data/aggtrades/
    python -m grid_bot.tools.footprint build BNBUSDT                                    # → data/BNBUSDT_FOOTPRINT_1h.csv
    python -m grid_bot.tools.footprint merge data/BNBUSDT_1h_730d.csv data/BNBUSDT_FOOTPRINT_1h.csv  # → *_fp.csv

aggTrades columns: agg_id, price, qty, first_id, last_id, time (µs in recent files, ms in old ones),
is_buyer_maker, is_best_match. is_buyer_maker=True → the SELLER was the aggressor (market sell = "bid" volume),
False → market buy ("ask" volume).

Per candle (fixed rules, decided before testing):
- price levels: bucket width = 0.05% of the candle's first trade price
- buy/sell imbalance (diagonal): ask[i] ≥ 3 × bid[i−1] (buy) / bid[i] ≥ 3 × ask[i+1] (sell), own side ≥ 1% of candle volume
- stack_buy / stack_sell: longest run of consecutive levels with the same imbalance
- bull_absorb: aggressive selling in the lowest 3 levels ≥ 20% of candle volume AND close in the upper half of the range
- bear_absorb: aggressive buying in the highest 3 levels ≥ 20% of candle volume AND close in the lower half
"""
from __future__ import annotations

import argparse
import io
import os
import time
import zipfile
from datetime import datetime, timedelta, timezone
from typing import Dict, List

import numpy as np
import pandas as pd
import requests

from grid_bot.tools.fetch_ohlcv import _verify_path

SPOT = "https://data.binance.vision/data/spot"
OUT_DIR = "data/aggtrades"
HOUR_MS = 3_600_000

BUCKET_PCT = 0.0005
IMB_RATIO = 3.0
IMB_MIN_SHARE = 0.01
EDGE_LEVELS = 3
ABSORB_SHARE = 0.20


# ----------------------------------------------------------------------
# download
# ----------------------------------------------------------------------
def _get(url: str, path: str, verify) -> bool:
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return True
    for attempt in range(6):  # the archive sometimes answers 5xx / drops the connection
        try:
            r = requests.get(url, timeout=300, verify=verify, stream=True)
            if r.status_code == 404:
                return False
            r.raise_for_status()
            tmp = path + ".part"
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
            os.replace(tmp, path)
            return True
        except (requests.HTTPError, requests.ConnectionError, requests.Timeout) as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status is not None and status < 500:
                raise
            wait = 5 * 2**attempt
            print(f"retry {attempt + 1}/6 in {wait}s: {e}", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"download failed after retries: {url}")


def download(symbol: str, start: str, end: str) -> List[str]:
    """Monthly zips from start..end (YYYY-MM); a month that is not published yet falls back to daily zips."""
    verify = _verify_path()
    os.makedirs(OUT_DIR, exist_ok=True)
    files = []
    cur = datetime.strptime(start, "%Y-%m").replace(tzinfo=timezone.utc)
    last = datetime.strptime(end, "%Y-%m").replace(tzinfo=timezone.utc)
    today = datetime.now(timezone.utc)
    while cur <= last:
        tag = cur.strftime("%Y-%m")
        path = f"{OUT_DIR}/{symbol}-aggTrades-{tag}.zip"
        if _get(f"{SPOT}/monthly/aggTrades/{symbol}/{symbol}-aggTrades-{tag}.zip", path, verify):
            files.append(path)
            print("month", tag, os.path.getsize(path) // 2**20, "MB", flush=True)
        else:
            d = cur
            while d.month == cur.month and d < today - timedelta(days=1):
                dtag = d.strftime("%Y-%m-%d")
                dpath = f"{OUT_DIR}/{symbol}-aggTrades-{dtag}.zip"
                if _get(f"{SPOT}/daily/aggTrades/{symbol}/{symbol}-aggTrades-{dtag}.zip", dpath, verify):
                    files.append(dpath)
                d += timedelta(days=1)
            print("daily files for", tag, flush=True)
        cur = datetime(cur.year + cur.month // 12, cur.month % 12 + 1, 1, tzinfo=timezone.utc)
    return files


# ----------------------------------------------------------------------
# features
# ----------------------------------------------------------------------
def _longest_run(mask: np.ndarray) -> int:
    best = run = 0
    for m in mask:
        run = run + 1 if m else 0
        best = max(best, run)
    return best


def candle_features(price: np.ndarray, qty: np.ndarray, seller_aggressor: np.ndarray) -> Dict[str, float]:
    """Footprint features for the trades of ONE candle (in time order)."""
    total = float(qty.sum())
    first, last = float(price[0]), float(price[-1])
    hi, lo = float(price.max()), float(price.min())
    width = first * BUCKET_PCT
    # small epsilon: prices on an exact bucket edge (e.g. 100.10 / 0.05 = 2001.9999…) must not fall one level down
    idx = np.floor(price / width + 1e-9).astype(np.int64)
    base = idx.min()
    n = int(idx.max() - base + 1)
    ask = np.bincount(idx - base, weights=np.where(seller_aggressor, 0.0, qty), minlength=n)  # market buys
    bid = np.bincount(idx - base, weights=np.where(seller_aggressor, qty, 0.0), minlength=n)  # market sells
    min_vol = IMB_MIN_SHARE * total
    # diagonal imbalances: level i vs the opposite side one level away
    buy_imb = np.zeros(n, dtype=bool)
    sell_imb = np.zeros(n, dtype=bool)
    if n > 1:
        buy_imb[1:] = (ask[1:] >= min_vol) & (ask[1:] >= IMB_RATIO * bid[:-1])
        sell_imb[:-1] = (bid[:-1] >= min_vol) & (bid[:-1] >= IMB_RATIO * ask[1:])
    close_pos = (last - lo) / (hi - lo) if hi > lo else 0.5
    k = min(EDGE_LEVELS, n)
    low_sell_share = float(bid[:k].sum()) / total if total > 0 else 0.0
    high_buy_share = float(ask[-k:].sum()) / total if total > 0 else 0.0
    poc = (int((ask + bid).argmax()) + base + 0.5) * width
    return {
        "fp_buy_vol": float(ask.sum()),
        "fp_sell_vol": float(bid.sum()),
        "fp_levels": n,
        "fp_stack_buy": _longest_run(buy_imb),
        "fp_stack_sell": _longest_run(sell_imb),
        "fp_low_sell_share": round(low_sell_share, 4),
        "fp_high_buy_share": round(high_buy_share, 4),
        "fp_close_pos": round(close_pos, 4),
        "fp_poc": poc,
        "fp_bull_absorb": int(low_sell_share >= ABSORB_SHARE and close_pos >= 0.5),
        "fp_bear_absorb": int(high_buy_share >= ABSORB_SHARE and close_pos <= 0.5),
    }


def _read_zip(path: str) -> pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        name = z.namelist()[0]
        with z.open(name) as fh:
            head = fh.read(200).decode()
    has_header = head[:1].isalpha()
    df = pd.read_csv(path, compression="zip", header=0 if has_header else None, usecols=[1, 2, 5, 6], names=None if has_header else ["agg_id", "price", "qty", "first", "last", "time", "maker", "best"])
    df.columns = ["price", "qty", "time", "maker"]
    t = df["time"].astype("int64")
    df["time_ms"] = np.where(t > 10**14, t // 1000, t)  # µs → ms
    df["maker"] = df["maker"].astype(str).str.lower().eq("true")
    return df[["time_ms", "price", "qty", "maker"]]


def build(symbol: str) -> str:
    files = sorted(f for f in os.listdir(OUT_DIR) if f.startswith(f"{symbol}-aggTrades-") and f.endswith(".zip"))
    rows = []
    for f in files:
        t0 = time.time()
        df = _read_zip(os.path.join(OUT_DIR, f))
        df["hour"] = df["time_ms"] // HOUR_MS
        price = df["price"].to_numpy(float)
        qty = df["qty"].to_numpy(float)
        maker = df["maker"].to_numpy(bool)
        hours = df["hour"].to_numpy(np.int64)
        cuts = np.flatnonzero(np.diff(hours)) + 1
        starts = np.concatenate([[0], cuts])
        ends = np.concatenate([cuts, [len(df)]])
        for s, e in zip(starts, ends):
            feat = candle_features(price[s:e], qty[s:e], maker[s:e])
            feat["Time"] = pd.to_datetime(int(hours[s]) * HOUR_MS, unit="ms")
            rows.append(feat)
        print(f"{f}: {len(df):,} trades, {len(starts)} candles, {time.time() - t0:.1f}s", flush=True)
    out = pd.DataFrame(rows).drop_duplicates("Time").sort_values("Time")
    path = f"data/{symbol}_FOOTPRINT_1h.csv"
    out[["Time"] + [c for c in out.columns if c != "Time"]].to_csv(path, index=False)
    print(path, len(out), "candles")
    return path


def merge(spot_csv: str, fp_csv: str) -> str:
    spot = pd.read_csv(spot_csv, parse_dates=["Time"])
    fp = pd.read_csv(fp_csv, parse_dates=["Time"])
    m = spot.merge(fp, on="Time", how="left")
    out = spot_csv.replace(".csv", "_fp.csv")
    m.to_csv(out, index=False)
    print(out, len(m), "rows; candles without footprint:", int(m["fp_levels"].isna().sum()))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download")
    d.add_argument("symbol")
    d.add_argument("--start", required=True)
    d.add_argument("--end", required=True)
    b = sub.add_parser("build")
    b.add_argument("symbol")
    m = sub.add_parser("merge")
    m.add_argument("spot_csv")
    m.add_argument("fp_csv")
    a = ap.parse_args()
    if a.cmd == "download":
        download(a.symbol, a.start, a.end)
    elif a.cmd == "build":
        build(a.symbol)
    else:
        merge(a.spot_csv, a.fp_csv)


if __name__ == "__main__":
    main()
