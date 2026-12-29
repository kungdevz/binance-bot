"""Trend v1 T4 – one-shot study CLI (spec `.kiro/specs/trend-following-v1/r04-one-shot-study/`).

plan       freeze the run set (`runs.json`: every config hash, data file + SHA-256, window rule, filters, gates, code fingerprint)
           and write `PLAN.md`; prints the run-set hash. Reads no price row (file names, `data/SHA256SUMS.txt`, git only).
run        refuses unless PLAN.md and runs.json are tracked and clean, PLAN.md holds the run-set hash, the run set rebuilt from the
           current code and data equals runs.json, and no `.study_ran` marker exists; then runs every run once -> `results.json`.
summarize  `results.json` -> `SUMMARY.md` (+ verdicts).
No strategy parameter is read from the command line. Backtest only, public market data only, no exchange call.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from typing import Callable, Dict, List, Optional

import pandas as pd

from grid_bot.strategy.trend_v1 import config as C
from grid_bot.strategy.trend_v1 import metrics as M
from grid_bot.strategy.trend_v1.indicators import daily_table
from grid_bot.strategy.trend_v1.session import TrendV1Session, align_frames

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO, "reports", "trend-v1-study")
DATA_DIR = os.path.join(REPO, "data")
WARMUP_DAYS = 120
EARN_RUNS = (C.R_EARN,)               # Binance TH: r_earn 0.0 only (no Earn variants)
CODE_PATHS = ("grid_bot/strategy/trend_v1", "grid_bot/strategy/harvester", "grid_bot/strategy/pyramid",
              "grid_bot/tools/trend_v1_report.py")
END_2026 = "2026-12-22"
HOLD = "{s}_1h_pyr_holdout.csv"
CALIB = "{s}_1h_pyr_calib.csv"
XS = "{s}_1h_harv_xs.csv"
MARKER = ".study_ran"

TRI = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
QUAD = C.PORTFOLIO_SYMBOLS
MODERN = {"BTCUSDT": CALIB, "ETHUSDT": CALIB, "BNBUSDT": CALIB, "SOLUSDT": XS}
# `score`: "first_ready" = 00:00 UTC of the day after the first 120 complete UTC days of the common bars;
#          an ISO date = that day 00:00 UTC (>= 120 complete days of earlier history required).
COHORTS: Dict[str, dict] = {
    "P1": dict(kind="portfolio", symbols=TRI, files={s: HOLD for s in TRI}, period="temporal", end=None,
               score="first_ready", decisive=True, title="2017-2021 full-cycle shared-cash portfolio (3 coins)"),
    "P2": dict(kind="portfolio", symbols=QUAD, files=MODERN, period="standard", end=END_2026,
               score="first_ready", decisive=True, title="2021-2026 full-cycle shared-cash portfolio (4 coins)"),
    "P3": dict(kind="portfolio", symbols=QUAD, files=MODERN, period="standard", end=END_2026,
               score="2025-12-22", decisive=False, title="2025-12-22 to 2026-12-22 forward slice (4 coins, warm indicators)"),
    "S1": dict(kind="single", symbols=TRI, files={s: HOLD for s in TRI}, period="temporal", end=None,
               score="first_ready", decisive=False, title="2017-2021 single-coin attribution"),
    "S2": dict(kind="single", symbols=QUAD, files=MODERN, period="standard", end=END_2026,
               score="first_ready", decisive=False, title="2021-2026 single-coin attribution"),
}
VERDICT_RULE = ("GO iff the decisive cohorts P1 and P2 each pass all 5 hard gates (r_earn 0.0, base cost 1.0x and stress cost 1.5x) "
                "and every run of the whole run set finished with 0 errors, 0 conservation gaps above 1e-9 and 0 trades before "
                "its score_from. P3, S1 and S2 are reported with the same gate flags and do not decide.")


ATTEMPT_NOTE = ("Attempt 1 (PLAN commit `42c57c5`, run-set hash `1a76afd7e327dedd9d07aab1150e24f9c1b019fc3622b02ea5be46ce550ceb47`) failed on a tool bug: "
                "`score_from_of` used the first complete UTC day + 120 calendar days instead of the approved rule, so fewer than 120 complete days "
                "preceded `score_from` and the pre-run check refused 18 of 20 runs (only P3 ran). The fix (commit `212952a`) implements the rule "
                "as written: 00:00 UTC of the day after the 120th complete day; scoring starts at the first existing bar at or after it. "
                "No strategy constant, cohort, fee, gate or verdict rule changed. Attempt 1 results (`results_attempt1.json`) were not read and "
                "are kept unread with the `.study_ran` marker. This plan (attempt 2) runs once with `--force --reason`.")


class StudyRefused(Exception):
    pass


# ---- helpers ---------------------------------------------------------------------------------------------------
def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _plain(o):
    """json fallback: numpy scalars -> Python scalars."""
    if hasattr(o, "item"):
        return o.item()
    raise TypeError(f"not JSON serializable: {type(o).__name__}")


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def runset_hash(runset: dict) -> str:
    return hashlib.sha256(canonical(runset).encode()).hexdigest()


def read_sums(data_dir: str) -> Dict[str, str]:
    """`data/SHA256SUMS.txt` (text) -> {file name: sha256}. Opens no CSV."""
    out = {}
    with open(os.path.join(data_dir, "SHA256SUMS.txt"), encoding="utf-8") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) >= 2:
                out[parts[-1].lstrip("*")] = parts[0].lower()
    return out


def _git(cwd: str, *args: str) -> str:
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise StudyRefused(f"git {' '.join(args)} failed: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def code_fingerprint(repo: str = REPO) -> dict:
    """git tree / blob ids of the code a run uses (HEAD). Refuses a dirty working tree under `grid_bot/`."""
    dirty = _git(repo, "status", "--porcelain", "--", "grid_bot")
    if dirty:
        raise StudyRefused("uncommitted changes under grid_bot/: commit them first:\n" + dirty)
    return {p: _git(repo, "rev-parse", f"HEAD:{p}") for p in CODE_PATHS}


def require_tracked_clean(path: str) -> None:
    d, f = os.path.dirname(os.path.abspath(path)), os.path.basename(path)
    if not os.path.isfile(path):
        raise StudyRefused(f"{path} not found")
    r = subprocess.run(["git", "-C", d, "ls-files", "--error-unmatch", f], capture_output=True, text=True)
    if r.returncode != 0:
        raise StudyRefused(f"{path} is not tracked by git: commit it first")
    if _git(d, "status", "--porcelain", "--", f):
        raise StudyRefused(f"{path} has uncommitted changes: commit it first")


# ---- run set ---------------------------------------------------------------------------------------------------
def items_of(cid: str, co: dict) -> List[tuple]:
    """[(item id, mode, symbols)]: one item for a portfolio cohort, one per coin for a single-coin cohort."""
    if co["kind"] == "portfolio":
        return [(cid, "portfolio", tuple(co["symbols"]))]
    return [(f"{cid}:{s}", "single", (s,)) for s in co["symbols"]]


def build_runs(data_dir: str, cohorts: dict = COHORTS, sums: Optional[Dict[str, str]] = None) -> List[dict]:
    """Deterministic run list: cohort item x r_earn x cost. Reads no price row (hashes come from SHA256SUMS.txt)."""
    sums = read_sums(data_dir) if sums is None else sums
    runs = []
    for cid, co in cohorts.items():
        for item, mode, syms in items_of(cid, co):
            files = {}
            for s in syms:
                name = co["files"][s].format(s=s)
                if name not in sums:
                    raise StudyRefused(f"{name} has no entry in SHA256SUMS.txt")
                files[s] = {"file": name, "sha256": sums[name]}
            for r in EARN_RUNS:
                for x in C.COST_MULTS:
                    cfg = C.TrendV1Config(mode=mode, symbols=syms, period=co["period"], r_earn=r, cost_mult=x)
                    runs.append({
                        "id": f"{item}:e{r:.3f}:x{x:.1f}", "cohort": cid, "item": item, "decisive": co["decisive"],
                        "mode": mode, "symbols": list(syms), "files": files, "period": co["period"],
                        "end_exclusive": co["end"], "score": co["score"], "warmup_days": WARMUP_DAYS,
                        "capital": cfg.capital, "w_max": cfg.w_max, "r_earn": r, "cost_mult": x,
                        "config_hash": cfg.hash(),
                        "filters": {s: dict(zip(("step", "min_qty", "tick", "min_notional"),
                                                (f.step, f.min_qty, f.tick, f.min_notional)))
                                    for s in syms for f in [C.exchange_filters(s, co["period"])]}})
    return runs


def build_runset(data_dir: str, code: dict, cohorts: dict = COHORTS, sums: Optional[Dict[str, str]] = None) -> dict:
    gates = {k: getattr(C, k) for k in ("GATE_MDD", "GATE_MDD_STRESS", "GATE_IOP_MIN", "GATE_IOP_END", "GATE_CAGR",
                                        "GATE_CAGR_STRESS", "GATE_CALMAR", "GATE_PF", "GATE_PF_STRESS", "GATE_CONSERVATION")}
    return {"version": 1, "code": code, "gates": gates, "verdict_rule": VERDICT_RULE,
            "runs": build_runs(data_dir, cohorts, sums)}


def _list(x) -> str:
    return ", ".join(x)


def render_plan(rs: dict, h: str, cohorts: dict = COHORTS) -> str:
    L = []
    a = L.append
    a("# Trend-Following Bot v1: one-shot study PLAN")
    a("")
    a("Frozen before any price row was read. Spec: `docs/TREND_FOLLOWING_V1_SPEC.md`; section T4 in `.kiro/specs/trend-following-v1/r04-one-shot-study/`. "
      "Backtest only, public market data only.")
    a("")
    a(f"Run-set hash: `{h}`")
    a("")
    a(f"Runs: {len(rs['runs'])}. `run` refuses unless this file and `runs.json` are tracked and clean, this file holds the hash above, "
      "the run set rebuilt from the current code and data has the same hash, and no `.study_ran` marker exists. "
      "A rerun needs `--force --reason \"...\"` and is appended to the marker.")
    a("")
    a("## Rules (no sweeps)")
    a("- Every strategy constant is locked in `grid_bot/strategy/trend_v1/config.py` and the spec; the CLI accepts none.")
    a("- Execution venue: Binance TH (`api.binance.th`) spot. Staking / Flexible Earn is not permitted under Thai SEC rules, so `r_earn` = 0.0 in every run; no Earn variant exists in this study.")
    a("- Two runs per item: cost 1.0x (gate baseline) and 1.5x (stress), both at `r_earn` 0.0. Gates use these two runs.")
    a(f"- Warm-up: `score_from` = 00:00 UTC of the day after the first {WARMUP_DAYS} complete 24-bar UTC days of the common bars "
      "(cohorts P1, P2, S1, S2; no trade can happen earlier). P3: `score_from` = 2025-12-22 00:00 UTC with the daily indicators "
      "computed on all earlier bars; its session starts flat one day earlier (no trade in that unscored day), so the first possible "
      "entry is at 2025-12-22 00:00 UTC.")
    a("- Frames are cut at `end_exclusive` before anything is computed, aligned to the common hours (portfolio), duplicates by `Time` dropped (counted).")
    a("- Capital: 10,000 USDT per coin (single 10,000; 3 coins 30,000; 4 coins 40,000). `w_max` 0.95 single, 0.25 portfolio (3 and 4 coins).")
    a("- Costs: Binance TH spot Crypto/USDT taker fee 0.10% VAT-inclusive (`f_taker` 0.0010 at 1.0x, 0.0015 at 1.5x) and slippage 2 bps per side (0.0002 at 1.0x, 0.0003 at 1.5x).")
    a("")
    a("## Gates (`r_earn` 0.0, cost 1.0x base and 1.5x stress)")
    g = rs["gates"]
    a(f"1. Core MDD <= {g['GATE_MDD']:.2f} (1.0x), <= {g['GATE_MDD_STRESS']:.2f} (1.5x).")
    a(f"2. I_op min >= {g['GATE_IOP_MIN']:.2f} and I_op end >= {g['GATE_IOP_END']:.2f} (1.0x run).")
    a(f"3. Total net CAGR >= {g['GATE_CAGR']:.2f} (1.0x), >= {g['GATE_CAGR_STRESS']:.2f} (1.5x).")
    a(f"4. Calmar >= {g['GATE_CALMAR']:.2f} and profit factor >= {g['GATE_PF']:.2f} (1.0x); profit factor >= {g['GATE_PF_STRESS']:.2f} (1.5x).")
    a(f"5. Book and coin conservation gap <= {g['GATE_CONSERVATION']:g} and 0 errors (both runs).")
    a("")
    a("## Verdict rule")
    a(rs["verdict_rule"])
    a("")
    a("## Disclosure")
    a("Data from 2021 to 2025 was seen in earlier grid studies (`docs/BACKTEST_RESULTS.md` sections 11 to 14). The 2017-2021 files `*_1h_pyr_holdout.csv` (P1, S1), "
      "`SOLUSDT_1h_harv_xs.csv` (P2, P3, S2) and the 2021-2026 files `*_1h_pyr_calib.csv` (P2, P3, S2) were all loaded before in the archived `regime-v3` hold-out run "
      "(`docs/BACKTEST_RESULTS.md` section 14). `trend_v1` is a different pure trend-following architecture (long-only spot, Donchian entry, Chandelier ATR exit) with zero parameter sweeps and "
      "locked constants, but none of its windows is unseen data. P3 is a forward slice only in the sense of its dates.")
    a("")
    a("## Attempt history")
    a(ATTEMPT_NOTE)
    a("")
    a("## Cohorts")
    a("| Cohort | Title | Decisive | Window end (exclusive) | score_from | Period |")
    a("|---|---|---|---|---|---|")
    for cid, co in cohorts.items():
        a(f"| {cid} | {co['title']} | {'yes' if co['decisive'] else 'no'} | {co['end'] or 'end of file'} | "
          f"{'first 120 complete days' if co['score'] == 'first_ready' else co['score'] + ' 00:00 UTC'} | {co['period']} |")
    a("")
    a("## Data files (SHA-256 from `data/SHA256SUMS.txt`, verified again at run time)")
    a("| Cohort | Symbol | File | SHA-256 |")
    a("|---|---|---|---|")
    seen = set()
    for r in rs["runs"]:
        for s, f in r["files"].items():
            key = (r["cohort"], s)
            if key not in seen:
                seen.add(key)
                a(f"| {r['cohort']} | {s} | `data/{f['file']}` | `{f['sha256']}` |")
    a("")
    a("## Run configs (`TrendV1Config` hash)")
    a("| Run id | Mode | Symbols | C_0 | w_max | r_earn | Cost | Config hash |")
    a("|---|---|---|---|---|---|---|---|")
    for r in rs["runs"]:
        a(f"| {r['id']} | {r['mode']} | {_list(r['symbols'])} | {r['capital']:.0f} | {r['w_max']} | {r['r_earn']} | {r['cost_mult']}x | `{r['config_hash'][:16]}` |")
    a("")
    a("## Code fingerprint (git ids at HEAD)")
    for p, v in rs["code"].items():
        a(f"- `{p}`: `{v}`")
    a("")
    return "\n".join(L) + "\n"


def make_plan(data_dir: str, out_dir: str, code: dict, cohorts: dict = COHORTS, sums: Optional[Dict[str, str]] = None) -> str:
    rs = build_runset(data_dir, code, cohorts, sums)
    h = runset_hash(rs)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "runs.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rs, fh, indent=1, sort_keys=True)
        fh.write("\n")
    with open(os.path.join(out_dir, "PLAN.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_plan(rs, h, cohorts))
    return h


# ---- guard -----------------------------------------------------------------------------------------------------
HASH_RE = re.compile(r"run[ _-]?set[ _-]?hash\W+([0-9a-f]{64})", re.I)


def plan_hash(plan_path: str) -> str:
    with open(plan_path, encoding="utf-8") as fh:
        m = HASH_RE.search(fh.read())
    if not m:
        raise StudyRefused(f"{plan_path} has no 'Run-set hash: <sha256>' line")
    return m.group(1).lower()


def guard(plan_path: str, h: str, force: bool = False, reason: str = "") -> dict:
    """PLAN tracked + clean + holds the hash; `.study_ran` blocks a rerun unless force and a reason are given."""
    require_tracked_clean(plan_path)
    if plan_hash(plan_path) != h.lower():
        raise StudyRefused(f"run-set hash mismatch: plan {plan_hash(plan_path)[:12]}, run {h[:12]}")
    d = os.path.dirname(os.path.abspath(plan_path))
    commit = _git(d, "rev-parse", "HEAD")
    marker = os.path.join(d, MARKER)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    if os.path.exists(marker):
        if not force or not reason.strip():
            raise StudyRefused(f"the study already ran ({marker}); a rerun needs --force --reason \"...\"")
        with open(marker, "a", encoding="utf-8") as fh:
            fh.write(f"FORCED RERUN {now} commit={commit} run_set_hash={h} reason={reason.strip()}\n")
        return {"commit": commit, "forced": True, "reason": reason.strip(), "time": now}
    with open(marker, "w", encoding="utf-8") as fh:
        fh.write(f"RAN {now} commit={commit} run_set_hash={h}\n")
    return {"commit": commit, "forced": False, "reason": "", "time": now}


# ---- one run ---------------------------------------------------------------------------------------------------
def complete_days(df: pd.DataFrame) -> pd.DatetimeIndex:
    t = pd.DatetimeIndex(df["Time"])
    n = pd.Series(1, index=t).groupby(t.normalize()).size()
    return n[n == 24].index


def score_from_of(spec: dict, frames: Dict[str, pd.DataFrame]) -> pd.Timestamp:
    first = next(iter(frames.values()))
    days = complete_days(first)
    if len(days) == 0:
        raise ValueError("no complete UTC day")
    if spec["score"] == "first_ready":                   # 00:00 UTC after the 120th complete day (gaps do not count as days)
        if len(days) < spec["warmup_days"]:
            raise ValueError(f"fewer than {spec['warmup_days']} complete days in the data")
        sf = days[spec["warmup_days"] - 1] + pd.Timedelta(days=1)
    else:
        sf = pd.Timestamp(spec["score"])
    if int((days < sf).sum()) < spec["warmup_days"]:
        raise ValueError(f"fewer than {spec['warmup_days']} complete days before score_from {sf}")
    return sf


def _load(spec: dict, data_dir: str, plan_path: str) -> tuple:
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


def run_one(spec: dict, data_dir: str, plan_path: str) -> dict:
    try:
        return _run_one(spec, data_dir, plan_path)
    except Exception as e:                               # a failed run is a recorded error, never a skipped one
        return {"id": spec["id"], "error": f"{type(e).__name__}: {e}"}


def _run_one(spec: dict, data_dir: str, plan_path: str) -> dict:
    cfg = C.TrendV1Config(mode=spec["mode"], symbols=tuple(spec["symbols"]), period=spec["period"],
                          r_earn=spec["r_earn"], cost_mult=spec["cost_mult"])
    if cfg.hash() != spec["config_hash"]:
        raise ValueError("config hash differs from the plan")
    frames, dups = _load(spec, data_dir, plan_path)
    sf = score_from_of(spec, frames)
    daily = {s: daily_table(frames[s]) for s in spec["symbols"]}         # causal; history before score_from warms it
    start = sf - pd.Timedelta(days=1)                                    # unscored flat pre-roll day (no queue, no trade)
    cut = {s: f[f["Time"] >= start].reset_index(drop=True) for s, f in frames.items()}
    res = TrendV1Session(cfg).run(cut, daily=daily)
    t_cut = pd.DatetimeIndex(cut[spec["symbols"][0]]["Time"])
    after = t_cut[t_cut >= sf]
    if len(after) == 0:
        raise ValueError(f"no bar at or after score_from {sf}")
    first_scored = after[0]                              # first existing bar >= score_from (the 00:00 bar may be missing)
    m = M.run_metrics(res, cut, sf)
    per = {}
    for s, t in res.trades:
        d = per.setdefault(s, {"trades": 0, "pi_net": 0.0, "wins": 0})
        d["trades"] += 1
        d["pi_net"] += t.pi_net
        d["wins"] += t.pi_net > 0
    early = sum(1 for _, t in res.trades if t.entry_time < sf)
    return {"id": spec["id"], "metrics": m, "per_symbol": per, "skips": res.skips, "session_errors": res.errors[:3],
            "pre_score_trades": early, "dup_rows": dups, "n_bars": len(res.tel), "first_bar": str(cut[spec["symbols"][0]]["Time"].iloc[0]),
            "last_bar": str(res.tel["time"].iloc[-1]), "score_from": str(sf), "first_scored_bar": str(first_scored), "open_at_end": int(res.tel["n_long"].iloc[-1])}


def _run_job(args):
    return run_one(*args)


# ---- verdicts --------------------------------------------------------------------------------------------------
def item_gates(runset: dict, results: Dict[str, dict]) -> Dict[str, dict]:
    out = {}
    for item in dict.fromkeys(r["item"] for r in runset["runs"]):
        def metrics(e, x):
            r = results.get(f"{item}:e{e:.3f}:x{x:.1f}")
            return r["metrics"] if r and "metrics" in r else None
        base, stress = metrics(C.R_EARN, 1.0), metrics(C.R_EARN, 1.5)
        out[item] = M.gates(base, stress) if base and stress else None
    return out


def verdicts(runset: dict, results: Dict[str, dict]) -> dict:
    ig = item_gates(runset, results)
    reasons = []
    for r in runset["runs"]:
        res = results.get(r["id"])
        if res is None:
            reasons.append(f"{r['id']}: no result")
        elif "error" in res:
            reasons.append(f"{r['id']}: {res['error']}")
        else:
            m = res["metrics"]
            if m["errors"] or m["max_book_gap"] > C.GATE_CONSERVATION or m["max_coin_gap"] > C.GATE_CONSERVATION:
                reasons.append(f"{r['id']}: conservation or session errors")
            if res["pre_score_trades"]:
                reasons.append(f"{r['id']}: {res['pre_score_trades']} trades before score_from")
    decisive = {c: ig.get(c) for c in dict.fromkeys(r["cohort"] for r in runset["runs"] if r["decisive"])}
    for c, g in decisive.items():
        if g is None:
            reasons.append(f"{c}: gates not computable")
        elif not g["go"]:
            reasons.append(f"{c}: failed gates " + ", ".join(k for k, v in g.items() if k != "go" and not v))
    go = bool(decisive) and not reasons
    return {"items": ig, "decisive": {c: (g["go"] if g else False) for c, g in decisive.items()},
            "strategy": "GO" if go else "NO-GO", "reasons": reasons}


# ---- run / summarize -------------------------------------------------------------------------------------------
def execute_run(plan_path: str, data_dir: str, code_fn: Callable[[], dict] = code_fingerprint, cohorts: dict = COHORTS,
                workers: int = 1, force: bool = False, reason: str = "", sums: Optional[Dict[str, str]] = None) -> dict:
    plan = os.path.abspath(plan_path)
    out_dir = os.path.dirname(plan)
    runs_path = os.path.join(out_dir, "runs.json")
    require_tracked_clean(runs_path)
    with open(runs_path, encoding="utf-8") as fh:
        committed = json.load(fh)
    rebuilt = build_runset(data_dir, code_fn(), cohorts, sums)
    h = runset_hash(rebuilt)
    if canonical(committed) != canonical(rebuilt):
        raise StudyRefused("runs.json differs from the run set rebuilt from the current code, configs and data")
    info = guard(plan, h, force=force, reason=reason)
    jobs = [(s, data_dir, plan) for s in committed["runs"]]
    results: Dict[str, dict] = {}
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            outs = list(ex.map(_run_job, jobs))
    else:
        outs = [run_one(*j) for j in jobs]
    for r in outs:
        results[r["id"]] = r
        print(f"{r['id']}: {'ERROR ' + r['error'] if 'error' in r else 'ok'}", flush=True)
    doc = {"run_set_hash": h, "guard": info, "runset": committed, "results": results,
           "verdicts": verdicts(committed, results)}
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True, default=_plain)
        fh.write("\n")
    return doc


def pct(x, d=1) -> str:
    return "n/a" if x is None else ("inf" if x == math.inf else f"{100 * x:.{d}f}%")


def num(x, d=2) -> str:
    return "n/a" if x is None else ("inf" if x == math.inf else f"{x:.{d}f}")


def render_summary(doc: dict) -> str:
    rs, res, vd = doc["runset"], doc["results"], doc["verdicts"]
    L = []
    a = L.append
    a("# Trend-Following Bot v1: one-shot study SUMMARY")
    a("")
    a(f"Run-set hash `{doc['run_set_hash']}`; PLAN commit `{doc['guard']['commit']}`; forced rerun: {doc['guard']['forced']}.")
    a("")
    a(f"## Verdict: **{vd['strategy']}**")
    a(rs["verdict_rule"])
    for c, ok in vd["decisive"].items():
        a(f"- Decisive {c}: {'pass' if ok else 'fail'}")
    for r in vd["reasons"]:
        a(f"- {r}")
    a("")
    a("## Gates (r_earn 0.0, 1.0x base and 1.5x stress)")
    a("| Item | Decisive | MDD | I_op | CAGR | Calmar/PF | Conservation | GO |")
    a("|---|---|---|---|---|---|---|---|")
    dec = {r["item"]: r["decisive"] for r in rs["runs"]}
    for item, g in vd["items"].items():
        if g is None:
            a(f"| {item} | {'yes' if dec[item] else 'no'} | n/a | n/a | n/a | n/a | n/a | no result |")
            continue
        f = lambda k: "pass" if g[k] else "FAIL"
        a(f"| {item} | {'yes' if dec[item] else 'no'} | {f('g1_mdd')} | {f('g2_iop')} | {f('g3_cagr')} | {f('g4_calmar_pf')} | "
          f"{f('g5_conservation')} | {'GO' if g['go'] else 'NO-GO'} |")
    a("")
    a("## Metrics per run")
    a("| Run | Score from | CAGR | MDD | I_op min / end | Calmar | PF | Trades | Win | Time in mkt | Wallet end | B&H CAGR / MDD | Skips |")
    a("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rs["runs"]:
        x = res.get(r["id"])
        if x is None or "metrics" not in x:
            a(f"| {r['id']} | ERROR | {x.get('error', 'missing') if x else 'missing'} |" + " |" * 10)
            continue
        m = x["metrics"]
        a(f"| {r['id']} | {x['score_from'][:10]} | {pct(m['total_net_cagr'])} | {pct(m['core_mdd'])} | "
          f"{num(m['i_op_min'], 3)} / {num(m['i_op_end'], 3)} | {num(m['calmar_ratio'])} | {num(m['profit_factor'])} | {m['trade_count']} | "
          f"{pct(m['win_rate'], 0)} | {num(m['time_in_market_pct'], 0)}% | {num(m['wallet_end'], 0)} | "
          f"{pct(m['buy_and_hold_cagr'])} / {pct(m['buy_and_hold_mdd'])} | {sum(x['skips'].values())} |")
    a("")
    a("## Trades per coin (r_earn 0.0, 1.0x)")
    a("| Item | Coin | Trades | Wins | Net PnL (USDT) |")
    a("|---|---|---|---|---|")
    for r in rs["runs"]:
        if r["r_earn"] == C.R_EARN and r["cost_mult"] == 1.0 and r["id"] in res and "per_symbol" in res[r["id"]]:
            for s, d in sorted(res[r["id"]]["per_symbol"].items()):
                a(f"| {r['item']} | {s} | {d['trades']} | {d['wins']} | {d['pi_net']:.0f} |")
    a("")
    a("Disclosure: all files were loaded before in the archived `regime-v3` hold-out run and 2021-2025 data in earlier grid studies; `trend_v1` is a different architecture with zero parameter sweeps, but none of its windows is unseen. P3 is a forward slice by date only.")
    return "\n".join(L) + "\n"


# ---- CLI -------------------------------------------------------------------------------------------------------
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
    a = ap.parse_args(argv)
    try:
        if a.cmd == "plan":
            h = make_plan(a.data_dir, a.out_dir, code_fingerprint())
            n = len(json.load(open(os.path.join(a.out_dir, "runs.json"), encoding="utf-8"))["runs"])
            print(f"runs: {n}\nrun-set hash: {h}")
        elif a.cmd == "run":
            doc = execute_run(a.plan, a.data_dir, workers=a.workers, force=a.force, reason=a.reason)
            errs = [k for k, v in doc["results"].items() if "error" in v]
            print(f"done: {len(doc['results'])} runs, {len(errs)} errors; verdict {doc['verdicts']['strategy']}")
            return 1 if errs else 0
        else:
            with open(a.results, encoding="utf-8") as fh:
                doc = json.load(fh)
            out = os.path.join(os.path.dirname(os.path.abspath(a.results)), "SUMMARY.md")
            with open(out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(render_summary(doc))
            print(f"wrote {out}; verdict {doc['verdicts']['strategy']}")
    except StudyRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
