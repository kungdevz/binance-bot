"""Pyramid grid R9 – metrics (manual §8.2, 365-day year), asset screening, rubric with auto-rejects, benchmarks."""
import math
from typing import Callable, Optional

import numpy as np
import pandas as pd

CAP = 99.0
LISTING = {"BTCUSDT": "2017-08-17", "ETHUSDT": "2017-08-17", "BNBUSDT": "2017-11-06"}   # Binance spot listing dates
REJECT = dict(eq_mdd=0.30, ddr=3.5, pf=1.5, fee_drag=0.30)
WEIGHTS = dict(safety=35, cashflow=30, efficiency=20, stability=15)


def _cap(x: float) -> float:
    return CAP if x is None or math.isinf(x) or x > CAP else x


def max_drawdown(curve: np.ndarray) -> float:
    """Peak-to-trough drawdown as a positive fraction of the running peak."""
    c = np.asarray(curve, float)
    if len(c) == 0:
        return 0.0
    peak = np.maximum.accumulate(c)
    return float(np.max((peak - c) / np.where(peak > 0, peak, 1.0)))


def longest_underwater_days(curve: np.ndarray) -> float:
    c = np.asarray(curve, float)
    below = c < np.maximum.accumulate(c) - 1e-9
    best = run = 0
    for b in below:
        run = run + 1 if b else 0
        best = max(best, run)
    return best / 24.0


def daily_returns(curve: np.ndarray, times) -> np.ndarray:
    s = pd.Series(np.asarray(curve, float), index=pd.DatetimeIndex(times))
    d = s.groupby(s.index.normalize()).last()
    return d.pct_change().dropna().to_numpy()


def sharpe_sortino(curve, times) -> tuple[float, float]:
    r = daily_returns(curve, times)
    if len(r) < 2:
        return 0.0, 0.0
    sd = r.std(ddof=1)
    sharpe = r.mean() / sd * math.sqrt(365) if sd > 0 else 0.0
    dd = math.sqrt(float(np.mean(np.minimum(r, 0.0) ** 2)))
    sortino = r.mean() / dd * math.sqrt(365) if dd > 0 else (CAP if r.mean() > 0 else 0.0)
    return float(sharpe), float(min(sortino, CAP))


def cagr(curve, capital_start: Optional[float] = None) -> float:
    c = np.asarray(curve, float)
    days = max(len(c) - 1, 1) / 24.0
    start = capital_start if capital_start else c[0]
    if start <= 0 or c[-1] <= 0:
        return -1.0
    return float((c[-1] / start) ** (365.0 / days) - 1)


def curve_metrics(curve, times, capital: float) -> dict:
    """Metrics that need only an equity curve (used for the benchmarks too)."""
    c = np.asarray(curve, float)
    sharpe, sortino = sharpe_sortino(c, times)
    mdd = max_drawdown(c)
    g = cagr(c, capital)
    return {"final_equity": float(c[-1]), "return_pct": float((c[-1] / capital - 1) * 100), "cagr": g, "eq_mdd": mdd,
            "sharpe": sharpe, "sortino": sortino, "calmar": _cap(g / mdd) if mdd > 0 else (CAP if g > 0 else 0.0),
            "underwater_days": longest_underwater_days(c)}


def week_start(ts) -> pd.Timestamp:
    ts = pd.Timestamp(ts)
    return ts.normalize() - pd.Timedelta(days=ts.weekday())


def weekly_net(sales: list, times, start: int = 0) -> pd.Series:
    """Net realized PnL per UTC week (Mon-Sun) that contains scored bars; zero for weeks without a sale.
    The first and last week may be partial. Weeks with no data at all (gaps between stitched windows) are not counted."""
    idx = pd.DatetimeIndex(times)
    present = (idx[start:].normalize() - pd.to_timedelta(idx[start:].weekday, unit="D")).unique().sort_values()
    net = pd.Series(0.0, index=present)
    for t, r in sales:
        net[week_start(idx[t])] += r
    return net


