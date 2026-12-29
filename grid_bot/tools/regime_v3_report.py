"""Regime v3.0 R5 – one-shot hold-out tool: `filters`, `plan`, `run`, `summarize` (spec `.kiro/specs/regime-cashflow-v3/r05-one-shot-holdouts/`).

filters    raw USD-M `exchangeInfo` (public) -> `grid_bot/strategy/regime_v3/perp_filters.json` (BTC / ETH / BNB perpetuals).
plan       freeze the run set (`runs.json`: every config hash, CSV path + SHA-256, span, warm-up rule, alpha / period flag,
           spot and perp filters, code fingerprint) and write `PLAN.md`; prints the run-set hash.
run        refuses unless PLAN.md is tracked, clean and holds the run-set hash, the rebuilt run set equals it, and no `.holdout_ran`
           marker exists; then runs every cohort once (4 runs per coin) and writes `results.json`.
summarize  `results.json` -> `SUMMARY.md` (+ verdicts in `results.json`).

Runs per coin: r_earn 0.035 (gate baseline) and 0.00 (diagnostic) x cost 1.0x and 1.5x. Gates use the 0.035 runs.
Warm-up: up to 120 days of history before the span start, else the first ready bar; scoring starts at max(span start, exec time of the
first ready daily row). Every frame is cut at the run's end before the session sees it. No parameter is read from the command line.
Backtest only, public market data only; the tool never calls an exchange except `filters` (public `exchangeInfo`).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.regime_v3 import config as C
from grid_bot.strategy.regime_v3 import metrics as M
from grid_bot.strategy.regime_v3.alpha_pod import PerpFilters
from grid_bot.strategy.regime_v3.config import RegimeV3Config, load_hourly
from grid_bot.strategy.regime_v3.regime import STATES, daily_frame
from grid_bot.strategy.regime_v3.session import RegimeV3Session
from grid_bot.tools import pyramid_guard as G

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join("reports", "regime-v3-holdouts")
PERP_FILTERS_PATH = os.path.join(REPO, "grid_bot", "strategy", "regime_v3", "perp_filters.json")
EXCHANGE_INFO_URL = "https://fapi.binance.com/fapi/v1/exchangeInfo"
PERP_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
LOT_MODES = ("market", "lot")            # PerpFilters from MARKET_LOT_SIZE (pod orders are market orders) or LOT_SIZE
WARMUP_DAYS = 120
TOL_GAP = 1e-9                           # book and coin gap, every bar of every run
TOL_RECON = 1e-6                         # end-to-end reconciliation (USDT, 4-year float sums; disclosed in PLAN.md)
EARN_RUNS = (C.R_EARN, C.R_EARN_DIAG)
CODE_PATHS = ("grid_bot/strategy/regime_v3", "grid_bot/strategy/harvester", "grid_bot/strategy/pyramid",
              "grid_bot/tools/regime_v3_report.py", "grid_bot/tools/pyramid_guard.py")
ROLLUP_COLS = ("time", "equity_core", "combined_equity", "inflow", "active", "i_op", "book_gap", "coin_gap", "v_alpha")
BTC_ETH_BNB = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
TIER_B = ("SOLUSDT", "XRPUSDT", "LINKUSDT", "UNIUSDT", "AVAXUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")

# cohort -> (label, symbols, spot file pattern, span start (None = first bar), end exclusive, alpha, period, rollup, decision)
COHORTS: Dict[str, dict] = {
    "c1": dict(label="Cohort 1: 2017-08 to 2021-11 temporal hold-out (BTC, ETH, BNB; alpha off, BNB tick 0.0001)", symbols=BTC_ETH_BNB,
               spot="{s}_1h_pyr_holdout.csv", span_start=None, end="2021-11-22", alpha=False, period="temporal", rollup=True, decision=True),
    "c2": dict(label="Cohort 2: 2025-12-22 to 2026-12-22 (BTC, ETH, BNB; perp + funding, alpha on)", symbols=BTC_ETH_BNB,
               spot="{s}_1h_pyr_calib.csv", span_start="2025-12-22", end="2026-12-22", alpha=True, period="current", rollup=True, decision=True),
    "c3": dict(label="Cohort 3: unseen Tier B (8 coins; alpha off)", symbols=TIER_B,
               spot="{s}_1h_harv_xs.csv", span_start=None, end="2026-12-22", alpha=False, period="current", rollup=False, decision=True),
    "d5": dict(label="D5 reference: seen 2021-11-22 to 2025-12-15 (BTC, ETH, BNB; perp + funding, alpha on; information only)",
               symbols=BTC_ETH_BNB, spot="{s}_1h_pyr_calib.csv", span_start="2021-11-22", end="2025-12-15", alpha=True,
               period="current", rollup=True, decision=False),
}

# Cohort pass criteria (user decision (a) in the PLAN step; see PLAN.md). Informational cohorts never decide.
COHORT_RULES = {
    "c1": "all 3 coins GO and the equal-weight rollup passes the five hard gates",
    "c2": "all 3 coins GO and the equal-weight rollup passes the five hard gates",
    "c3": "all 8 coins GO",
    "d5": "information only (no decision power)",
}
LINE_RULE = "line GO = cohorts 1, 2 and 3 all GO; the D5 row never counts"


# ---------------------------------------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------------------------------------
def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def runset_hash(runset: dict) -> str:
    return hashlib.sha256(canonical(runset).encode()).hexdigest()


def read_time(col: pd.Series) -> pd.Series:
    """Naive-UTC timestamps from ISO strings or epoch milliseconds (funding files use epoch ms)."""
    if pd.api.types.is_numeric_dtype(col):
        return pd.to_datetime(col, unit="ms", utc=True).dt.tz_localize(None)
    return pd.to_datetime(col, utc=True).dt.tz_localize(None)


def load_perp(path: str, lo: Optional[pd.Timestamp], end: pd.Timestamp) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["Time"] = read_time(df["Time"])
    df = df[df["Time"] < end]
    if lo is not None:
        df = df[df["Time"] >= lo]
    return df.sort_values("Time").reset_index(drop=True)


def load_funding(path: str, lo: Optional[pd.Timestamp], end: pd.Timestamp) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["Time"] = read_time(df["Time"])
    df = df[df["Time"] < end]
    if lo is not None:
        df = df[df["Time"] >= lo]
    return df.sort_values("Time").reset_index(drop=True)


# ---------------------------------------------------------------------------------------------------------------------------
# filters
# ---------------------------------------------------------------------------------------------------------------------------
def parse_perp_info(info: dict, symbols=PERP_SYMBOLS) -> Dict[str, dict]:
    out = {}
    for s in info["symbols"]:
        if s["symbol"] in symbols and s.get("contractType") == "PERPETUAL":
            f = {x["filterType"]: x for x in s["filters"]}
            need = ("PRICE_FILTER", "LOT_SIZE", "MARKET_LOT_SIZE", "MIN_NOTIONAL")
            if any(k not in f for k in need):
                raise ValueError(f"{s['symbol']}: missing one of {need}")
            out[s["symbol"]] = {
                "tickSize": float(f["PRICE_FILTER"]["tickSize"]), "stepSize": float(f["LOT_SIZE"]["stepSize"]),
                "minQty": float(f["LOT_SIZE"]["minQty"]), "marketStepSize": float(f["MARKET_LOT_SIZE"]["stepSize"]),
                "marketMinQty": float(f["MARKET_LOT_SIZE"]["minQty"]), "minNotional": float(f["MIN_NOTIONAL"]["notional"]),
                "status": s["status"], "contractType": s["contractType"]}
    missing = set(symbols) - set(out)
    if missing:
        raise ValueError(f"exchangeInfo lacks PERPETUAL {sorted(missing)}")
    return out


def cmd_filters(a) -> int:
    if a.raw:
        info = json.load(open(a.raw, encoding="utf-8"))
        src = EXCHANGE_INFO_URL
    else:
        import urllib.request
        with urllib.request.urlopen(EXCHANGE_INFO_URL, timeout=60) as r:       # public market data, no keys
            info = json.loads(r.read().decode("utf-8"))
        src = EXCHANGE_INFO_URL
    snap = {"source": src, "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "symbols": parse_perp_info(info)}
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(snap, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(f"wrote {a.out}: {sorted(snap['symbols'])}")
    return 0


def perp_filter_values(snap: dict, symbol: str, lot: str) -> dict:
    if lot not in LOT_MODES:
        raise ValueError(f"lot must be one of {LOT_MODES}")
    f = snap["symbols"][symbol]
    step, mq = (f["marketStepSize"], f["marketMinQty"]) if lot == "market" else (f["stepSize"], f["minQty"])
    return {"step": step, "min_qty": mq, "min_notional": f["minNotional"], "lot": lot}


# ---------------------------------------------------------------------------------------------------------------------------
# plan: the frozen run set
# ---------------------------------------------------------------------------------------------------------------------------
def code_fingerprint(repo: str = REPO) -> dict:
    """git tree / blob ids of the code the run uses (HEAD). Refuses a dirty working tree under `grid_bot/`."""
    dirty = G._git(repo, "status", "--porcelain", "--", "grid_bot")
    if dirty:
        raise G.HoldoutRefused("uncommitted changes under grid_bot/: commit them before the plan or the run:\n" + dirty)
    return {p: G._git(repo, "rev-parse", f"HEAD:{p}") for p in CODE_PATHS}


def build_runs(data_dir: str, perp_snap: dict, lot: str = "market", sha: Callable[[str], str] = sha256_file,
               spot_filters: Callable[[str, str], F.Filters] = F.get) -> List[dict]:
    """Deterministic run list: cohort x coin x r_earn x cost. Reads no price rows (only file hashes)."""
    runs = []
    for cid, co in COHORTS.items():
        for sym in co["symbols"]:
            spot = co["spot"].format(s=sym)
            perp = f"{sym}_PERP_1h_1857d.csv" if co["alpha"] else None
            fund = f"{sym}_FUNDING_1857d.csv" if co["alpha"] else None
            flt = spot_filters(sym, co["period"])
            for r in EARN_RUNS:
                for x in C.COST_MULTS:
                    cfg = RegimeV3Config(sym, C.CAPITAL, r, x, co["alpha"], co["period"])
                    runs.append({
                        "id": f"{cid}:{sym}:e{r:.3f}:x{x:.1f}", "cohort": cid, "symbol": sym, "decision": co["decision"],
                        "spot_file": spot, "spot_sha256": sha(os.path.join(data_dir, spot)),
                        "perp_file": perp, "perp_sha256": sha(os.path.join(data_dir, perp)) if perp else None,
                        "funding_file": fund, "funding_sha256": sha(os.path.join(data_dir, fund)) if fund else None,
                        "span_start": co["span_start"], "end_exclusive": co["end"], "warmup_days": WARMUP_DAYS,
                        "capital": C.CAPITAL, "r_earn": r, "cost_mult": x, "alpha_enabled": co["alpha"], "period": co["period"],
                        "config_hash": cfg.hash(),
                        "spot_filters": {"step": flt.step, "min_qty": flt.min_qty, "tick": flt.tick, "min_notional": flt.min_notional},
                        "perp_filters": perp_filter_values(perp_snap, sym, lot) if co["alpha"] else None})
    return runs


def build_runset(data_dir: str, perp_snap: dict, lot: str, code: dict, **kw) -> dict:
    return {"version": 1, "lot": lot, "code": code, "perp_filter_source": perp_snap.get("source"),
            "perp_filter_fetched_utc": perp_snap.get("fetched_utc"), "runs": build_runs(data_dir, perp_snap, lot, **kw)}


def _fmt(x) -> str:
    return "n/a" if x is None else str(x)


def render_plan(rs: dict, h: str) -> str:
    runs = rs["runs"]
    L = []
    a = L.append
    a("# Regime-Adaptive Concentrated LIFO & House-Money Alpha v3.0: one-shot hold-out PLAN (R5)")
    a("")
    a("Spec: `.kiro/specs/regime-cashflow-v3/` (R5) · manual: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` · tool: `grid_bot/tools/regime_v3_report.py`.")
    a("")
    a(f"Config hash: {h}")
    a("")
    a("The hash above is the SHA-256 of the canonical JSON in `runs.json` (the run-set hash): every run's config hash, CSV file and SHA-256, span, "
      "warm-up rule, `alpha_enabled`, `period`, spot and perp filters, and the git ids of the code. `run` refuses unless this file is tracked and "
      "clean, the run set rebuilt from the current code and data has this hash, and no `.holdout_ran` marker exists.")
    a("")
    a("## Rules")
    a("- Zero parameter sweeps. Every constant comes from the manual or decisions D1–D8 (spec README). No parameter changes after results are read.")
    a("- Each cohort runs exactly once, in one foreground process. A second run needs `--force --reason` and a documented bug.")
    a("- 4 runs per coin: `r_earn` 0.035 (gate baseline) and 0.00 (diagnostic), each at 1.0x and 1.5x fees and slippage. Capital `C_0` = 10,000 USDT per coin.")
    a("- Gates use the 0.035 runs (1.0x and 1.5x). The 0.00 pair is reported beside them.")
    a("- Warm-up rule: load up to 120 days of history before the span start (clamped to the first row of the file). Scoring starts at "
      "`max(span start, exec time of the first ready daily row)`; for spans without a start date (cohorts 1 and 3) scoring starts at the first ready bar. "
      "Every frame is cut at the end time before the session sees it.")
    a("- Cash-flow audit before any verdict: `max |book_gap|` and `max |coin_gap|` <= 1e-9 on every bar of every run, and an end-to-end reconciliation "
      "(core equity change = realized + Earn settled - profit moved into V_alpha + swept to W_cf + unrealized coin value) <= 1e-6 USDT. "
      "A run with an error or a failed audit voids its cohort (no verdict).")
    a("")
    a("## Step 7 gates (resolved 2026-12-28; boundaries inclusive)")
    a("1. Core total equity MDD <= 25.0%.")
    a("2. Operating principal integrity I_op >= 0.80 at every scored bar and >= 1.00 at the end.")
    a("3. Cash-flow wallet yield >= 6.5% per year on C_0 at 1.0x costs with `r_earn` 0.035.")
    a("4. >= 90.0% positive months over all full scored UTC months (>= 672 scored hours; WAIT and BEAR_CASH_OUT months included, D7).")
    a("5. At 1.5x: wallet yield >= 5.0% per year and core MDD <= 25.0%.")
    a("")
    a("Informational (not gates): core MDD <= 20.0%; wallet yield >= 8.0% per year.")
    a("")
    a("## Cohort pass criteria")
    for cid in COHORTS:
        a(f"- **{cid}**: {COHORT_RULES[cid]}.")
    a(f"- **Line**: {LINE_RULE}.")
    a("- Coin GO = all five hard gates (on the 0.035 runs). The portfolio rollup is the equal-weight sum of the three coins on shared scored hours "
      "(inner join on time; equity, inflow and V_alpha summed; `w_cf` = cumulative shared inflow; I_op weighted by C_0; C_0 = 30,000).")
    a("")
    a("## Cohorts, files and spans")
    a("| Cohort | Coins | Spot file | Span | Perp + funding | alpha | period |")
    a("|---|---|---|---|---|---|---|")
    for cid, co in COHORTS.items():
        span = f"{co['span_start'] or 'first bar'} → {co['end']} (exclusive)"
        a(f"| {cid} | {', '.join(s[:-4] for s in co['symbols'])} | `data/{co['spot'].format(s='<SYM>')}` | {span} | "
          f"{'`<SYM>_PERP_1h_1857d.csv`, `<SYM>_FUNDING_1857d.csv`' if co['alpha'] else 'none'} | {co['alpha']} | {co['period']} |")
    a("")
    a("Per-coin files (SHA-256 of the CSV as checked at run time):")
    a("")
    a("| Cohort | Symbol | Spot CSV | SHA-256 |")
    a("|---|---|---|---|")
    seen = set()
    for r in runs:
        k = (r["cohort"], r["symbol"])
        if k not in seen:
            seen.add(k)
            a(f"| {r['cohort']} | {r['symbol']} | `data/{r['spot_file']}` | `{r['spot_sha256']}` |")
    a("")
    a("| Symbol | Perp CSV SHA-256 | Funding CSV SHA-256 |")
    a("|---|---|---|")
    done = set()
    for r in runs:
        if r["perp_file"] and r["symbol"] not in done:
            done.add(r["symbol"])
            a(f"| {r['symbol']} | `{r['perp_sha256']}` | `{r['funding_sha256']}` |")
    a("")
    a(f"Perp filters (public USD-M `exchangeInfo` snapshot `grid_bot/strategy/regime_v3/perp_filters.json`, fetched {rs['perp_filter_fetched_utc']}); "
      f"`PerpFilters` use **{'MARKET_LOT_SIZE (pod orders are market orders)' if rs['lot'] == 'market' else 'LOT_SIZE'}**:")
    a("")
    a("| Symbol | step | min qty | min notional |")
    a("|---|---|---|---|")
    for r in runs:
        pf = r["perp_filters"]
        if pf and r["id"].endswith("e0.035:x1.0") and r["cohort"] == "c2":
            a(f"| {r['symbol']} | {pf['step']} | {pf['min_qty']} | {pf['min_notional']} |")
    a("")
    a("Spot filters are today's (`grid_bot/strategy/harvester/filters.json`), except the BNB tick override 0.0001 for `period` = temporal (cohort 1).")
    a("")
    a("## Run matrix (config hash per run)")
    a("")
    a("| Run id | Config hash | alpha | period | r_earn | cost | Decision |")
    a("|---|---|---|---|---|---|---|")
    for r in runs:
        a(f"| `{r['id']}` | `{r['config_hash']}` | {r['alpha_enabled']} | {r['period']} | {r['r_earn']} | {r['cost_mult']} | "
          f"{'yes' if r['decision'] else 'information only'} |")
    a("")
    a("## Code fingerprint (git ids at the plan commit)")
    a("")
    for p, v in rs["code"].items():
        a(f"- `{p}`: `{v}`")
    a("")
    a("## Disclosures")
    a("- The 2025-12-22 → 2026-12-22 span was seen by Pyramid study diagnostics (windows up to 2026-11-22), so cohort 2 is not fully clean.")
    a("- Cohort 1 has no perp data (the files start 2021-11-22): the pod is off and the split is 70/30/0 (D6). The 2017-2021 files had their first 100 warm-up "
      "days and an R2 data check read earlier; no study scored them.")
    a("- Tier B (cohort 3) is a 2026 survivor list: survivorship bias flatters it. SUI is scored after its own warm-up from 2023-05-03 12:00.")
    a("- Spot filters are today's snapshot except the BNB tick override. Perp filters are today's snapshot.")
    a("- Klines have about 28 outage gaps (2017-2026), the same hours on all coins. Days with gaps are dropped by the complete-24h-day rule (R1).")
    a("- The D5 row (2021-11-22 → 2025-12-15, seen) runs once for information; it has no decision power. Its scoring starts at the first ready bar "
      "(about 2021-12-12) because the file holds only 100 days before 2021-11-22.")
    a("- Funding rows marked `Estimated` (the month after the last published archive file) are an estimate; their count in each scored span is reported in `results.json`.")
    a("- The end-to-end reconciliation tolerance (1e-6 USDT) is looser than the per-bar 1e-9 gap limit because the 1e-9 limit was only shown on 1-year synthetic runs "
      "(<= 3.7e-12); 4-year real runs are longer.")
    a("- Wallet yield = W_cf_end / C_0 x 8760 / scored hours (simple annual rate).")
    a("")
    return "\n".join(L) + "\n"


def cmd_plan(a) -> int:
    out = a.out_dir
    os.makedirs(out, exist_ok=True)
    snap = json.load(open(PERP_FILTERS_PATH, encoding="utf-8"))
    code = code_fingerprint()
    rs = build_runset(a.data_dir, snap, a.lot, code)
    h = runset_hash(rs)
    with open(os.path.join(out, "runs.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rs, fh, indent=1, sort_keys=True)
        fh.write("\n")
    with open(os.path.join(out, "PLAN.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_plan(rs, h))
    print(f"runs: {len(rs['runs'])}\nrun-set hash: {h}")
    return 0


# ---------------------------------------------------------------------------------------------------------------------------
# one run
# ---------------------------------------------------------------------------------------------------------------------------
def reconcile(tel: pd.DataFrame, ledger) -> float:
    """End-to-end gap: core equity at the end vs C_0 + realized + Earn settled - V_alpha funded + swept to W_cf + unrealized coin."""
    last = tel.iloc[-1]
    funded = sum(s.v_alpha for s in ledger.splits)
    unreal = last["coin"] * last["close"] - last["cost_held"]
    expected = ledger.c0 + ledger.realized + ledger.earn_settled - funded + ledger.alpha_swept + unreal
    gap_equity = float(last["equity_core"] - expected)
    wallet = sum(s.w_cf for s in ledger.splits) + ledger.alpha_swept
    gap_wallet = float(last["w_cf"] - wallet)
    return max(abs(gap_equity), abs(gap_wallet))


def state_shares(tel: pd.DataFrame) -> Dict[str, float]:
    vc = tel["state"].value_counts(normalize=True)
    return {s: float(vc.get(s, 0.0)) for s in STATES}


def run_one(spec: dict, data_dir: str, plan_path: str, keep_tel: bool = False) -> dict:
    """Execute one frozen run. Returns {"id", "metrics", "tel" (reduced, only for rollups)} or {"id", "error"}."""
    try:
        sp = os.path.join(data_dir, spec["spot_file"])
        if sha256_file(sp) != spec["spot_sha256"]:
            raise RuntimeError(f"SHA-256 mismatch: {sp}")
        end = pd.Timestamp(spec["end_exclusive"])
        span = pd.Timestamp(spec["span_start"]) if spec["span_start"] else None
        lo = span - pd.Timedelta(days=spec["warmup_days"]) if span is not None else None
        df = load_hourly(sp, plan_path)
        df = df[df["Time"] < end]
        if lo is not None:
            df = df[df["Time"] >= lo]
        df = df.reset_index(drop=True)
        ready = daily_frame(df)
        ready = ready.loc[ready["ready"], "exec_time"]
        if ready.empty:
            raise RuntimeError("no ready daily row: not enough history")
        score_from = max(ready.min(), span) if span is not None else ready.min()
        perp = fund = None
        est = 0
        if spec["alpha_enabled"]:
            for k in ("perp", "funding"):
                p = os.path.join(data_dir, spec[f"{k}_file"])
                if sha256_file(p) != spec[f"{k}_sha256"]:
                    raise RuntimeError(f"SHA-256 mismatch: {p}")
            perp = load_perp(os.path.join(data_dir, spec["perp_file"]), lo, end)
            fund = load_funding(os.path.join(data_dir, spec["funding_file"]), lo, end)
            if "Estimated" in fund:
                est = int(fund.loc[fund["Time"] >= score_from, "Estimated"].astype(str).str.lower().eq("true").sum())
        cfg = RegimeV3Config(spec["symbol"], spec["capital"], spec["r_earn"], spec["cost_mult"], spec["alpha_enabled"], spec["period"])
        if cfg.hash() != spec["config_hash"]:
            raise RuntimeError("config hash differs from the plan")
        sf = spec["spot_filters"]
        pf = spec["perp_filters"]
        sess = RegimeV3Session(cfg, flt=F.Filters(sf["step"], sf["min_qty"], sf["tick"], sf["min_notional"]),
                               perp_flt=PerpFilters(pf["step"], pf["min_qty"], pf["min_notional"]) if pf else None)
        tel = sess.run(df, score_from, perp, fund)
        m = M.run_metrics(tel, cfg.capital, sess.pod)
        lg = sess.ledger
        m.update({"sinking_unlocks": lg.sinking_unlocks, "bear_cashouts": lg.bear_cashouts, "organic_sellouts": lg.organic_sellouts,
                  "deficit_paid": lg.deficit_paid, "unamortized_deficit": lg.unamortized_deficit, "earn_settled": lg.earn_settled,
                  "realized": lg.realized, "alpha_sweeps": sum(1 for t in sess.pod.trades if t.swept > 0) if sess.pod else 0,
                  "state_share": state_shares(tel), "score_from": str(tel["time"].iloc[0]), "score_to": str(tel["time"].iloc[-1]),
                  "history_from": str(df["Time"].iloc[0]), "estimated_funding_rows": est, "recon_gap": reconcile(tel, lg)})
        m["audit_ok"] = bool(m["max_book_gap"] <= TOL_GAP and m["max_coin_gap"] <= TOL_GAP and m["recon_gap"] <= TOL_RECON)
        out = {"id": spec["id"], "metrics": m}
        if keep_tel:
            out["tel"] = tel[list(ROLLUP_COLS)]
        return out
    except Exception as e:                                                  # recorded, makes the run an error
        return {"id": spec["id"], "error": f"{type(e).__name__}: {e}"}


def _run_job(args):
    return run_one(*args)


# ---------------------------------------------------------------------------------------------------------------------------
# rollup, verdicts
# ---------------------------------------------------------------------------------------------------------------------------
def rollup(tels: Dict[str, pd.DataFrame], c0: float = C.CAPITAL) -> pd.DataFrame:
    """Equal-weight portfolio on shared scored hours: inner join on time, sums of equity / inflow / V_alpha, cumulative shared W_cf."""
    keys = sorted(tels)
    idx = None
    for k in keys:
        t = pd.DatetimeIndex(tels[k]["time"])
        idx = t if idx is None else idx.intersection(t)
    if idx is None or len(idx) == 0:
        raise ValueError("no shared scored hours")
    parts = [tels[k].set_index("time").loc[idx] for k in keys]
    out = pd.DataFrame(index=idx)
    out["equity_core"] = sum(p["equity_core"] for p in parts)
    out["combined_equity"] = sum(p["combined_equity"] for p in parts)
    out["inflow"] = sum(p["inflow"] for p in parts)
    out["v_alpha"] = sum(p["v_alpha"] for p in parts)
    out["active"] = np.any([p["active"].to_numpy(bool) for p in parts], axis=0)
    out["i_op"] = sum(p["i_op"] * c0 for p in parts) / (c0 * len(parts))
    out["book_gap"] = np.max([p["book_gap"].abs().to_numpy() for p in parts], axis=0)
    out["coin_gap"] = np.max([p["coin_gap"].abs().to_numpy() for p in parts], axis=0)
    out["w_cf"] = out["inflow"].cumsum()
    out.index.name = "time"
    return out.reset_index()


def rollup_metrics(tels: Dict[str, pd.DataFrame], per_coin: Dict[str, dict], c0: float = C.CAPITAL) -> dict:
    roll = rollup(tels, c0)
    m = M.run_metrics(roll, c0 * len(tels))
    for k in ("alpha_trades", "alpha_sweeps", "sinking_unlocks", "bear_cashouts"):
        m[k] = int(sum(v.get(k, 0) for v in per_coin.values()))
    m["score_from"], m["score_to"] = str(roll["time"].iloc[0]), str(roll["time"].iloc[-1])
    m["recon_gap"] = max(v["recon_gap"] for v in per_coin.values())
    m["audit_ok"] = bool(m["max_book_gap"] <= TOL_GAP and m["max_coin_gap"] <= TOL_GAP and m["recon_gap"] <= TOL_RECON)
    return m


def require_tracked_clean(path: str) -> None:
    d, f = os.path.dirname(os.path.abspath(path)), os.path.basename(path)
    if not os.path.isfile(path):
        raise G.HoldoutRefused(f"{path} not found")
    try:
        G._git(d, "ls-files", "--error-unmatch", f)
    except G.HoldoutRefused:
        raise G.HoldoutRefused(f"{path} is not tracked by git: commit it first") from None
    if G._git(d, "status", "--porcelain", "--", f):
        raise G.HoldoutRefused(f"{path} has uncommitted changes: commit it with PLAN.md")


def cmd_run(a) -> int:
    repo = REPO
    plan = os.path.abspath(a.plan)
    out_dir = os.path.dirname(plan)
    runs_path = os.path.join(out_dir, "runs.json")
    require_tracked_clean(runs_path)
    committed = json.load(open(runs_path, encoding="utf-8"))
    snap = json.load(open(PERP_FILTERS_PATH, encoding="utf-8"))
    rebuilt = build_runset(a.data_dir, snap, committed["lot"], code_fingerprint(repo))
    h = runset_hash(rebuilt)
    if canonical(committed) != canonical(rebuilt):
        raise G.HoldoutRefused("runs.json differs from the run set rebuilt from the current code, filters and data")
    info = G.guard(plan, h, force=a.force, reason=a.reason)          # PLAN tracked + clean + holds the hash; marker blocks a rerun
    specs = committed["runs"]
    jobs = [(s, a.data_dir, plan, s["cohort"] in ("c1", "c2", "d5")) for s in specs]
    results: Dict[str, dict] = {}
    if a.workers > 1:
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            for r in ex.map(_run_job, jobs):
                results[r["id"]] = r
                print(f"{r['id']}: {'ERROR ' + r['error'] if 'error' in r else 'ok'}", flush=True)
    else:
        for j in jobs:
            r = run_one(*j)
            results[r["id"]] = r
            print(f"{r['id']}: {'ERROR ' + r['error'] if 'error' in r else 'ok'}", flush=True)
    doc = assemble(committed, results, info, h)
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write("\n")
    errs = [r["id"] for r in results.values() if "error" in r]
    print(f"done: {len(results)} runs, {len(errs)} errors")
    return 1 if errs else 0


def assemble(runset: dict, results: Dict[str, dict], info: dict, h: str) -> dict:
    runs, rolls, errors = [], {}, []
    for s in runset["runs"]:
        r = results[s["id"]]
        row = {k: s[k] for k in ("id", "cohort", "symbol", "r_earn", "cost_mult", "config_hash", "decision", "alpha_enabled", "period")}
        if "error" in r:
            row["error"] = r["error"]
            errors.append(s["id"])
        else:
            row["metrics"] = r["metrics"]
        runs.append(row)
    for cid, co in COHORTS.items():
        if not co["rollup"]:
            continue
        for e in EARN_RUNS:
            for x in C.COST_MULTS:
                ids = [f"{cid}:{sym}:e{e:.3f}:x{x:.1f}" for sym in co["symbols"]]
                if any("error" in results[i] for i in ids):
                    continue
                tels = {sym: results[i]["tel"] for sym, i in zip(co["symbols"], ids)}
                per = {sym: results[i]["metrics"] for sym, i in zip(co["symbols"], ids)}
                rolls[f"{cid}:e{e:.3f}:x{x:.1f}"] = rollup_metrics(tels, per)
    return {"plan_commit": info["commit"], "run_time_utc": info["time"], "runset_hash": h, "forced": info["forced"], "lot": runset["lot"],
            "runs": runs, "rollups": rolls, "errors": errors}


# ---------------------------------------------------------------------------------------------------------------------------
# summarize
# ---------------------------------------------------------------------------------------------------------------------------
def coin_verdicts(doc: dict) -> Dict[str, Dict[str, dict]]:
    """{cohort: {symbol: {"gates", "go", "audit_ok"}}} from the 0.035 runs (1.0x base, 1.5x stress)."""
    by = {r["id"]: r for r in doc["runs"]}
    out: Dict[str, Dict[str, dict]] = {}
    for cid, co in COHORTS.items():
        for sym in co["symbols"]:
            b, s = by.get(f"{cid}:{sym}:e0.035:x1.0"), by.get(f"{cid}:{sym}:e0.035:x1.5")
            if not b or not s or "metrics" not in b or "metrics" not in s:
                out.setdefault(cid, {})[sym] = {"gates": None, "go": False, "audit_ok": False}
                continue
            g = M.gates(b["metrics"], s["metrics"])
            ok = all(by[f"{cid}:{sym}:e{e:.3f}:x{x:.1f}"].get("metrics", {}).get("audit_ok", False) for e in EARN_RUNS for x in C.COST_MULTS)
            out.setdefault(cid, {})[sym] = {"gates": g, "go": bool(g["all_hard"]), "audit_ok": ok}
    return out


def cohort_verdicts(doc: dict) -> dict:
    cv = coin_verdicts(doc)
    roll_ok = {}
    for cid, co in COHORTS.items():
        if not co["rollup"]:
            continue
        b, s = doc["rollups"].get(f"{cid}:e0.035:x1.0"), doc["rollups"].get(f"{cid}:e0.035:x1.5")
        roll_ok[cid] = None if not b or not s else M.gates(b, s)
    out = {}
    for cid, co in COHORTS.items():
        coins = cv[cid]
        audit = all(v["audit_ok"] for v in coins.values()) and (not co["rollup"] or (cid in roll_ok and roll_ok[cid] is not None))
        if co["rollup"] and cid in roll_ok and roll_ok[cid] is not None:
            audit = audit and all(doc["rollups"][f"{cid}:e{e:.3f}:x{x:.1f}"]["audit_ok"] for e in EARN_RUNS for x in C.COST_MULTS)
        all_go = all(v["go"] for v in coins.values())
        roll_go = True if not co["rollup"] else bool(roll_ok.get(cid) and roll_ok[cid]["all_hard"])
        if not co["decision"]:
            verdict = "INFO"
        elif not audit:
            verdict = "AUDIT FAIL"
        else:
            verdict = "GO" if (all_go and roll_go) else "NO-GO"
        out[cid] = {"verdict": verdict, "coins_go": [s for s, v in coins.items() if v["go"]], "coins_no_go": [s for s, v in coins.items() if not v["go"]],
                    "rollup_gates": roll_ok.get(cid), "audit_ok": audit}
    decisive = [out[c]["verdict"] for c, co in COHORTS.items() if co["decision"]]
    line = "AUDIT FAIL" if "AUDIT FAIL" in decisive else ("GO" if all(v == "GO" for v in decisive) else "NO-GO")
    return {"coins": cv, "cohorts": out, "line": line}


def pct(x, d=1) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{d}f}%"


def _fails(g: Optional[dict]) -> str:
    if g is None:
        return "no data"
    f = [k for k in ("G1_mdd", "G2_integrity", "G3_yield", "G4_positive_months", "G5_stress") if not g[k]]
    return "all pass" if not f else "fails " + ", ".join(f)


def _coin_row(sym: str, by: dict, cid: str, v: dict) -> str:
    b = by[f"{cid}:{sym}:e0.035:x1.0"].get("metrics")
    z = by[f"{cid}:{sym}:e0.000:x1.0"].get("metrics")
    s = by[f"{cid}:{sym}:e0.035:x1.5"].get("metrics")
    if not b or not z or not s:
        return f"| {sym[:-4]} | error | | | | | | | | | | | | | | |"
    ss = b["state_share"]
    verdict = "GO" if v["go"] else "NO-GO"
    return (f"| {sym[:-4]} | {pct(b['mdd'])} | {pct(b.get('combined_mdd'))} | {b['i_op_min']:.3f} / {b['i_op_end']:.3f} | {pct(b['wallet_yield'], 2)} | "
            f"{pct(z['wallet_yield'], 2)} | {pct(s['wallet_yield'], 2)} | {pct(b['positive_share'], 0)} | "
            f"{pct(ss['WAIT'], 0)} / {pct(ss['SIDEWAYS_HARVEST'], 0)} / {pct(ss['DEFENSIVE_FREEZE'], 0)} / {pct(ss['BEAR_CASH_OUT'], 0)} | "
            f"{b['sinking_unlocks']} | {b['bear_cashouts']} | {b['alpha_trades']} / {b['alpha_sweeps']} | {verdict} ({_fails(v['gates'])}) |")


def render_summary(doc: dict, vd: dict) -> str:
    by = {r["id"]: r for r in doc["runs"]}
    L = []
    a = L.append
    a("# Regime v3.0 one-shot hold-out SUMMARY (R5)")
    a("")
    a(f"Plan commit `{doc['plan_commit']}` · run-set hash `{doc['runset_hash']}` · run at {doc['run_time_utc']} UTC · errors: {len(doc['errors'])} · "
      f"forced rerun: {doc['forced']}.")
    a("")
    decisive = [c for c in COHORTS if c != "d5"]; n_go = sum(1 for c in decisive if vd["cohorts"][c]["verdict"] == "GO")
    a(f"**Line verdict: {vd['line']}** ({LINE_RULE}). Cohorts GO: {n_go}/{len(decisive)}.")
    a("")
    a("| Cohort | Verdict | Coins GO | Rule |")
    a("|---|---|---|---|")
    for cid in COHORTS:
        k = vd["cohorts"][cid]
        a(f"| {cid} | **{k['verdict']}** | {len(k['coins_go'])}/{len(COHORTS[cid]['symbols'])} | {COHORT_RULES[cid]} |")
    head = ("| Coin | Core MDD | Combined MDD | I_op min / end | Yield 3.5% Earn | Yield 0% Earn | 1.5x yield (3.5%) | Positive months | "
            "WAIT / HARVEST / FREEZE / BEAR | Unlocks | Bear cash-outs | Alpha trades / +3R sweeps | Verdict |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cid, co in COHORTS.items():
        a("")
        a(f"## {co['label']}")
        a("")
        a(head)
        for sym in co["symbols"]:
            a(_coin_row(sym, by, cid, vd["coins"][cid][sym]))
        a("")
        a("| Coin | 1.5x core MDD | Scored span | Hours | Estimated funding rows | max book gap | max coin gap | recon gap |")
        a("|---|---|---|---|---|---|---|---|")
        for sym in co["symbols"]:
            b, s = by[f"{cid}:{sym}:e0.035:x1.0"].get("metrics"), by[f"{cid}:{sym}:e0.035:x1.5"].get("metrics")
            if b and s:
                a(f"| {sym[:-4]} | {pct(s['mdd'])} | {b['score_from']} → {b['score_to']} | {b['hours']} | {b['estimated_funding_rows']} | "
                  f"{b['max_book_gap']:.2e} | {b['max_coin_gap']:.2e} | {b['recon_gap']:.2e} |")
        if co["rollup"]:
            rb, rs = doc["rollups"].get(f"{cid}:e0.035:x1.0"), doc["rollups"].get(f"{cid}:e0.035:x1.5")
            rz = doc["rollups"].get(f"{cid}:e0.000:x1.0")
            if rb and rs and rz:
                g = vd["cohorts"][cid]["rollup_gates"]
                a("")
                a(f"Equal-weight BTC+ETH+BNB rollup (shared hours {rb['score_from']} → {rb['score_to']}, {rb['hours']} h): core MDD {pct(rb['mdd'])}, "
                  f"combined MDD {pct(rb.get('combined_mdd'))}, I_op min / end {rb['i_op_min']:.3f} / {rb['i_op_end']:.3f}, yield {pct(rb['wallet_yield'], 2)} "
                  f"(0% Earn {pct(rz['wallet_yield'], 2)}), 1.5x yield {pct(rs['wallet_yield'], 2)}, 1.5x MDD {pct(rs['mdd'])}, positive months "
                  f"{pct(rb['positive_share'], 0)}, alpha trades / sweeps {rb['alpha_trades']} / {rb['alpha_sweeps']}: {_fails(g)}.")
        a("")
        a(f"Cohort verdict: **{vd['cohorts'][cid]['verdict']}**; coins GO: {len(vd['cohorts'][cid]['coins_go'])}/{len(co['symbols'])} ({', '.join(s[:-4] for s in vd['cohorts'][cid]['coins_go']) or 'none'}).")
    if doc["errors"]:
        a("")
        a("## Errors")
        for e in doc["errors"]:
            a(f"- `{e}`: {by[e]['error']}")
    a("")
    return "\n".join(L) + "\n"


def cmd_summarize(a) -> int:
    path = os.path.join(a.out_dir, "results.json")
    doc = json.load(open(path, encoding="utf-8"))
    vd = cohort_verdicts(doc)
    doc["verdicts"] = vd
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write("\n")
    with open(os.path.join(a.out_dir, "SUMMARY.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_summary(doc, vd))
    print(f"line verdict: {vd['line']}; cohorts: " + ", ".join(f"{c}={v['verdict']}" for c, v in vd["cohorts"].items()))
    return 0


# ---------------------------------------------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("filters")
    f.add_argument("--raw", help="saved exchangeInfo JSON (default: fetch the public endpoint)")
    f.add_argument("--out", default=PERP_FILTERS_PATH)
    p = sub.add_parser("plan")
    p.add_argument("--lot", choices=LOT_MODES, required=True, help="PerpFilters from MARKET_LOT_SIZE (market) or LOT_SIZE (lot)")
    p.add_argument("--data-dir", default="data")
    p.add_argument("--out-dir", default=OUT_DIR)
    r = sub.add_parser("run")
    r.add_argument("--plan", required=True)
    r.add_argument("--data-dir", default="data")
    r.add_argument("--workers", type=int, default=1)
    r.add_argument("--force", action="store_true")
    r.add_argument("--reason", default="")
    s = sub.add_parser("summarize")
    s.add_argument("--out-dir", default=OUT_DIR)
    a = ap.parse_args(argv)
    return {"filters": cmd_filters, "plan": cmd_plan, "run": cmd_run, "summarize": cmd_summarize}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
