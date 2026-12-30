"""Trend v2 M3 - one-shot study CLI (spec `.kiro/specs/trend-v2-dual-momentum/r03-one-shot-study/`).
plan       freeze the run set (`runs.json`: every config hash, data file + SHA-256, window rule, filters, gates, code fingerprint)
           and write `PLAN.md`; prints the run-set hash. Reads no price row (file names, `data/SHA256SUMS.txt`, git only).
run        refuses unless PLAN.md and runs.json are tracked and clean, PLAN.md holds the run-set hash, the run set rebuilt from the
           current code and data equals runs.json, and no `.study_ran` marker exists; then runs every run once -> `results.json`.
summarize  `results.json` -> `SUMMARY.md` (+ verdict).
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
from grid_bot.strategy.trend_v2 import config as C
from grid_bot.strategy.trend_v2 import metrics as M
from grid_bot.strategy.trend_v2.session import run_session
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO, "reports", "trend-v2-study")
DATA_DIR = os.path.join(REPO, "data")
WARMUP_DAYS = C.SMA_DAYS            # 100 complete UTC days
CODE_PATHS = ("grid_bot/strategy/trend_v2", "grid_bot/core", "grid_bot/tools/trend_v2_report.py")
END_2026 = "2026-12-22"
HOLD = "{s}_1h_pyr_holdout.csv"
CALIB = "{s}_1h_pyr_calib.csv"
XS = "{s}_1h_harv_xs.csv"
MARKER = ".study_ran"
TRI = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
U1_SYMBOLS = ("XRPUSDT", "LINKUSDT", "UNIUSDT", "AVAXUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")
MODERN4 = {"BTCUSDT": CALIB, "ETHUSDT": CALIB, "BNBUSDT": CALIB, "SOLUSDT": XS}
ALL11 = {s: (CALIB if s in TRI else XS) for s in C.UNIVERSE}
# `score`: "first_warm" = 00:00 UTC of the day after the 100th complete 24-bar UTC day of the earliest-listed coin of the cohort;
#          an ISO date = that day 00:00 UTC (>= 100 complete days of earlier history required). `period`: "standard" = current
#          spot filters ("calib"), "temporal" = 2017-2021 filter overrides (BNB tickSize 0.0001).
COHORTS: Dict[str, dict] = {
    "U1": dict(symbols=U1_SYMBOLS, files={s: XS for s in U1_SYMBOLS}, period="standard", end=END_2026, score="first_warm",
               decisive=True, title="Unseen trend altcoins 2021-2026 (7 coins)"),
    "C1": dict(symbols=TRI, files={s: HOLD for s in TRI}, period="temporal", end=None, score="first_warm",
               decisive=True, title="2017-2021 core (BTC, ETH, BNB)"),
    "C2": dict(symbols=tuple(MODERN4), files=MODERN4, period="standard", end=END_2026, score="first_warm",
               decisive=True, title="2021-2026 core + SOL (4 coins)"),
    "A1": dict(symbols=C.UNIVERSE, files=ALL11, period="standard", end=END_2026, score="first_warm",
               decisive=False, title="All 11 coins 2021-2026 (informational)"),
    "F1": dict(symbols=C.UNIVERSE, files=ALL11, period="standard", end=END_2026, score="2025-12-22",
               decisive=False, title="All 11 coins, 2025-12-22 to 2026-12-22 forward slice, warm indicators (informational)"),
}
VERDICT_RULE = ("GO iff the decisive cohorts U1, C1 and C2 each pass all 5 hard gates (r_earn 0.0, base cost 1.0x and stress cost 1.5x) "
                "and every run of the whole run set finished with 0 errors, 0 conservation gaps above 1e-9 and 0 fills before "
                "its score_from. A1 and F1 are reported with the same gate flags and do not decide. The report shows X/3 decisive cohorts passed.")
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
def build_runs(data_dir: str, cohorts: dict = COHORTS, sums: Optional[Dict[str, str]] = None) -> List[dict]:
    """Deterministic run list: cohort x cost (1.0x, 1.5x). Reads no price row (hashes come from SHA256SUMS.txt)."""
    sums = read_sums(data_dir) if sums is None else sums
    runs = []
    for cid, co in cohorts.items():
        files = {}
        for s in co["symbols"]:
            name = co["files"][s].format(s=s)
            if name not in sums:
                raise StudyRefused(f"{name} has no entry in SHA256SUMS.txt")
            files[s] = {"file": name, "sha256": sums[name]}
        for x in C.COST_MULTS:
            cfg = C.TrendV2Config(symbols=tuple(co["symbols"]), period=co["period"], cost_mult=x)
            runs.append({
                "id": f"{cid}:x{x:.1f}", "cohort": cid, "decisive": co["decisive"], "symbols": list(co["symbols"]), "files": files,
                "period": co["period"], "end_exclusive": co["end"], "score": co["score"], "warmup_days": WARMUP_DAYS,
                "capital": cfg.capital, "r_earn": C.R_EARN, "cost_mult": x, "config_hash": cfg.hash(),
                "filters": {s: dict(zip(("step", "min_qty", "tick", "min_notional"), (f.step, f.min_qty, f.tick, f.min_notional)))
                            for s in co["symbols"] for f in [C.exchange_filters(s, co["period"])]}})
    return runs
def build_runset(data_dir: str, code: dict, cohorts: dict = COHORTS, sums: Optional[Dict[str, str]] = None) -> dict:
    return {"version": 1, "code": code, "gates": dict(C.LOCKED["gates"]), "verdict_rule": VERDICT_RULE,
            "runs": build_runs(data_dir, cohorts, sums)}
def render_plan(rs: dict, h: str, cohorts: dict = COHORTS) -> str:
    L = []
    a = L.append
    a("# Trend v2 (weekly dual-momentum rotation): one-shot study PLAN")
    a("")
    a("Frozen before any price row was read. Spec: `docs/TREND_V2_DUAL_MOMENTUM_SPEC.md`; section M3 in `.kiro/specs/trend-v2-dual-momentum/r03-one-shot-study/`. "
      "Backtest only, public market data only.")
    a("")
    a(f"Run-set hash: `{h}`")
    a("")
    a(f"Runs: {len(rs['runs'])}. `run` refuses unless this file and `runs.json` are tracked and clean, this file holds the hash above, "
      "the run set rebuilt from the current code and data has the same hash, and no `.study_ran` marker exists. "
      "A rerun needs `--force --reason \"...\"` and is appended to the marker.")
    a("")
    a("## Rules (no sweeps)")
    a("- Every strategy constant is locked in `grid_bot/strategy/trend_v2/config.py` and the spec; the CLI accepts none. Zero parameter sweeps.")
    a("- Venue: Binance TH spot, Crypto/USDT pairs, long-only. No Earn: `r_earn` = 0.0 in every run.")
    a("- Two runs per cohort: cost 1.0x (gate baseline) and 1.5x (stress). Taker fee 0.10% (0.0010 and 0.0015), slippage 2 bps per side (0.0002 and 0.0003).")
    a("- Capital: `C_0` = 10,000 USDT total per cohort, shared across its coins; at most 2 coins held, each at most 0.48 of equity.")
    a("- Decisions use data known at the 23:00 UTC close and fill at the next bar open. Weekly evaluation on Sunday 23:00 UTC, fills Monday 00:00 UTC. "
      "(Live scheduling: 23:05 UTC is a pre-close health and preview check with zero orders; evaluation and orders at 00:00:05 UTC.)")
    a(f"- Warm-up and zero pre-score fills: `score_from` = 00:00 UTC of the day after the {WARMUP_DAYS}th complete 24-bar UTC day of the earliest-listed coin of the cohort "
      "(U1, C1, C2, A1); the first scored bar is the first existing union bar at or after it. The portfolio is 100% USDT at `C_0` until then and no order fills before `score_from`: "
      "a Sunday 23:00 UTC signal fills only if the next bar is at or after `score_from` (the Sunday just before a Monday `score_from`). "
      "F1: indicators warm on all earlier bars, session flat before 2025-12-22 00:00 UTC (the 2025-12-21 23:00 UTC Sunday signal may fill at 2025-12-22 00:00 UTC), bars `< 2026-12-22 00:00 UTC`.")
    a("- Later-listed coins join the rotation once `warm_ready`; the union of hourly timestamps is used, nothing is truncated to the shortest history. Duplicate `Time` rows are dropped (counted).")
    a("- Cohort windows end before `end_exclusive` (when set); frames are cut before any indicator is computed.")
    a("")
    a("## Gates (`r_earn` 0.0, cost 1.0x base and 1.5x stress)")
    g = rs["gates"]
    a(f"1. Core MDD <= {g['mdd']:.2f} (1.0x), <= {g['mdd_stress']:.2f} (1.5x).")
    a(f"2. I_op min >= {g['iop_min']:.2f} and I_op end >= {g['iop_end']:.2f} (1.0x run).")
    a(f"3. Total net CAGR >= {g['cagr']:.2f} (1.0x), >= {g['cagr_stress']:.2f} (1.5x).")
    a(f"4. Calmar >= {g['calmar']:.2f} and profit factor >= {g['pf']:.2f} (1.0x); profit factor >= {g['pf_stress']:.2f} (1.5x).")
    a(f"5. Book and coin conservation gap <= {g['conservation']:g} and 0 errors (both runs).")
    a("")
    a("## Verdict rule")
    a(rs["verdict_rule"])
    a("")
    a("## Disclosure")
    a("All CSV files in this plan were loaded before in the archived grid `regime_v3` runs. The core files of C1 (`*_1h_pyr_holdout.csv`) and C2 (`*_1h_pyr_calib.csv`, `SOLUSDT_1h_harv_xs.csv`) "
      "were also loaded in the `trend_v1` study (closed NO-GO, `docs/BACKTEST_RESULTS.md` section 1). The seven coins of U1 (XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI) have zero prior exposure to any "
      "trend-following strategy. `trend_v2` was written and tested on synthetic data only (M1, M2) and uses zero parameter sweeps; its constants were fixed in the spec before this plan. "
      "A1 and F1 overlap the data of U1, C2 and `trend_v1` and are informational. F1 is a forward slice by date only.")
    a("")
    a("## Cohorts")
    a("| Cohort | Title | Decisive | Window end (exclusive) | score_from | Period |")
    a("|---|---|---|---|---|---|")
    for cid, co in cohorts.items():
        a(f"| {cid} | {co['title']} | {'yes' if co['decisive'] else 'no'} | {co['end'] or 'end of file'} | "
          f"{'day after the 100th complete day' if co['score'] == 'first_warm' else co['score'] + ' 00:00 UTC'} | {co['period']} |")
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
    a("## Run configs (`TrendV2Config` hash)")
    a("| Run id | Symbols | C_0 | r_earn | Cost | Period | Config hash |")
    a("|---|---|---|---|---|---|---|")
    for r in rs["runs"]:
        a(f"| {r['id']} | {', '.join(r['symbols'])} | {r['capital']:.0f} | {r['r_earn']} | {r['cost_mult']}x | {r['period']} | `{r['config_hash'][:16]}` |")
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
    """`first_warm`: day after the 100th complete day of the earliest-listed coin. An ISO date needs >= 100 complete days before it."""
    first = min(frames.values(), key=lambda f: f["Time"].min())
    days = complete_days(first)
    n = spec["warmup_days"]
    if spec["score"] == "first_warm":
        if len(days) < n:
            raise ValueError(f"fewer than {n} complete days in the data")
        sf = days[n - 1] + pd.Timedelta(days=1)
    else:
        sf = pd.Timestamp(spec["score"])
    if int((days < sf).sum()) < n:
        raise ValueError(f"fewer than {n} complete days before score_from {sf}")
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
    return frames, dups
def run_one(spec: dict, data_dir: str, plan_path: str) -> dict:
    try:
        return _run_one(spec, data_dir, plan_path)
    except Exception as e:                               # a failed run is a recorded error, never a skipped one
        return {"id": spec["id"], "error": f"{type(e).__name__}: {e}"}
def _run_one(spec: dict, data_dir: str, plan_path: str) -> dict:
    cfg = C.TrendV2Config(symbols=tuple(spec["symbols"]), period=spec["period"], cost_mult=spec["cost_mult"])
    if cfg.hash() != spec["config_hash"]:
        raise ValueError("config hash differs from the plan")
    frames, dups = _load(spec, data_dir, plan_path)
    sf = score_from_of(spec, frames)
    res = run_session(frames, cfg, None, trade_from=sf)
    m = M.compute_metrics(res, sf, frames)
    pre = sum(1 for t in res.trades if t["ts"] < sf)
    per = {}
    for c in res.cycles:
        if c.exit_ts >= sf:
            d = per.setdefault(c.symbol, {"cycles": 0, "pi": 0.0, "wins": 0})
            d["cycles"] += 1
            d["pi"] += c.pi_cycle
            d["wins"] += c.pi_cycle > 0
    reasons = {}
    for c in res.cycles:
        reasons[c.exit_reason] = reasons.get(c.exit_reason, 0) + 1
    scored = res.telemetry[res.telemetry.index >= sf]
    return {"id": spec["id"], "metrics": m, "per_symbol": per, "exit_reasons": reasons, "skipped": len(res.skipped),
            "session_errors": res.errors[:3], "pre_score_fills": pre, "dup_rows": dups, "n_bars": len(res.telemetry),
            "first_bar": str(res.telemetry.index[0]), "last_bar": str(res.telemetry.index[-1]), "score_from": str(sf),
            "first_scored_bar": str(scored.index[0]), "open_at_end": int(res.telemetry["n_pos"].iloc[-1])}
def _run_job(args):
    return run_one(*args)
# ---- verdicts --------------------------------------------------------------------------------------------------
def item_gates(runset: dict, results: Dict[str, dict]) -> Dict[str, Optional[dict]]:
    out = {}
    for cid in dict.fromkeys(r["cohort"] for r in runset["runs"]):
        b, s = results.get(f"{cid}:x1.0"), results.get(f"{cid}:x1.5")
        out[cid] = M.gates(b["metrics"], s["metrics"]) if b and s and "metrics" in b and "metrics" in s else None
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
            if m["n_errors"] or m["max_book_gap"] > C.GATE_CONSERVATION or m["max_coin_gap"] > C.GATE_CONSERVATION:
                reasons.append(f"{r['id']}: conservation or session errors")
            if res["pre_score_fills"]:
                reasons.append(f"{r['id']}: {res['pre_score_fills']} fills before score_from")
    decisive = {c: ig.get(c) for c in dict.fromkeys(r["cohort"] for r in runset["runs"] if r["decisive"])}
    for c, g in decisive.items():
        if g is None:
            reasons.append(f"{c}: gates not computable")
        elif not g["pass"]:
            reasons.append(f"{c}: failed gates " + ", ".join(k for k, v in g.items() if k != "pass" and not v))
    passed = sum(1 for g in decisive.values() if g and g["pass"])
    return {"items": ig, "decisive": {c: bool(g and g["pass"]) for c, g in decisive.items()},
            "decisive_passed": f"{passed}/{len(decisive)}", "strategy": "GO" if decisive and not reasons else "NO-GO", "reasons": reasons}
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
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            outs = list(ex.map(_run_job, jobs))
    else:
        outs = [run_one(*j) for j in jobs]
    results: Dict[str, dict] = {}
    for r in outs:
        results[r["id"]] = r
        print(f"{r['id']}: {'ERROR ' + r['error'] if 'error' in r else 'ok'}", flush=True)
    doc = {"run_set_hash": h, "guard": info, "runset": committed, "results": results, "verdicts": verdicts(committed, results)}
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True, default=_plain)
        fh.write("\n")
    return doc
def pct(x, d=1) -> str:
    return "n/a" if x is None or x != x else ("inf" if x == math.inf else f"{100 * x:.{d}f}%")
def num(x, d=2) -> str:
    return "n/a" if x is None or x != x else ("inf" if x == math.inf else f"{x:.{d}f}")
def render_summary(doc: dict) -> str:
    rs, res, vd = doc["runset"], doc["results"], doc["verdicts"]
    L = []
    a = L.append
    a("# Trend v2 (weekly dual-momentum rotation): one-shot study SUMMARY")
    a("")
    a(f"Run-set hash `{doc['run_set_hash']}`; PLAN commit `{doc['guard']['commit']}`; forced rerun: {doc['guard']['forced']}.")
    a("")
    a(f"## Verdict: **{vd['strategy']}** ({vd['decisive_passed']} decisive cohorts passed)")
    a(rs["verdict_rule"])
    for c, ok in vd["decisive"].items():
        a(f"- Decisive {c}: {'pass' if ok else 'fail'}")
    for r in vd["reasons"]:
        a(f"- {r}")
    a("")
    a("## Gates (r_earn 0.0, 1.0x base and 1.5x stress)")
    a("| Cohort | Decisive | G1 MDD | G2 I_op | G3 CAGR | G4 Calmar/PF | G5 Conservation | Result |")
    a("|---|---|---|---|---|---|---|---|")
    dec = {r["cohort"]: r["decisive"] for r in rs["runs"]}
    for c, g in vd["items"].items():
        if g is None:
            a(f"| {c} | {'yes' if dec[c] else 'no'} | n/a | n/a | n/a | n/a | n/a | no result |")
            continue
        f = lambda k: "pass" if g[k] else "FAIL"
        a(f"| {c} | {'yes' if dec[c] else 'no'} | {f('G1')} | {f('G2')} | {f('G3')} | {f('G4')} | {f('G5')} | {'GO' if g['pass'] else 'NO-GO'} |")
    a("")
    a("## Metrics per run")
    a("| Run | Score from | CAGR | MDD | I_op min / end | Calmar | PF | Cycles | Wallet end | Wallet yield p.a. | B&H CAGR / MDD | Skipped orders |")
    a("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rs["runs"]:
        x = res.get(r["id"])
        if x is None or "metrics" not in x:
            a(f"| {r['id']} | ERROR | {x.get('error', 'missing') if x else 'missing'} |" + " |" * 9)
            continue
        m = x["metrics"]
        a(f"| {r['id']} | {x['score_from'][:10]} | {pct(m['total_net_cagr'])} | {pct(m['core_mdd'])} | "
          f"{num(m['i_op_min'], 3)} / {num(m['i_op_end'], 3)} | {num(m['calmar_ratio'])} | {num(m['profit_factor'])} | {m['n_cycles']} | "
          f"{num(m['wallet_end'], 0)} | {pct(m['annualized_wallet_yield'])} | {pct(m.get('bh_cagr'))} / {pct(m.get('bh_mdd'))} | {x['skipped']} |")
    a("")
    a("## Cycles per coin (1.0x)")
    a("| Cohort | Coin | Cycles | Wins | Net PnL (USDT) |")
    a("|---|---|---|---|---|")
    for r in rs["runs"]:
        if r["cost_mult"] == 1.0 and r["id"] in res and "per_symbol" in res[r["id"]]:
            for s, d in sorted(res[r["id"]]["per_symbol"].items()):
                a(f"| {r['cohort']} | {s} | {d['cycles']} | {d['wins']} | {d['pi']:.0f} |")
    a("")
    a("## Exit reasons (1.0x)")
    for r in rs["runs"]:
        if r["cost_mult"] == 1.0 and r["id"] in res and "exit_reasons" in res[r["id"]]:
            a(f"- {r['cohort']}: " + ", ".join(f"{k} {v}" for k, v in sorted(res[r['id']]["exit_reasons"].items())))
    a("")
    a("Disclosure: all files were loaded before in archived `regime_v3` runs; C1 and C2 also in `trend_v1`; U1 (7 coins) has zero prior exposure to any trend-following strategy; zero parameter sweeps. F1 is a forward slice by date only.")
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
            print(f"done: {len(doc['results'])} runs, {len(errs)} errors; verdict {doc['verdicts']['strategy']} ({doc['verdicts']['decisive_passed']})")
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