def longest_negative_run(net: pd.Series) -> int:
    best = run = 0
    for v in net:
        run = run + 1 if v < 0 else 0
        best = max(best, run)
    return best


def regime_mix(adx: np.ndarray, times, start: int) -> dict:
    """Share of scored weeks with mean ADX_4h < 25, >= 25 and rising, >= 25 and falling (manual §8.1.3)."""
    s = pd.Series(np.asarray(adx, float)[start:], index=pd.DatetimeIndex(times)[start:]).dropna()
    out = {"low": 0, "rising": 0, "falling": 0}
    wk = s.groupby(s.index.map(week_start))
    for _, g in wk:
        if g.mean() < 25:
            out["low"] += 1
        elif g.iloc[-1] >= g.iloc[0]:
            out["rising"] += 1
        else:
            out["falling"] += 1
    n = sum(out.values()) or 1
    return {k: v / n for k, v in out.items()}


def metrics_from_parts(eq, tm, sales: list, fees: float, slip: float, capital: float, counters: dict, adx_mix: dict,
                       months_days: float = 30.4375) -> dict:
    """Manual §8.2 metrics from an equity curve, its times, sales [(index into eq, realized)], costs and counters."""
    eq = np.asarray(eq, float)
    out = curve_metrics(eq, tm, capital)
    pos = sum(r for _, r in sales if r > 0)
    neg = -sum(r for _, r in sales if r < 0)
    pf = (CAP if pos > 0 else 0.0) if neg == 0 else min(pos / neg, CAP)
    fee_drag = (fees + slip) / pos if pos > 0 else CAP
    net = weekly_net(sales, tm, 0)
    bal = capital + np.cumsum(np.bincount([t for t, _ in sales], weights=[r for _, r in sales], minlength=len(eq))[:len(eq)])
    bal_mdd = max_drawdown(bal)
    ddr = out["eq_mdd"] / bal_mdd if bal_mdd >= 0.01 else None
    days = max(len(eq) - 1, 1) / 24.0
    n_sells = len(sales)
    out.update({
        "weekly_yield": float(net.mean() / capital), "pct_pos_weeks": float((net > 0).mean()),
        "max_neg_weeks": longest_negative_run(net), "weeks": len(net), "profit_factor": float(pf),
        "fees": float(fees), "slippage": float(slip), "fee_drag": float(min(fee_drag, CAP)),
        "bal_mdd": bal_mdd, "ddr": ddr, "ddr_text": "n/a (no realized drawdown)" if ddr is None else f"{ddr:.2f}",
        "cycles_per_week": n_sells / max(len(net), 1), "sells": n_sells, "regime_mix": adx_mix,
        "resets_per_month": (counters["upper_resets"] + counters["lower_resets"]) / (days / months_days),
        **counters,
    })
    return out


def compute_metrics(result: dict, capital: float) -> dict:
    """Full manual §8.2 metrics for one backtest result of `session.run_backtest`."""
    s, start = result["session"], result["start"]
    times = pd.DatetimeIndex(result["times"])
    eq, tm = result["equity"][start:], times[start:]
    sales = [(t - start, r) for t, r in s.sales_log if t >= start]
    n = max(len(eq) - 1, 1)
    counters = {"lock_activations": s.main.lock_buy_activations + s.main.lock_sell_activations,
                "pct_time_s1": s.main.hours["S1"] / n, "upper_resets": s.upper_resets, "lower_resets": s.lower_resets,
                "returns": s.returns, "pct_frozen": s.hours["FROZEN"] / n, "pct_hedged": s.hours.get("HEDGED", 0) / n,
                "hedge_pnl": s.hedge.realized if s.hedge else 0.0, "hedge_funding": s.hedge.funding if s.hedge else 0.0,
                "hedge_fees": s.hedge.fees if s.hedge else 0.0, "hedge_liquidations": s.hedge.liquidations if s.hedge else 0, "trend_exits": s.trend_exits, "pct_exited": s.hours["EXITED"] / n, "s0_timeouts": s.s0_timeouts,
                "wallet_end": float(sum(e.wallet for e in s.engines())) if hasattr(s, "engines") else 0.0,
                "config_hash": result["config_hash"], "cashflow_gap": float(result["cashflow_gap"])}
    fees = s.fees_total() + (s.hedge.fees if s.hedge else 0.0)
    return metrics_from_parts(eq, tm, sales, fees, s.slippage_total(), capital, counters,
                              regime_mix(np.asarray(result["adx"])[start:], tm, 0))


