"""
Backtest study tool: run backtests with per-bar equity, pick market-regime windows, sweep parameters.
Uses the real BacktestGridStrategy and DynamoDB (Local) with a throw-away table prefix per run.

    # one run → reports/<name>/ (summary.json, equity.svg)
    python -m grid_bot.tools.backtest_report run data/BNBUSDT_1h.csv --name bnb-baseline

    # cut up/down/sideways windows out of long histories → data/windows/*.csv
    python -m grid_bot.tools.backtest_report windows data/BNBUSDT_1h_730d.csv data/BTCUSDT_1h_730d.csv --bars 1500

    # parameter sweep over CSVs → reports/<name>/results.json + results.md
    python -m grid_bot.tools.backtest_report sweep data/windows/*.csv --name sweep --atr 1.0 1.5 2.0 --levels 5 10 --reserve 0.2 0.3 \
        --modes liquidate carry carry_all --futures off on

Env: DYNAMODB_ENDPOINT_URL (e.g. http://127.0.0.1:8000), AWS_REGION, dummy AWS keys for DynamoDB Local.
"""
from __future__ import annotations

import argparse
import itertools
import json
import glob
import os
import re
import time
import uuid
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List

import pandas as pd

DEFAULTS = {"initial_capital": 1000.0, "grid_levels": 10, "atr_multiplier": 1.0, "reserve_ratio": 0.3, "order_size_usdt": 0.0, "recenter_mode": "liquidate", "futures": False, "of_gate": "off", "warmup_bars": 100, "hedge": True, "spacing_mode": "atr", "tp_spacings": 1.0}

VARIANT_KEYS = ("recenter_mode", "of_gate", "spacing_mode", "hedge", "tp_spacings")


def parse_variant(spec: str) -> dict:
    """mode:gate[:spacing[:hedge on|off[:tp]]] e.g. carry_all:buy:vp:off:2"""
    parts = spec.split(":")
    out = {"recenter_mode": parts[0], "of_gate": parts[1] if len(parts) > 1 else "off"}
    if len(parts) > 2:
        out["spacing_mode"] = parts[2]
    if len(parts) > 3:
        out["hedge"] = parts[3] == "on"
    if len(parts) > 4:
        out["tp_spacings"] = float(parts[4])
    return out


def _csv_time_range(path: str) -> tuple:
    """(first Time, last Time) of a CSV with a leading Time column, read without loading the file."""
    with open(path, "rb") as f:
        f.readline()
        first = f.readline().decode().split(",")[0]
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - 4096))
        last = f.read().decode().strip().splitlines()[-1].split(",")[0]
    return first, last


def futures_files(csv_path: str) -> tuple:
    """
    data/<SYM>_... → (data/<SYM>_PERP_1h_<N>d.csv, data/<SYM>_FUNDING_<N>d.csv) from fetch_ohlcv --futures.
    Picks the shortest pair whose perp candles cover the CSV's time range (730d first, so earlier studies are
    unchanged); a hold-out CSV from before the 730-day window uses a longer download.
    """
    sym = os.path.basename(csv_path).split("_")[0]
    lo, hi = _csv_time_range(csv_path)
    pairs = []
    for fut in glob.glob(f"data/{sym}_PERP_1h_*d.csv"):
        days = fut.rsplit("_", 1)[1][:-5]
        fnd = f"data/{sym}_FUNDING_{days}d.csv"
        if days.isdigit() and os.path.exists(fnd):
            pairs.append((int(days), fut, fnd))
    for _, fut, fnd in sorted(pairs):
        f_lo, f_hi = _csv_time_range(fut)
        if f_lo <= lo and hi <= f_hi:
            return fut, fnd
    raise FileNotFoundError(f"futures data for {sym} covering {lo} → {hi} missing: run python -m grid_bot.tools.fetch_ohlcv {sym} --futures --days <N>")


