"""Trend v2 M1: config, daily momentum table, weekly allocator. Synthetic data only; no CSV is opened."""
import math
import os
import subprocess
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.trend_v2 import allocator as A
from grid_bot.strategy.trend_v2 import config as C
from grid_bot.strategy.trend_v2.indicators import daily_momentum_table

SUNDAY_EVAL = pd.Timestamp("2024-01-07 23:00")   # a Sunday
assert SUNDAY_EVAL.weekday() == 6


def make_1h(days, start="2024-01-01", seed=1, drift=0.0005, vol=0.02, skip_hours=()):
    rng = np.random.default_rng(seed)
    r = rng.normal(drift, vol, days)
    daily = 100.0 * np.cumprod(1 + r)
    rows = []
    t0 = pd.Timestamp(start)
    for d in range(days):
        prev = daily[d - 1] if d else 100.0
        for h in range(24):
            o = prev + (daily[d] - prev) * h / 24
            c = prev + (daily[d] - prev) * (h + 1) / 24
            rows.append((t0 + pd.Timedelta(days=d, hours=h), o, max(o, c) * 1.001, min(o, c) * 0.999, c, 1.0))
    df = pd.DataFrame(rows, columns=["Time", "Open", "High", "Low", "Close", "Volume"])
    if skip_hours:
        df = df.drop(index=list(skip_hours)).reset_index(drop=True)
    return df


FLT = SimpleNamespace(step=0.001, min_qty=0.001, min_notional=5.0)
FILTERS = {s: FLT for s in C.UNIVERSE}


def sig(m=1.0, close=110.0, sma=50.0, sigma_ann=0.5, warm=True):
    return {"m_score": m, "close": close, "sma_100d": sma, "sigma_ann": sigma_ann, "warm_ready": warm}


# ---------------- config ----------------
def test_friction_and_universe():
    c = C.TrendV2Config(cost_mult=1.5)
    assert c.f_taker == pytest.approx(0.0015) and c.slippage == pytest.approx(0.0003) and C.R_EARN == 0.0
    assert len(C.UNIVERSE) == 11 and C.TrendV2Config().f_taker == pytest.approx(0.001)


def test_locked_constants():
    assert (C.K_MAX, C.SIGMA_TARGET, C.W_SLOT_MAX, C.REBAL_BAND) == (2, 0.30, 0.48, 0.10)
    assert C.VOL_BUDGET_PER_SLOT == pytest.approx(0.15)
    assert (C.SMA_DAYS, C.ATR_DAYS, C.MOM_SHORT_DAYS, C.MOM_LONG_DAYS) == (100, 14, 30, 90)


def test_hash_deterministic_and_sensitive():
    a, b = C.TrendV2Config(), C.TrendV2Config()
    assert a.hash() == b.hash() and len(a.hash()) == 64
    assert a.hash() != C.TrendV2Config(cost_mult=1.5).hash()
    assert a.hash() != C.TrendV2Config(period="temporal").hash()
    assert a.hash() != C.TrendV2Config(symbols=("BTCUSDT", "ETHUSDT")).hash()


@pytest.mark.parametrize("kw", [dict(symbols=()), dict(symbols=("ETHUSDT", "BTCUSDT")), dict(symbols=("BTCUSDT", "BTCUSDT")),
                                dict(symbols=("DOGEUSDT",)), dict(period="x"), dict(cost_mult=2.0)])
def test_config_validation(kw):
    with pytest.raises(ValueError):
        C.TrendV2Config(**kw)


def test_filters_for_all_symbols():
    for s in C.UNIVERSE:
        f = C.exchange_filters(s)
        assert f.step > 0 and f.min_qty > 0 and f.min_notional > 0
    assert C.exchange_filters("BNBUSDT", "temporal").tick == pytest.approx(0.0001)
    with pytest.raises(ValueError):
        C.exchange_filters("BTCUSDT", "bad")


def test_csv_guard(tmp_path):
    with pytest.raises(C.CsvRefused):
        C.guard_path("data/BTCUSDT_1h.csv")
    with pytest.raises(C.CsvRefused):
        C.load_hourly("data/BTCUSDT_1h.csv")
    C.guard_path("anything.json")  # non-CSV passes
    plan = tmp_path / "reports" / "trend-v2-study" / "PLAN.md"
    plan.parent.mkdir(parents=True)
    plan.write_text("x")
    assert not C.plan_is_approved(str(plan))           # not tracked
    assert not C.plan_is_approved(None)
    with pytest.raises(C.CsvRefused):
        C.guard_path("data/x.csv", str(plan))