# ---- asset screening (manual Category 1) ---------------------------------------------------------------
def screening(df: pd.DataFrame, symbol: str, period_start=None) -> dict:
    d = df.sort_values("Time")
    t = pd.DatetimeIndex(d["Time"])
    start = pd.Timestamp(period_start) if period_start is not None else t[0]
    sub = d[t >= start]
    close = sub.set_index("Time")["Close"]
    daily = close.groupby(close.index.normalize()).last()
    vol = float(np.log(daily).diff().dropna().std(ddof=1) * math.sqrt(365)) if len(daily) > 2 else float("nan")
    age = (start - pd.Timestamp(LISTING[symbol])).days / 365.25
    qv = sub["QuoteVolume"] if "QuoteVolume" in sub else sub["Volume"] * sub["Close"]
    qv24 = float(qv.sum() / max((len(sub) / 24.0), 1e-9))
    return {"symbol": symbol, "annual_vol": vol, "vol_ok": bool(vol >= 0.20), "listing_age_years": float(age),
            "age_ok": bool(age >= 3.0), "mean_24h_quote_volume": qv24}


# ---- benchmarks ---------------------------------------------------------------------------------------
def hold_curve(close: np.ndarray, capital: float, x: float, taker_fee: float = 0.001, cost_mult: float = 1.0) -> np.ndarray:
    """X x capital in coin bought at the first close (taker fee in coin), the rest in cash."""
    c = np.asarray(close, float)
    coin = x * capital / c[0] * (1 - taker_fee * cost_mult)
    return (1 - x) * capital + coin * c


def benchmarks(close: np.ndarray, times, capital: float, x: float, taker_fee: float = 0.001) -> dict:
    return {"hold_x": curve_metrics(hold_curve(close, capital, x, taker_fee), times, capital),
            "buy_hold": curve_metrics(hold_curve(close, capital, 1.0, taker_fee), times, capital)}


def current_engine_benchmark(csv_path: str, variants=("liquidate:off", "liquidate:buy:vp:off:2"),
                             runner: Optional[Callable] = None) -> dict:
    """Run the current engine on the same file (needs its perp data and local DynamoDB). Errors are reported, not raised."""
    out = {}
    try:
        if runner is None:
            from grid_bot.tools.backtest_report import parse_variant, run_backtest as runner_  # lazy: heavy imports
            runner = lambda path, spec: runner_(path, {**{"futures": True}, **parse_variant(spec)})  # noqa: E731
        for v in variants:
            r = runner(csv_path, v)
            out[v] = {k: r.get(k) for k in ("return_pct", "max_drawdown_pct", "final_equity", "period")}
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
    return out


# ---- rubric --------------------------------------------------------------------------------------------
def reject_reasons(per_coin: dict, use_ddr: bool = True) -> list:
    """per_coin: {coin: metrics}. Return the list of auto-reject reasons (empty = kept). use_ddr=False reports DDR only."""
    why = []
    for coin, m in per_coin.items():
        if m["eq_mdd"] > REJECT["eq_mdd"]:
            why.append(f"{coin}: equity MDD {m['eq_mdd']:.1%} > 30%")
        if use_ddr and m["ddr"] is not None and m["ddr"] > REJECT["ddr"]:
            why.append(f"{coin}: DDR {m['ddr']:.2f} > 3.5")
        if m["profit_factor"] < REJECT["pf"]:
            why.append(f"{coin}: profit factor {m['profit_factor']:.2f} < 1.5")
        if m["fee_drag"] > REJECT["fee_drag"]:
            why.append(f"{coin}: fee drag {m['fee_drag']:.1%} > 30%")
    return why