# ----------------------------------------------------------------------
# single run
# ----------------------------------------------------------------------
class _RecLogger:
    def __init__(self):
        self.lines: List[tuple] = []

    def log(self, message, level="INFO", env=None):
        self.lines.append((level, message))


def run_backtest(csv_path: str, params: Dict[str, Any] | None = None, keep_tables: bool = False) -> Dict[str, Any]:
    """Run one backtest; returns metrics + equity curve. Tables use a unique backtest_ prefix and are dropped after."""
    p = {**DEFAULTS, **(params or {})}
    prefix = f"backtest_{uuid.uuid4().hex[:8]}_"
    os.environ["DYNAMODB_TABLE_PREFIX"] = prefix
    os.environ.setdefault("BACKTEST_RESET", "true")
    os.environ["BACKTEST_WARMUP_BARS"] = str(int(p["warmup_bars"]))

    from grid_bot.backtest_strategy import BacktestGridStrategy

    class Recorder(BacktestGridStrategy):
        def on_bar(self, timestamp_ms, open_price, high, low, close, volume, hist_df=None, taker_buy_volume=None, bar_features=None):
            super().on_bar(timestamp_ms, open_price, high, low, close, volume, hist_df, taker_buy_volume, bar_features)
            if self.hedge_position and not self.positions:
                self.naked_hedge_bars += 1
            self.curve.append((timestamp_ms, close, self._calc_equity(close), len(self.positions) > 0))

    lg = _RecLogger()
    fut, fnd = futures_files(csv_path) if p["futures"] else (None, None)
    bt = Recorder(
        symbol="BNB/USDT", symbol_future="BNB/USDT", initial_capital=p["initial_capital"], grid_levels=int(p["grid_levels"]), atr_multiplier=p["atr_multiplier"],
        reserve_ratio=p["reserve_ratio"], logger=lg, order_size_usdt=p["order_size_usdt"], recenter_mode=p["recenter_mode"], futures_file=fut, funding_file=fnd, of_gate=p["of_gate"], hedge_enabled=bool(p["hedge"]), spacing_mode=p["spacing_mode"], tp_spacings=float(p["tp_spacings"]),
    )
    bt.curve = []
    bt.naked_hedge_bars = 0
    t0 = time.time()
    try:
        bt._run(csv_path)
    finally:
        if not keep_tables:
            for repo in (bt.grid_db, bt.ohlcv_db, bt.spot_orders_db, bt.futures_db, bt.acc_balance_db):
                try:
                    repo.drop_table()
                except Exception:
                    pass
    return _metrics(csv_path, p, bt, lg, time.time() - t0)