def test_plan_guard_tracked_clean(tmp_path):
    def g(*a):
        return subprocess.run(["git", *a], cwd=tmp_path, capture_output=True, text=True, check=True)
    g("init")
    g("config", "user.email", "t@t")
    g("config", "user.name", "t")
    plan = tmp_path / "reports" / "trend-v2-study" / "PLAN.md"
    plan.parent.mkdir(parents=True)
    plan.write_text("v1")
    g("add", "-A")
    g("commit", "-m", "plan")
    assert C.plan_is_approved(str(plan))
    C.guard_path("data/x.csv", str(plan))
    plan.write_text("v2")                               # dirty
    assert not C.plan_is_approved(str(plan))
    wrong = tmp_path / "PLAN.md"
    wrong.write_text("x")
    g("add", "-A")
    g("commit", "-m", "wrong")
    assert not C.plan_is_approved(str(wrong))            # wrong location


# ---------------- indicators ----------------
def test_indicator_exactness():
    df = make_1h(130)
    t = daily_momentum_table(df)
    d = df.set_index("Time").resample("1D").agg({"Close": "last", "High": "max", "Low": "min"})
    c = d["Close"]
    i = 120
    r = c / c.shift(1) - 1
    assert t["close"].iloc[i] == pytest.approx(c.iloc[i])
    assert t["r_30d"].iloc[i] == pytest.approx(c.iloc[i] / c.iloc[i - 30] - 1)
    assert t["r_90d"].iloc[i] == pytest.approx(c.iloc[i] / c.iloc[i - 90] - 1)
    s30 = r.iloc[i - 29:i + 1].std(ddof=1)
    s90 = r.iloc[i - 89:i + 1].std(ddof=1)
    assert t["sigma_30d"].iloc[i] == pytest.approx(s30) and t["sigma_90d"].iloc[i] == pytest.approx(s90)
    assert t["sigma_ann"].iloc[i] == pytest.approx(s30 * math.sqrt(365))
    z30 = (c.iloc[i] / c.iloc[i - 30] - 1) / (s30 * math.sqrt(30))
    z90 = (c.iloc[i] / c.iloc[i - 90] - 1) / (s90 * math.sqrt(90))
    assert t["z_30d"].iloc[i] == pytest.approx(z30) and t["z_90d"].iloc[i] == pytest.approx(z90)
    assert t["m_score"].iloc[i] == pytest.approx(0.5 * z30 + 0.5 * z90)
    assert t["sma_100d"].iloc[i] == pytest.approx(c.iloc[i - 99:i + 1].mean())


def test_atr_wilder_seed_and_first_value():
    df = make_1h(40)
    t = daily_momentum_table(df)
    d = df.set_index("Time").resample("1D").agg({"Close": "last", "High": "max", "Low": "min"})
    pc = d["Close"].shift(1)
    tr = pd.concat([d["High"] - d["Low"], (d["High"] - pc).abs(), (d["Low"] - pc).abs()], axis=1).max(axis=1)
    assert t["atr_14d"].iloc[:14].isna().all() and not math.isnan(t["atr_14d"].iloc[14])
    assert t["atr_14d"].iloc[14] == pytest.approx(tr.iloc[1:15].mean())
    assert t["atr_14d"].iloc[15] == pytest.approx((13 * t["atr_14d"].iloc[14] + tr.iloc[15]) / 14)


def test_warm_ready_boundary():
    t = daily_momentum_table(make_1h(130))
    first = t.index[t["warm_ready"]][0]
    assert t.index.get_loc(first) == 99                  # SMA_100d is the longest window: the 100th day
    assert not t["warm_ready"].iloc[:99].any() and t["warm_ready"].iloc[99:].all()


def test_flat_prices_not_warm():
    df = make_1h(130)
    df[["Open", "High", "Low", "Close"]] = 100.0
    t = daily_momentum_table(df)
    assert not t["warm_ready"].any()                     # sigma = 0
    assert t["m_score"].isna().all()