def stability_score(sharpe: float, sharpe_minus: float, sharpe_plus: float) -> float:
    """1 - |Sharpe(W +/- 15%) - Sharpe(W)| / |Sharpe(W)|, clipped to [0, 1], mean of both sides."""
    if sharpe == 0:
        return 0.0
    sides = [min(max(1 - abs(s - sharpe) / abs(sharpe), 0.0), 1.0) for s in (sharpe_minus, sharpe_plus)]
    return sum(sides) / 2


def _minmax(values: dict, higher_better: bool = True) -> dict:
    lo, hi = min(values.values()), max(values.values())
    if hi - lo < 1e-12:
        return {k: 1.0 for k in values}
    return {k: (v - lo) / (hi - lo) if higher_better else (hi - v) / (hi - lo) for k, v in values.items()}


def _coin_cashflow(m: dict) -> tuple:
    return (0.0, 0.0) if m["max_neg_weeks"] > 3 else (m["weekly_yield"], m["pct_pos_weeks"])


def score_settings(results: dict, stability: Optional[dict] = None, use_ddr: bool = True) -> dict:
    """results: {setting: {coin: metrics}}; stability: {setting: 0..1} (needs the W +/- 15% runs).

    use_ddr=False (calibration study 2): DDR is not an auto-reject and the safety half that used it scores -equity MDD (min-max).
    Returns {"scores": {setting: {...}}, "rejected": {setting: [reasons]}, "winner": setting | None, "max_points": 85 | 100}.
    """
    rejected = {k: r for k, v in results.items() if (r := reject_reasons(v, use_ddr))}
    kept = {k: v for k, v in results.items() if k not in rejected}
    out = {"rejected": rejected, "scores": {}, "winner": None, "max_points": 100 if stability else 85}
    if not kept:
        return out
    avg = {}
    for k, v in kept.items():
        ms = list(v.values())
        n = len(ms)
        cf = [_coin_cashflow(m) for m in ms]
        ddrs = [m["ddr"] for m in ms if m["ddr"] is not None]
        avg[k] = dict(calmar=sum(m["calmar"] for m in ms) / n, mdd=sum(m["eq_mdd"] for m in ms) / n, ddr=(sum(ddrs) / len(ddrs)) if ddrs else None,
                      yld=sum(c[0] for c in cf) / n, pos=sum(c[1] for c in cf) / n,
                      sortino=sum(m["sortino"] for m in ms) / n, pf=sum(m["profit_factor"] for m in ms) / n)
    nm = {m: _minmax({k: a[m] for k, a in avg.items()}) for m in ("calmar", "yld", "pos", "sortino", "pf")}
    defined = {k: a["ddr"] for k, a in avg.items() if a["ddr"] is not None}
    ddr_n = _minmax(defined, higher_better=False) if defined else {}
    if not use_ddr:
        ddr_n = _minmax({k: a["mdd"] for k, a in avg.items()}, higher_better=False)
    for k in kept:
        ddr_part = ddr_n.get(k, 1.0)
        safety = WEIGHTS["safety"] * (0.5 * nm["calmar"][k] + 0.5 * ddr_part)
        cash = WEIGHTS["cashflow"] * (0.5 * nm["yld"][k] + 0.5 * nm["pos"][k])
        eff = WEIGHTS["efficiency"] * (0.5 * nm["sortino"][k] + 0.5 * nm["pf"][k])
        stab = WEIGHTS["stability"] * stability[k] if stability and k in stability else 0.0
        out["scores"][k] = {"safety": safety, "cashflow": cash, "efficiency": eff, "stability": stab,
                            "total": safety + cash + eff + stab}
    out["winner"] = max(out["scores"], key=lambda k: out["scores"][k]["total"])
    return out
