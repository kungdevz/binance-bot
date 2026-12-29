"""Regime v3.0 R5: hold-out tool (`grid_bot/tools/regime_v3_report.py`): filters, run set and hash, guard, warm-up, truncation, rollup,
cash-flow audit, summary. Synthetic data only: a tiny cohort set replaces the real one; no market CSV is read.
"""
import copy
import json
import math
import os
import subprocess

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.regime_v3 import config as C
from grid_bot.strategy.regime_v3.config import RegimeV3Config
from grid_bot.tools import pyramid_guard as G
from grid_bot.tools import regime_v3_report as R
from tests.test_regime_v3_r01 import hourly_from_daily, noise_closes

SNAP = json.load(open(R.PERP_FILTERS_PATH, encoding="utf-8"))
START = pd.Timestamp("2020-01-06")                         # Monday
FAKE_CODE = {p: "0" * 40 for p in R.CODE_PATHS}


# ---- fixtures --------------------------------------------------------------------------------------------------------------
def tiny_cohorts(span_start=None):
    return {
        "c1": dict(label="tiny c1", symbols=("BTCUSDT", "ETHUSDT"), spot="{s}_1h_pyr_holdout.csv", span_start=span_start, end="2020-09-01",
                   alpha=False, period="temporal", rollup=True, decision=True),
        "c2": dict(label="tiny c2", symbols=("BTCUSDT", "ETHUSDT"), spot="{s}_1h_pyr_calib.csv", span_start=None, end="2020-09-01",
                   alpha=True, period="current", rollup=True, decision=True),
        "c3": dict(label="tiny c3", symbols=("SOLUSDT",), spot="{s}_1h_harv_xs.csv", span_start=None, end="2020-09-01",
                   alpha=False, period="current", rollup=False, decision=True),
        "d5": dict(label="tiny d5", symbols=("BTCUSDT",), spot="{s}_1h_pyr_calib.csv", span_start=None, end="2020-09-01",
                   alpha=True, period="current", rollup=True, decision=False)}


def write_spot(path, days=230, seed=0, extra_days=0):
    n = days + extra_days
    closes = noise_closes(n, base=100.0, amp=1.0, seed=seed + 1)
    df = hourly_from_daily(closes, start=START, seed=seed)
    df.to_csv(path, index=False)
    return df