def test_no_lookahead_truncation():
    df = make_1h(130)
    full = daily_momentum_table(df)
    cut = daily_momentum_table(df[df["Time"] < pd.Timestamp("2024-01-01") + pd.Timedelta(days=110)])
    cols = [c for c in full.columns if c not in ("eval_time", "exec_time")]
    pd.testing.assert_frame_equal(full.loc[cut.index, cols], cut[cols])
    # day d does not depend on later days
    df2 = df.copy()
    df2.loc[df2["Time"] >= pd.Timestamp("2024-01-01") + pd.Timedelta(days=120), "Close"] *= 3
    alt = daily_momentum_table(df2)
    idx = full.index[:120]
    pd.testing.assert_frame_equal(full.loc[idx, cols], alt.loc[idx, cols])


def test_incomplete_day_bridged_and_times():
    df = make_1h(130, skip_hours=[24 * 50 + 5])          # day 50 loses one hour
    t = daily_momentum_table(df)
    assert len(t) == 129 and pd.Timestamp("2024-02-20") not in t.index
    full = make_1h(130)
    ft = daily_momentum_table(full)
    assert (t.index[1] - t.index[0]) == pd.Timedelta(days=1)
    r = t.index.get_loc(pd.Timestamp("2024-02-21"))
    assert t["ret_1d"].iloc[r] == pytest.approx(t["close"].iloc[r] / t["close"].iloc[r - 1] - 1)  # previous row
    row = ft.iloc[10]
    assert row["eval_time"] == ft.index[10] + pd.Timedelta(hours=23)
    assert row["exec_time"] == ft.index[10] + pd.Timedelta(days=1)
    assert bool(ft["is_sunday"].iloc[6]) == (ft.index[6].weekday() == 6)


def test_missing_columns():
    with pytest.raises(ValueError):
        daily_momentum_table(make_1h(5).drop(columns=["Volume"]))


# ---------------- allocator ----------------
def run(signals, holdings=None, equity=10_000.0, t=SUNDAY_EVAL, symbols=None):
    return A.compute_rebalance_targets(t, signals, holdings or {}, equity, FILTERS, symbols)


def kinds(res):
    return {a.symbol: a.kind for a in res.actions}


def test_not_rebalance_time():
    for t in (pd.Timestamp("2024-01-08 23:00"), pd.Timestamp("2024-01-07 22:00"), pd.Timestamp("2024-01-07 00:00")):
        r = run({"BTCUSDT": sig()}, t=t)
        assert not r.is_rebalance_day and r.actions == () and r.total_weight == 0.0


def test_gate_all_fail_cash():
    s = {"BTCUSDT": sig(m=-1), "ETHUSDT": sig(m=0.0), "BNBUSDT": sig(close=99, sma=100), "SOLUSDT": sig(close=100, sma=100),
         "XRPUSDT": sig(warm=False), "LINKUSDT": sig(m=float("nan"))}
    r = run(s)
    assert r.eligible == () and r.selected == () and r.actions == () and r.total_weight == 0.0
    assert all(w == 0.0 for w in r.w_target.values())


def test_top2_ranking_and_tiebreak():
    s = {"BTCUSDT": sig(m=1.0), "ETHUSDT": sig(m=3.0), "BNBUSDT": sig(m=2.0), "SOLUSDT": sig(m=2.0)}
    r = run(s)
    assert r.selected == ("ETHUSDT", "BNBUSDT") and r.eligible == ("ETHUSDT", "BNBUSDT", "SOLUSDT", "BTCUSDT")
    r2 = run({"SOLUSDT": sig(m=2.0), "BNBUSDT": sig(m=2.0), "BTCUSDT": sig(m=2.0)})
    assert r2.selected == ("BTCUSDT", "BNBUSDT")        # config order breaks ties
    r3 = run({"BTCUSDT": sig(m=1.0)})
    assert r3.selected == ("BTCUSDT",)                  # fewer than K_max is fine


