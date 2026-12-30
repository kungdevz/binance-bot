"""channel_v1 R4 - one-shot study CLI (spec `.kiro/specs/channel-v1-study/r04-one-shot-study/`, model: trend_v1_report.py).
plan       freeze the run set (`runs.json`) and write `PLAN.md`; reads no price row (file names, SHA256SUMS.txt, git only).
run        refuses unless PLAN.md and runs.json are tracked and clean, hashes match and no `.study_ran` marker exists; runs once.
summarize  `results.json` (+ optional pytest log) -> gates C1-C6 per mode -> `SUMMARY.md`.
No strategy parameter is read from the command line. Backtest only, public market data only.
"""
from __future__ import annotations
import argparse
import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from grid_bot.strategy.channel_v1 import config as C
from grid_bot.strategy.channel_v1.coordinator import run_combined
from grid_bot.strategy.channel_v1.indicators import daily_table, signal_table
from grid_bot.strategy.channel_v1.session import ChannelV1Session
from grid_bot.strategy.trend_v1 import config as TC
from grid_bot.strategy.trend_v1 import metrics as M
from grid_bot.strategy.trend_v1.indicators import daily_table as trend_daily
from grid_bot.strategy.trend_v1.session import TrendV1Session, align_frames
from grid_bot.tools import trend_v1_report as TR
from grid_bot.tools.trend_v1_report import StudyRefused, canonical, guard, read_sums, require_tracked_clean, runset_hash, sha256_file

