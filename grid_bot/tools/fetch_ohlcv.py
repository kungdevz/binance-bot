"""
Download public historical klines (market data only, no API keys) from data-api.binance.vision
into a backtest CSV (Time,Open,High,Low,Close,Volume).

    python -m grid_bot.tools.fetch_ohlcv BNBUSDT --interval 1h --days 730
    # USDT-M perpetual klines + funding (public archive files on data.binance.vision):
    python -m grid_bot.tools.fetch_ohlcv BNBUSDT --interval 1h --days 730 --futures
    # Pyramid grid data: exact date window + USDT quote volume column (opt-in; default columns unchanged)
    python -m grid_bot.tools.fetch_ohlcv BTCUSDT --quote-volume --start 2017-01-01 --end 2026-12-22 --out data/BTCUSDT_1h_full.csv
    # behind a TLS-intercepting proxy: EXTRA_CA_BUNDLE=/path/to/corp-ca.crt python -m ...
"""
import argparse
import io
import os
import tempfile
import time
import zipfile
from datetime import datetime, timedelta, timezone
from typing import List, Optional

import pandas as pd
import requests

BASE = "https://data-api.binance.vision/api/v3/klines"


def _verify_path():
    """certifi bundle + optional corporate CA (EXTRA_CA_BUNDLE)."""
    extra = os.getenv("EXTRA_CA_BUNDLE")
    if not extra:
        return True
    import certifi

    bundle = tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False)
    bundle.write(open(certifi.where()).read() + "\n" + open(extra).read())
    bundle.close()
    return bundle.name


def klines_to_frame(rows: list, quote_volume: bool = False) -> pd.DataFrame:
    """
    Binance kline rows → DataFrame. Fields: 0 open time, 1-5 OHLCV, 7 quote (USDT) volume, 9 taker buy base volume.
    The QuoteVolume column is added only when asked, so existing CSVs keep their columns.
    """
    cols = ["Time", "Open", "High", "Low", "Close", "Volume", "TakerBuyVolume"] + (["QuoteVolume"] if quote_volume else [])
    data = [[pd.to_datetime(k[0], unit="ms"), *map(float, k[1:6]), float(k[9])] + ([float(k[7])] if quote_volume else []) for k in rows]
    df = pd.DataFrame(data, columns=cols)
    return df.drop_duplicates("Time").sort_values("Time").reset_index(drop=True)


def date_window_ms(start: str, end: str) -> tuple:
    """UTC dates YYYY-MM-DD → (start ms inclusive, end ms inclusive = end date 00:00 minus 1 ms)."""
    to_ms = lambda d: int(datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)
    return to_ms(start), to_ms(end) - 1


def fetch(symbol: str, interval: str, start_ms: int, end_ms: int, quote_volume: bool = False) -> pd.DataFrame:
    verify = _verify_path()
    rows, cursor = [], start_ms
    while cursor < end_ms:
        r = requests.get(BASE, params={"symbol": symbol, "interval": interval, "startTime": cursor, "endTime": end_ms, "limit": 1000}, timeout=30, verify=verify)
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        rows.extend(batch)
        nxt = int(batch[-1][0]) + 1
        if nxt <= cursor:
            break
        cursor = nxt
        time.sleep(0.1)  # be polite to the public endpoint
    return klines_to_frame(rows, quote_volume=quote_volume)


# ----------------------------------------------------------------------
# USDT-M futures: public archive files on data.binance.vision (no API host, no keys)
# ----------------------------------------------------------------------
ARCHIVE = "https://data.binance.vision/data/futures/um"


def _zip_csv(url: str, verify) -> Optional[pd.DataFrame]:
    r = requests.get(url, timeout=60, verify=verify)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        raw = z.read(z.namelist()[0]).decode()
    first = raw.split("\n", 1)[0]
    header = 0 if any(ch.isalpha() for ch in first.split(",")[0]) else None
    return pd.read_csv(io.StringIO(raw), header=header)