def test_weight_formula_and_caps():
    assert A.target_weight(0.5) == pytest.approx(0.30)
    assert A.target_weight(0.2) == pytest.approx(0.48)  # capped
    assert A.target_weight(0.3125) == pytest.approx(0.48)
    assert A.target_weight(0.0) == 0.0 and A.target_weight(float("nan")) == 0.0 and A.target_weight(-1.0) == 0.0
    r = run({"BTCUSDT": sig(m=2, sigma_ann=0.1), "ETHUSDT": sig(m=1, sigma_ann=0.1)})
    assert r.total_weight == pytest.approx(0.96) and r.total_weight <= 0.96 + 1e-12


def test_enter_quantities_and_order():
    r = run({"BTCUSDT": sig(m=2, close=50_000.0, sigma_ann=0.5), "ETHUSDT": sig(m=1, close=2_500.0, sigma_ann=1.0)})
    a = {x.symbol: x for x in r.actions}
    assert a["BTCUSDT"].kind == A.ENTER and a["BTCUSDT"].side == "BUY"
    assert a["BTCUSDT"].qty == pytest.approx(0.06)       # 0.30 x 10000 / 50000
    assert a["ETHUSDT"].qty == pytest.approx(0.6)        # 0.15 x 10000 / 2500
    assert all(x.executable for x in r.actions)


def test_hold_inside_band_and_boundary():
    # target 0.30; held 0.39 -> |d| = 0.09 <= band: HOLD
    s = {"BTCUSDT": sig(m=1, close=100.0, sigma_ann=0.5)}
    r = run(s, {"BTCUSDT": 39.0})
    assert kinds(r) == {"BTCUSDT": A.HOLD} and r.actions[0].qty == 0.0 and r.actions[0].side == ""
    # exactly at the band (0.40 -> d = 0.10) is HOLD (strict >)
    assert kinds(run(s, {"BTCUSDT": 40.0})) == {"BTCUSDT": A.HOLD}


def test_top_up_and_trim():
    s = {"BTCUSDT": sig(m=1, close=100.0, sigma_ann=0.5)}  # target 0.30
    up = run(s, {"BTCUSDT": 10.0})                          # w_cur 0.10, d = 0.20
    assert kinds(up) == {"BTCUSDT": A.TOP_UP} and up.actions[0].side == "BUY" and up.actions[0].qty == pytest.approx(20.0)
    tr = run(s, {"BTCUSDT": 50.0})                          # w_cur 0.50, d = -0.20
    assert kinds(tr) == {"BTCUSDT": A.TRIM} and tr.actions[0].side == "SELL" and tr.actions[0].qty == pytest.approx(20.0)


def test_full_exit_when_deselected_or_gate_fails():
    s = {"BTCUSDT": sig(m=3), "ETHUSDT": sig(m=2), "BNBUSDT": sig(m=1, close=100.0), "SOLUSDT": sig(m=-1, close=100.0)}
    r = run(s, {"BNBUSDT": 5.0, "SOLUSDT": 5.0})
    k = kinds(r)
    assert k["BNBUSDT"] == A.FULL_EXIT and k["SOLUSDT"] == A.FULL_EXIT
    fe = [a for a in r.actions if a.kind == A.FULL_EXIT]
    assert all(a.qty == 5.0 and a.w_target == 0.0 and a.side == "SELL" for a in fe)


def test_sells_before_buys_and_symbol_order():
    s = {"BTCUSDT": sig(m=3, close=100.0), "ETHUSDT": sig(m=2, close=100.0, sigma_ann=0.5), "BNBUSDT": sig(m=0.5, close=100.0),
         "SOLUSDT": sig(m=-1, close=100.0)}
    r = run(s, {"ETHUSDT": 5.0, "SOLUSDT": 2.0, "BNBUSDT": 1.0})
    order = [(a.kind, a.symbol) for a in r.actions]
    sells = [i for i, (k, _) in enumerate(order) if k in (A.FULL_EXIT, A.TRIM)]
    buys = [i for i, (k, _) in enumerate(order) if k in (A.ENTER, A.TOP_UP)]
    assert max(sells) < min(buys)
    assert order[0] == (A.FULL_EXIT, "BNBUSDT") and order[1] == (A.FULL_EXIT, "SOLUSDT")