def _metrics(csv_path, p, bt, lg, elapsed) -> Dict[str, Any]:
    curve = pd.DataFrame(bt.curve, columns=["ts", "close", "equity", "in_market"])
    curve["dd"] = curve["equity"] / curve["equity"].cummax() - 1
    c0, c1 = float(curve["close"].iloc[0]), float(curve["close"].iloc[-1])
    cap = float(p["initial_capital"])
    msgs = [m for _, m in lg.lines]

    def count(pat):
        return sum(1 for m in msgs if re.search(pat, m))

    def pnl_of(lines):
        return [float(re.search(r"pnl=([-\d.e]+)", m).group(1)) for m in lines]

    tp = pnl_of([m for m in msgs if "Grid SELL:" in m])
    hedge = [m for m in msgs if "[HEDGE] CLOSE reason=" in m]
    buy_fees = sum(float(re.search(r"fee=([-\d.e]+)", m).group(1)) for m in msgs if "Grid BUY filled" in m)
    last_px = c1
    unreal = sum((last_px - x.entry_price) * x.qty for x in bt.positions)
    realized = float(bt.realized_grid_profit)
    hedge_closed = sum(pnl_of(hedge))
    hedge_open = float(bt._hedge_unrealized(last_px)) if bt.hedge_position else 0.0
    funding = float(getattr(bt, "funding_pnl", 0.0))
    final_eq = float(curve["equity"].iloc[-1])
    # F20: equity change must equal the sum of the parts (closed + open hedge included)
    gap = (final_eq - cap) - (realized + hedge_closed + hedge_open + funding - buy_fees + unreal)
    fmt = lambda ms: datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
    return {
        "dataset": os.path.basename(csv_path),
        "period": [fmt(curve["ts"].iloc[0]), fmt(curve["ts"].iloc[-1])],
        "bars": len(curve),
        "params": p,
        "elapsed_s": round(elapsed, 1),
        "price_change_pct": round((c1 / c0 - 1) * 100, 2),
        "final_equity": round(float(curve["equity"].iloc[-1]), 2),
        "return_pct": round((curve["equity"].iloc[-1] / cap - 1) * 100, 2),
        "max_drawdown_pct": round(float(curve["dd"].min()) * 100, 2),
        "buy_hold_pct": round((c1 / c0 - 1) * 100, 2),
        "buy_hold_spot_share_pct": round((c1 / c0 - 1) * (1 - 2 * float(p["reserve_ratio"])) * 100, 2),
        "time_in_market_pct": round(100 * float(curve["in_market"].mean()), 1),
        "grid_tp_sells": len(tp),
        "grid_tp_pnl": round(sum(tp), 2),
        "forced_exit_pnl": round(realized - sum(tp), 2),  # recenter/rebalance/emergency sells (after sell fees)
        "hedge_pnl": round(hedge_closed, 2),
        "hedge_open_pnl": round(hedge_open, 2),
        "cashflow_gap": round(gap, 2),
        "hedge_naked_bars": int(getattr(bt, "naked_hedge_bars", 0)),
        "funding_pnl": round(float(getattr(bt, "funding_pnl", 0.0)), 2),
        "funding_events": int(getattr(bt, "funding_events", 0)),
        "carried_positions_end": len(bt.positions),
        "of_blocked_bar_pct": round(100 * getattr(bt, "of_blocked_bars", 0) / max(1, len(curve)), 1),
        "of_exits": int(getattr(bt, "of_exits", 0)),
        "fp_activations": int(getattr(bt, "fp_activations", 0)),
        "fp_deactivations": int(getattr(bt, "fp_deactivations", 0)),
        "hedge_closes": dict(Counter(re.search(r"reason=(\w+)", m).group(1) for m in hedge)),
        "buy_fees": round(buy_fees, 2),
        "unrealized": round(unreal, 2),
        "grid_buys": count(r"Grid BUY filled"),
        "full_recenters": count(r"\[GRID\] recentered"),
        # downtrend recenter: events = outcomes (pending / no hedge); calls = every _recenter_downtrend entry
        # (also when carry_all sells nothing); partial_sells = real half-sell fills; grid_rebuilds = all F19 rebuilds
        "down_recenter_events": count(r"recenter DOWN pending|recenter DOWN: no hedge open|recenter DOWN \(spot-only\)"),
        "down_recenter_calls": count(r"\[GRID\] recenter_downtrend: cancel open BUY"),
        "down_partial_sells": count(r"\[RECENTER_DOWN\]\[PAPER\] partial SELL"),
        "grid_rebuilds": count(r"recenter DOWN: no hedge open, rebuild grid at|recenter DOWN dropped by hedge"),
        "down_rebuilds_after_hedge": count(r"recenter DOWN dropped by hedge"),
        "recovery_entries": count(r"ENTER recovery_mode"),
        "errors": sum(1 for lvl, _ in lg.lines if lvl == "ERROR"),
        "_curve": curve[["ts", "close", "equity"]].values.tolist(),
    }


