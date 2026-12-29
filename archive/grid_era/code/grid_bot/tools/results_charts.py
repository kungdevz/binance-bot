"""
Charts for docs/BACKTEST_RESULTS.md, built from the result files in reports/ (no new strategy logic).

    # continuous equity curves (slow: runs backtests against DynamoDB Local) → reports/overview/curves.json
    python -m grid_bot.tools.results_charts curves --workers 4
    # all figures from reports/*/results.json (+ curves.json) → reports/overview/*.png
    python -m grid_bot.tools.results_charts charts

Needs matplotlib (requirements-dev.txt); the bot itself does not.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics as st
from concurrent.futures import ProcessPoolExecutor
from typing import Dict, List

OUT = "reports/overview"
LABELS = ["down", "drift", "sideways", "up"]
CANDS = ["liquidate", "liquidate+gate:buy+tp2", "carry_all+tp2", "carry_all+gate:buy+tp2"]
NICE = {
    "liquidate": "Default (liquidate)",
    "liquidate+gate:buy+tp2": "liquidate + gate:buy + tp2",
    "carry_all+tp2": "carry_all + tp2",
    "carry_all+gate:buy+tp2": "carry_all + gate:buy + tp2",
}
COLORS = {
    "liquidate": "#7f7f7f",
    "liquidate+gate:buy+tp2": "#1f77b4",
    "carry_all+tp2": "#ff7f0e",
    "carry_all+gate:buy+tp2": "#2ca02c",
}
LABEL_COLORS = {"down": "#d62728", "drift": "#9467bd", "sideways": "#8c8c8c", "up": "#2ca02c"}
CURVE_VARIANTS = ["liquidate:off", "liquidate:buy:atr:on:2", "carry_all:off:atr:on:2"]
CURVE_SYMBOLS = ["BNBUSDT", "BTCUSDT", "ETHUSDT"]
HOLDOUT_END = "2024-12-22 17:00:00"  # first in-sample bar


# ----------------------------------------------------------------------
# data
# ----------------------------------------------------------------------
def load(results: str, tiles: str):
    from grid_bot.tools.backtest_report import variant_name

    lab = {t["dataset"]: t["label"] for t in json.load(open(tiles))}
    by: Dict[str, Dict[str, dict]] = {}
    for r in json.load(open(results)):
        by.setdefault(variant_name(r["params"]), {})[r["dataset"]] = r
    return by, lab


def paired(by, a: str, b: str) -> List[float]:
    """b minus a on the same blocks (pp)."""
    return [by[b][k]["return_pct"] - by[a][k]["return_pct"] for k in by[b] if k in by[a]]


def boot_ci(xs: List[float], n: int = 4000, seed: int = 7) -> tuple:
    """90% bootstrap interval of the mean (fixed seed, reproducible)."""
    rnd = random.Random(seed)
    m = [st.mean(rnd.choices(xs, k=len(xs))) for _ in range(n)]
    m.sort()
    return m[int(0.05 * n)], m[int(0.95 * n)]


# ----------------------------------------------------------------------
# continuous equity curves
# ----------------------------------------------------------------------
def _curve_input(sym: str) -> str:
    """The 1857-day spot file cut at the last perp candle (spot data runs a day longer), so the hedge is always perp-priced."""
    from grid_bot.tools.backtest_report import _csv_time_range

    out = f"data/{sym}_1h_curve.csv"
    end = _csv_time_range(f"data/{sym}_PERP_1h_1857d.csv")[1]
    with open(f"data/{sym}_1h_1857d.csv") as f, open(out, "w") as g:
        g.write(f.readline())
        for line in f:
            if line.split(",", 1)[0] <= end:
                g.write(line)
    return out


def _curve_job(args):
    sym, spec = args
    from grid_bot.tools.backtest_report import parse_variant, run_backtest, variant_name

    p = parse_variant(spec)
    hedge = p.pop("hedge", True)
    r = run_backtest(f"data/{sym}_1h_curve.csv", {**p, "hedge": hedge, "futures": True, "warmup_bars": 720})
    from datetime import datetime, timezone

    pts = r["_curve"][::24]  # daily
    if pts[-1] is not r["_curve"][-1]:
        pts.append(r["_curve"][-1])
    return {
        "symbol": sym,
        "variant": variant_name({**p, "hedge": hedge}),
        "return_pct": r["return_pct"],
        "max_drawdown_pct": r["max_drawdown_pct"],
        "price_change_pct": r["price_change_pct"],
        "cashflow_gap": r.get("cashflow_gap"),
        "errors": r["errors"],
        "t": [datetime.fromtimestamp(x[0] / 1000, tz=timezone.utc).strftime("%Y-%m-%d") for x in pts],
        "close": [round(x[1], 4) for x in pts],
        "equity": [round(x[2], 2) for x in pts],
    }


def cmd_curves(workers: int) -> None:
    os.makedirs(OUT, exist_ok=True)
    for sym in CURVE_SYMBOLS:  # once, before the workers start (several workers read the same file)
        _curve_input(sym)
    jobs = [(s, v) for s in CURVE_SYMBOLS for v in CURVE_VARIANTS]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_curve_job, jobs))
    for r in res:
        print(f"{r['symbol']} {r['variant']}: return {r['return_pct']:+.2f}% DD {r['max_drawdown_pct']}% price {r['price_change_pct']:+.1f}% gap {r['cashflow_gap']} errors {r['errors']}")
    json.dump(res, open(f"{OUT}/curves.json", "w"))


# ----------------------------------------------------------------------
# charts
# ----------------------------------------------------------------------
def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 110, "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.alpha": 0.25, "axes.titleweight": "bold"})
    return plt


def _save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(f"{OUT}/{name}", bbox_inches="tight")
    print(f"{OUT}/{name}")


def fig_money_flow(plt, I, H) -> None:
    """Where the money goes: PnL parts per 30-day block (USDT on 1,000), in-sample vs hold-out."""
    parts = [("grid_tp_pnl", "Grid take-profits", "#2ca02c"), ("forced_exit_pnl", "Forced sells (recenter)", "#d62728"),
             ("hedge", "Hedge (closed + open)", "#1f77b4"), ("fees", "Buy fees", "#ff7f0e"), ("unrealized", "Open spot at block end", "#9467bd")]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
    for ax, (title, by) in zip(axes, [("In-sample 2024-12 → 2026-12 (69 blocks)", I), ("Hold-out 2021-12 → 2024-12 (108 blocks)", H)]):
        for i, v in enumerate(CANDS):
            rs = list(by[v].values())
            vals = {
                "grid_tp_pnl": st.mean(r["grid_tp_pnl"] for r in rs),
                "forced_exit_pnl": st.mean(r["forced_exit_pnl"] for r in rs),
                "hedge": st.mean(r["hedge_pnl"] + r.get("hedge_open_pnl", 0) + r.get("funding_pnl", 0) for r in rs),
                "fees": -st.mean(r["buy_fees"] for r in rs),
                "unrealized": st.mean(r["unrealized"] for r in rs),
            }
            pos = neg = 0.0
            for key, name, col in parts:
                x = vals[key]
                bottom = pos if x >= 0 else neg
                ax.bar(i, x, bottom=bottom, color=col, width=0.62, label=name if i == 0 else None)
                if x >= 0:
                    pos += x
                else:
                    neg += x
            net = st.mean(r["final_equity"] - 1000 for r in rs)
            ax.plot(i, net, "kD", ms=7, label="Net result" if i == 0 else None)
            ax.annotate(f"net {net:+.1f}", (i, net), xytext=(0, -14), textcoords="offset points", ha="center", fontsize=8.5, weight="bold")
        ax.axhline(0, color="k", lw=0.8)
        ax.set_xticks(range(len(CANDS)), [NICE[v].replace(" + ", "\n+ ") for v in CANDS], fontsize=8.5)
        ax.set_title(title)
    axes[0].set_ylabel("USDT per 30-day block (capital 1,000)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=6, fontsize=8.5, bbox_to_anchor=(0.5, -0.07), frameon=False)
    fig.suptitle("Where the money goes: the grid earns, forced sells on recenter take it back", weight="bold")
    _save(fig, "fig1_money_flow.png")


def fig_means(plt, I, H) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    y = range(len(CANDS))
    h = 0.36
    for off, (name, by, alpha) in zip((-h / 2, h / 2), [("In-sample 2024–2026", I, 0.45), ("Hold-out 2021–2024", H, 1.0)]):
        means = [st.mean(r["return_pct"] for r in by[v].values()) for v in CANDS]
        bars = ax.barh([i + off for i in y], means, height=h, color=[COLORS[v] for v in CANDS], alpha=alpha, label=name)
        for b, m in zip(bars, means):
            ax.text(m - 0.04, b.get_y() + b.get_height() / 2, f"{m:+.2f}%", va="center", ha="right", fontsize=8.5)
    ax.axvline(0, color="k", lw=0.8)
    ax.set_xlim(left=min(st.mean(r["return_pct"] for r in by[v].values()) for by in (I, H) for v in CANDS) - 0.45)
    ax.set_yticks(list(y), [NICE[v] for v in CANDS])
    ax.invert_yaxis()
    ax.set_xlabel("Mean return per 30-day block (%)")
    ax.set_title("Mean return per block: every candidate loses less than the default, in both periods")
    ax.legend(loc="lower left", fontsize=8.5)
    _save(fig, "fig2_mean_returns.png")


def fig_by_market(plt, I, H, il, hl) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    w = 0.2
    for ax, (title, by, lab) in zip(axes, [("In-sample 2024–2026", I, il), ("Hold-out 2021–2024", H, hl)]):
        for j, v in enumerate(CANDS):
            vals = [st.mean(r["return_pct"] for k, r in by[v].items() if lab[k] == l) for l in LABELS]
            xs = [i + (j - 1.5) * w for i in range(len(LABELS))]
            ax.bar(xs, vals, width=w, color=COLORS[v], label=NICE[v])
        n = {l: sum(1 for x in lab.values() if x == l) for l in LABELS}
        ax.set_xticks(range(len(LABELS)), [f"{l}\n({n[l]} blocks)" for l in LABELS])
        ax.axhline(0, color="k", lw=0.8)
        ax.set_title(title)
    axes[0].set_ylabel("Mean return per block (%)")
    axes[0].legend(fontsize=8, loc="lower right")
    fig.suptitle("By market type: down markets decide the result (down ≤ −10%, up ≥ +10%, sideways ±3%, else drift)", weight="bold")
    _save(fig, "fig3_by_market.png")


def fig_distribution(plt, H, hl) -> None:
    fig, ax = plt.subplots(figsize=(10, 4.8))
    rnd = random.Random(3)
    for i, v in enumerate(CANDS):
        rs = H[v]
        vals = [r["return_pct"] for r in rs.values()]
        ax.boxplot([vals], positions=[i], widths=0.5, showfliers=False, medianprops={"color": "k"}, boxprops={"color": COLORS[v]})
        for k, r in rs.items():
            ax.plot(i + rnd.uniform(-0.18, 0.18), r["return_pct"], "o", ms=3.2, alpha=0.7, color=LABEL_COLORS[hl[k]])
        ax.annotate(f"worst {min(vals):+.1f}%", (i, min(vals)), xytext=(0, -12), textcoords="offset points", ha="center", fontsize=8)
    for l, c in LABEL_COLORS.items():
        ax.plot([], [], "o", color=c, label=f"{l} block")
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(range(len(CANDS)), [NICE[v].replace(" + ", "\n+ ") for v in CANDS])
    ax.set_ylabel("Return per 30-day block (%)")
    ax.set_title("Hold-out: every block's return (box = middle half). carry_all wins more often but has the deepest losses")
    ax.legend(fontsize=8, loc="upper right")
    _save(fig, "fig4_distribution.png")


def fig_paired(plt, H, hl) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
    for ax, v in zip(axes, CANDS[1:]):
        d = sorted(((H[v][k]["return_pct"] - H["liquidate"][k]["return_pct"], k) for k in H[v]), reverse=True)
        ax.bar(range(len(d)), [x for x, _ in d], color=["#2ca02c" if x > 0 else "#d62728" for x, _ in d], width=1.0)
        better = sum(x > 0.005 for x, _ in d)
        m = st.mean(x for x, _ in d)
        ax.set_title(f"{NICE[v]}\nbetter in {better}/{len(d)} blocks, mean {m:+.2f} pp", fontsize=9)
        ax.axhline(0, color="k", lw=0.8)
        ax.set_xlabel("hold-out blocks, sorted")
        ax.set_xticks([])
    axes[0].set_ylabel("Return minus default, same block (pp)")
    fig.suptitle("Hold-out, block by block: how often each candidate beats the default", weight="bold")
    _save(fig, "fig5_paired_vs_default.png")


def fig_effects(plt) -> None:
    """Each tested change as a paired effect vs its baseline on the same blocks (post-fix engine only)."""
    Ifx, il = load("reports/hedge-tp2-fixed/results.json", "data/tiles_of/tiles.json")
    Hh, _ = load("reports/holdout-2022-2024/results.json", "data/tiles_holdout/tiles.json")
    S, _ = load("reports/spot-only-400/results.json", "data/tiles_of/tiles.json")
    F, _ = load("reports/footprint-tp2-bnb-fixed/results.json", "data/tiles_fp/tiles.json")

    def cross(a_by, a, b_by, b):
        return [b_by[b][k]["return_pct"] - a_by[a][k]["return_pct"] for k in b_by[b] if k in a_by[a]]

    rows = [
        ("Take profit at 2 spacings (tp2)", paired(Ifx, "liquidate", "liquidate+tp2"), None),
        ("Buy gate (value area + taker pressure)", paired(Ifx, "liquidate", "liquidate+gate:buy"), None),
        ("Buy gate + tp2", paired(Ifx, "liquidate", "liquidate+gate:buy+tp2"), paired(Hh, "liquidate", "liquidate+gate:buy+tp2")),
        ("carry_all (keep losing spot on recenter)", paired(Ifx, "liquidate", "carry_all"), None),
        ("carry_all + tp2", paired(Ifx, "liquidate", "carry_all+tp2"), paired(Hh, "liquidate", "carry_all+tp2")),
        ("carry_all + buy gate + tp2", paired(Ifx, "liquidate", "carry_all+gate:buy+tp2"), paired(Hh, "liquidate", "carry_all+gate:buy+tp2")),
        ("No hedge, same 400 USDT grid", cross(Ifx, "liquidate", S, "liquidate+nohedge"), None),
        ("No hedge + value-area spacing", cross(Ifx, "liquidate", S, "liquidate+vp+nohedge"), None),
        ("Tick footprint buy gate (BNB only)", paired(F, "liquidate", "liquidate+gate:fp_buy"), None),
    ]
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    for i, (name, d_in, d_ho) in enumerate(rows):
        for d, off, col, lab in ((d_in, -0.14, "#555555", "in-sample 2024–2026"), (d_ho, 0.14, "#1f77b4", "hold-out 2021–2024")):
            if not d:
                continue
            m = st.mean(d)
            lo, hi = boot_ci(d)
            ax.errorbar(m, i + off, xerr=[[m - lo], [hi - m]], fmt="o", color=col, capsize=3, ms=6, label=lab if i == 2 else None)
            ax.text(hi + 0.06, i + off, f"{m:+.2f} pp, better in {sum(x > 0.005 for x in d)}/{len(d)}", va="center", fontsize=8)
    ax.axvline(0, color="k", lw=0.8)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlabel("Change in return per 30-day block vs the default on the same blocks (pp); bar = 90% bootstrap interval")
    ax.set_title("What each change does (right of 0 = loses less than the default)")
    ax.legend(fontsize=8, loc="upper right")
    ax.set_xlim(right=ax.get_xlim()[1] + 1.3)
    _save(fig, "fig6_effect_of_each_change.png")


def fig_placebo(plt) -> None:
    F, _ = load("reports/footprint-tp2-bnb-fixed/results.json", "data/tiles_fp/tiles.json")
    real = [r["return_pct"] for r in F["liquidate+gate:fp_buy+tp2"].values()]
    base = [r["return_pct"] for r in F["liquidate"].values()]
    groups = [("Default\n(no gate)", base, "#7f7f7f"), ("Footprint gate\n(real signals)", real, "#1f77b4")]
    for s in (168, 336, 504):
        P, _ = load(f"reports/footprint-tp2-placebo-shift{s}-fixed/results.json", "data/tiles_fp/tiles.json")
        groups.append((f"Placebo\nshift {s // 24} days", [r["return_pct"] for r in next(iter(P.values())).values()], "#bdbdbd"))
    fig, ax = plt.subplots(figsize=(9, 3.9))
    for i, (name, vals, col) in enumerate(groups):
        ax.bar(i, st.mean(vals), color=col, width=0.6)
        ax.plot(i, min(vals), "v", color="#d62728", ms=7, label="worst block" if i == 0 else None)
        ax.text(i, st.mean(vals) - 0.15, f"{st.mean(vals):+.2f}%", ha="center", va="top", fontsize=8.5)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups])
    ax.set_ylabel("Return per block (%)")
    ax.set_title("BNB tick-footprint gate + tp2 (23 blocks): shifted signals get most of the gain → mostly 'trading less'", fontsize=9.5)
    ax.legend(fontsize=8)
    _save(fig, "fig7_footprint_placebo.png")


def fig_fix(plt) -> None:
    B, _ = load("reports/hedge-tp2/results.json", "data/tiles_of/tiles.json")
    A, _ = load("reports/hedge-tp2-fixed/results.json", "data/tiles_of/tiles.json")
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 3.9))
    w = 0.38
    for ax, (title, fn) in zip(axes, [("Mean return per block", lambda rs: st.mean(rs)), ("Worst block", lambda rs: min(rs))]):
        for i, v in enumerate(CANDS):
            for off, by, col, lab in ((-w / 2, B, "#bdbdbd", "before F18/F19"), (w / 2, A, COLORS[v], "after F18/F19")):
                x = fn([r["return_pct"] for r in by[v].values()])
                ax.bar(i + off, x, width=w, color=col, label=lab if (i == 0) else None)
                ax.text(i + off, x, f"{x:+.1f}", ha="center", va="top" if x < 0 else "bottom", fontsize=7.5)
        ax.set_xticks(range(len(CANDS)), [NICE[v].replace(" + ", "\n+ ") for v in CANDS], fontsize=8)
        ax.axhline(0, color="k", lw=0.8)
        ax.set_title(title)
        ax.set_ylabel("%")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, fontsize=8.5, bbox_to_anchor=(0.5, -0.06), frameon=False)
    fig.suptitle("Engine fixes (naked hedge F18, repeated half-sell F19): averages barely move, crash blocks get worse", weight="bold")
    _save(fig, "fig8_engine_fix_effect.png")


def fig_equity(plt) -> None:
    path = f"{OUT}/curves.json"
    if not os.path.exists(path):
        print("skip fig9 (run `curves` first)")
        return
    from datetime import datetime

    curves = json.load(open(path))
    fig, axes = plt.subplots(3, 1, figsize=(12, 9.5), sharex=True)
    cut = datetime.strptime(HOLDOUT_END[:10], "%Y-%m-%d")
    for ax, sym in zip(axes, CURVE_SYMBOLS):
        cs = [c for c in curves if c["symbol"] == sym]
        t = [datetime.strptime(x, "%Y-%m-%d") for x in cs[0]["t"]]
        close = cs[0]["close"]
        bh = [1000 * c / close[0] for c in close]
        share = [1000 + 400 * (c / close[0] - 1) for c in close]
        ax.plot(t, bh, color="#c7c7c7", lw=1.0, label=f"Buy and hold 1,000 USDT ({(close[-1] / close[0] - 1) * 100:+.0f}%)")
        ax.plot(t, share, color="#9e9e9e", lw=1.0, ls="--", label="Buy and hold the 40% spot share")
        for c in cs:
            ax.plot([datetime.strptime(x, "%Y-%m-%d") for x in c["t"]], c["equity"], color=COLORS.get(c["variant"], "k"), lw=1.4,
                    label=f"{NICE.get(c['variant'], c['variant'])} ({c['return_pct']:+.1f}%, max DD {c['max_drawdown_pct']:.1f}%)")
        ax.axvspan(t[0], cut, color="#1f77b4", alpha=0.05)
        ax.axvline(cut, color="#1f77b4", lw=0.8, ls=":")
        ax.text(cut, ax.get_ylim()[1], "  ← hold-out | in-sample →", va="top", fontsize=8, color="#1f77b4")
        ax.set_title(sym)
        ax.set_ylabel("Equity (USDT)")
        ax.legend(fontsize=7.5, loc="upper left")
        ax.set_ylim(bottom=max(0, min(min(bh), min(share)) * 0.9), top=min(max(bh) * 1.05, 2600))
    fig.suptitle("One continuous run per symbol, 2021-12 → 2026-12 (illustration: positions carry across months, unlike the 30-day blocks)", weight="bold")
    _save(fig, "fig9_equity_curves.png")


def cmd_charts() -> None:
    os.makedirs(OUT, exist_ok=True)
    plt = _plt()
    I, il = load("reports/hedge-tp2-fixed/results.json", "data/tiles_of/tiles.json")
    H, hl = load("reports/holdout-2022-2024/results.json", "data/tiles_holdout/tiles.json")
    fig_money_flow(plt, I, H)
    fig_means(plt, I, H)
    fig_by_market(plt, I, H, il, hl)
    fig_distribution(plt, H, hl)
    fig_paired(plt, H, hl)
    fig_effects(plt)
    fig_placebo(plt)
    fig_fix(plt)
    fig_equity(plt)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("curves")
    c.add_argument("--workers", type=int, default=4)
    sub.add_parser("charts")
    a = ap.parse_args()
    cmd_curves(a.workers) if a.cmd == "curves" else cmd_charts()


if __name__ == "__main__":
    main()
