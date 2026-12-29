"""Trend v1 T4 step 1 – study CLI: run set, PLAN guard, one-shot marker, runner, verdicts. Synthetic CSVs only."""
import copy
import json
import math
import os
import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.trend_v1 import config as C
from grid_bot.tools import trend_v1_report as T

CODE = {"fake/code": "1" * 40}
SHORT = [(130, 0.0003), (40, -0.0010), (70, 0.0008)]
TRI = ("BTCUSDT", "ETHUSDT", "BNBUSDT")


def walk(seed, plan=SHORT, vol=0.004, p0=100.0, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    mu = np.concatenate([np.full(d * 24, m) for d, m in plan])
    c = p0 * np.exp(np.cumsum(mu + rng.normal(0, vol, len(mu))))
    o = np.r_[p0, c[:-1]]
    u, v = rng.uniform(0, 0.002, len(c)), rng.uniform(0, 0.002, len(c))
    return pd.DataFrame({"Time": pd.date_range(start, periods=len(c), freq="h"), "Open": o,
                         "High": np.maximum(o, c) * (1 + u), "Low": np.minimum(o, c) * (1 - v), "Close": c, "Volume": 1.0})


SYN = "{s}_syn.csv"
SYN_COHORTS = {
    "PA": dict(kind="portfolio", symbols=TRI, files={s: SYN for s in TRI}, period="standard", end=None,
               score="first_ready", decisive=True, title="synthetic portfolio, first-ready score"),
    "PB": dict(kind="portfolio", symbols=TRI, files={s: SYN for s in TRI}, period="temporal", end="2024-08-15",
               score="2024-06-01", decisive=False, title="synthetic slice with warm indicators"),
    "SA": dict(kind="single", symbols=("BTCUSDT",), files={"BTCUSDT": SYN}, period="standard", end=None,
               score="first_ready", decisive=False, title="synthetic single coin"),
}


def fake_sums(cohorts=T.COHORTS):
    names = {co["files"][s].format(s=s) for co in cohorts.values() for s in co["symbols"]}
    return {n: (f"{i:02x}" * 32)[:64] for i, n in enumerate(sorted(names))}


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, check=True,
                   capture_output=True)


