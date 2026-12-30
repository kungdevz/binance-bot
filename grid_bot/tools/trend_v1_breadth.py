"""Trend v1 breadth study CLI (spec `.kiro/specs/trend-v1-breadth/`, plan `reports/trend-v1-breadth/PLAN.md`).
plan       freeze the run set (`runs.json`: configs, data files + SHA-256, window rule, validation parameters, gates, code
           fingerprint) and write its hash into PLAN.md. Reads no price row (file names, `data/SHA256SUMS.txt`, git only).
run        refuses unless PLAN.md and runs.json are tracked and clean, PLAN.md holds the run-set hash, the run set rebuilt from
           the current code and data equals runs.json, and no `.study_ran` marker exists; then runs everything once
           (core runs, P2 reproduction, V3 jackknife, V2 slippage Monte Carlo, V1 bootstrap) -> `results.json`.
summarize  `results.json` -> `SUMMARY.md`.
No strategy parameter is read from the command line. Backtest only, public market data only, no exchange call.
"""
from __future__ import annotations
import argparse
import json
import math
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from grid_bot.core import plan_guard
from grid_bot.strategy.trend_v1 import breadth as B
from grid_bot.strategy.trend_v1 import config as C
from grid_bot.strategy.trend_v1 import metrics as M
from grid_bot.strategy.trend_v1.indicators import daily_table
from grid_bot.strategy.trend_v1.session import TrendV1Session, align_frames
from grid_bot.tools import trend_v1_report as R
from grid_bot.tools.trend_v1_report import StudyRefused, canonical, runset_hash, sha256_file, read_sums

REPO = R.REPO
OUT_DIR = os.path.join(REPO, "reports", "trend-v1-breadth")
DATA_DIR = R.DATA_DIR
SUFFIX = ("reports", "trend-v1-breadth", "PLAN.md")
OLD_RESULTS = os.path.join(REPO, "reports", "trend-v1-study", "results.json")
CODE_PATHS = ("grid_bot/strategy/trend_v1", "grid_bot/core", "grid_bot/tools/trend_v1_breadth.py", "grid_bot/tools/trend_v1_report.py")
END = R.END_2026
WARMUP = R.WARMUP_DAYS
FILE = {"BTCUSDT": R.CALIB, "ETHUSDT": R.CALIB, "BNBUSDT": R.CALIB}          # everything else: harv_xs
MC_CHUNK = 50
REPRO_KEYS = ("config_hash", "years", "total_net_cagr", "core_mdd", "i_op_min", "i_op_end", "calmar_ratio", "profit_factor",
              "trade_count", "wallet_end", "max_book_gap", "max_coin_gap", "errors")
VERDICT_RULE = (
    "Decisive: cohort B1, risk_per_trade 0.01 (the primary mechanism gate). An arm (A1 or A2) ADVANCES iff, matched to the A0 baseline "
    "of the same cohort window, risk and cost: (hard) Core MDD <= 0.20 / 0.22 at 1.0x / 1.5x; bootstrap MDD 95th percentile <= 0.25 / 0.30; "
    "I_op min >= 0.85 / 0.80 and I_op end >= 1.00 (1.0x); profit factor >= 1.30 / 1.20; book and coin gaps <= 1e-9 and 0 errors; and "
    "(uplift) trades per year >= 1.4x baseline (1.0x); utilization above baseline (1.0x); CAGR >= baseline at 1.0x, at 1.5x and at the "
    "25th percentile of the slippage Monte Carlo (each cost level against its own baseline); Core MDD <= baseline + 3.0 pp / + 4.0 pp; "
    "and at least 3 of 4 leave-one-coin-out runs with CAGR >= baseline and Core MDD <= baseline + 3.0 pp (1.0x) and + 4.0 pp (1.5x), "
    "both cost levels required for a drop to count. If both arms pass, the higher 1.5x Calmar wins. The study is INVALID (no verdict) if "
    "any run errors, any run has a conservation gap above 1e-9 or a trade before score_from, or the A0 reproduction of P2 at risk 0.01 "
    "differs from reports/trend-v1-study/results.json in any compared field. B2 and risk 0.02 are reported only.")


