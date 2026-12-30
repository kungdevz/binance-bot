"""Trend v2 M3: zero pre-score fills (trade_from), run set, PLAN guard, one-shot run and verdicts. Synthetic data only."""
import json
import os
import subprocess

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.trend_v2 import config as C
from grid_bot.strategy.trend_v2.session import run_session
from grid_bot.tools import trend_v2_report as T
from tests.test_trend_v2_r02 import R, conserved, fake_table, flat_frame, random_frame, trades, ts, week

FAKE_SUMS = {name.format(s=s): "ab" * 32 for name in (T.HOLD, T.CALIB, T.XS) for s in C.UNIVERSE}


# ---------------- trade_from ----------------
def test_trade_from_sunday_signal_fills_at_monday_score_from():
    a = flat_frame()
    tabs = {"BTCUSDT": fake_table(a, lambda d: 2.0)}
    res = run_session({"BTCUSDT": a}, C.TrendV2Config(symbols=("BTCUSDT",)), tabs, trade_from=ts("2024-01-08 00:00"))
    conserved(res)
    assert trades(res).iloc[0]["ts"] == ts("2024-01-08 00:00")           # the Jan 7 23:00 signal fills at score_from
    res2 = run_session({"BTCUSDT": a}, C.TrendV2Config(symbols=("BTCUSDT",)), tabs, trade_from=ts("2024-01-15 00:00"))
    assert trades(res2).iloc[0]["ts"] == ts("2024-01-15 00:00")          # Jan 14 signal; the Jan 7 signal is not carried


def test_trade_from_midweek_drops_stale_signal():
    a = flat_frame()
    tabs = {"BTCUSDT": fake_table(a, lambda d: 2.0)}
    res = run_session({"BTCUSDT": a}, C.TrendV2Config(symbols=("BTCUSDT",)), tabs, trade_from=ts("2024-01-10 00:00"))
    conserved(res)
    assert trades(res).iloc[0]["ts"] == ts("2024-01-15 00:00")           # nothing fills Jan 8 to Jan 14
    assert (res.telemetry.loc[:ts("2024-01-14 23:00"), "e_total"] == C.CAPITAL).all()      # flat in USDT at C_0


def test_trade_from_none_unchanged_and_no_early_fill():
    a = flat_frame()
    tabs = {"BTCUSDT": fake_table(a, lambda d: 2.0)}
    base = run_session({"BTCUSDT": a}, C.TrendV2Config(symbols=("BTCUSDT",)), tabs)
    assert trades(base).iloc[0]["ts"] == ts("2024-01-08 00:00")
    late = run_session({"BTCUSDT": a}, C.TrendV2Config(symbols=("BTCUSDT",)), tabs, trade_from=ts("2024-01-09 00:00"))
    assert all(t["ts"] >= ts("2024-01-09") for t in late.trades)


def test_trade_from_real_indicators_zero_early_fills():
    fr = {"BTCUSDT": random_frame(230, 21), "ETHUSDT": random_frame(230, 22)}
    sf = ts("2023-09-01") + pd.Timedelta(days=100)
    res = run_session(fr, C.TrendV2Config(symbols=("BTCUSDT", "ETHUSDT")), None, trade_from=sf)
    conserved(res)
    assert len(res.trades) > 0 and min(t["ts"] for t in res.trades) >= sf


# ---------------- score_from_of ----------------
def spec(score="first_warm", n=100):
    return {"score": score, "warmup_days": n}


def test_score_from_first_warm_is_day_after_100th_complete_day():
    a = flat_frame(days=120)
    assert T.score_from_of(spec(), {"BTCUSDT": a}) == ts("2024-04-10")           # day 100 = Apr 9 (Jan 1 + 99 days), score Apr 10
    b = flat_frame(days=120, drop=["2024-01-05 03:00"])                           # one incomplete day does not count
    assert T.score_from_of(spec(), {"BTCUSDT": b}) == ts("2024-04-11")