def make_repo(tmp_path, with_data=True):
    data = tmp_path / "data"
    data.mkdir()
    if with_data:
        sums = []
        for i, s in enumerate(TRI):
            p = data / f"{s}_syn.csv"
            walk(i + 11).to_csv(p, index=False)
            sums.append(f"{T.sha256_file(str(p))}  {p.name}")
        (data / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n")
    git(tmp_path, "init", "-q")
    out = tmp_path / "reports" / "trend-v1-study"
    out.mkdir(parents=True)
    return str(data), str(out)


def commit_plan(tmp_path):
    git(tmp_path, "add", "reports")
    git(tmp_path, "commit", "-q", "-m", "plan")


def rebuild_args(data):
    return dict(data_dir=data, code_fn=lambda: CODE, cohorts=SYN_COHORTS)


# ---- run set (no CSV is opened: the data directory does not exist) -----------------------------------------------
def test_real_cohort_run_set_reads_no_csv():
    rs = T.build_runset("does/not/exist", CODE, sums=fake_sums())
    runs = rs["runs"]
    assert len(runs) == 20 and len({r["id"] for r in runs}) == 20 and len({(r["cohort"], r["config_hash"]) for r in runs}) == 20
    by = lambda cid: [r for r in runs if r["cohort"] == cid]
    assert {r["cohort"] for r in runs if r["decisive"]} == {"P1", "P2"}
    assert len(by("P1")) == len(by("P2")) == len(by("P3")) == 2 and len(by("S1")) == 6 and len(by("S2")) == 8
    p1, p2, p3 = by("P1")[0], by("P2")[0], by("P3")[0]
    assert p1["symbols"] == list(TRI) and p1["capital"] == 30_000.0 and p1["w_max"] == 0.25 and p1["period"] == "temporal"
    assert {f["file"] for f in p1["files"].values()} == {f"{s}_1h_pyr_holdout.csv" for s in TRI}
    assert p2["symbols"] == list(C.PORTFOLIO_SYMBOLS) and p2["capital"] == 40_000.0 and p2["end_exclusive"] == "2026-12-22"
    assert p2["files"]["SOLUSDT"]["file"] == "SOLUSDT_1h_harv_xs.csv"
    assert p2["files"]["BTCUSDT"]["file"] == "BTCUSDT_1h_pyr_calib.csv" and p2["period"] == "standard"
    assert p3["files"] == p2["files"] and p3["score"] == "2025-12-22" and p2["score"] == "first_ready"
    assert not p3["decisive"]
    for r in by("S1") + by("S2"):
        assert r["mode"] == "single" and r["capital"] == 10_000.0 and r["w_max"] == 0.95 and len(r["symbols"]) == 1
    assert {s for r in by("S2") for s in r["symbols"]} == set(C.PORTFOLIO_SYMBOLS)
    for r in runs:
        assert {(r["r_earn"], r["cost_mult"])} <= {(0.0, 1.0), (0.0, 1.5)}
        cfg = C.TrendV1Config(mode=r["mode"], symbols=tuple(r["symbols"]), period=r["period"], r_earn=r["r_earn"],
                              cost_mult=r["cost_mult"])
        assert cfg.hash() == r["config_hash"] and r["warmup_days"] == 120
    assert {(r["r_earn"], r["cost_mult"]) for r in by("P1")} == {(0.0, 1.0), (0.0, 1.5)}                       # no r_earn 0.035 variant
    assert all(r["r_earn"] == 0.0 and "e0.035" not in r["id"] for r in runs)


def test_run_set_hash_is_deterministic_and_sensitive():
    a = T.runset_hash(T.build_runset("x", CODE, sums=fake_sums()))
    assert a == T.runset_hash(T.build_runset("y", CODE, sums=fake_sums()))
    s = fake_sums()
    s["SOLUSDT_1h_harv_xs.csv"] = "f" * 64
    assert T.runset_hash(T.build_runset("x", CODE, sums=s)) != a
    assert T.runset_hash(T.build_runset("x", {"fake/code": "2" * 40}, sums=fake_sums())) != a
    co = copy.deepcopy(T.COHORTS)
    co["P2"]["end"] = "2026-12-23"
    assert T.runset_hash(T.build_runset("x", CODE, co, fake_sums())) != a
    with pytest.raises(T.StudyRefused):
        T.build_runset("x", CODE, sums={})


def test_plan_text_and_hash_line(tmp_path):
    rs = T.build_runset("x", CODE, sums=fake_sums())
    h = T.runset_hash(rs)
    txt = T.render_plan(rs, h)
    p = tmp_path / "PLAN.md"
    p.write_text(txt, encoding="utf-8")
    assert T.plan_hash(str(p)) == h
    for needle in ("Run-set hash", "Disclosure", "2021 to 2025", "first 120 complete", "Attempt history", "212952a", "not read", "2025-12-22", "w_max", "`.study_ran`", "regime-v3", "pyr_holdout", "Binance TH", "api.binance.th", "VAT-inclusive", "r_earn` = 0.0",
                   "P1", "P2", "P3", "S1", "S2", "SOLUSDT_1h_harv_xs.csv", "no sweeps", "GO iff"):
        assert needle in txt
    assert txt.count("`" + rs["runs"][0]["config_hash"][:16] + "`") == 1
    q = tmp_path / "x.md"
    q.write_text("nothing")
    with pytest.raises(T.StudyRefused):
        T.plan_hash(str(q))


# ---- guard -----------------------------------------------------------------------------------------------------
def test_guard_requires_tracked_clean_plan_and_matching_hash(tmp_path):
    data, out = make_repo(tmp_path, with_data=False)
    plan = os.path.join(out, "PLAN.md")
    h = "ab" * 32
    open(plan, "w").write(f"Run-set hash: `{h}`\n")
    with pytest.raises(T.StudyRefused, match="not tracked"):
        T.guard(plan, h)
    commit_plan(tmp_path)
    with pytest.raises(T.StudyRefused, match="mismatch"):
        T.guard(plan, "cd" * 32)
    assert not os.path.exists(os.path.join(out, T.MARKER))
    open(plan, "a").write("edit\n")
    with pytest.raises(T.StudyRefused, match="uncommitted"):
        T.guard(plan, h)
    git(tmp_path, "checkout", "--", "reports")
    info = T.guard(plan, h)
    marker = os.path.join(out, T.MARKER)
    assert not info["forced"] and open(marker).read().startswith("RAN ")
    with pytest.raises(T.StudyRefused, match="already ran"):
        T.guard(plan, h)
    with pytest.raises(T.StudyRefused, match="already ran"):
        T.guard(plan, h, force=True, reason="  ")
    info = T.guard(plan, h, force=True, reason="fixed a typo")
    assert info["forced"] and open(marker).read().count("FORCED RERUN") == 1 and "fixed a typo" in open(marker).read()


def test_execute_run_refuses_before_running(tmp_path):
    data, out = make_repo(tmp_path)
    T.make_plan(data, out, CODE, SYN_COHORTS)
    plan = os.path.join(out, "PLAN.md")
    with pytest.raises(T.StudyRefused, match="not tracked"):
        T.execute_run(plan, **rebuild_args(data), workers=1)               # nothing committed yet
    commit_plan(tmp_path)
    with pytest.raises(T.StudyRefused, match="differs"):                   # code fingerprint changed
        T.execute_run(plan, data, lambda: {"fake/code": "9" * 40}, SYN_COHORTS)
    other = copy.deepcopy(SYN_COHORTS)
    other["PA"]["period"] = "temporal"
    with pytest.raises(T.StudyRefused, match="differs"):                   # a config changed
        T.execute_run(plan, data, lambda: CODE, other)
    assert not os.path.exists(os.path.join(out, T.MARKER)) and not os.path.exists(os.path.join(out, "results.json"))


# ---- window rule -------------------------------------------------------------------------------------------------
def test_complete_days_and_score_from_rule():
    t = pd.date_range("2024-01-01 05:00", periods=24 * 130, freq="h")     # starts mid-day
    df = pd.DataFrame({"Time": t})
    days = T.complete_days(df)
    assert days[0] == pd.Timestamp("2024-01-02")
    spec = {"score": "first_ready", "warmup_days": 120}
    assert T.score_from_of(spec, {"A": df}) == pd.Timestamp("2024-05-01")  # the day after the 120th complete day (2024-04-30)
    holes = df[df["Time"] != pd.Timestamp("2024-01-10 07:00")]             # an incomplete day does not count
    assert T.complete_days(holes).shape[0] == days.shape[0] - 1
    assert T.score_from_of(spec, {"A": holes}) == pd.Timestamp("2024-05-02")   # one incomplete day pushes the 120th complete day one day later
    assert T.score_from_of(spec, {"A": holes}) > T.score_from_of(spec, {"A": df})
    with pytest.raises(ValueError, match="fewer than 120"):
        T.score_from_of(spec, {"A": df.iloc[:24 * 100]})
    spec2 = {"score": "2024-05-03", "warmup_days": 120}
    assert T.score_from_of(spec2, {"A": df}) == pd.Timestamp("2024-05-03")
    with pytest.raises(ValueError, match="fewer than 120"):
        T.score_from_of({"score": "2024-03-01", "warmup_days": 120}, {"A": df})
    with pytest.raises(ValueError):
        T.score_from_of(spec, {"A": df.iloc[:10]})


# ---- full synthetic pipeline -------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def study(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("study")
    data, out = make_repo(tmp)
    h = T.make_plan(data, out, CODE, SYN_COHORTS)
    commit_plan(tmp)
    plan = os.path.join(out, "PLAN.md")
    doc = T.execute_run(plan, **rebuild_args(data), workers=1)
    return dict(tmp=tmp, data=data, out=out, plan=plan, hash=h, doc=doc)


def test_pipeline_runs_every_run_once(study):
    doc = study["doc"]
    assert doc["run_set_hash"] == study["hash"] and len(doc["results"]) == 6      # (2 + 2 + 2) runs
    assert all("error" not in r for r in doc["results"].values()), {k: v for k, v in doc["results"].items() if "error" in v}
    assert os.path.exists(os.path.join(study["out"], T.MARKER))
    on_disk = json.load(open(os.path.join(study["out"], "results.json")))
    assert on_disk["run_set_hash"] == study["hash"] and set(on_disk["results"]) == set(doc["results"])
    assert open(os.path.join(study["out"], "PLAN.md")).read().count(study["hash"]) == 1


def test_pipeline_windows_and_no_early_trades(study):
    res = study["doc"]["results"]
    a = res["PA:e0.000:x1.0"]
    assert a["score_from"].startswith("2024-04-30")                        # 2024-01-01 + 120 days
    assert a["first_bar"] == "2024-04-29 00:00:00"                         # one flat unscored pre-roll day
    n_days = 240
    assert a["last_bar"] == str(pd.Timestamp("2024-01-01") + pd.Timedelta(days=n_days) - pd.Timedelta(hours=1))
    b = res["PB:e0.000:x1.0"]
    assert b["score_from"].startswith("2024-06-01") and b["first_bar"] == "2024-05-31 00:00:00"
    assert a["first_scored_bar"] == a["score_from"] and b["first_scored_bar"] == b["score_from"]
    assert b["last_bar"] == "2024-08-14 23:00:00"                          # end_exclusive 2024-08-15 respected
    assert b["n_bars"] == 24 * ((pd.Timestamp("2024-08-15") - pd.Timestamp("2024-05-31")).days)
    for r in res.values():
        assert r["pre_score_trades"] == 0 and r["dup_rows"] == 0
        m = r["metrics"]
        assert m["max_book_gap"] <= 1e-9 and m["max_coin_gap"] <= 1e-9 and m["errors"] == 0
        assert m["years"] == pytest.approx((r["n_bars"] - 24) / 8760)
        assert sum(d["trades"] for d in r["per_symbol"].values()) == m["trade_count"]
        assert m["buy_and_hold_cagr"] is not None
    assert {k for k in res if k.startswith("SA:")} == {f"SA:BTCUSDT:e{e:.3f}:x{x:.1f}" for e in (0.0,) for x in (1.0, 1.5)}


def test_pipeline_cost_variants_differ_and_no_earn(study):
    r = study["doc"]["results"]
    m = {k: v["metrics"] for k, v in r.items()}
    assert m["PA:e0.000:x1.0"]["config_hash"] != m["PA:e0.000:x1.5"]["config_hash"]
    assert m["PA:e0.000:x1.5"]["total_net_cagr"] <= m["PA:e0.000:x1.0"]["total_net_cagr"]    # higher costs never help
    assert all(v["r_earn"] == 0.0 and v["earn_swept"] == 0.0 for v in m.values())             # Binance TH: no Earn anywhere
    assert all(v["cost_mult"] in (1.0, 1.5) for v in m.values())


def test_pipeline_verdict_is_consistent(study):
    vd = study["doc"]["verdicts"]
    assert set(vd["items"]) == {"PA", "PB", "SA:BTCUSDT"} and set(vd["decisive"]) == {"PA"}
    assert (vd["strategy"] == "GO") == (not vd["reasons"])
    assert vd["items"]["PA"]["go"] == vd["decisive"]["PA"]
    again = T.verdicts(study["doc"]["runset"], study["doc"]["results"])
    assert again == vd


def test_second_run_is_refused_and_force_needs_reason(study):
    with pytest.raises(T.StudyRefused, match="already ran"):
        T.execute_run(study["plan"], **rebuild_args(study["data"]), workers=1)
    with pytest.raises(T.StudyRefused, match="already ran"):
        T.execute_run(study["plan"], **rebuild_args(study["data"]), workers=1, force=True)
    doc = T.execute_run(study["plan"], **rebuild_args(study["data"]), workers=1, force=True, reason="test rerun")
    assert doc["guard"]["forced"] and "test rerun" in open(os.path.join(study["out"], T.MARKER)).read()


def test_data_file_change_is_an_error_not_a_silent_run(study, tmp_path):
    spec = study["doc"]["runset"]["runs"][0]
    d2 = tmp_path / "data2"
    shutil.copytree(study["data"], d2)
    with open(d2 / "BTCUSDT_syn.csv", "a") as fh:
        fh.write("\n")
    r = T.run_one(spec, str(d2), study["plan"])
    assert "error" in r and "SHA-256" in r["error"]
    assert "error" not in T.run_one(spec, study["data"], study["plan"])


def test_run_one_refuses_csv_without_approved_plan(study):
    spec = study["doc"]["runset"]["runs"][0]
    r = T.run_one(spec, study["data"], os.path.join(study["tmp"], "missing", "PLAN.md"))
    assert "CsvRefused" in r["error"]
    bad = dict(spec, config_hash="0" * 64)
    assert "config hash" in T.run_one(bad, study["data"], study["plan"])["error"]


def test_summary_files(study, tmp_path):
    txt = T.render_summary(study["doc"])
    for needle in ("Verdict", "PA", "PB", "SA:BTCUSDT", "Disclosure", "Metrics per run", "Trades per coin"):
        assert needle in txt
    assert T.main(["summarize", "--results", os.path.join(study["out"], "results.json")]) == 0
    assert "Verdict" in open(os.path.join(study["out"], "SUMMARY.md"), encoding="utf-8").read()


# ---- verdict logic on crafted results ---------------------------------------------------------------------------
def good(cost):
    return dict(cost_mult=cost, r_earn=0.0, config_hash="h", total_net_cagr=0.30, core_mdd=0.10, i_op_min=0.95, i_op_end=1.2,
                calmar_ratio=3.0, profit_factor=2.5, max_book_gap=1e-12, max_coin_gap=0.0, errors=0, trade_count=10)


def crafted():
    cohorts = {"P1": dict(T.COHORTS["P1"]), "P2": dict(T.COHORTS["P2"]), "S1": dict(T.COHORTS["S1"])}
    cohorts["S1"]["symbols"] = ("BTCUSDT",)
    rs = T.build_runset("x", CODE, cohorts, fake_sums(cohorts))
    res = {}
    for r in rs["runs"]:
        m = dict(good(r["cost_mult"]), r_earn=r["r_earn"])
        res[r["id"]] = {"id": r["id"], "metrics": m, "pre_score_trades": 0, "per_symbol": {}, "skips": {}}
    return rs, res


def test_verdict_go_and_each_no_go_path():
    rs, res = crafted()
    assert T.verdicts(rs, res)["strategy"] == "GO"
    r2 = copy.deepcopy(res)
    r2["P2:e0.000:x1.0"]["metrics"]["core_mdd"] = 0.21
    v = T.verdicts(rs, r2)
    assert v["strategy"] == "NO-GO" and v["decisive"] == {"P1": True, "P2": False} and any("g1_mdd" in x for x in v["reasons"])
    r3 = copy.deepcopy(res)
    r3["S1:BTCUSDT:e0.000:x1.0"]["metrics"]["core_mdd"] = 0.9                  # informational cohort failing does not decide
    assert T.verdicts(rs, r3)["strategy"] == "GO" and not T.verdicts(rs, r3)["items"]["S1:BTCUSDT"]["go"]
    r4 = copy.deepcopy(res)
    r4["S1:BTCUSDT:e0.000:x1.5"] = {"id": "S1:BTCUSDT:e0.000:x1.5", "error": "ValueError: boom"}
    assert T.verdicts(rs, r4)["strategy"] == "NO-GO"
    r5 = copy.deepcopy(res)
    del r5["P1:e0.000:x1.5"]
    v5 = T.verdicts(rs, r5)
    assert v5["strategy"] == "NO-GO" and v5["decisive"]["P1"] is False
    r6 = copy.deepcopy(res)
    r6["P1:e0.000:x1.0"]["pre_score_trades"] = 1
    assert T.verdicts(rs, r6)["strategy"] == "NO-GO"
    r7 = copy.deepcopy(res)
    r7["P2:e0.000:x1.5"]["metrics"]["max_book_gap"] = 2e-9                    # a diagnostic run still has to conserve
    assert T.verdicts(rs, r7)["strategy"] == "NO-GO"
    r8 = copy.deepcopy(res)
    r8["P1:e0.000:x1.0"]["metrics"]["errors"] = 1
    assert T.verdicts(rs, r8)["strategy"] == "NO-GO"


# ---- CLI -------------------------------------------------------------------------------------------------------
def test_cli_accepts_no_strategy_parameters(tmp_path):
    for flag in ("--r-earn", "--cost-mult", "--w-max", "--atr-mult", "--score-from"):
        with pytest.raises(SystemExit):
            T.main(["run", flag, "0.1"])
    with pytest.raises(SystemExit):
        T.main([])


def test_cli_run_refused_exit_code(tmp_path, capsys):
    assert T.main(["run", "--plan", str(tmp_path / "reports" / "trend-v1-study" / "PLAN.md"), "--data-dir", str(tmp_path)]) == 2
    assert "REFUSED" in capsys.readouterr().err


def test_score_from_resolves_when_its_midnight_bar_is_missing(tmp_path):
    """The 00:00 UTC bar of score_from is absent: scoring starts at the next existing bar, all 120 complete days precede it."""
    data = tmp_path / "data"
    data.mkdir()
    df = walk(11)
    sf = pd.Timestamp("2024-04-30")                                        # day after the 120th complete day (2024-04-29)
    df = df[df["Time"] != sf].reset_index(drop=True)
    p = data / "BTCUSDT_syn.csv"
    df.to_csv(p, index=False)
    (data / "SHA256SUMS.txt").write_text(f"{T.sha256_file(str(p))}  {p.name}\n")
    git(tmp_path, "init", "-q")
    out = tmp_path / "reports" / "trend-v1-study"
    out.mkdir(parents=True)
    cohorts = {"SA": SYN_COHORTS["SA"]}
    T.make_plan(str(data), str(out), CODE, cohorts)
    commit_plan(tmp_path)
    days = T.complete_days(df)
    assert T.score_from_of({"score": "first_ready", "warmup_days": 120}, {"BTCUSDT": df}) == sf
    assert int((days < sf).sum()) == 120 and days[119] == pd.Timestamp("2024-04-29")
    spec = T.build_runs(str(data), cohorts)[0]
    r = T.run_one(spec, str(data), str(out / "PLAN.md"))
    assert "error" not in r, r.get("error")
    assert r["score_from"] == "2024-04-30 00:00:00" and r["first_scored_bar"] == "2024-04-30 01:00:00"
    assert r["first_bar"] == "2024-04-29 00:00:00" and r["pre_score_trades"] == 0
    m = r["metrics"]
    assert m["years"] == pytest.approx((r["n_bars"] - 24) / 8760)          # scored span starts at the 01:00 bar
    assert m["max_book_gap"] <= 1e-9 and m["errors"] == 0
