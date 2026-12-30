"""channel_v1 R4: study tool offline checks (no real CSV): guard, run set, gates, pipeline smoke on synthetic data."""
import os
import numpy as np
import pandas as pd
import pytest
from grid_bot.strategy.channel_v1 import config as C
from grid_bot.tools import channel_v1_report as R


def test_csv_refused_without_plan(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("Time,Open,High,Low,Close,Volume\n")
    with pytest.raises(C.CsvRefused):
        C.load_hourly(str(p), None)
    with pytest.raises(C.CsvRefused):
        C.load_hourly(str(p), str(tmp_path / "PLAN.md"))


def test_build_runs_reads_no_csv_and_is_deterministic(tmp_path):
    sums = {}
    for co in R.COHORTS.values():
        for s in co["symbols"]:
            sums[co["files"][s].format(s=s)] = "ab" * 32
    a, b = R.build_runs(str(tmp_path), sums), R.build_runs(str(tmp_path), sums)
    assert a == b and len(a) == 12
    assert {r["mode"] for r in a} == set(C.MODES) and {r["cost_mult"] for r in a} == {1.0, 1.5}
    assert len({r["config_hash"] for r in a}) == 8        # P2 and P3 share configs


def good_unit(mode="1D_PURE", pf=2.0, mdd=0.05, iop=0.95, med=0.06, overlap=0):
    m = dict(profit_factor=pf, core_mdd=mdd, i_op_min=iop, max_book_gap=0.0, max_coin_gap=0.0, errors=0, calmar_ratio=2.0,
             total_net_cagr=0.10)
    t = dict(m, calmar_ratio=1.0, total_net_cagr=0.08)
    return {"channel": {"metrics": m, "median_win_gross_return": med, "pre_score_trades": 0},
            "combined": {"metrics": m, "overlap_bars": overlap}, "trend_baseline": {"metrics": t}}


def all_units(mode="1D_PURE", **kw):
    return {f"{c}:{mode}:x{x:.1f}": good_unit(mode, **kw) for c in R.COHORT_IDS for x in C.COST_MULTS}


C6_OK = {"pass": True}


def test_gates_all_pass_and_each_gate_can_fail():
    assert R.mode_gates(all_units(), "1D_PURE", C6_OK)["go"]
    assert not R.mode_gates(all_units(pf=1.0), "1D_PURE", C6_OK)["gates"]["C1"]
    assert not R.mode_gates(all_units(mdd=0.13), "1D_PURE", C6_OK)["gates"]["C2"]
    assert not R.mode_gates(all_units(iop=0.87), "1D_PURE", C6_OK)["gates"]["C2"]
    assert not R.mode_gates(all_units(med=0.03), "1D_PURE", C6_OK)["gates"]["C3"]
    assert not R.mode_gates(all_units(overlap=1), "1D_PURE", C6_OK)["gates"]["C5"]
    assert not R.mode_gates(all_units(), "1D_PURE", {"pass": False})["go"]


def test_c3_threshold_is_three_and_a_half_percent():
    assert R.G["C3_MEDIAN_WIN"] == 0.035
    assert R.mode_gates(all_units(med=0.036), "1D_PURE", C6_OK)["gates"]["C3"]


def test_c4_needs_calmar_or_cagr_uplift_and_mdd_cap():
    u = all_units()
    for v in u.values():
        v["combined"]["metrics"] = dict(v["combined"]["metrics"], calmar_ratio=0.5, total_net_cagr=0.085)
    assert not R.mode_gates(u, "1D_PURE", C6_OK)["gates"]["C4"]          # calmar worse, uplift 0.5 pt
    for v in u.values():
        v["combined"]["metrics"]["total_net_cagr"] = 0.095
    assert R.mode_gates(u, "1D_PURE", C6_OK)["gates"]["C4"]              # uplift 1.5 pt
    for v in u.values():
        v["combined"]["metrics"]["core_mdd"] = 0.21
    assert not R.mode_gates(u, "1D_PURE", C6_OK)["gates"]["C4"]


def test_missing_results_fail_closed():
    assert not R.mode_gates({}, "1D_PURE", C6_OK)["go"]
    u = all_units()
    u["P2:1D_PURE:x1.5"] = {"id": "x", "error": "boom"}
    assert not R.mode_gates(u, "1D_PURE", C6_OK)["go"]


def test_verdict_prefers_1d_pure(monkeypatch):
    monkeypatch.setattr(R, "c6", lambda log: C6_OK)
    res = {**all_units("1D_PURE"), **all_units("HYBRID_1D_4H")}
    assert R.verdicts(res, None)["chosen_mode"] == "1D_PURE"
    res = {**all_units("1D_PURE", pf=1.0), **all_units("HYBRID_1D_4H")}
    assert R.verdicts(res, None)["chosen_mode"] == "HYBRID_1D_4H"
    res = {**all_units("1D_PURE", pf=1.0), **all_units("HYBRID_1D_4H", pf=1.0)}
    assert R.verdicts(res, None)["strategy"] == "NO-GO"


def test_c6_parses_pytest_log(tmp_path, monkeypatch):
    log = tmp_path / "t.log"
    log.write_text("300 passed, 2 warnings in 80s\n")
    r = R.c6(str(log))
    assert r["detail"]["passed"] == 300 and r["tests_ok"]
    log.write_text("1 failed, 299 passed in 80s\n")
    assert not R.c6(str(log))["tests_ok"]


def synth(n_days, seed):
    rng = np.random.default_rng(seed)
    n = n_days * 24
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.006, n)) + 0.0003 * np.arange(n) ** 0.8 / 10)
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"Time": pd.date_range("2020-01-01", periods=n, freq="h"), "Open": o,
                         "High": np.maximum(o, c) * 1.003, "Low": np.minimum(o, c) * 0.997, "Close": c, "Volume": 1.0})


@pytest.mark.parametrize("mode", C.MODES)
def test_pipeline_smoke_on_synthetic_data(monkeypatch, mode):
    syms = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
    frames = {s: synth(420, i) for i, s in enumerate(syms)}
    monkeypatch.setattr(R, "sha256_file", lambda p: "00")
    monkeypatch.setattr(C, "load_hourly", lambda path, plan=None: frames[os.path.basename(path)[:-4]].copy())
    cfg = C.ChannelV1Config(symbols=syms, mode=mode)
    from grid_bot.strategy.trend_v1 import config as TC
    spec = {"id": f"T:{mode}:x1.0", "symbols": list(syms), "mode": mode, "cost_mult": 1.0, "period": "temporal",
            "files": {s: {"file": f"{s}.csv", "sha256": "00"} for s in syms}, "end_exclusive": None, "score": "first_ready",
            "warmup_days": 120, "config_hash": C.ChannelV1Config(symbols=syms, mode=mode, period="temporal").hash(),
            "trend_baseline_hash": TC.TrendV1Config(mode="portfolio", symbols=syms, period="temporal").hash()}
    out = R.run_one(spec, "dummy", "dummy")
    assert "error" not in out, out
    assert out["combined"]["overlap_bars"] == 0 and out["channel"]["pre_score_trades"] == 0
    for k in ("channel", "combined"):
        m = out[k]["metrics"]
        assert m["max_book_gap"] <= 1e-9 and m["max_coin_gap"] <= 1e-9 and m["errors"] == 0