def test_filters_min_notional_min_qty_step():
    s = {"BTCUSDT": sig(m=1, close=100.0, sigma_ann=0.5)}
    tiny = run(s, equity=10.0)                              # 0.30 x 10 / 100 = 0.03 -> notional 3 < 5
    assert not tiny.actions[0].executable and tiny.actions[0].reason == "below_min_notional"
    zero = run(s, equity=0.01)                              # qty floors to 0
    assert zero.actions[0].reason == "below_min_qty" and zero.actions[0].qty == 0.0
    fl = {"BTCUSDT": SimpleNamespace(step=0.01, min_qty=0.05, min_notional=1.0)}
    r = A.compute_rebalance_targets(SUNDAY_EVAL, s, {}, 100.0, fl, ("BTCUSDT",))  # 0.30 x 100 / 100 = 0.3 -> ok
    assert r.actions[0].executable and r.actions[0].qty == pytest.approx(0.30)
    r = A.compute_rebalance_targets(SUNDAY_EVAL, s, {}, 33.0, fl, ("BTCUSDT",))   # 0.099 -> floor 0.09
    assert r.actions[0].qty == pytest.approx(0.09)
    r = A.compute_rebalance_targets(SUNDAY_EVAL, s, {}, 10.0, fl, ("BTCUSDT",))   # 0.03 < min_qty 0.05
    assert r.actions[0].reason == "below_min_qty"


def test_full_exit_dust_flagged():
    s = {"BTCUSDT": sig(m=-1, close=100.0)}
    r = run(s, {"BTCUSDT": 0.01})                           # 1 USDT < 5 min notional
    assert r.actions[0].kind == A.FULL_EXIT and not r.actions[0].executable and r.actions[0].reason == "below_min_notional"


def test_floor_step_decimal_exact():
    assert A.floor_step(0.3, 0.1) == pytest.approx(0.3)     # float 0.3 // 0.1 would give 0.2
    assert A.floor_step(1.0, 0.001) == 1.0
    assert A.floor_step(0.0004, 0.001) == 0.0 and A.floor_step(-1, 0.1) == 0.0 and A.floor_step(1, 0) == 0.0
    assert A.floor_step(float("nan"), 0.1) == 0.0


def test_input_validation():
    with pytest.raises(ValueError):
        run({"BTCUSDT": sig()}, equity=0.0)
    with pytest.raises(ValueError):
        run({"BTCUSDT": sig()}, equity=float("nan"))
    with pytest.raises(ValueError):
        run({"DOGEUSDT": sig()})
    with pytest.raises(ValueError):
        run({"BTCUSDT": sig()}, {"ETHUSDT": 1.0})           # held without a price


def test_late_listed_coin_absent_then_joins():
    syms = ("BTCUSDT", "SUIUSDT")
    r = run({"BTCUSDT": sig(m=1)}, symbols=syms)
    assert r.selected == ("BTCUSDT",) and r.w_target["SUIUSDT"] == 0.0
    r = run({"BTCUSDT": sig(m=1), "SUIUSDT": sig(m=5, warm=True)}, symbols=syms)
    assert r.selected == ("SUIUSDT", "BTCUSDT")


def test_end_to_end_with_table():
    rows = {}
    for i, s in enumerate(("BTCUSDT", "ETHUSDT", "BNBUSDT")):
        rows[s] = daily_momentum_table(make_1h(130, seed=10 + i, drift=0.004))
    day = rows["BTCUSDT"].index[rows["BTCUSDT"]["is_sunday"] & rows["BTCUSDT"]["warm_ready"]][0]
    signals = {s: t.loc[day].to_dict() for s, t in rows.items() if bool(t.loc[day, "warm_ready"])}
    r = run(signals, t=rows["BTCUSDT"].loc[day, "eval_time"], symbols=("BTCUSDT", "ETHUSDT", "BNBUSDT"))
    assert r.is_rebalance_day and len(r.selected) <= 2 and r.total_weight <= 0.96 + 1e-12


def test_no_forbidden_imports():
    root = os.path.join(os.path.dirname(__file__), "..", "grid_bot", "strategy", "trend_v2")
    for f in os.listdir(root):
        if f.endswith(".py"):
            src = open(os.path.join(root, f), encoding="utf-8").read()
            assert "archive" not in src.replace("`archive/`", "") or "import archive" not in src
            for bad in ("trend_v1", "import requests", "sqlite3", "from grid_bot.db"):
                assert bad not in src.replace("trend_v1`", "").replace("none from `trend_v1`", ""), (f, bad)