def test_score_from_uses_earliest_listed_coin():
    early, late = flat_frame(days=120), flat_frame(start="2024-02-01", days=120)
    assert T.score_from_of(spec(), {"B": late, "A": early}) == ts("2024-04-10")


def test_score_from_iso_and_errors():
    a = flat_frame(days=150)
    assert T.score_from_of(spec("2024-04-15"), {"A": a}) == ts("2024-04-15")
    with pytest.raises(ValueError):
        T.score_from_of(spec("2024-04-05"), {"A": a})            # only 95 complete days before
    with pytest.raises(ValueError):
        T.score_from_of(spec(), {"A": flat_frame(days=50)})


# ---------------- run set ----------------
def test_runset_shape_and_ids():
    runs = T.build_runs("unused", sums=FAKE_SUMS)
    assert len(runs) == 10 and [r["id"] for r in runs][:4] == ["U1:x1.0", "U1:x1.5", "C1:x1.0", "C1:x1.5"]
    assert {r["cohort"] for r in runs if r["decisive"]} == {"U1", "C1", "C2"}
    assert all(r["r_earn"] == 0.0 and r["capital"] == 10_000.0 and r["warmup_days"] == 100 for r in runs)
    by = {r["id"]: r for r in runs}
    assert by["U1:x1.0"]["symbols"] == ["XRPUSDT", "LINKUSDT", "UNIUSDT", "AVAXUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT"]
    assert by["U1:x1.0"]["files"]["SUIUSDT"]["file"] == "SUIUSDT_1h_harv_xs.csv" and by["U1:x1.0"]["period"] == "standard"
    assert by["C1:x1.0"]["period"] == "temporal" and by["C1:x1.0"]["files"]["BNBUSDT"]["file"] == "BNBUSDT_1h_pyr_holdout.csv"
    assert by["C1:x1.0"]["filters"]["BNBUSDT"]["tick"] == pytest.approx(0.0001) and by["C1:x1.0"]["end_exclusive"] is None
    assert [by["C2:x1.0"]["files"][s]["file"] for s in by["C2:x1.0"]["symbols"]] == [
        "BTCUSDT_1h_pyr_calib.csv", "ETHUSDT_1h_pyr_calib.csv", "BNBUSDT_1h_pyr_calib.csv", "SOLUSDT_1h_harv_xs.csv"]
    assert by["C2:x1.0"]["end_exclusive"] == "2026-12-22" and len(by["A1:x1.0"]["symbols"]) == 11
    assert by["F1:x1.0"]["score"] == "2025-12-22" and by["A1:x1.0"]["score"] == "first_warm"
    assert by["U1:x1.5"]["cost_mult"] == 1.5 and by["U1:x1.0"]["config_hash"] != by["U1:x1.5"]["config_hash"]
    assert [r["decisive"] for r in runs if r["cohort"] in ("A1", "F1")] == [False] * 4


def test_runset_hash_deterministic_and_sensitive():
    code = {"p": "1"}
    a = T.runset_hash(T.build_runset("x", code, sums=FAKE_SUMS))
    assert a == T.runset_hash(T.build_runset("x", code, sums=FAKE_SUMS))
    assert a != T.runset_hash(T.build_runset("x", {"p": "2"}, sums=FAKE_SUMS))
    bad = dict(FAKE_SUMS, **{"XRPUSDT_1h_harv_xs.csv": "cd" * 32})
    assert a != T.runset_hash(T.build_runset("x", code, sums=bad))
    with pytest.raises(T.StudyRefused):
        T.build_runs("x", sums={})


def test_plan_reads_no_price_csv(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    (d / "SHA256SUMS.txt").write_text("".join(f"{h}  {n}\n" for n, h in FAKE_SUMS.items()))
    out = tmp_path / "out"
    h = T.make_plan(str(d), str(out), {"p": "1"})                 # no CSV exists in the data dir: any CSV read would fail
    plan = (out / "PLAN.md").read_text(encoding="utf-8")
    assert h in plan and "Run-set hash" in plan and len(json.loads((out / "runs.json").read_text())["runs"]) == 10
    for needle in ("zero prior exposure", "regime_v3", "trend_v1", "Zero parameter sweeps", "00:00:05 UTC", "r_earn", "U1", "F1", "2025-12-22"):
        assert needle in plan
    assert T.plan_hash(str(out / "PLAN.md")) == h


# ---------------- guard / one-shot ----------------
def git(repo, *a):
    return subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, check=True).stdout