# ----------------------------------------------------------------------
# chart
# ----------------------------------------------------------------------
def equity_svg(result: Dict[str, Any], title: str) -> str:
    curve = result["_curve"]
    ts = [r[0] for r in curve]
    px = [r[1] for r in curve]
    eq = [r[2] for r in curve]
    cap = result["params"]["initial_capital"]
    bh = [cap * x / px[0] for x in px]
    W, H, L, R, T, B = 900, 420, 70, 20, 40, 60
    lo, hi = min(min(eq), min(bh)), max(max(eq), max(bh))
    pad = (hi - lo) * 0.08 or 10
    ymin, ymax = lo - pad, hi + pad
    X = lambda i: L + (W - L - R) * i / max(1, len(curve) - 1)
    Y = lambda v: T + (H - T - B) * (ymax - v) / (ymax - ymin)
    step = max(1, len(curve) // 160)

    def line(vals, color, width):
        pts = " ".join(f"{X(i):.0f},{Y(v):.0f}" for i, v in enumerate(vals) if i % step == 0 or i == len(vals) - 1)
        return f'<polyline fill="none" stroke="{color}" stroke-width="{width}" points="{pts}"/>'

    ticks = [ymin + (ymax - ymin) * k / 5 for k in range(6)]
    g = "".join(f'<line x1="{L}" x2="{W-R}" y1="{Y(v):.0f}" y2="{Y(v):.0f}" stroke="#e5e7eb"/><text x="{L-8}" y="{Y(v)+4:.0f}" text-anchor="end" font-size="11" fill="#6b7280">{v:.0f}</text>' for v in ticks)
    g += "".join(
        f'<text x="{X(i):.0f}" y="{H-B+18}" text-anchor="middle" font-size="11" fill="#6b7280">{datetime.fromtimestamp(ts[i]/1000, tz=timezone.utc).strftime("%b %d")}</text>'
        for i in range(0, len(curve), max(1, len(curve) // 6))
    )
    r = result
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif"><rect width="{W}" height="{H}" fill="white"/>'
        f'<text x="{L}" y="24" font-size="15" font-weight="bold" fill="#111827">{title}</text>{g}'
        f'<line x1="{L}" x2="{W-R}" y1="{Y(cap):.0f}" y2="{Y(cap):.0f}" stroke="#9ca3af" stroke-dasharray="4 4"/>'
        f'{line(bh, "#ef4444", 1.5)}{line(eq, "#2563eb", 2.5)}'
        f'<rect x="{W-R-260}" y="{T+8}" width="250" height="52" fill="white" stroke="#e5e7eb"/>'
        f'<line x1="{W-R-248}" x2="{W-R-224}" y1="{T+26}" y2="{T+26}" stroke="#2563eb" stroke-width="2.5"/><text x="{W-R-216}" y="{T+30}" font-size="12">Grid bot: {eq[-1]:.2f} ({r["return_pct"]:+.2f}%)</text>'
        f'<line x1="{W-R-248}" x2="{W-R-224}" y1="{T+46}" y2="{T+46}" stroke="#ef4444" stroke-width="1.5"/><text x="{W-R-216}" y="{T+50}" font-size="12">Buy &amp; hold: {bh[-1]:.2f} ({r["buy_hold_pct"]:+.2f}%)</text>'
        f'<text x="{L}" y="{H-12}" font-size="11" fill="#6b7280">{r["period"][0]} to {r["period"][1]}, {r["bars"]} bars, max drawdown {r["max_drawdown_pct"]}%. {r["dataset"]}</text></svg>'
    )


# ----------------------------------------------------------------------
# regime windows
# ----------------------------------------------------------------------
def pick_windows(csv_path: str, bars: int, out_dir: str, warmup: int = 100) -> List[Dict[str, Any]]:
    """Pick the strongest up, strongest down and flattest window of `bars` traded bars (+ warm-up)."""
    df = pd.read_csv(csv_path)
    n = bars + warmup
    if len(df) < n:
        return []
    close = df["Close"].to_numpy()
    starts = range(0, len(df) - n + 1, 24)
    stats = []
    for s in starts:
        c0, c1 = close[s + warmup], close[s + n - 1]
        seg = close[s + warmup : s + n]
        stats.append((s, c1 / c0 - 1, (seg.max() - seg.min()) / seg.mean()))
    up = max(stats, key=lambda x: x[1])
    down = min(stats, key=lambda x: x[1])
    flat = min(stats, key=lambda x: abs(x[1]) + 0.25 * x[2])  # small net move and narrow range
    base = os.path.basename(csv_path).split("_")[0]
    os.makedirs(out_dir, exist_ok=True)
    out = []
    for regime, (s, chg, rng) in (("up", up), ("down", down), ("sideways", flat)):
        path = os.path.join(out_dir, f"{base}_{regime}.csv")
        df.iloc[s : s + n].to_csv(path, index=False)
        out.append({"file": path, "regime": regime, "start": str(df["Time"].iloc[s + warmup]), "end": str(df["Time"].iloc[s + n - 1]), "change_pct": round(float(chg) * 100, 2), "range_pct": round(float(rng) * 100, 2)})
    return out


# ----------------------------------------------------------------------
# non-overlapping tiles with threshold labels
# ----------------------------------------------------------------------
TILE_RULES = {"down": -10.0, "up": 10.0, "sideways": 3.0}  # % net change over the traded bars


def label_change(chg_pct: float) -> str:
    if chg_pct <= TILE_RULES["down"]:
        return "down"
    if chg_pct >= TILE_RULES["up"]:
        return "up"
    if abs(chg_pct) <= TILE_RULES["sideways"]:
        return "sideways"
    return "drift"


def tile_windows(csv_path: str, bars: int, out_dir: str, warmup: int = 100) -> List[Dict[str, Any]]:
    """
    Cut back-to-back blocks whose TRADED bars do not overlap (each block = previous `warmup` bars + `bars`).
    Every block is labeled by net change (TILE_RULES) and by the strategy's own EMA trend rule
    (share of bars with price<EMA14<EMA50<EMA200 = down, price>EMA14>EMA50 = up; EMAs on the full history).
    """
    df = pd.read_csv(csv_path)
    close = df["Close"].astype(float)
    e14, e50, e200 = (close.ewm(span=s, adjust=False).mean() for s in (14, 50, 200))
    ema_down = (close < e14) & (e14 < e50) & (e50 < e200)
    ema_up = (close > e14) & (e14 > e50)
    sym = os.path.basename(csv_path).split("_")[0]
    os.makedirs(out_dir, exist_ok=True)
    out, i, k = [], warmup, 0
    while i + bars <= len(df):
        seg = close.iloc[i : i + bars]
        chg = (seg.iloc[-1] / seg.iloc[0] - 1) * 100
        rng = (seg.max() - seg.min()) / seg.mean() * 100
        path = os.path.join(out_dir, f"{sym}_t{k:02d}.csv")
        df.iloc[i - warmup : i + bars].to_csv(path, index=False)
        out.append(
            {
                "file": path,
                "dataset": os.path.basename(path),
                "symbol": sym,
                "block": k,
                "start": str(df["Time"].iloc[i]),
                "end": str(df["Time"].iloc[i + bars - 1]),
                "change_pct": round(float(chg), 2),
                "range_pct": round(float(rng), 2),
                "label": label_change(float(chg)),
                "ema_down_share_pct": round(float(ema_down.iloc[i : i + bars].mean()) * 100, 1),
                "ema_up_share_pct": round(float(ema_up.iloc[i : i + bars].mean()) * 100, 1),
            }
        )
        i += bars
        k += 1
    return out


def variant_name(p: Dict[str, Any]) -> str:
    """Readable variant label; only non-default parts are shown (defaults: hedge on, atr spacing, tp 1)."""
    name = p["recenter_mode"]
    if p.get("of_gate", "off") != "off":
        name += f"+gate:{p['of_gate']}"
    if p.get("spacing_mode", "atr") != "atr":
        name += f"+{p['spacing_mode']}"
    if not p.get("hedge", True):
        name += "+nohedge"
    if float(p.get("tp_spacings", 1.0)) != 1.0:
        name += f"+tp{float(p['tp_spacings']):g}"
    return name


def regime_summary(results: List[Dict[str, Any]], tiles: List[Dict[str, Any]]) -> str:
    """Markdown: per label × mode statistics, paired mode deltas, and per-date-block view."""
    meta = {t["dataset"]: t for t in tiles}
    def variant(r):
        return variant_name(r["params"])

    rows = [dict(r, **{k: meta[r["dataset"]][k] for k in ("label", "block", "start", "symbol", "ema_down_share_pct")}, variant=variant(r)) for r in results if r["dataset"] in meta]
    order = ["liquidate", "carry", "carry_all"]
    modes = sorted({r["variant"] for r in rows}, key=lambda v: (order.index(v.split("+")[0]), v))
    labels = ["down", "drift", "sideways", "up"]

    def med(v):
        v = sorted(v)
        n = len(v)
        return (v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2) if n else float("nan")

    md = [f"Rules (net change over the traded bars of each block): down ≤ {TILE_RULES['down']}%, up ≥ +{TILE_RULES['up']}%, sideways within ±{TILE_RULES['sideways']}%, otherwise drift.\n"]
    md.append("| Label | Blocks | Distinct dates | Avg price Δ | Avg EMA-down share | Mode | Mean return | Median | Profitable | Worst | Mean max DD |\n|---|---|---|---|---|---|---|---|---|---|---|\n")
    for lb in labels:
        sel = [r for r in rows if r["label"] == lb]
        if not sel:
            continue
        blocks = {(r["symbol"], r["block"]) for r in sel}
        dates = {r["block"] for r in sel}
        tl = [meta[d] for d in meta if meta[d]["label"] == lb]
        for m in modes:
            xs = [r["return_pct"] for r in sel if r["variant"] == m]
            dds = [r["max_drawdown_pct"] for r in sel if r["variant"] == m]
            md.append(
                f"| {lb} | {len(blocks)} | {len(dates)} | {sum(t['change_pct'] for t in tl)/len(tl):+.1f}% | {sum(t['ema_down_share_pct'] for t in tl)/len(tl):.0f}% | {m} | **{sum(xs)/len(xs):+.2f}%** | {med(xs):+.2f}% | {sum(1 for x in xs if x > 0)}/{len(xs)} | {min(xs):+.2f}% | {sum(dds)/len(dds):+.2f}% |\n"
            )
    # paired deltas vs liquidate
    by = {(r["dataset"], r["variant"]): r for r in rows}
    md.append("\nPaired difference vs `liquidate` (same block):\n\n| Label | Mode | Mean Δ return | Blocks better | Blocks worse |\n|---|---|---|---|---|\n")
    for lb in labels:
        ds = sorted({r["dataset"] for r in rows if r["label"] == lb})
        for m in modes:
            if m == "liquidate":
                continue
            d = [by[(x, m)]["return_pct"] - by[(x, "liquidate")]["return_pct"] for x in ds if (x, m) in by and (x, "liquidate") in by]
            if d:
                md.append(f"| {lb} | {m} | {sum(d)/len(d):+.2f} pp | {sum(1 for v in d if v > 0)} | {sum(1 for v in d if v < 0)} |\n")
    # overall
    md.append("\nAll blocks:\n\n| Mode | Mean return | Median | Profitable | Worst | Best |\n|---|---|---|---|---|---|\n")
    for m in modes:
        xs = [r["return_pct"] for r in rows if r["variant"] == m]
        md.append(f"| {m} | **{sum(xs)/len(xs):+.2f}%** | {med(xs):+.2f}% | {sum(1 for x in xs if x > 0)}/{len(xs)} | {min(xs):+.2f}% | {max(xs):+.2f}% |\n")
    # per date block (correlation view)
    md.append("\nPer date block (mean over the 3 symbols):\n\n| Block | Start | Labels (BNB/BTC/ETH) | Avg price Δ | " + " | ".join(modes) + " |\n|---|---|---|---|" + "---|" * len(modes) + "\n")
    for b in sorted({r["block"] for r in rows}):
        bt = sorted([t for t in tiles if t["block"] == b], key=lambda t: t["symbol"])
        cells = []
        for m in modes:
            xs = [r["return_pct"] for r in rows if r["block"] == b and r["variant"] == m]
            cells.append(f"{sum(xs)/len(xs):+.2f}%" if xs else "-")
        md.append(f"| {b:02d} | {bt[0]['start'][:10]} | {'/'.join(t['label'] for t in bt)} | {sum(t['change_pct'] for t in bt)/len(bt):+.1f}% | " + " | ".join(cells) + " |\n")
    return "".join(md)


# ----------------------------------------------------------------------
# sweep
# ----------------------------------------------------------------------
def _job(args):
    csv_path, params = args
    r = run_backtest(csv_path, params)
    r.pop("_curve", None)
    return r


def sweep(csvs: List[str], grid: Dict[str, List[Any]], workers: int = 4, pairs=None) -> List[Dict[str, Any]]:
    keys = list(grid)
    combos = [dict(zip(keys, vals)) for vals in itertools.product(*(grid[k] for k in keys))]
    if pairs:  # explicit variants (dicts from parse_variant) instead of the full product of modes × gates
        base = [{k: v for k, v in c.items() if k not in ("recenter_mode", "of_gate")} for c in combos]
        uniq = [dict(t) for t in {tuple(sorted(b.items())) for b in base}]
        combos = [{**DEFAULTS, **b, **v} for b in uniq for v in pairs]
        combos = [{k: c[k] for k in DEFAULTS if k in c} for c in combos]
    jobs = [(c, params) for c in csvs for params in combos]
    results = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_job, j) for j in jobs]
        for f in as_completed(futs):
            r = f.result()
            results.append(r)
            pp = r["params"]
            print(f"done {r['dataset']} {variant_name(pp)} fut={pp['futures']} {pp['atr_multiplier']}/{pp['grid_levels']}/{pp['reserve_ratio']} → {r['return_pct']}%", flush=True)
    return sorted(results, key=lambda r: (r["dataset"], -r["return_pct"]))


