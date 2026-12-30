"""Trend v1 breadth study tool: run set, plan hash line, worker jobs on synthetic data, Monte Carlo stats, verdict, reproduction check."""
import json
import os
import numpy as np
import pandas as pd
import pytest
from grid_bot.strategy.trend_v1 import breadth as B
from grid_bot.strategy.trend_v1.indicators import daily_table
from grid_bot.tools import trend_v1_breadth as T
from tests.test_trend_v1_breadth import frames

SUMS = {f"{s}_1h_pyr_calib.csv": "a" * 64 for s in ("BTCUSDT", "ETHUSDT", "BNBUSDT")}
SUMS.update({f"{s}_1h_harv_xs.csv": "b" * 64 for s in ("SOLUSDT", "XRPUSDT", "UNIUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")})
CODE = {p: "c" * 40 for p in T.CODE_PATHS}


def test_runset_shape_and_determinism():
    rs = T.build_runset(CODE, SUMS)
    kinds = [r["kind"] for r in rs["runs"]]
    assert kinds.count("core") == 24 and kinds.count("repro") == 2 and kinds.count("jk") == 16 and kinds.count("mc") == 4
    assert len({r["id"] for r in rs["runs"]}) == len(rs["runs"])
    assert T.runset_hash(rs) == T.runset_hash(T.build_runset(CODE, SUMS))
    assert rs["cohorts"]["B1"]["symbols"] == list(B.COHORT_SYMBOLS["B1"]) and "SUIUSDT" in rs["cohorts"]["B2"]["symbols"]
    assert rs["cohorts"]["B1"]["decisive"] and not rs["cohorts"]["B2"]["decisive"]
    assert rs["cohorts"]["B1"]["files"]["BTCUSDT"]["file"] == "BTCUSDT_1h_pyr_calib.csv"
    assert rs["cohorts"]["B1"]["files"]["XRPUSDT"]["file"] == "XRPUSDT_1h_harv_xs.csv"
    assert "LINKUSDT" not in json.dumps(rs["cohorts"]) and "AVAXUSDT" not in json.dumps(rs["cohorts"])
    assert {r["config_hash"] for r in rs["runs"] if r["kind"] == "repro"} == {r["config_hash"] for r in rs["runs"] if r["kind"] == "core" and r["arm"] == "A0" and r["risk"] == 0.01 and r["cohort"] == "B1"}


def test_make_plan_writes_hash_only(tmp_path):
    (tmp_path / "PLAN.md").write_text("# plan\nRun-set hash: `TBD`\nbody `x`\n", encoding="utf-8", newline="")
    h = T.make_plan(str(tmp_path), CODE, SUMS)
    txt = (tmp_path / "PLAN.md").read_text(encoding="utf-8")
    assert f"Run-set hash: `{h}`" in txt and "body `x`" in txt and len(h) == 64
    assert json.loads((tmp_path / "runs.json").read_text(encoding="utf-8"))["runs"]
    (tmp_path / "PLAN.md").write_text("no hash line", encoding="utf-8")
    with pytest.raises(T.StudyRefused):
        T.make_plan(str(tmp_path), CODE, SUMS)


@pytest.fixture()
def synthetic_pre():
    syms = B.COHORT_SYMBOLS["B1"]
    fr = frames(syms=syms, amps=(0.003, 0.001, 0.004, 0.002, 0.005, 0.0015, 0.0035, 0.0025))
    sf = pd.Timestamp("2024-03-01")
    start = sf - pd.Timedelta(days=1)
    cut = {s: f[f["Time"] >= start].reset_index(drop=True) for s, f in fr.items()}
    T._PRE.clear()
    T._PRE["B1"] = {"cut": cut, "daily": {s: daily_table(f) for s, f in fr.items()}, "sf": sf, "first_scored": sf, "dups": 0}
    yield
    T._PRE.clear()


def _spec(rid):
    return next(r for r in T.build_runset(CODE, SUMS)["runs"] if r["id"] == rid)


def test_run_one_core_and_jackknife(synthetic_pre):
    a1 = T._run_one(_spec("B1:A1:r0.01:x1.0"), None, None, None)
    assert a1["metrics"]["errors"] == 0 and a1["metrics"]["max_concurrent"] <= 4 and a1["bootstrap"]["trials"] == B.BOOT_TRIALS
    assert a1["pre_score_trades"] == 0 and a1["metrics"]["trades_per_year"] >= 0
    a2 = T._run_one(_spec("B1:A2:r0.01:x1.5"), None, None, None)
    assert a2["metrics"]["max_concurrent"] <= 6 and a2["metrics"]["errors"] == 0
    a0 = T._run_one(_spec("B1:A0:r0.02:x1.0"), None, None, None)
    assert set(a0["per_symbol"]) <= set(B.BASE4)
    jk = T._run_one(_spec("B1:A1:r0.01:x1.0:drop-UNIUSDT"), None, None, None)
    assert "UNIUSDT" not in jk["per_symbol"] and "bootstrap" not in jk


def test_run_one_reports_error_not_exception(synthetic_pre):
    bad = dict(_spec("B1:A1:r0.01:x1.0"), config_hash="0" * 64)
    assert "error" in T.run_one(bad, None, None, None)