def _months(start: datetime, end: datetime) -> List[datetime]:
    out, cur = [], datetime(start.year, start.month, 1, tzinfo=timezone.utc)
    while cur <= end:
        out.append(cur)
        cur = datetime(cur.year + (cur.month // 12), cur.month % 12 + 1, 1, tzinfo=timezone.utc)
    return out


def _days(month: datetime, end: datetime) -> List[datetime]:
    out, cur = [], month
    while cur.month == month.month and cur < end:
        out.append(cur)
        cur += timedelta(days=1)
    return out


def _archive_frames(kind: str, symbol: str, interval: Optional[str], start: datetime, end: datetime, verify) -> List[pd.DataFrame]:
    """Monthly files where published, else daily files for that month (current month)."""
    frames = []
    for m in _months(start, end):
        tag = m.strftime("%Y-%m")
        path = f"{kind}/{symbol}/{interval}/{symbol}-{interval}-{tag}.zip" if interval else f"{kind}/{symbol}/{symbol}-{kind}-{tag}.zip"
        df = _zip_csv(f"{ARCHIVE}/monthly/{path}", verify)
        if df is None and interval:
            for d in _days(m, end):
                dtag = d.strftime("%Y-%m-%d")
                ddf = _zip_csv(f"{ARCHIVE}/daily/{kind}/{symbol}/{interval}/{symbol}-{interval}-{dtag}.zip", verify)
                if ddf is not None:
                    frames.append(ddf)
        elif df is not None:
            frames.append(df)
        time.sleep(0.05)
    return frames


def _ms(col: pd.Series) -> pd.Series:
    col = col.astype("int64")
    return col.where(col < 10**14, col // 1000)  # some archives use microseconds


def fetch_futures_klines(symbol: str, interval: str, start: datetime, end: datetime, verify) -> pd.DataFrame:
    frames = _archive_frames("klines", symbol, interval, start, end, verify)
    df = pd.concat([f.iloc[:, :6].set_axis(["t", "o", "h", "l", "c", "v"], axis=1) for f in frames], ignore_index=True)
    df["t"] = _ms(df["t"])
    df = df[(df["t"] >= int(start.timestamp() * 1000)) & (df["t"] < int(end.timestamp() * 1000))]
    out = pd.DataFrame({"Time": pd.to_datetime(df["t"], unit="ms"), "Open": df["o"].astype(float), "High": df["h"].astype(float), "Low": df["l"].astype(float), "Close": df["c"].astype(float), "Volume": df["v"].astype(float)})
    return out.drop_duplicates("Time").sort_values("Time").reset_index(drop=True)


def fetch_funding(symbol: str, start: datetime, end: datetime, verify) -> pd.DataFrame:
    """
    Published funding rates (monthly files). Months not published yet (the current month) are filled
    with one rate per 8h slot (00/08/16 UTC) equal to the mean of the last 90 published rates (≈ 30 days);
    column `Estimated` marks those rows. (An estimate from the hourly premium index was tested and
    over-estimated Nov-2026 BNB funding by ~4x, so it is not used.)
    """
    rows = []
    for m in _months(start, end):
        df = _zip_csv(f"{ARCHIVE}/monthly/fundingRate/{symbol}/{symbol}-fundingRate-{m.strftime('%Y-%m')}.zip", verify)
        if df is None:
            continue
        for ts, rate in zip(_ms(df.iloc[:, 0]), df.iloc[:, -1].astype(float)):
            rows.append((int(ts) // 1000 * 1000, float(rate), False))
    df = pd.DataFrame(rows, columns=["Time", "Rate", "Estimated"]).drop_duplicates("Time").sort_values("Time")
    slot = 8 * 3_600_000
    hi = int(end.timestamp() * 1000)
    if not df.empty:
        fill_rate = float(df["Rate"].tail(90).mean())
        t = (int(df["Time"].iloc[-1]) // slot + 1) * slot
        extra = []
        while t < hi:
            extra.append((t, fill_rate, True))
            t += slot
        df = pd.concat([df, pd.DataFrame(extra, columns=df.columns)], ignore_index=True)
    lo = int(start.timestamp() * 1000)
    return df[(df["Time"] >= lo) & (df["Time"] < hi)].reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("symbol", help="Binance symbol without slash, e.g. BNBUSDT")
    ap.add_argument("--interval", default="1h")
    ap.add_argument("--days", type=int, default=730)
    ap.add_argument("--out", default=None, help="default data/<SYMBOL>_<interval>_<days>d.csv")
    ap.add_argument("--futures", action="store_true", help="USDT-M perpetual klines + funding from data.binance.vision")
    ap.add_argument("--quote-volume", action="store_true", help="add a QuoteVolume column (kline field 7, USDT volume); spot only")
    ap.add_argument("--start", default=None, help="UTC start date YYYY-MM-DD (overrides --days; needs --end)")
    ap.add_argument("--end", default=None, help="UTC end date YYYY-MM-DD, exclusive")
    a = ap.parse_args()
    if bool(a.start) != bool(a.end):
        ap.error("--start and --end go together")
    if a.start:
        start, end = date_window_ms(a.start, a.end)
    else:
        end = int(time.time() * 1000)
        start = end - a.days * 86_400_000
    if a.futures:
        verify = _verify_path()
        s_dt, e_dt = datetime.fromtimestamp(start / 1000, tz=timezone.utc), datetime.fromtimestamp(end / 1000, tz=timezone.utc)
        k = fetch_futures_klines(a.symbol, a.interval, s_dt, e_dt, verify)
        kout = a.out or f"data/{a.symbol}_PERP_{a.interval}_{a.days}d.csv"
        os.makedirs(os.path.dirname(kout) or ".", exist_ok=True)
        k.to_csv(kout, index=False)
        f = fetch_funding(a.symbol, s_dt, e_dt, verify)
        fout = kout.replace(f"_PERP_{a.interval}_", "_FUNDING_")
        f.to_csv(fout, index=False)
        print(f"{kout}: {len(k)} rows {k.Time.min()} → {k.Time.max()}")
        print(f"{fout}: {len(f)} rows, estimated={int(f['Estimated'].sum())}, mean rate={f['Rate'].mean():.6f}")
        return
    df = fetch(a.symbol, a.interval, start, end, quote_volume=a.quote_volume)
    out = a.out or f"data/{a.symbol}_{a.interval}_{a.days}d.csv"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    df.to_csv(out, index=False)
    print(f"{out}: {len(df)} rows {df.Time.min()} → {df.Time.max()}")


if __name__ == "__main__":
    main()