def write_perp(dirpath, sym, df):
    p = df[["Time", "Open", "High", "Low", "Close", "Volume"]].copy()
    p.to_csv(os.path.join(dirpath, f"{sym}_PERP_1h_1857d.csv"), index=False)
    f = pd.DataFrame({"Time": ((pd.DatetimeIndex(df["Time"][::8]) - pd.Timestamp("1970-01-01")) // pd.Timedelta(milliseconds=1)), "Rate": 0.0001, "Estimated": False})
    f.to_csv(os.path.join(dirpath, f"{sym}_FUNDING_1857d.csv"), index=False)


@pytest.fixture()
def data_dir(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    for k, sym in enumerate(("BTCUSDT", "ETHUSDT", "SOLUSDT")):
        df = write_spot(d / f"{sym}_1h_pyr_holdout.csv", seed=k)
        df.to_csv(d / f"{sym}_1h_pyr_calib.csv", index=False)
        df.to_csv(d / f"{sym}_1h_harv_xs.csv", index=False)
        write_perp(str(d), sym, df)
    return str(d)


@pytest.fixture()
def tiny(monkeypatch):
    monkeypatch.setattr(R, "COHORTS", tiny_cohorts())
    monkeypatch.setattr(R, "COHORT_RULES", {k: "x" for k in tiny_cohorts()})


# ---- filters ---------------------------------------------------------------------------------------------------------------
def fake_info():
    def sym(name, step, mstep, tick, notional, ctype="PERPETUAL"):
        return {"symbol": name, "status": "TRADING", "contractType": ctype, "filters": [
            {"filterType": "PRICE_FILTER", "tickSize": str(tick)}, {"filterType": "LOT_SIZE", "stepSize": str(step), "minQty": str(step)},
            {"filterType": "MARKET_LOT_SIZE", "stepSize": str(mstep), "minQty": str(mstep)},
            {"filterType": "MIN_NOTIONAL", "notional": str(notional)}]}
    return {"symbols": [sym("BTCUSDT", 0.001, 0.002, 0.1, 100), sym("ETHUSDT", 0.001, 0.001, 0.01, 20), sym("BNBUSDT", 0.01, 0.01, 0.01, 5),
                        sym("BTCUSDT", 1, 1, 1, 1, ctype="CURRENT_QUARTER"), sym("DOGEUSDT", 1, 1, 0.1, 5)]}


def test_parse_perp_info_keeps_only_perpetuals_of_the_three_symbols():
    out = R.parse_perp_info(fake_info())
    assert sorted(out) == ["BNBUSDT", "BTCUSDT", "ETHUSDT"]
    assert out["BTCUSDT"] == {"tickSize": 0.1, "stepSize": 0.001, "minQty": 0.001, "marketStepSize": 0.002, "marketMinQty": 0.002,
                              "minNotional": 100.0, "status": "TRADING", "contractType": "PERPETUAL"}


def test_parse_perp_info_refuses_missing_symbol_or_filter():
    info = fake_info()
    info["symbols"] = [s for s in info["symbols"] if s["symbol"] != "BNBUSDT"]
    with pytest.raises(ValueError, match="lacks"):
        R.parse_perp_info(info)
    info = fake_info()
    info["symbols"][0]["filters"] = [f for f in info["symbols"][0]["filters"] if f["filterType"] != "MARKET_LOT_SIZE"]
    with pytest.raises(ValueError, match="missing"):
        R.parse_perp_info(info)


def test_cmd_filters_writes_snapshot(tmp_path):
    raw, out = tmp_path / "raw.json", tmp_path / "pf.json"
    raw.write_text(json.dumps(fake_info()))
    assert R.main(["filters", "--raw", str(raw), "--out", str(out)]) == 0
    snap = json.loads(out.read_text())
    assert set(snap) == {"source", "fetched_utc", "symbols"} and snap["source"].startswith("https://fapi.binance.com")
    assert "\r" not in out.read_text()


def test_committed_snapshot_has_the_three_perps_and_all_fields():
    assert SNAP["source"] == R.EXCHANGE_INFO_URL and SNAP["fetched_utc"]
    for s in R.PERP_SYMBOLS:
        f = SNAP["symbols"][s]
        assert f["contractType"] == "PERPETUAL" and f["status"] == "TRADING"
        for k in ("tickSize", "stepSize", "minQty", "marketStepSize", "marketMinQty", "minNotional"):
            assert f[k] > 0


def test_perp_filter_values_market_vs_lot():
    snap = {"symbols": {"BTCUSDT": {"stepSize": 0.001, "minQty": 0.001, "marketStepSize": 0.002, "marketMinQty": 0.004, "minNotional": 100.0}}}
    assert R.perp_filter_values(snap, "BTCUSDT", "market") == {"step": 0.002, "min_qty": 0.004, "min_notional": 100.0, "lot": "market"}
    assert R.perp_filter_values(snap, "BTCUSDT", "lot") == {"step": 0.001, "min_qty": 0.001, "min_notional": 100.0, "lot": "lot"}
    with pytest.raises(ValueError):
        R.perp_filter_values(snap, "BTCUSDT", "other")


# ---- run set and hash ------------------------------------------------------------------------------------------------------
def fake_sha(path):
    return "sha:" + os.path.basename(path)


def real_runs(lot="market"):
    return R.build_runs("data", SNAP, lot, sha=fake_sha)


def test_run_set_size_ids_and_cohort_flags():
    runs = real_runs()
    assert len(runs) == 17 * 4 and len({r["id"] for r in runs}) == 68
    by = {c: [r for r in runs if r["cohort"] == c] for c in ("c1", "c2", "c3", "d5")}
    assert [len(by[c]) for c in ("c1", "c2", "c3", "d5")] == [12, 12, 32, 12]
    assert all(not r["alpha_enabled"] and r["period"] == "temporal" and r["perp_file"] is None and r["perp_filters"] is None for r in by["c1"])
    assert all(r["spot_file"].endswith("_pyr_holdout.csv") for r in by["c1"])
    assert all(r["alpha_enabled"] and r["period"] == "current" and r["perp_file"].endswith("_PERP_1h_1857d.csv") for r in by["c2"] + by["d5"])
    assert all(r["spot_file"].endswith("_pyr_calib.csv") for r in by["c2"] + by["d5"])
    assert all(not r["alpha_enabled"] and r["spot_file"].endswith("_harv_xs.csv") for r in by["c3"])
    assert {r["symbol"] for r in by["c3"]} == set(R.TIER_B)
    assert {(r["r_earn"], r["cost_mult"]) for r in runs} == {(0.035, 1.0), (0.035, 1.5), (0.0, 1.0), (0.0, 1.5)}
    assert [(r["span_start"], r["end_exclusive"]) for r in by["c2"][:1]] == [("2025-12-22", "2026-12-22")]
    assert [(r["span_start"], r["end_exclusive"]) for r in by["d5"][:1]] == [("2021-11-22", "2025-12-15")]
    assert all(r["end_exclusive"] <= "2026-12-22" and r["warmup_days"] == 120 for r in runs)


def test_config_hash_and_filters_per_run():
    for r in real_runs():
        cfg = RegimeV3Config(r["symbol"], r["capital"], r["r_earn"], r["cost_mult"], r["alpha_enabled"], r["period"])
        assert r["config_hash"] == cfg.hash()
    bnb = next(r for r in real_runs() if r["id"] == "c1:BNBUSDT:e0.035:x1.0")
    assert bnb["spot_filters"]["tick"] == 0.0001                                   # D6 history override
    assert next(r for r in real_runs() if r["id"] == "c2:BNBUSDT:e0.035:x1.0")["spot_filters"]["tick"] == F.get("BNBUSDT").tick
    assert real_runs("market")[0]["perp_filters"] is None and real_runs()[12]["perp_filters"]["lot"] == "market"


def test_runset_hash_is_stable_and_sensitive():
    mk = lambda lot="market", code=FAKE_CODE, sha=fake_sha: R.build_runset("data", SNAP, lot, code, sha=sha)  # noqa: E731
    h = R.runset_hash(mk())
    assert h == R.runset_hash(mk()) and len(h) == 64
    assert h != R.runset_hash(mk(code={**FAKE_CODE, R.CODE_PATHS[0]: "1" * 40}))
    assert h != R.runset_hash(mk(sha=lambda p: "other"))
    snap2 = copy.deepcopy(SNAP)
    snap2["symbols"]["BTCUSDT"]["minNotional"] += 1
    assert h != R.runset_hash(R.build_runset("data", snap2, "market", FAKE_CODE, sha=fake_sha))


def test_plan_renders_hash_line_that_the_guard_parses(tmp_path):
    rs = R.build_runset("data", SNAP, "market", FAKE_CODE, sha=fake_sha)
    h = R.runset_hash(rs)
    p = tmp_path / "PLAN.md"
    text = R.render_plan(rs, h)
    p.write_text(text, encoding="utf-8")
    assert G.plan_hash(str(p)) == h
    for r in rs["runs"]:
        assert r["config_hash"] in text and r["spot_sha256"] in text
    for needle in ("Core total equity MDD <= 25.0%", "672", "1.5x", "Disclosures", "survivor", "MARKET_LOT_SIZE", "120 days"):
        assert needle in text


# ---- warm-up, truncation, one run ------------------------------------------------------------------------------------------
def spec_for(data_dir, cohort="c1", sym="BTCUSDT", r_earn=0.035, cost=1.0, span_start=None, end="2020-09-01", sha=True):
    co = tiny_cohorts(span_start)[cohort]
    old = R.COHORTS
    try:
        R.COHORTS = {cohort: {**co, "span_start": span_start, "end": end, "symbols": (sym,)}}
        runs = R.build_runs(data_dir, SNAP, "market", sha=R.sha256_file if sha else fake_sha)
    finally:
        R.COHORTS = old
    return next(r for r in runs if r["r_earn"] == r_earn and r["cost_mult"] == cost)


PLAN_FILE = "PLAN.md"


@pytest.fixture()
def plan_file(tmp_path):
    p = tmp_path / PLAN_FILE
    p.write_text("x")
    return str(p)


def test_first_ready_bar_starts_scoring_without_span(data_dir, plan_file):
    r = R.run_one(spec_for(data_dir), data_dir, plan_file)
    assert "error" not in r, r
    m = r["metrics"]
    first_ready = pd.Timestamp(m["score_from"])
    assert first_ready > START + pd.Timedelta(days=118) and first_ready.hour == 0                  # after the 120-day warm-up
    assert m["history_from"] == str(START)


def test_span_start_warmup_clamped_and_max_rule(data_dir, plan_file):
    # span starts 200 days in: 120 days of warm-up exist, scoring starts at the span start
    span = START + pd.Timedelta(days=200)
    m = R.run_one(spec_for(data_dir, span_start=str(span.date())), data_dir, plan_file)["metrics"]
    assert pd.Timestamp(m["score_from"]) == span
    assert pd.Timestamp(m["history_from"]) == span - pd.Timedelta(days=120)
    # span starts 20 days in: history is clamped to the file start and scoring waits for the first ready bar
    early = START + pd.Timedelta(days=20)
    m2 = R.run_one(spec_for(data_dir, span_start=str(early.date())), data_dir, plan_file)["metrics"]
    assert pd.Timestamp(m2["history_from"]) == START
    assert pd.Timestamp(m2["score_from"]) > early + pd.Timedelta(days=90)


def test_rows_at_or_after_end_are_never_seen(tmp_path, plan_file):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    full = write_spot(b / "BTCUSDT_1h_pyr_holdout.csv", days=240, seed=3)
    full.iloc[: 200 * 24].to_csv(a / "BTCUSDT_1h_pyr_holdout.csv", index=False)
    end = str((START + pd.Timedelta(days=200)).date())
    sa, sb = (spec_for(str(d), end=end) for d in (a, b))
    ra, rb = (R.run_one(s, str(d), plan_file, keep_tel=True) for s, d in ((sa, a), (sb, b)))
    assert "error" not in ra and "error" not in rb
    assert ra["metrics"]["score_to"] == rb["metrics"]["score_to"] == str(pd.Timestamp(end) - pd.Timedelta(hours=1))
    pd.testing.assert_frame_equal(ra["tel"].reset_index(drop=True), rb["tel"].reset_index(drop=True))
    assert ra["metrics"]["wallet_end"] == rb["metrics"]["wallet_end"]

def test_run_is_deterministic_and_audit_passes(data_dir, plan_file):
    s = spec_for(data_dir)
    r1, r2 = R.run_one(s, data_dir, plan_file), R.run_one(s, data_dir, plan_file)
    assert json.dumps(r1["metrics"], sort_keys=True) == json.dumps(r2["metrics"], sort_keys=True)   # NaN-safe
    m = r1["metrics"]
    assert m["audit_ok"] and m["max_book_gap"] <= R.TOL_GAP and m["max_coin_gap"] <= R.TOL_GAP and m["recon_gap"] <= R.TOL_RECON
    assert abs(sum(m["state_share"].values()) - 1.0) < 1e-12 and set(m["state_share"]) == set(R.STATES)
    for k in ("sinking_unlocks", "bear_cashouts", "alpha_trades", "alpha_sweeps", "estimated_funding_rows"):
        assert k in m


def test_alpha_run_loads_perp_and_epoch_ms_funding(data_dir, plan_file):
    r = R.run_one(spec_for(data_dir, cohort="c2"), data_dir, plan_file)
    assert "error" not in r, r
    assert r["metrics"]["audit_ok"] and "combined_mdd" in r["metrics"]
    f = R.load_funding(os.path.join(data_dir, "BTCUSDT_FUNDING_1857d.csv"), None, pd.Timestamp("2020-09-01"))
    assert f["Time"].iloc[0] == START and str(f["Time"].dtype).startswith("datetime64")


def test_sha_mismatch_and_config_mismatch_are_errors(data_dir, plan_file):
    s = spec_for(data_dir)
    assert "SHA-256 mismatch" in R.run_one({**s, "spot_sha256": "0" * 64}, data_dir, plan_file)["error"]
    assert "config hash" in R.run_one({**s, "config_hash": "0" * 64}, data_dir, plan_file)["error"]
    r = R.run_one(s, data_dir, str(os.path.join(data_dir, "missing_plan.md")))                   # holdout name, no plan file
    assert "HoldoutRefused" in r["error"]


# ---- rollup ----------------------------------------------------------------------------------------------------------------
def tel(times, eq, inflow, iop, active=True, v=0.0, gap=0.0):
    n = len(times)
    return pd.DataFrame({"time": times, "equity_core": eq, "combined_equity": np.asarray(eq) + v, "inflow": inflow, "active": active,
                         "i_op": iop, "book_gap": gap, "coin_gap": 0.0, "v_alpha": v})


def test_rollup_inner_join_sums_and_cumulative_wallet():
    t1 = pd.date_range("2022-01-01", periods=10, freq="h")
    t2 = pd.date_range("2022-01-01 03:00", periods=10, freq="h")
    a = tel(t1, np.full(10, 10_000.0), np.arange(10, dtype=float), np.full(10, 1.0), v=5.0)
    b = tel(t2, np.full(10, 10_100.0), np.ones(10), np.full(10, 0.9), v=7.0, gap=2e-12)
    out = R.rollup({"A": a, "B": b}, 10_000.0)
    assert list(out["time"]) == list(pd.date_range("2022-01-01 03:00", periods=7, freq="h"))
    assert (out["equity_core"] == 20_100.0).all() and (out["combined_equity"] == 20_112.0).all()
    assert np.allclose(out["i_op"], 0.95) and np.allclose(out["v_alpha"], 12.0)
    assert np.allclose(out["inflow"], np.arange(3, 10) + 1.0)
    assert np.allclose(out["w_cf"], np.cumsum(np.arange(3, 10) + 1.0))                              # shared inflow only
    assert (out["book_gap"] == 2e-12).all()


def test_rollup_metrics_uses_three_coin_capital_and_sums_counts():
    t = pd.date_range("2022-01-01", periods=24 * 40, freq="h")
    mk = lambda: tel(t, np.full(len(t), 10_000.0), np.full(len(t), 0.01), np.full(len(t), 1.0))  # noqa: E731
    per = {s: {"alpha_trades": 2, "alpha_sweeps": 1, "sinking_unlocks": 3, "bear_cashouts": 0, "recon_gap": 1e-10} for s in "ABC"}
    m = R.rollup_metrics({s: mk() for s in "ABC"}, per, 10_000.0)
    w_end = 0.03 * len(t)
    assert m["wallet_end"] == pytest.approx(w_end)
    assert m["wallet_yield"] == pytest.approx(w_end / 30_000.0 * 8760 / len(t))
    assert m["alpha_trades"] == 6 and m["alpha_sweeps"] == 3 and m["sinking_unlocks"] == 9 and m["audit_ok"]
    with pytest.raises(ValueError):
        R.rollup({"A": mk(), "B": tel(pd.date_range("2030-01-01", periods=5, freq="h"), [1.0] * 5, [0.0] * 5, [1.0] * 5)})


# ---- reconcile -------------------------------------------------------------------------------------------------------------
def test_reconcile_detects_leaks(data_dir, plan_file, monkeypatch):
    seen = {}
    orig = R.reconcile
    monkeypatch.setattr(R, "reconcile", lambda tel, lg: seen.update(tel=tel, lg=lg) or orig(tel, lg))
    assert R.run_one(spec_for(data_dir, cohort="c2"), data_dir, plan_file)["metrics"]["recon_gap"] < R.TOL_RECON
    tel_, lg = seen["tel"].copy(), seen["lg"]
    assert orig(tel_, lg) < R.TOL_RECON
    bad = tel_.copy()
    bad.loc[bad.index[-1], "w_cf"] += 1.0                                                              # wallet not backed by splits
    assert orig(bad, lg) == pytest.approx(1.0)
    lg.realized += 0.5                                                                                 # equity not backed by realized
    assert orig(tel_, lg) == pytest.approx(0.5)

# ---- guard, plan, run, summarize (tiny cohort set, real git repo) ---------------------------------------------------------
def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def repo(tmp_path, data_dir, tiny, monkeypatch):
    r = tmp_path / "repo"
    (r / "reports").mkdir(parents=True)
    git(r, "init", "-q")
    git(r, "config", "user.email", "t@t")
    git(r, "config", "user.name", "t")
    monkeypatch.setattr(R, "code_fingerprint", lambda repo=None: dict(FAKE_CODE))
    out = r / "reports"
    assert R.main(["plan", "--lot", "market", "--data-dir", data_dir, "--out-dir", str(out)]) == 0
    return r, out, data_dir


def commit_plan(r):
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "plan")


def test_plan_writes_runs_and_plan_with_matching_hash(repo):
    r, out, _ = repo
    rs = json.loads((out / "runs.json").read_text())
    assert G.plan_hash(str(out / "PLAN.md")) == R.runset_hash(rs)
    assert len(rs["runs"]) == (2 + 2 + 1 + 1) * 4 and "\r" not in (out / "PLAN.md").read_text()


def run_args(out, data_dir, **kw):
    a = ["run", "--plan", str(out / "PLAN.md"), "--data-dir", data_dir]
    for k, v in kw.items():
        a += [f"--{k}"] + ([] if v is True else [str(v)])
    return a


def test_run_refuses_untracked_dirty_and_hash_mismatch(repo):
    r, out, data_dir = repo
    with pytest.raises(G.HoldoutRefused, match="not tracked"):
        R.main(run_args(out, data_dir))
    commit_plan(r)
    (out / "PLAN.md").write_text((out / "PLAN.md").read_text() + "\nedit\n")
    with pytest.raises(G.HoldoutRefused, match="uncommitted"):
        R.main(run_args(out, data_dir))
    git(r, "checkout", "--", "reports/PLAN.md")
    rs = json.loads((out / "runs.json").read_text())
    rs["runs"][0]["span_start"] = "2019-01-01"                                                           # edited run set
    (out / "runs.json").write_text(json.dumps(rs, indent=1, sort_keys=True) + "\n")
    with pytest.raises(G.HoldoutRefused, match="uncommitted"):
        R.main(run_args(out, data_dir))
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "edit runs")
    with pytest.raises(G.HoldoutRefused, match="differs"):
        R.main(run_args(out, data_dir))
    assert not (out / ".holdout_ran").exists()


def test_run_refuses_changed_data_and_code(repo, monkeypatch):
    r, out, data_dir = repo
    commit_plan(r)
    monkeypatch.setattr(R, "code_fingerprint", lambda repo=None: {**FAKE_CODE, R.CODE_PATHS[0]: "f" * 40})
    with pytest.raises(G.HoldoutRefused, match="differs"):
        R.main(run_args(out, data_dir))
    monkeypatch.setattr(R, "code_fingerprint", lambda repo=None: dict(FAKE_CODE))
    with open(os.path.join(data_dir, "SOLUSDT_1h_harv_xs.csv"), "a") as fh:
        fh.write("\n")
    with pytest.raises(G.HoldoutRefused, match="differs"):
        R.main(run_args(out, data_dir))
    assert not (out / ".holdout_ran").exists()


def test_full_run_marker_second_run_blocked_and_summary(repo):
    r, out, data_dir = repo
    commit_plan(r)
    assert R.main(run_args(out, data_dir)) == 0
    assert (out / ".holdout_ran").exists() and (out / "results.json").exists()
    with pytest.raises(G.HoldoutRefused, match="already ran"):
        R.main(run_args(out, data_dir))
    doc = json.loads((out / "results.json").read_text())
    assert doc["errors"] == [] and len(doc["runs"]) == 24 and doc["runset_hash"] == G.plan_hash(str(out / "PLAN.md"))
    assert doc["plan_commit"] == git(r, "rev-parse", "HEAD")
    assert set(doc["rollups"]) == {f"{c}:e{e:.3f}:x{x:.1f}" for c in ("c1", "c2", "d5") for e in (0.035, 0.0) for x in (1.0, 1.5)}
    assert all(run["metrics"]["audit_ok"] for run in doc["runs"])
    assert R.main(["summarize", "--out-dir", str(out)]) == 0
    text = (out / "SUMMARY.md").read_text()
    for needle in ("Line verdict", "WAIT / HARVEST / FREEZE / BEAR", "Equal-weight BTC+ETH+BNB rollup", "tiny c1", "Cohort verdict"):
        assert needle in text
    vd = json.loads((out / "results.json").read_text())["verdicts"]
    assert vd["cohorts"]["d5"]["verdict"] == "INFO" and vd["line"] in ("GO", "NO-GO")


def test_forced_second_run_needs_reason_and_is_logged(repo):
    r, out, data_dir = repo
    commit_plan(r)
    assert R.main(run_args(out, data_dir, workers=2)) == 0                                               # process pool path
    with pytest.raises(G.HoldoutRefused):
        R.main(run_args(out, data_dir, force=True))
    assert R.main(run_args(out, data_dir, force=True, reason="fix documented bug")) == 0
    assert "FORCED RERUN" in (out / ".holdout_ran").read_text()


def test_code_fingerprint_refuses_dirty_grid_bot(tmp_path):
    r = tmp_path / "r"
    (r / "grid_bot").mkdir(parents=True)
    git(r, "init", "-q")
    git(r, "config", "user.email", "t@t")
    git(r, "config", "user.name", "t")
    (r / "grid_bot" / "x.py").write_text("x = 1\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "c")
    (r / "grid_bot" / "x.py").write_text("x = 2\n")
    with pytest.raises(G.HoldoutRefused, match="uncommitted"):
        R.code_fingerprint(str(r))


def test_real_code_fingerprint_names_every_path():
    code = R.code_fingerprint(R.REPO) if not G._git(R.REPO, "status", "--porcelain", "--", "grid_bot") else dict(FAKE_CODE)
    assert set(code) == set(R.CODE_PATHS) and all(len(v) == 40 for v in code.values())


# ---- verdicts --------------------------------------------------------------------------------------------------------------
def metrics(**kw):
    m = {"mdd": 0.10, "combined_mdd": 0.10, "i_op_min": 0.95, "i_op_end": 1.02, "wallet_yield": 0.07, "positive_share": 0.95,
         "state_share": {"WAIT": 0.3, "SIDEWAYS_HARVEST": 0.6, "DEFENSIVE_FREEZE": 0.1, "BEAR_CASH_OUT": 0.0}, "audit_ok": True,
         "sinking_unlocks": 1, "bear_cashouts": 0, "alpha_trades": 0, "alpha_sweeps": 0, "alpha_net_pnl": 0.0, "score_from": "a", "score_to": "b",
         "hours": 100, "estimated_funding_rows": 0, "max_book_gap": 0.0, "max_coin_gap": 0.0, "recon_gap": 0.0}
    m.update(kw)
    return m


def fake_doc(bad=None, audit_bad=None):
    runs = []
    for cid, co in R.COHORTS.items():
        for sym in co["symbols"]:
            for e in R.EARN_RUNS:
                for x in C.COST_MULTS:
                    m = metrics(wallet_yield=0.07 if x == 1.0 else 0.055)
                    if bad == (cid, sym):
                        m["mdd"] = 0.30
                    if audit_bad == (cid, sym):
                        m["audit_ok"] = False
                    runs.append({"id": f"{cid}:{sym}:e{e:.3f}:x{x:.1f}", "cohort": cid, "symbol": sym, "metrics": m})
    rolls = {f"{c}:e{e:.3f}:x{x:.1f}": metrics(wallet_yield=0.07 if x == 1.0 else 0.055)
             for c, co in R.COHORTS.items() if co["rollup"] for e in R.EARN_RUNS for x in C.COST_MULTS}
    return {"runs": runs, "rollups": rolls, "errors": [], "plan_commit": "c", "runset_hash": "h", "run_time_utc": "t", "forced": False}


def test_cohort_rules_all_coins_and_rollup(tiny):
    vd = R.cohort_verdicts(fake_doc())
    assert {c: v["verdict"] for c, v in vd["cohorts"].items()} == {"c1": "GO", "c2": "GO", "c3": "GO", "d5": "INFO"} and vd["line"] == "GO"
    vd = R.cohort_verdicts(fake_doc(bad=("c1", "ETHUSDT")))
    assert vd["cohorts"]["c1"]["verdict"] == "NO-GO" and vd["cohorts"]["c1"]["coins_no_go"] == ["ETHUSDT"] and vd["line"] == "NO-GO"
    vd = R.cohort_verdicts(fake_doc(bad=("c3", "SOLUSDT")))
    assert vd["cohorts"]["c3"]["verdict"] == "NO-GO" and vd["line"] == "NO-GO"
    vd = R.cohort_verdicts(fake_doc(bad=("d5", "BTCUSDT")))
    assert vd["cohorts"]["d5"]["verdict"] == "INFO" and vd["line"] == "GO"                                # D5 never decides


def test_rollup_must_pass_and_audit_failure_voids_the_cohort(tiny):
    doc = fake_doc()
    doc["rollups"]["c2:e0.035:x1.0"]["wallet_yield"] = 0.01
    assert R.cohort_verdicts(doc)["cohorts"]["c2"]["verdict"] == "NO-GO"
    vd = R.cohort_verdicts(fake_doc(audit_bad=("c3", "SOLUSDT")))
    assert vd["cohorts"]["c3"]["verdict"] == "AUDIT FAIL" and vd["line"] == "AUDIT FAIL"


def test_gate_failures_are_named(tiny):
    g = R.M.gates(metrics(wallet_yield=0.05), metrics(wallet_yield=0.04))
    assert not g["G3_yield"] and not g["G5_stress"] and R._fails(g) == "fails G3_yield, G5_stress"
    assert R._fails(R.M.gates(metrics(), metrics(wallet_yield=0.055))) == "all pass" and R._fails(None) == "no data"
    assert R.pct(float("nan")) == "n/a" and R.pct(0.1234, 1) == "12.3%" and not math.isnan(0.0)