def test_mc_job_deterministic(synthetic_pre):
    spec = _spec("B1:A1:r0.01:x1.0:mc")
    a, b = T.run_mc(spec, 0, 3, None, None, None), T.run_mc(spec, 0, 3, None, None, None)
    assert a["rows"] == b["rows"] and len(a["rows"]) == 3 and "error" not in a
    s = T.mc_stats(a["rows"])
    assert s["trials"] == 3 and s["errors"] == 0 and s["cagr_p05"] <= s["cagr_p25"] <= s["cagr_p50"] <= s["cagr_p75"]


def _m(cagr, mdd, tpy=10.0, util=0.2, pf=2.0):
    return dict(total_net_cagr=cagr, core_mdd=mdd, profit_factor=pf, trades_per_year=tpy, utilization=util, i_op_min=0.95, i_op_end=1.1,
                max_book_gap=0.0, max_coin_gap=0.0, errors=0, calmar_ratio=cagr / mdd, trade_count=10, years=4.0)


def _fake(arm_good=True):
    rs = T.build_runset(CODE, SUMS)
    res = {}
    for r in rs["runs"]:
        if r["kind"] in ("mc",):
            continue
        good = r["arm"] != "A0" and arm_good
        m = _m(0.12 if good else 0.05, 0.12 if good else 0.10, tpy=16 if good else 10, util=0.4 if good else 0.2)
        if r["cost"] == 1.5:
            m["total_net_cagr"] -= 0.01
        x = {"id": r["id"], "metrics": m, "pre_score_trades": 0, "per_symbol": {}, "rejects": {}}
        if r["kind"] == "core" and r["cohort"] == "B1":
            x["bootstrap"] = {"mdd_p95": 0.2}
        res[r["id"]] = x
    mcs = {r["id"]: {"trials": r["trials"], "cagr_p25": 0.06, "errors": 0, "max_gap": 0.0} for r in rs["runs"] if r["kind"] == "mc"}
    return rs, res, mcs


def test_verdict_advance_nogo_invalid():
    rs, res, mcs = _fake()
    v = T.verdict(rs, res, mcs, {})
    assert v["status"] == "ADVANCE" and v["winner"] == "A1"                      # tie on 1.5x Calmar goes to A1
    res["B1:A2:r0.01:x1.5"]["metrics"]["calmar_ratio"] = 9.0
    assert T.verdict(rs, res, mcs, {})["winner"] == "A2"
    rs, res, mcs = _fake(arm_good=False)
    assert T.verdict(rs, res, mcs, {})["status"] == "NO-GO"
    rs, res, mcs = _fake()
    res["B1:A1:r0.01:x1.0"]["metrics"]["errors"] = 1
    assert T.verdict(rs, res, mcs, {})["status"] == "INVALID"
    rs, res, mcs = _fake()
    assert T.verdict(rs, res, mcs, {"P2:A0:r0.01:x1.0": {"match": False, "diff": ["core_mdd"]}})["status"] == "INVALID"
    rs, res, mcs = _fake()
    del mcs["B1:A1:r0.01:x1.0:mc"]
    assert T.verdict(rs, res, mcs, {})["status"] == "INVALID"
    rs, res, mcs = _fake()
    res["B1:A1:r0.01:x1.0:drop-XRPUSDT"] = {"id": "x", "error": "boom"}
    assert T.verdict(rs, res, mcs, {})["status"] == "INVALID"


def test_repro_check(tmp_path):
    rs = T.build_runset(CODE, SUMS)
    m = _m(0.04, 0.07)
    m.update(config_hash="h")
    old = {"results": {"P2:e0.000:x1.0": {"metrics": dict(m)}, "P2:e0.000:x1.5": {"metrics": dict(m)}}}
    p = tmp_path / "old.json"
    p.write_text(json.dumps(old), encoding="utf-8")
    res = {"P2:A0:r0.01:x1.0": {"metrics": dict(m)}, "P2:A0:r0.01:x1.5": {"metrics": dict(m, core_mdd=0.0700001)}}
    out = T.repro_check(res, rs, str(p))
    assert out["P2:A0:r0.01:x1.0"]["match"] and out["P2:A0:r0.01:x1.5"]["diff"] == ["core_mdd"]


def test_summary_renders():
    rs, res, mcs = _fake()
    mc_stats = {k: dict(trials=1000, cagr_p05=0.0, cagr_p25=0.06, cagr_p50=0.07, cagr_p75=0.08, mdd_p50=0.1, mdd_p95=0.15, max_gap=0.0, errors=0) for k in mcs}
    for r in res.values():
        r.setdefault("score_from", "2022-01-01")
        r["metrics"].update(max_concurrent=3)
    doc = {"run_set_hash": "h", "guard": {"commit": "c", "forced": False}, "runset": rs, "results": res, "monte_carlo": mc_stats,
           "reproduction": {}, "verdict": T.verdict(rs, res, mcs, {})}
    txt = T.render_summary(doc)
    assert "Verdict: **ADVANCE**" in txt and "V2 slippage Monte Carlo" in txt