def code_fingerprint(repo: str = REPO) -> dict:
    dirty = R._git(repo, "status", "--porcelain", "--", "grid_bot")
    if dirty:
        raise StudyRefused("uncommitted changes under grid_bot/: commit them first:\n" + dirty)
    return {p: R._git(repo, "rev-parse", f"HEAD:{p}") for p in CODE_PATHS}


# ---- run set ---------------------------------------------------------------------------------------------------
def cohort_defs(sums: Dict[str, str]) -> dict:
    def files(syms):
        out = {}
        for s in syms:
            name = FILE.get(s, R.XS).format(s=s)
            if name not in sums:
                raise StudyRefused(f"{name} has no entry in SHA256SUMS.txt")
            out[s] = {"file": name, "sha256": sums[name]}
        return out
    defs = {}
    for cid, syms in (("B1", B.COHORT_SYMBOLS["B1"]), ("B2", B.COHORT_SYMBOLS["B2"]), ("P2", B.BASE4)):
        defs[cid] = {"symbols": list(syms), "files": files(syms), "end_exclusive": END, "score": "first_ready", "warmup_days": WARMUP,
                     "decisive": cid == "B1",
                     "filters": {s: dict(zip(("step", "min_qty", "tick", "min_notional"), (f.step, f.min_qty, f.tick, f.min_notional)))
                                 for s in syms for f in [C.exchange_filters(s, "standard")]}}
    return defs


def _entry(rid, kind, cohort, arm, risk, cost, drop=None, **extra):
    cfg = B.arm_config(arm, "B1" if cohort == "P2" else cohort, risk, cost, drop)
    e = {"id": rid, "kind": kind, "cohort": cohort, "arm": arm, "risk": risk, "cost": cost, "drop": drop,
         "symbols": list(cfg.symbols), "config_hash": cfg.hash(), "config": json.loads(cfg.to_json())["config"],
         "decisive": cohort == "B1"}
    e.update(extra)
    return e


def build_runs() -> List[dict]:
    runs = []
    for cohort in ("B1", "B2"):
        for arm in B.ARMS:
            for risk in B.RISKS:
                for cost in B.COSTS:
                    runs.append(_entry(f"{cohort}:{arm}:r{risk:.2f}:x{cost:.1f}", "core", cohort, arm, risk, cost))
    for cost in B.COSTS:
        runs.append(_entry(f"P2:A0:r0.01:x{cost:.1f}", "repro", "P2", "A0", 0.01, cost, compare_to=f"P2:e0.000:x{cost:.1f}"))
    for arm in ("A1", "A2"):
        for cost in B.COSTS:
            for drop in B.ADDED:
                runs.append(_entry(f"B1:{arm}:r0.01:x{cost:.1f}:drop-{drop}", "jk", "B1", arm, 0.01, cost, drop=drop))
    idx = 0
    for arm in ("A1", "A2"):
        for cost in B.COSTS:
            runs.append(_entry(f"B1:{arm}:r0.01:x{cost:.1f}:mc", "mc", "B1", arm, 0.01, cost, index=idx, trials=B.MC_TRIALS))
            idx += 1
    return runs


def build_runset(code: dict, sums: Optional[Dict[str, str]] = None, data_dir: str = DATA_DIR) -> dict:
    sums = read_sums(data_dir) if sums is None else sums
    return {"version": 1, "code": code, "verdict_rule": VERDICT_RULE,
            "params": {"seed": B.SEED, "bootstrap_trials": B.BOOT_TRIALS, "block_days": B.BLOCK_DAYS, "mc_trials": B.MC_TRIALS,
                       "mc_slippage_factor": [B.MC_LOW, B.MC_HIGH], "mc_coins": list(B.ADDED), "capital": B.CAPITAL,
                       "w_max": C.W_MAX_BREADTH, "w_max_thin": B.W_MAX_THIN, "thin": list(B.THIN), "slots": B.SLOTS,
                       "heat_ceiling_slots": B.HEAT_CEILING, "heat_cap_r": B.HEAT_R, "warmup_days": WARMUP, "end_exclusive": END},
            "cohorts": cohort_defs(sums), "runs": build_runs()}