def make_study(tmp_path):
    """Tiny git repo with two synthetic coins, a 1-cohort run set, committed PLAN and runs.json."""
    repo = tmp_path / "repo"
    data = repo / "data"
    data.mkdir(parents=True)
    git(repo, "init")
    git(repo, "config", "user.email", "t@t")
    git(repo, "config", "user.name", "t")
    syms = ("BTCUSDT", "ETHUSDT")
    for i, s in enumerate(syms):
        random_frame(230, 31 + i).to_csv(data / f"{s}_t.csv", index=False)
    sums = {f"{s}_t.csv": T.sha256_file(str(data / f"{s}_t.csv")) for s in syms}
    (data / "SHA256SUMS.txt").write_text("".join(f"{h}  {n}\n" for n, h in sums.items()))
    cohorts = {"T1": dict(symbols=syms, files={s: "{s}_t.csv" for s in syms}, period="standard", end=None, score="first_warm",
                          decisive=True, title="t")}
    out = repo / "reports" / "trend-v2-study"
    code = {"p": "1"}
    h = T.make_plan(str(data), str(out), code, cohorts)
    git(repo, "add", "reports")
    git(repo, "commit", "-m", "plan")
    return repo, data, out, cohorts, code, h


def test_run_refused_before_plan_committed(tmp_path):
    repo, data, out, cohorts, code, h = make_study(tmp_path)
    plan = out / "PLAN.md"
    plan.write_text(plan.read_text() + "\nedit\n")                                      # dirty
    with pytest.raises(T.StudyRefused):
        T.execute_run(str(plan), str(data), lambda: code, cohorts)
    git(repo, "checkout", "--", "reports")
    git(repo, "rm", "-q", "--cached", "reports/trend-v2-study/PLAN.md")                  # untracked
    with pytest.raises(T.StudyRefused):
        T.execute_run(str(plan), str(data), lambda: code, cohorts)
    assert not (out / T.MARKER).exists()


def test_csv_never_opened_without_plan(tmp_path):
    repo, data, out, cohorts, code, h = make_study(tmp_path)
    spec_ = json.loads((out / "runs.json").read_text())["runs"][0]
    git(repo, "rm", "-q", "--cached", "reports/trend-v2-study/PLAN.md")
    r = T.run_one(spec_, str(data), str(out / "PLAN.md"))
    assert "CsvRefused" in r["error"]


def test_full_study_once_then_refused(tmp_path):
    repo, data, out, cohorts, code, h = make_study(tmp_path)
    plan = str(out / "PLAN.md")
    doc = T.execute_run(plan, str(data), lambda: code, cohorts)
    assert (out / T.MARKER).read_text().startswith("RAN ") and set(doc["results"]) == {"T1:x1.0", "T1:x1.5"}
    for r in doc["results"].values():
        assert "error" not in r, r
        assert r["pre_score_fills"] == 0 and r["metrics"]["max_book_gap"] <= 1e-9 and r["metrics"]["n_errors"] == 0
        assert pd.Timestamp(r["first_scored_bar"]) >= pd.Timestamp(r["score_from"])
        assert pd.Timestamp(r["score_from"]) == pd.Timestamp("2023-09-01") + pd.Timedelta(days=100)
    assert doc["results"]["T1:x1.0"]["metrics"]["total_net_cagr"] >= doc["results"]["T1:x1.5"]["metrics"]["total_net_cagr"]
    with pytest.raises(T.StudyRefused):
        T.execute_run(plan, str(data), lambda: code, cohorts)                      # marker blocks a second run
    with pytest.raises(T.StudyRefused):
        T.execute_run(plan, str(data), lambda: code, cohorts, force=True)          # force needs a reason
    d2 = T.execute_run(plan, str(data), lambda: code, cohorts, force=True, reason="test rerun")
    assert d2["guard"]["forced"] and "FORCED RERUN" in (out / T.MARKER).read_text()
    (out / "results.json").write_text(json.dumps(doc, default=T._plain))
    txt = T.render_summary(json.loads((out / "results.json").read_text()))
    assert "Verdict" in txt and "T1:x1.0" in txt