def results_markdown(results: List[Dict[str, Any]]) -> str:
    head = "| Dataset | Period | Price Δ | Mode | Futures | ATR× | Levels | Reserve | Return | Max DD | B&H spot share | Grid TP | Forced exits | Hedge | Funding | Buy fees | Open pos | Buys |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n"
    rows = "".join(
        f"| {r['dataset']} | {r['period'][0]} → {r['period'][1]} | {r['price_change_pct']:+.1f}% | {r['params'].get('recenter_mode', 'liquidate')} | {'perp' if r['params'].get('futures') else 'spot'} | {r['params']['atr_multiplier']} | {r['params']['grid_levels']} | {r['params']['reserve_ratio']} | **{r['return_pct']:+.2f}%** | {r['max_drawdown_pct']}% | {r['buy_hold_spot_share_pct']:+.2f}% | {r['grid_tp_pnl']:+.2f} | {r['forced_exit_pnl']:+.2f} | {r['hedge_pnl']:+.2f} | {r.get('funding_pnl', 0.0):+.2f} | {r['buy_fees']:.2f} | {r.get('carried_positions_end', '-')} | {r['grid_buys']} |\n"
        for r in results
    )
    return head + rows


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_run = sub.add_parser("run")
    a_run.add_argument("csv")
    a_run.add_argument("--name", required=True)
    a_run.add_argument("--atr", type=float, default=DEFAULTS["atr_multiplier"])
    a_run.add_argument("--levels", type=int, default=DEFAULTS["grid_levels"])
    a_run.add_argument("--reserve", type=float, default=DEFAULTS["reserve_ratio"])
    a_run.add_argument("--mode", default="liquidate", choices=["liquidate", "carry", "carry_all"])
    a_run.add_argument("--futures", action="store_true")
    a_win = sub.add_parser("windows")
    a_win.add_argument("csvs", nargs="+")
    a_win.add_argument("--bars", type=int, default=1500)
    a_win.add_argument("--out", default="data/windows")
    a_tile = sub.add_parser("tile")
    a_tile.add_argument("csvs", nargs="+")
    a_tile.add_argument("--bars", type=int, default=720)
    a_tile.add_argument("--out", default="data/tiles")
    a_tile.add_argument("--warmup", type=int, default=100)
    a_sum = sub.add_parser("summarize")
    a_sum.add_argument("--results", required=True, help="reports/<name>/results.json from sweep")
    a_sum.add_argument("--tiles", default="data/tiles/tiles.json")
    a_sw = sub.add_parser("sweep")
    a_sw.add_argument("csvs", nargs="+")
    a_sw.add_argument("--name", required=True)
    a_sw.add_argument("--atr", type=float, nargs="+", default=[1.0])
    a_sw.add_argument("--levels", type=int, nargs="+", default=[10])
    a_sw.add_argument("--reserve", type=float, nargs="+", default=[0.3])
    a_sw.add_argument("--modes", nargs="+", default=["liquidate"], choices=["liquidate", "carry", "carry_all"])
    a_sw.add_argument("--futures", nargs="+", default=["off"], choices=["off", "on"], help="hedge priced from perp data + funding")
    a_sw.add_argument("--gates", nargs="+", default=["off"], choices=["off", "buy", "exit", "fp_buy", "fp_exit"], help="order-flow gate (fp_* need *_fp.csv inputs)")
    a_sw.add_argument("--warmup", type=int, default=100, help="warm-up bars at the start of each CSV")
    a_sw.add_argument("--variants", nargs="*", default=None, help="explicit variants mode:gate[:spacing[:hedge on|off[:tp]]], e.g. liquidate:off carry_all:buy:vp:off:2 (overrides --modes/--gates)")
    a_sw.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()

    if a.cmd == "run":
        r = run_backtest(a.csv, {"atr_multiplier": a.atr, "grid_levels": a.levels, "reserve_ratio": a.reserve, "recenter_mode": a.mode, "futures": a.futures})
        out = os.path.join("reports", a.name)
        os.makedirs(out, exist_ok=True)
        open(os.path.join(out, "equity.svg"), "w").write(equity_svg(r, f"{r['dataset']}: equity vs buy-and-hold"))
        r.pop("_curve")
        json.dump(r, open(os.path.join(out, "summary.json"), "w"), indent=2)
        print(json.dumps(r, indent=2))
    elif a.cmd == "tile":
        allt = [t for c in a.csvs for t in tile_windows(c, a.bars, a.out, warmup=a.warmup)]
        json.dump(allt, open(os.path.join(a.out, "tiles.json"), "w"), indent=2)
        print(dict(Counter(t["label"] for t in allt)), f"{len(allt)} blocks")
    elif a.cmd == "summarize":
        md = regime_summary(json.load(open(a.results)), json.load(open(a.tiles)))
        out = os.path.join(os.path.dirname(a.results), "summary.md")
        open(out, "w").write(md)
        print(md)
    elif a.cmd == "windows":
        allw = [w for c in a.csvs for w in pick_windows(c, a.bars, a.out)]
        json.dump(allw, open(os.path.join(a.out, "windows.json"), "w"), indent=2)
        for w in allw:
            print(w)
    else:
        grid = {"atr_multiplier": a.atr, "grid_levels": a.levels, "reserve_ratio": a.reserve, "recenter_mode": a.modes, "futures": [f == "on" for f in a.futures], "of_gate": a.gates, "warmup_bars": [a.warmup]}
        pairs = [parse_variant(v) for v in a.variants] if a.variants else None
        res = sweep(a.csvs, grid, workers=a.workers, pairs=pairs)
        out = os.path.join("reports", a.name)
        os.makedirs(out, exist_ok=True)
        json.dump(res, open(os.path.join(out, "results.json"), "w"), indent=2)
        open(os.path.join(out, "results.md"), "w").write(results_markdown(res))
        print(results_markdown(res))


if __name__ == "__main__":
    main()