HASH_LINE = re.compile(r"^(Run-set hash:\s*)`[^`]*`", re.M)


def make_plan(out_dir: str, code: dict, sums: Optional[Dict[str, str]] = None, data_dir: str = DATA_DIR) -> str:
    rs = build_runset(code, sums, data_dir)
    h = runset_hash(rs)
    with open(os.path.join(out_dir, "runs.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rs, fh, indent=1, sort_keys=True)
        fh.write("\n")
    path = os.path.join(out_dir, "PLAN.md")
    with open(path, encoding="utf-8", newline="") as fh:
        txt = fh.read()
    if not HASH_LINE.search(txt):
        raise StudyRefused("PLAN.md has no 'Run-set hash: `...`' line")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(HASH_LINE.sub(lambda m: f"{m.group(1)}`{h}`", txt, count=1))
    return h


# ---- one cohort prepared once per process ------------------------------------------------------------------------
_PRE: dict = {}


def _prepare(cohort: str, runset: dict, data_dir: str, plan: str) -> dict:
    if cohort in _PRE:
        return _PRE[cohort]
    co = runset["cohorts"][cohort]
    frames, dups = {}, 0
    for s in co["symbols"]:
        f = co["files"][s]
        path = os.path.join(data_dir, f["file"])
        if sha256_file(path) != f["sha256"]:
            raise ValueError(f"{f['file']}: SHA-256 differs from the plan")
        df = plan_guard.load_hourly(path, plan, SUFFIX)[["Time", "Open", "High", "Low", "Close", "Volume"]]
        df = df[df["Time"] < pd.Timestamp(co["end_exclusive"])]
        n = len(df)
        df = df.drop_duplicates("Time").reset_index(drop=True)
        dups += n - len(df)
        frames[s] = df
    frames = align_frames(frames)
    sf = R.score_from_of({"score": co["score"], "warmup_days": co["warmup_days"]}, frames)
    daily = {s: daily_table(frames[s]) for s in co["symbols"]}
    start = sf - pd.Timedelta(days=1)                                   # unscored flat pre-roll day
    cut = {s: f[f["Time"] >= start].reset_index(drop=True) for s, f in frames.items()}
    t_cut = pd.DatetimeIndex(cut[co["symbols"][0]]["Time"])
    after = t_cut[t_cut >= sf]
    if len(after) == 0:
        raise ValueError(f"no bar at or after score_from {sf}")
    _PRE[cohort] = {"cut": cut, "daily": daily, "sf": sf, "first_scored": after[0], "dups": dups}
    return _PRE[cohort]


def _config(spec: dict) -> C.TrendV1Config:
    cfg = B.arm_config(spec["arm"], "B1" if spec["cohort"] == "P2" else spec["cohort"], spec["risk"], spec["cost"], spec["drop"])
    if cfg.hash() != spec["config_hash"]:
        raise ValueError("config hash differs from the plan")
    return cfg


def _session(cfg, pre, slip_mult=None):
    syms = cfg.symbols
    return TrendV1Session(cfg, slip_mult=slip_mult).run({s: pre["cut"][s] for s in syms}, daily={s: pre["daily"][s] for s in syms})


def run_one(spec: dict, runset: dict, data_dir: str, plan: str) -> dict:
    try:
        return _run_one(spec, runset, data_dir, plan)
    except Exception as e:                                       # a failed run is a recorded error, never a skipped one
        return {"id": spec["id"], "error": f"{type(e).__name__}: {e}"}


def _run_one(spec, runset, data_dir, plan) -> dict:
    pre = _prepare(spec["cohort"], runset, data_dir, plan)
    cfg = _config(spec)
    res = _session(cfg, pre)
    sf = pre["sf"]
    m = M.run_metrics(res, {s: pre["cut"][s] for s in cfg.symbols}, sf)
    x = B.extra_metrics(res, m, sf)
    per = {}
    for s, t in res.trades:
        d = per.setdefault(s, {"trades": 0, "pi_net": 0.0, "wins": 0})
        d["trades"] += 1
        d["pi_net"] += t.pi_net
        d["wins"] += t.pi_net > 0
    out = {"id": spec["id"], "metrics": {**m, **x}, "per_symbol": per, "skips": res.skips, "rejects": res.rejects,
           "session_errors": res.errors[:3], "pre_score_trades": sum(1 for _, t in res.trades if t.entry_time < sf),
           "dup_rows": pre["dups"], "n_bars": len(res.tel), "score_from": str(sf), "first_scored_bar": str(pre["first_scored"]),
           "last_bar": str(res.tel["time"].iloc[-1]), "open_at_end": int(res.tel["n_long"].iloc[-1])}
    if spec["kind"] == "core" and spec["cohort"] == "B1":                # V1 on every decisive-cohort core run
        mdd = B.block_bootstrap_mdd(B.daily_returns(res, sf))
        out["bootstrap"] = {"mdd_p50": B.percentile(mdd, 50), "mdd_p95": B.percentile(mdd, 95), "mdd_mean": float(mdd.mean()),
                            "trials": len(mdd)}
    return out


def run_mc(spec: dict, lo: int, hi: int, runset: dict, data_dir: str, plan: str) -> dict:
    try:
        pre = _prepare(spec["cohort"], runset, data_dir, plan)
        cfg = _config(spec)
        rows = []
        for k in range(lo, hi):
            res = _session(cfg, pre, slip_mult=B.mc_multipliers(spec["index"], k))
            m = M.run_metrics(res, None, pre["sf"])
            rows.append((k, m["total_net_cagr"], m["core_mdd"], m["trade_count"], m["max_book_gap"], m["max_coin_gap"], m["errors"]))
        return {"id": spec["id"], "rows": rows}
    except Exception as e:
        return {"id": spec["id"], "error": f"{type(e).__name__}: {e}", "rows": []}


def _job(args):
    kind = args[0]
    if kind == "mc":
        return ("mc",) + (run_mc(*args[1:]),)
    return ("run",) + (run_one(*args[1:]),)


# ---- assembly and verdict ----------------------------------------------------------------------------------------
def mc_stats(rows: list) -> dict:
    a = np.array(sorted(rows), float)
    cagr, mdd = a[:, 1], a[:, 2]
    return {"trials": len(a), "cagr_p05": B.percentile(cagr, 5), "cagr_p25": B.percentile(cagr, 25), "cagr_p50": B.percentile(cagr, 50),
            "cagr_p75": B.percentile(cagr, 75), "mdd_p50": B.percentile(mdd, 50), "mdd_p95": B.percentile(mdd, 95),
            "max_gap": float(max(a[:, 4].max(), a[:, 5].max())), "errors": int(a[:, 6].sum())}


def repro_check(results: Dict[str, dict], runset: dict, old_path: str = OLD_RESULTS) -> dict:
    with open(old_path, encoding="utf-8") as fh:
        old = json.load(fh)["results"]
    out = {}
    for r in runset["runs"]:
        if r["kind"] != "repro":
            continue
        new = results.get(r["id"], {}).get("metrics")
        ref = old.get(r["compare_to"], {}).get("metrics")
        if not new or not ref:
            out[r["id"]] = {"match": False, "diff": ["missing result"]}
            continue
        diff = [k for k in REPRO_KEYS if new.get(k) != ref.get(k)]
        out[r["id"]] = {"match": not diff, "diff": diff, "compared_to": r["compare_to"]}
    return out


def verdict(runset: dict, results: Dict[str, dict], mcs: Dict[str, dict], repro: dict) -> dict:
    invalid = []
    for r in runset["runs"]:
        x = results.get(r["id"])
        if r["kind"] == "mc":
            s = mcs.get(r["id"])
            if s is None or s["trials"] != r["trials"]:
                invalid.append(f"{r['id']}: Monte Carlo incomplete")
            elif s["errors"] or s["max_gap"] > C.GATE_CONSERVATION:
                invalid.append(f"{r['id']}: conservation or session errors in Monte Carlo")
            continue
        if x is None or "metrics" not in x:
            invalid.append(f"{r['id']}: {x.get('error', 'no result') if x else 'no result'}")
            continue
        m = x["metrics"]
        if m["errors"] or m["max_book_gap"] > C.GATE_CONSERVATION or m["max_coin_gap"] > C.GATE_CONSERVATION:
            invalid.append(f"{r['id']}: conservation or session errors")
        if x["pre_score_trades"]:
            invalid.append(f"{r['id']}: {x['pre_score_trades']} trades before score_from")
    for rid, c in repro.items():
        if not c["match"]:
            invalid.append(f"{rid}: P2 reproduction differs in {c['diff']}")
    arms, passing = {}, {}
    if not invalid:
        def met(arm, cost, cohort="B1", risk=0.01):
            return results[f"{cohort}:{arm}:r{risk:.2f}:x{cost:.1f}"]["metrics"]
        b0, s0 = met("A0", 1.0), met("A0", 1.5)
        for arm in ("A1", "A2"):
            b, s = met(arm, 1.0), met(arm, 1.5)
            jk = [{"drop": d, "b": results[f"B1:{arm}:r0.01:x1.0:drop-{d}"]["metrics"], "s": results[f"B1:{arm}:r0.01:x1.5:drop-{d}"]["metrics"]}
                  for d in B.ADDED]
            g = B.arm_gates(b, s, b0, s0, results[f"B1:{arm}:r0.01:x1.0"]["bootstrap"]["mdd_p95"],
                            results[f"B1:{arm}:r0.01:x1.5"]["bootstrap"]["mdd_p95"], mcs[f"B1:{arm}:r0.01:x1.0:mc"]["cagr_p25"],
                            mcs[f"B1:{arm}:r0.01:x1.5:mc"]["cagr_p25"], jk)
            arms[arm] = g
            if g["pass"]:
                passing[arm] = s["calmar_ratio"]
    winner = B.pick_winner(passing)
    status = "INVALID" if invalid else ("ADVANCE" if winner else "NO-GO")
    return {"status": status, "winner": winner, "arms": arms, "invalid_reasons": invalid}


def execute_run(plan_path: str, data_dir: str = DATA_DIR, workers: int = 7, force: bool = False, reason: str = "",
                code_fn=code_fingerprint) -> dict:
    plan = os.path.abspath(plan_path)
    out_dir = os.path.dirname(plan)
    runs_path = os.path.join(out_dir, "runs.json")
    R.require_tracked_clean(runs_path)
    with open(runs_path, encoding="utf-8") as fh:
        committed = json.load(fh)
    rebuilt = build_runset(code_fn(), None, data_dir)
    h = runset_hash(rebuilt)
    if canonical(committed) != canonical(rebuilt):
        raise StudyRefused("runs.json differs from the run set rebuilt from the current code, configs and data")
    info = R.guard(plan, h, force=force, reason=reason)
    jobs = []
    for spec in committed["runs"]:
        if spec["kind"] == "mc":
            for lo in range(0, spec["trials"], MC_CHUNK):
                jobs.append(("mc", spec, lo, min(spec["trials"], lo + MC_CHUNK), committed, data_dir, plan))
        else:
            jobs.append(("run", spec, committed, data_dir, plan))
    jobs.sort(key=lambda j: 0 if j[0] == "mc" else 1)                    # long jobs first
    results: Dict[str, dict] = {}
    mc_rows: Dict[str, list] = {}
    mc_err: Dict[str, str] = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for kind, out in ex.map(_job, jobs):
            if kind == "mc":
                mc_rows.setdefault(out["id"], []).extend(out["rows"])
                if "error" in out:
                    mc_err[out["id"]] = out["error"]
            else:
                results[out["id"]] = out
                print(f"{out['id']}: {'ERROR ' + out['error'] if 'error' in out else 'ok'}", flush=True)
    mcs = {k: mc_stats(v) for k, v in mc_rows.items() if v}
    repro = repro_check(results, committed)
    doc = {"run_set_hash": h, "guard": info, "runset": committed, "results": results, "monte_carlo": mcs, "mc_errors": mc_err,
           "reproduction": repro, "verdict": verdict(committed, results, mcs, repro)}
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True, default=R._plain)
        fh.write("\n")
    return doc


# ---- summary -----------------------------------------------------------------------------------------------------
def pct(x, d=1):
    return "n/a" if x is None else ("inf" if x == math.inf else f"{100 * x:.{d}f}%")


def num(x, d=2):
    return "n/a" if x is None else ("inf" if x == math.inf else f"{x:.{d}f}")


def render_summary(doc: dict) -> str:
    rs, res, vd = doc["runset"], doc["results"], doc["verdict"]
    L = []
    a = L.append
    a("# Trend v1 breadth study: SUMMARY")
    a("")
    a(f"Run-set hash `{doc['run_set_hash']}`; PLAN commit `{doc['guard']['commit']}`; forced rerun: {doc['guard']['forced']}.")
    a("")
    a(f"## Verdict: **{vd['status']}**" + (f" (winner {vd['winner']} {B.ARM_TITLE[vd['winner']]})" if vd["winner"] else ""))
    a(rs["verdict_rule"])
    for r in vd["invalid_reasons"]:
        a(f"- INVALID: {r}")
    a("")
    for arm, g in vd["arms"].items():
        a(f"### {arm} {B.ARM_TITLE[arm]} (B1, risk 0.01): {'PASS' if g['pass'] else 'FAIL'}")
        a("- hard: " + ", ".join(f"{k} {'ok' if v else 'FAIL'}" for k, v in g["hard"].items()))
        a("- uplift: " + ", ".join(f"{k} {'ok' if v else 'FAIL'}" for k, v in g["uplift"].items()))
        a("- jackknife (drop -> pass): " + ", ".join(f"{k} {'ok' if v else 'FAIL'}" for k, v in g["jackknife_pass"].items()))
    a("")
    a("## P2 reproduction (A0, risk 0.01, P2 window) against reports/trend-v1-study/results.json")
    for k, v in doc["reproduction"].items():
        a(f"- {k} vs {v.get('compared_to')}: {'identical' if v['match'] else 'DIFFERENT ' + str(v['diff'])}")
    a("")
    a("## Core runs")
    a("| Run | Score from | CAGR | MDD | I_op min / end | Calmar | PF | Trades/yr | Util | Max conc. | Rejects | Boot MDD p95 |")
    a("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rs["runs"]:
        if r["kind"] != "core":
            continue
        x = res.get(r["id"])
        if not x or "metrics" not in x:
            a(f"| {r['id']} | ERROR {x.get('error') if x else 'missing'} |" + " |" * 10)
            continue
        m = x["metrics"]
        bs = x.get("bootstrap")
        a(f"| {r['id']} | {x['score_from'][:10]} | {pct(m['total_net_cagr'])} | {pct(m['core_mdd'])} | {num(m['i_op_min'], 3)} / "
          f"{num(m['i_op_end'], 3)} | {num(m['calmar_ratio'])} | {num(m['profit_factor'])} | {num(m['trades_per_year'])} | "
          f"{pct(m['utilization'])} | {m['max_concurrent']} | {sum(x['rejects'].values())} | {pct(bs['mdd_p95']) if bs else 'n/a'} |")
    a("")
    a("## V2 slippage Monte Carlo (B1, risk 0.01; 2x-6x slippage on XRP, UNI, NEAR, AAVE)")
    a("| Config | Trials | CAGR p05 | p25 | p50 | p75 | MDD p50 | MDD p95 |")
    a("|---|---|---|---|---|---|---|---|")
    for k, s in sorted(doc["monte_carlo"].items()):
        a(f"| {k} | {s['trials']} | {pct(s['cagr_p05'])} | {pct(s['cagr_p25'])} | {pct(s['cagr_p50'])} | {pct(s['cagr_p75'])} | "
          f"{pct(s['mdd_p50'])} | {pct(s['mdd_p95'])} |")
    a("")
    a("## V3 leave-one-coin-out (B1, risk 0.01)")
    a("| Run | CAGR | MDD | PF | Trades/yr |")
    a("|---|---|---|---|---|")
    for r in rs["runs"]:
        if r["kind"] == "jk" and r["id"] in res and "metrics" in res[r["id"]]:
            m = res[r["id"]]["metrics"]
            a(f"| {r['id']} | {pct(m['total_net_cagr'])} | {pct(m['core_mdd'])} | {num(m['profit_factor'])} | {num(m['trades_per_year'])} |")
    a("")
    a("## Trades per coin (core runs, 1.0x, risk 0.01)")
    a("| Run | Coin | Trades | Wins | Net PnL (USDT) |")
    a("|---|---|---|---|---|")
    for r in rs["runs"]:
        if r["kind"] == "core" and r["cost"] == 1.0 and r["risk"] == 0.01 and r["id"] in res and "per_symbol" in res[r["id"]]:
            for s, d in sorted(res[r["id"]]["per_symbol"].items()):
                a(f"| {r['id']} | {s} | {d['trades']} | {d['wins']} | {d['pi_net']:.0f} |")
    a("")
    a("Disclosure: all price files were loaded in earlier studies; no window is unseen (PLAN.md).")
    return "\n".join(L) + "\n"


# ---- CLI -------------------------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--out-dir", default=OUT_DIR)
    p.add_argument("--data-dir", default=DATA_DIR)
    r = sub.add_parser("run")
    r.add_argument("--plan", default=os.path.join(OUT_DIR, "PLAN.md"))
    r.add_argument("--workers", type=int, default=7)
    r.add_argument("--data-dir", default=DATA_DIR, help="folder of the CSV files and SHA256SUMS.txt (a worktree has no data/ of its own)")
    r.add_argument("--force", action="store_true")
    r.add_argument("--reason", default="")
    s = sub.add_parser("summarize")
    s.add_argument("--results", default=os.path.join(OUT_DIR, "results.json"))
    a = ap.parse_args(argv)
    try:
        if a.cmd == "plan":
            h = make_plan(a.out_dir, code_fingerprint(), None, a.data_dir)
            n = len(json.load(open(os.path.join(a.out_dir, "runs.json"), encoding="utf-8"))["runs"])
            print(f"runs: {n}\nrun-set hash: {h}")
        elif a.cmd == "run":
            doc = execute_run(a.plan, a.data_dir, workers=a.workers, force=a.force, reason=a.reason)
            errs = [k for k, v in doc["results"].items() if "error" in v] + list(doc["mc_errors"])
            print(f"done: {len(doc['results'])} runs, {len(errs)} errors; verdict {doc['verdict']['status']}")
            return 1 if errs else 0
        else:
            with open(a.results, encoding="utf-8") as fh:
                doc = json.load(fh)
            out = os.path.join(os.path.dirname(os.path.abspath(a.results)), "SUMMARY.md")
            with open(out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(render_summary(doc))
            print(f"wrote {out}; verdict {doc['verdict']['status']}")
    except StudyRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