REPO = TR.REPO
OUT_DIR = os.path.join(REPO, "reports", "channel-v1-study")
def _data_dir() -> str:
    """`data/` of this checkout, else of the main checkout (a git worktree has no gitignored data)."""
    d = os.path.join(REPO, "data")
    if os.path.isdir(d):
        return d
    r = subprocess.run(["git", "-C", REPO, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
    return os.path.join(os.path.dirname(r.stdout.strip()), "data") if r.returncode == 0 else d


DATA_DIR = _data_dir()
TREND_RUNS = os.path.join(REPO, "reports", "trend-v1-study", "runs.json")
BASE_COMMIT = "43ca9e1"
PROTECTED = ("grid_bot/strategy/trend_v1", "grid_bot/tools/trend_v1_paper.py", "reports/trend-v1-study/runs.json")
CODE_PATHS = ("grid_bot/strategy/channel_v1", "grid_bot/strategy/trend_v1", "grid_bot/core", "grid_bot/tools/channel_v1_report.py",
              "grid_bot/tools/trend_v1_report.py")
WARMUP_DAYS = 120
COHORT_IDS = ("P1", "P2", "P3")
COHORTS = {k: TR.COHORTS[k] for k in COHORT_IDS}
G = dict(C1_PF=1.35, C1_PF_STRESS=1.20, C2_MDD=0.12, C2_IOP=0.88, C3_MEDIAN_WIN=0.035, C4_MDD=0.20, C4_CAGR_UPLIFT=0.015,
         C5_GAP=1e-9, C6_MIN_TESTS=275)
VERDICT_RULE = ("A mode is GO iff gates C1-C6 all pass (definitions D26-D31 in `.kiro/specs/channel-v1-study/r04-one-shot-study/design.md`). "
                "The study is GO iff at least one mode is GO; if both are GO the chosen mode is `1D_PURE`. P1 and P2 decide C1, C3, C4; "
                "C2 and C5 use P1, P2 and P3. A NO-GO is reported as NO-GO.")
ATTEMPT_NOTE = (
    "Attempt 1 (PLAN commit `154169d`, run-set hash `9c77472a8168418ddaf6af6249de3b844488c24fa93c76e621ebdd1eda308812`, spec constants KC 2.0 ATR, RSI < 35, ER < 0.25, ADX < 22, W_half 0.045-0.150, R:R >= 1.80 to the midline, stop = KC_lower - 1.0 ATR with a 1.2 ATR floor) "
    "opened 0 trades in all 12 runs. Two causes. (a) Algebra: with `KC_mid - KC_lower = 2 ATR`, `P_entry > KC_lower` and `delta >= 1.2 ATR` (stop one ATR below the lower band), midline R:R = (2 ATR - x) / (x + ATR) for x = P_entry - KC_lower; "
    "the 1.80 hurdle needs x <= 0.07 ATR, so almost no reclaim close qualified (HYBRID: all 10 and 26 signals died on `rr_below_min`). "
    "(b) Empirics: on BTCUSDT 2021-2026 the regime gate held on 193 of 1,835 days, the daily low reached KC_lower on 2 of them and daily RSI(14) was below 35 on 0 (SOLUSDT: 70 regime days, 0 and 0); a 2-ATR drop usually breaks the SMA or lifts ER/ADX first. "
    "Attempt 1 produced no trade return, but its diagnostic counts WERE read on 2021-2026 BTCUSDT and SOLUSDT data (daily table only) before Attempt 2 was written. "
    "Attempt 2 changes, all decided by the user after that read and therefore not out-of-sample for those two symbols: regime `close <= H_20d_prev`, ER <= 0.30, ADX < 28, W_half 0.035-0.180; KC_lower = EMA20 - 1.75 ATR; RSI < 42; "
    "stop anchored at the sweep low minus 0.50 ATR, clamped to 0.80-1.50 ATR; R:R 1.40 measured to the 50/50 blend of TP1 and TP2; midline return >= 2.5%; C3 median winner >= 3.5%. "
    "Gates C1, C2, C4, C5, C6, the position-level controls, the fee and dust rules, the 70/30 coordinator and the mutex are unchanged; `trend_v1` is untouched. "
    "Attempt 1 files are archived as `*_attempt1_deadlock.*` in this folder. The `.study_ran` marker exists, so this plan runs once with `--force --reason`."
)
DECISIONS = (
    "D1-D8 (R1): `H_20d,d-1` = `h_20d_prev` of row d; ADX/RSI Wilder with mean-seeded smoothing (RSI 100 when no losses, 50 when flat); "
    "`1D_PURE` triggers on complete days, `HYBRID_1D_4H` on complete 4h blocks with levels of the latest day closed at or before the block close; "
    "symbols = ordered subset of 3 or 4 coins (P1 has no SOL data); sleeve capital = 10,000 x coins x 0.30. "
    "Attempt 2 regime gate: close > SMA120 and close <= H20_prev and ER <= 0.30 and ADX < 28 and 0.035 <= W_half <= 0.180; KC_lower = EMA20 - 1.75 ATR; RSI < 42.",
    "D9-D19 (R2, Attempt 2): `delta_stop_0 = min(max(P_entry - (min(L_tau, L_tau-1) - 0.50 ATR), 0.80 ATR), 1.50 ATR)`, initial stop = `P_entry - delta`; skips `tp2_below_tp1`, blended R:R `(0.5 TP1 + 0.5 TP2 - P_entry) / delta < 1.40`, `(TP1 - P_entry)/P_entry < 0.025`; TP/stop/forced fill prices at `max(Open, TP) x (1-s)`, `P_stop x (1-s)`, `Open x (1-s)`; "
    "per-bar order gap stop > forced exit at open > entries > intrabar stop > TP1 > TP2 > ratchet (ratchet applies from the next bar); "
    "`bars_held` counts the entry bar as 1 and the time stop exits at the next open once it reaches 240; macro exit at the next 00:00 open; "
    "dust (step remainder) is carried per symbol, sold with the next final exit and valued 0 in equity; sweep evaluated when a trade closes completely.",
    "D20-D25 (R3): the trend sleeve (70%, unmodified `TrendV1Session`, scaled capital via a subclass defined in `channel_v1`) runs first and its trade intervals "
    "drive the mutex (inclusive entry..exit bar) and the preemption handoff at the trend entry open; combined equity = sum of sleeve `e_total`; "
    "overlap = bars where both sleeves hold the same symbol at the bar close; C4 baseline = unmodified portfolio `TrendV1Config` at full capital.",
    "D26-D33 (R4): gate measurements as in the gate list below; two modes tested, tie rule prefers `1D_PURE`, no multiplicity adjustment.",
)
GATES_TEXT = (
    "C1 (P1 and P2, standalone, trades exiting at or after score_from): PF >= 1.35 at 1.0x and >= 1.20 at 1.5x.",
    "C2 (P1, P2, P3, standalone 1.0x): Core MDD <= 0.12 and I_op min >= 0.88.",
    "C3 (P1 and P2, standalone 1.0x): median gross return of winning trades (qty-weighted mean exit price / P_entry - 1, before fees) >= 0.045.",
    "C4 (P1 and P2, costs 1.0x and 1.5x): combined Core MDD <= 0.20 and (combined Calmar > trend baseline Calmar or combined CAGR - baseline CAGR >= 0.015).",
    "C5 (all runs of the mode): concurrent same-symbol bars == 0, book and coin gaps <= 1e-9, 0 errors, 0 entries before score_from.",
    "C6: the 20 `TrendV1Config` hashes rebuilt from current code equal `reports/trend-v1-study/runs.json`; `git diff 43ca9e1` on trend_v1, trend_v1_paper.py and that runs.json is empty; "
    "full pytest log has 0 failures and >= 275 passed.",
)


# ---- run set ---------------------------------------------------------------------------------------------------
def _git(*args: str) -> str:
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise StudyRefused(f"git {' '.join(args)} failed: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def code_fingerprint() -> dict:
    dirty = _git("status", "--porcelain", "--", "grid_bot")
    if dirty:
        raise StudyRefused("uncommitted changes under grid_bot/: commit them first:\n" + dirty)
    return {p: _git("rev-parse", f"HEAD:{p}") for p in CODE_PATHS}


def build_runs(data_dir: str, sums: Optional[Dict[str, str]] = None) -> List[dict]:
    sums = read_sums(data_dir) if sums is None else sums
    runs = []
    for cid, co in COHORTS.items():
        files = {}
        for s in co["symbols"]:
            name = co["files"][s].format(s=s)
            if name not in sums:
                raise StudyRefused(f"{name} has no entry in SHA256SUMS.txt")
            files[s] = {"file": name, "sha256": sums[name]}
        for mode in C.MODES:
            for x in C.COST_MULTS:
                cfg = C.ChannelV1Config(symbols=co["symbols"], mode=mode, cost_mult=x, period=co["period"])
                tcfg = TC.TrendV1Config(mode="portfolio", symbols=co["symbols"], period=co["period"], cost_mult=x)
                runs.append({"id": f"{cid}:{mode}:x{x:.1f}", "cohort": cid, "mode": mode, "cost_mult": x,
                             "symbols": list(co["symbols"]), "files": files, "period": co["period"],
                             "end_exclusive": co["end"], "score": co["score"], "warmup_days": WARMUP_DAYS,
                             "channel_capital": cfg.capital, "config_hash": cfg.hash(), "trend_baseline_hash": tcfg.hash(),
                             "filters": {s: dict(zip(("step", "min_qty", "tick", "min_notional"),
                                                     (f.step, f.min_qty, f.tick, f.min_notional)))
                                         for s in co["symbols"] for f in [C.exchange_filters(s, co["period"])]}})
    return runs


def build_runset(data_dir: str, code: dict, sums: Optional[Dict[str, str]] = None) -> dict:
    return {"version": 1, "base_commit": BASE_COMMIT, "code": code, "gates": G, "verdict_rule": VERDICT_RULE,
            "runs": build_runs(data_dir, sums)}


def render_plan(rs: dict, h: str) -> str:
    L = []
    a = L.append
    a("# channel_v1: one-shot study PLAN (Attempt 2)")
    a("")
    a("Frozen before any price row was read. Spec: `docs/TREND_CHANNEL_V1_SPEC.md`; pre-registration in `.kiro/specs/channel-v1-study/` "
      f"(committed before this plan). Base commit `{rs['base_commit']}`. Backtest only, public market data only.")
    a("")
    a(f"Run-set hash: `{h}`")
    a("")
    a(f"Run units: {len(rs['runs'])} (cohort x mode x cost); each unit runs a standalone channel sleeve, the combined 70/30 portfolio and the standalone trend baseline. "
      "`run` refuses unless this file and `runs.json` are tracked and clean, this file holds the hash above, the run set rebuilt from current code and data has the same hash, "
      "and no `.study_ran` marker exists. A rerun needs `--force --reason \"...\"` and is appended to the marker.")
    a("")
    a("## Attempt history")
    a(ATTEMPT_NOTE)
    a("")
    a("## Rules (no sweeps)")
    a("- Every strategy constant is locked in `grid_bot/strategy/channel_v1/config.py` and the spec; the CLI accepts none.")
    a("- Two pre-registered modes only: `1D_PURE` and `HYBRID_1D_4H`. Costs 1.0x (baseline) and 1.5x (stress), `r_earn` 0.0, taker 0.10% (base-coin on buys), slippage 2 bps per side.")
    a("- Cohorts, data files, windows, warm-up (first 120 complete days; P3 `score_from` 2025-12-22) and the flat pre-roll day are those of the closed `trend_v1` study.")
    a("- Capital: 10,000 USDT per coin in total; combined = 70% `trend_v1` + 30% `channel_v1`; standalone channel uses its 30% sleeve; standalone trend baseline = full capital.")
    a("")
    a("## Locked interpretations (full text in the spec folder)")
    for d in DECISIONS:
        a(f"- {d}")
    a("")
    a("## Gates")
    for g in GATES_TEXT:
        a(f"- {g}")
    a("")
    a("## Verdict rule")
    a(rs["verdict_rule"])
    a("")
    a("## Disclosure")
    a("The same CSV files were loaded in the closed `trend_v1` study and in earlier grid studies (`docs/BACKTEST_RESULTS.md`); no window is unseen. "
      "The spec's motivation (idle USDT share of `trend_v1`) comes from the `trend_v1` results. P3 is a forward slice by date only. Two modes are tested without multiplicity adjustment.")
    a("")
    a("## Cohorts")
    a("| Cohort | Title | Window end (exclusive) | score_from | Period |")
    a("|---|---|---|---|---|")
    for cid, co in COHORTS.items():
        a(f"| {cid} | {co['title']} | {co['end'] or 'end of file'} | "
          f"{'first 120 complete days' if co['score'] == 'first_ready' else co['score'] + ' 00:00 UTC'} | {co['period']} |")
    a("")
    a("## Data files (SHA-256 from `data/SHA256SUMS.txt`, verified again at run time)")
    a("| Cohort | Symbol | File | SHA-256 |")
    a("|---|---|---|---|")
    seen = set()
    for r in rs["runs"]:
        for s, f in r["files"].items():
            if (r["cohort"], s) not in seen:
                seen.add((r["cohort"], s))
                a(f"| {r['cohort']} | {s} | `data/{f['file']}` | `{f['sha256']}` |")
    a("")
    a("## Run configs")
    a("| Run id | Symbols | Channel C_0 | `ChannelV1Config` hash | Trend baseline hash |")
    a("|---|---|---|---|---|")
    for r in rs["runs"]:
        a(f"| {r['id']} | {', '.join(r['symbols'])} | {r['channel_capital']:.0f} | `{r['config_hash'][:16]}` | `{r['trend_baseline_hash'][:16]}` |")
    a("")
    a("## Code fingerprint (git ids at HEAD)")
    for p, v in rs["code"].items():
        a(f"- `{p}`: `{v}`")
    a("")
    return "\n".join(L) + "\n"


def make_plan(data_dir: str, out_dir: str, code: dict, sums: Optional[Dict[str, str]] = None) -> str:
    rs = build_runset(data_dir, code, sums)
    h = runset_hash(rs)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "runs.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rs, fh, indent=1, sort_keys=True)
        fh.write("\n")
    with open(os.path.join(out_dir, "PLAN.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_plan(rs, h))
    return h


# ---- one run unit ----------------------------------------------------------------------------------------------
def _load(spec: dict, data_dir: str, plan_path: str):
    frames, dups = {}, 0
    for s in spec["symbols"]:
        f = spec["files"][s]
        path = os.path.join(data_dir, f["file"])
        if sha256_file(path) != f["sha256"]:
            raise ValueError(f"{f['file']}: SHA-256 differs from the plan")
        df = C.load_hourly(path, plan_path)[["Time", "Open", "High", "Low", "Close", "Volume"]]
        if spec["end_exclusive"]:
            df = df[df["Time"] < pd.Timestamp(spec["end_exclusive"])]
        n = len(df)
        df = df.drop_duplicates("Time").reset_index(drop=True)
        dups += n - len(df)
        frames[s] = df
    return align_frames(frames), dups


def _extra(res, sf, first_scored) -> dict:
    tr = [t for _, t in res.trades if t.exit_time >= first_scored]
    wins = [t.gross_return for t in tr if t.pi_net > 0]
    return {"median_win_gross_return": float(np.median(wins)) if wins else None, "n_wins": len(wins),
            "pre_score_trades": sum(1 for _, t in res.trades if t.entry_time < sf),
            "exit_reasons": {k: sum(1 for _, t in res.trades if t.exit_reason == k) for k in sorted({t.exit_reason for _, t in res.trades})}}


def run_one(spec: dict, data_dir: str, plan_path: str) -> dict:
    try:
        return _run_one(spec, data_dir, plan_path)
    except Exception as e:                         # a failed run is a recorded error, never a skipped one
        return {"id": spec["id"], "error": f"{type(e).__name__}: {e}"}


def _run_one(spec: dict, data_dir: str, plan_path: str) -> dict:
    cfg = C.ChannelV1Config(symbols=tuple(spec["symbols"]), mode=spec["mode"], cost_mult=spec["cost_mult"], period=spec["period"])
    tcfg = TC.TrendV1Config(mode="portfolio", symbols=tuple(spec["symbols"]), period=spec["period"], cost_mult=spec["cost_mult"])
    if cfg.hash() != spec["config_hash"] or tcfg.hash() != spec["trend_baseline_hash"]:
        raise ValueError("config hash differs from the plan")
    frames, dups = _load(spec, data_dir, plan_path)
    sf = TR.score_from_of(spec, frames)
    syms = tuple(spec["symbols"])
    dl = {s: daily_table(frames[s], cfg) for s in syms}
    td = {s: trend_daily(frames[s]) for s in syms}
    sg = {s: signal_table(frames[s], cfg, dl[s]) for s in syms}
    cut = {s: f[f["Time"] >= sf - pd.Timedelta(days=1)].reset_index(drop=True) for s, f in frames.items()}
    t_cut = pd.DatetimeIndex(cut[syms[0]]["Time"])
    after = t_cut[t_cut >= sf]
    if len(after) == 0:
        raise ValueError(f"no bar at or after score_from {sf}")
    first = after[0]
    ch = ChannelV1Session(cfg).run(cut, daily=dl, signals=sg, trade_from=sf)
    comb, summed = run_combined(cfg, cut, td, dl, sg, sf)
    base = TrendV1Session(tcfg).run(cut, daily=td)
    out = {"id": spec["id"], "score_from": str(sf), "first_scored_bar": str(first), "dup_rows": dups, "n_bars": len(ch.tel),
           "channel": {"metrics": M.run_metrics(ch, cut, sf), "skips": ch.skips, "session_errors": ch.errors[:3], **_extra(ch, sf, first),
                       "signals": {s: int((sg[s].index >= sf).sum()) for s in syms}},
           "combined": {"metrics": M.run_metrics(summed, cut, sf), "overlap_bars": comb.overlap_bars, "mutex_blocks": comb.mutex_blocks,
                        "handoffs": comb.handoffs, "channel_skips": comb.channel.skips, "errors": len(summed.errors),
                        "trend_sleeve_trades": len(comb.trend.trades),
                        "channel_sleeve_pi_net": float(sum(t.pi_net for _, t in comb.channel.trades)),
                        "trend_sleeve_pi_net": float(sum(t.pi_net for _, t in comb.trend.trades))},
           "trend_baseline": {"metrics": M.run_metrics(base, cut, sf), "pre_score_trades": sum(1 for _, t in base.trades if t.entry_time < sf)}}
    return out


def _run_job(args):
    return run_one(*args)


# ---- gates -----------------------------------------------------------------------------------------------------
def c6(pytest_log: Optional[str]) -> dict:
    """Zero regression on trend_v1: hashes, git diff against the base commit, test log."""
    out = {"hashes_equal": False, "diff_empty": False, "tests_ok": False, "detail": {}}
    try:
        with open(TREND_RUNS, encoding="utf-8") as fh:
            committed = {r["id"]: r["config_hash"] for r in json.load(fh)["runs"]}
        rebuilt = {r["id"]: r["config_hash"] for r in TR.build_runs(DATA_DIR, sums=TR.read_sums(DATA_DIR))}
        out["hashes_equal"] = committed == rebuilt and len(committed) == 20
        out["detail"]["n_hashes"] = len(committed)
    except Exception as e:
        out["detail"]["hash_error"] = f"{type(e).__name__}: {e}"
    try:
        out["diff_empty"] = _git("diff", "--stat", BASE_COMMIT, "--", *PROTECTED) == ""
    except StudyRefused as e:
        out["detail"]["diff_error"] = str(e)
    if pytest_log and os.path.isfile(pytest_log):
        txt = open(pytest_log, encoding="utf-8", errors="replace").read()
        m = re.search(r"(\d+) passed", txt)
        bad = re.search(r"(\d+) (failed|error)", txt)
        n = int(m.group(1)) if m else 0
        out["detail"]["passed"] = n
        out["tests_ok"] = bool(m) and not bad and n >= G["C6_MIN_TESTS"]
    out["pass"] = out["hashes_equal"] and out["diff_empty"] and out["tests_ok"]
    return out


def mode_gates(results: Dict[str, dict], mode: str, c6res: dict) -> dict:
    def r(c, x):
        return results.get(f"{c}:{mode}:x{x:.1f}")
    ok = lambda c, x: (r(c, x) is not None and "error" not in r(c, x))
    g, why = {}, []
    # C1
    try:
        g["C1"] = all(r(c, 1.0)["channel"]["metrics"]["profit_factor"] >= G["C1_PF"] and r(c, 1.5)["channel"]["metrics"]["profit_factor"] >= G["C1_PF_STRESS"]
                      for c in ("P1", "P2"))
        g["C2"] = all(r(c, 1.0)["channel"]["metrics"]["core_mdd"] <= G["C2_MDD"] and r(c, 1.0)["channel"]["metrics"]["i_op_min"] >= G["C2_IOP"]
                      for c in COHORT_IDS)
        g["C3"] = all((r(c, 1.0)["channel"]["median_win_gross_return"] or -1) >= G["C3_MEDIAN_WIN"] for c in ("P1", "P2"))
        c4 = []
        for c in ("P1", "P2"):
            for x in C.COST_MULTS:
                cm, tm = r(c, x)["combined"]["metrics"], r(c, x)["trend_baseline"]["metrics"]
                c4.append(cm["core_mdd"] <= G["C4_MDD"] and (cm["calmar_ratio"] > tm["calmar_ratio"]
                                                             or cm["total_net_cagr"] - tm["total_net_cagr"] >= G["C4_CAGR_UPLIFT"]))
        g["C4"] = all(c4)
        c5 = True
        for c in COHORT_IDS:
            for x in C.COST_MULTS:
                u = r(c, x)
                for k in ("channel", "combined"):
                    m = u[k]["metrics"]
                    c5 &= m["max_book_gap"] <= G["C5_GAP"] and m["max_coin_gap"] <= G["C5_GAP"] and m["errors"] == 0
                c5 &= u["combined"]["overlap_bars"] == 0 and u["channel"]["pre_score_trades"] == 0
        g["C5"] = bool(c5)
    except (TypeError, KeyError) as e:
        why.append(f"missing or failed runs: {type(e).__name__}: {e}")
        for k in ("C1", "C2", "C3", "C4", "C5"):
            g.setdefault(k, False)
    g["C6"] = bool(c6res["pass"])
    g = {k: bool(v) for k, v in g.items()}
    return {"gates": g, "go": all(g.get(k, False) for k in ("C1", "C2", "C3", "C4", "C5", "C6")), "notes": why}


def verdicts(results: Dict[str, dict], pytest_log: Optional[str]) -> dict:
    c6res = c6(pytest_log)
    modes = {m: mode_gates(results, m, c6res) for m in C.MODES}
    errs = [k for k, v in results.items() if "error" in v]
    go_modes = [m for m in C.MODES if modes[m]["go"] and not errs]
    chosen = "1D_PURE" if "1D_PURE" in go_modes else (go_modes[0] if go_modes else None)
    return {"modes": modes, "c6": c6res, "run_errors": errs, "strategy": "GO" if chosen else "NO-GO", "chosen_mode": chosen}


# ---- run / summarize -------------------------------------------------------------------------------------------
def execute_run(plan_path: str, data_dir: str, workers: int = 1, force: bool = False, reason: str = "",
                sums: Optional[Dict[str, str]] = None) -> dict:
    plan = os.path.abspath(plan_path)
    out_dir = os.path.dirname(plan)
    runs_path = os.path.join(out_dir, "runs.json")
    require_tracked_clean(runs_path)
    with open(runs_path, encoding="utf-8") as fh:
        committed = json.load(fh)
    rebuilt = build_runset(data_dir, code_fingerprint(), sums)
    h = runset_hash(rebuilt)
    if canonical(committed) != canonical(rebuilt):
        raise StudyRefused("runs.json differs from the run set rebuilt from the current code, configs and data")
    info = guard(plan, h, force=force, reason=reason)
    jobs = [(s, data_dir, plan) for s in committed["runs"]]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            outs = list(ex.map(_run_job, jobs))
    else:
        outs = [run_one(*j) for j in jobs]
    results = {}
    for r in outs:
        results[r["id"]] = r
        print(f"{r['id']}: {'ERROR ' + r['error'] if 'error' in r else 'ok'}", flush=True)
    doc = {"run_set_hash": h, "guard": info, "runset": committed, "results": results}
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True, default=TR._plain)
        fh.write("\n")
    return doc


def pct(x, d=1) -> str:
    return "n/a" if x is None else ("inf" if x == math.inf else f"{100 * x:.{d}f}%")


def num(x, d=2) -> str:
    return "n/a" if x is None else ("inf" if x == math.inf else f"{x:.{d}f}")


def render_summary(doc: dict, vd: dict) -> str:
    res, L = doc["results"], []
    a = L.append
    a("# channel_v1: one-shot study SUMMARY")
    a("")
    a(f"Run-set hash `{doc['run_set_hash']}`; PLAN commit `{doc['guard']['commit']}`; forced rerun: {doc['guard']['forced']}.")
    a("")
    a(f"## Verdict: **{vd['strategy']}**" + (f" (mode `{vd['chosen_mode']}`)" if vd["chosen_mode"] else ""))
    a(doc["runset"]["verdict_rule"])
    a("")
    a("| Mode | C1 | C2 | C3 | C4 | C5 | C6 | GO |")
    a("|---|---|---|---|---|---|---|---|")
    for m, v in vd["modes"].items():
        g = v["gates"]
        a(f"| {m} | " + " | ".join("pass" if g[k] else "FAIL" for k in ("C1", "C2", "C3", "C4", "C5", "C6")) + f" | {'GO' if v['go'] else 'NO-GO'} |")
    a("")
    a(f"C6 detail: {json.dumps(vd['c6'])}")
    for e in vd["run_errors"]:
        a(f"- run error: {e}: {res[e]['error']}")
    a("")
    a("## Standalone channel sleeve")
    a("| Run | CAGR | MDD | I_op min | PF | Trades | Win | Median win gross | Time in mkt | Wallet end | Skips |")
    a("|---|---|---|---|---|---|---|---|---|---|---|")
    for k, x in res.items():
        if "error" in x:
            continue
        m = x["channel"]["metrics"]
        a(f"| {k} | {pct(m['total_net_cagr'])} | {pct(m['core_mdd'])} | {num(m['i_op_min'], 3)} | {num(m['profit_factor'])} | {m['trade_count']} | "
          f"{pct(m['win_rate'], 0)} | {pct(x['channel']['median_win_gross_return'])} | {num(m['time_in_market_pct'], 1)}% | {num(m['wallet_end'], 0)} | "
          f"{sum(x['channel']['skips'].values())} |")
    a("")
    a("## Combined 70/30 vs standalone trend_v1 (full capital)")
    a("| Run | Comb CAGR | Comb MDD | Comb Calmar | Trend CAGR | Trend MDD | Trend Calmar | Overlap bars | Mutex blocks | Handoffs |")
    a("|---|---|---|---|---|---|---|---|---|---|")
    for k, x in res.items():
        if "error" in x:
            continue
        c, t = x["combined"], x["trend_baseline"]["metrics"]
        m = c["metrics"]
        a(f"| {k} | {pct(m['total_net_cagr'])} | {pct(m['core_mdd'])} | {num(m['calmar_ratio'])} | {pct(t['total_net_cagr'])} | "
          f"{pct(t['core_mdd'])} | {num(t['calmar_ratio'])} | {c['overlap_bars']} | {c['mutex_blocks']} | {c['handoffs']} |")
    a("")
    a("Exit reasons (standalone, 1.0x):")
    for k, x in res.items():
        if "error" not in x and k.endswith("x1.0"):
            a(f"- {k}: {x['channel']['exit_reasons']}")
    a("")
    a("Disclosure: no window is unseen (same files as the closed trend_v1 study and earlier grid studies); two modes tested without multiplicity adjustment.")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--data-dir", default=DATA_DIR)
    p.add_argument("--out-dir", default=OUT_DIR)
    r = sub.add_parser("run")
    r.add_argument("--plan", default=os.path.join(OUT_DIR, "PLAN.md"))
    r.add_argument("--data-dir", default=DATA_DIR)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--force", action="store_true")
    r.add_argument("--reason", default="")
    s = sub.add_parser("summarize")
    s.add_argument("--results", default=os.path.join(OUT_DIR, "results.json"))
    s.add_argument("--pytest-log", default=None)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "plan":
            h = make_plan(a.data_dir, a.out_dir, code_fingerprint())
            n = len(json.load(open(os.path.join(a.out_dir, "runs.json"), encoding="utf-8"))["runs"])
            print(f"runs: {n}\nrun-set hash: {h}")
        elif a.cmd == "run":
            doc = execute_run(a.plan, a.data_dir, workers=a.workers, force=a.force, reason=a.reason)
            errs = [k for k, v in doc["results"].items() if "error" in v]
            print(f"done: {len(doc['results'])} runs, {len(errs)} errors")
            return 1 if errs else 0
        else:
            with open(a.results, encoding="utf-8") as fh:
                doc = json.load(fh)
            vd = verdicts(doc["results"], a.pytest_log)
            out = os.path.join(os.path.dirname(os.path.abspath(a.results)), "SUMMARY.md")
            with open(out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(render_summary(doc, vd))
            with open(os.path.join(os.path.dirname(out), "verdict.json"), "w", encoding="utf-8", newline="\n") as fh:
                json.dump(vd, fh, indent=1, sort_keys=True, default=TR._plain)
            print(f"wrote {out}; verdict {vd['strategy']} {vd['chosen_mode']}")
    except StudyRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