def test_run_refused_when_code_or_data_changed(tmp_path):
    repo, data, out, cohorts, code, h = make_study(tmp_path)
    with pytest.raises(T.StudyRefused):
        T.execute_run(str(out / "PLAN.md"), str(data), lambda: {"p": "2"}, cohorts)       # code fingerprint differs
    assert not (out / T.MARKER).exists()


def test_data_hash_mismatch_is_recorded_error(tmp_path):
    repo, data, out, cohorts, code, h = make_study(tmp_path)
    spec_ = json.loads((out / "runs.json").read_text())["runs"][0]
    with open(data / "BTCUSDT_t.csv", "a") as fh:
        fh.write("\n")
    r = T.run_one(spec_, str(data), str(out / "PLAN.md"))
    assert "SHA-256 differs" in r["error"]


def test_plan_without_hash_line_refused(tmp_path):
    p = tmp_path / "PLAN.md"
    p.write_text("no hash here")
    with pytest.raises(T.StudyRefused):
        T.plan_hash(str(p))


# ---------------- verdicts ----------------
def results_for(bad=()):
    runs = T.build_runs("x", sums=FAKE_SUMS)
    res = {}
    for r in runs:
        kw = dict(core_mdd=0.3) if r["cohort"] in bad else {}
        m = R(**kw)
        m.update(n_errors=0)
        res[r["id"]] = {"id": r["id"], "metrics": m, "pre_score_fills": 0}
    return {"runs": runs}, res


def test_verdict_go_and_counts():
    rs, res = results_for()
    v = T.verdicts(rs, res)
    assert v["strategy"] == "GO" and v["decisive_passed"] == "3/3" and v["reasons"] == []
    assert all(v["items"][c]["pass"] for c in ("U1", "C1", "C2", "A1", "F1"))


@pytest.mark.parametrize("bad,n", [(("U1",), "2/3"), (("C1",), "2/3"), (("C2",), "2/3"), (("U1", "C1", "C2"), "0/3")])
def test_verdict_nogo_when_a_decisive_cohort_fails(bad, n):
    rs, res = results_for(bad)
    v = T.verdicts(rs, res)
    assert v["strategy"] == "NO-GO" and v["decisive_passed"] == n and any("failed gates G1" in r for r in v["reasons"])


def test_informational_cohorts_do_not_decide():
    rs, res = results_for(("A1", "F1"))
    v = T.verdicts(rs, res)
    assert v["strategy"] == "GO" and not v["items"]["A1"]["pass"] and v["decisive_passed"] == "3/3"


def test_verdict_nogo_on_error_missing_gap_or_early_fill():
    rs, res = results_for()
    res["A1:x1.0"] = {"id": "A1:x1.0", "error": "ValueError: boom"}
    assert T.verdicts(rs, res)["strategy"] == "NO-GO"
    rs, res = results_for()
    del res["C1:x1.5"]
    v = T.verdicts(rs, res)
    assert v["strategy"] == "NO-GO" and v["items"]["C1"] is None
    rs, res = results_for()
    res["F1:x1.0"]["pre_score_fills"] = 2
    assert "2 fills before score_from" in " ".join(T.verdicts(rs, res)["reasons"])
    rs, res = results_for()
    res["U1:x1.0"]["metrics"]["max_book_gap"] = 1e-6
    assert T.verdicts(rs, res)["strategy"] == "NO-GO"


def test_cli_plan_and_run_refuse_without_hash(tmp_path, capsys):
    assert T.main(["run", "--plan", str(tmp_path / "missing" / "PLAN.md"), "--data-dir", str(tmp_path)]) == 2
