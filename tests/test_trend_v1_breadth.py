"""Trend v1 breadth study (spec .kiro/specs/trend-v1-breadth): hash neutrality, slot cap with ER ranking, open-heat cap,
thin-coin w_max, slippage overlay, bootstrap / Monte Carlo determinism and the decisive gates. Synthetic data only."""
import json
import os
import numpy as np
import pandas as pd
import pytest
from grid_bot.strategy.trend_v1 import breadth as B
from grid_bot.strategy.trend_v1 import config as C
from grid_bot.strategy.trend_v1.indicators import daily_table
from grid_bot.strategy.trend_v1.position import Position
from grid_bot.strategy.trend_v1.session import TrendV1Session

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SYMS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT")


def frames(n_days=420, amps=(0.003, 0.001, 0.004, 0.002), jump=0.06, start_trend=250, drift=0.006, seed=7, syms=SYMS):
    """Flat base with a +/- wiggle (amplitude differs per coin, so ER_14d differs), a common breakout jump on day `start_trend`
    (all 4 coins signal the same day), then a noisy up-trend."""
    out = {}
    t0 = pd.Timestamp("2024-01-01")
    for k, s in enumerate(syms):
        rng = np.random.default_rng(seed + k)
        close = [100.0]
        for d in range(n_days):
            if d < start_trend:
                step = amps[k % len(amps)] * (1 if d % 2 else -1)
            elif d == start_trend:
                step = jump
            else:
                step = drift + rng.normal(0, 0.004)
            close.append(close[-1] * (1 + step))
        rows = []
        for d in range(n_days):
            a, b = close[d], close[d + 1]
            for h in range(24):
                o = a + (b - a) * h / 24
                c = a + (b - a) * (h + 1) / 24
                rows.append((t0 + pd.Timedelta(days=d, hours=h), o, max(o, c) * 1.0005, min(o, c) * 0.9995, c, 1000.0))
        out[s] = pd.DataFrame(rows, columns=["Time", "Open", "High", "Low", "Close", "Volume"])
    return out


def cfg(**kw):
    base = dict(mode="breadth", symbols=SYMS, capital_override=40_000.0)
    base.update(kw)
    return C.TrendV1Config(**base)


def test_all_20_existing_hashes_unchanged():
    runs = json.load(open(os.path.join(REPO, "reports", "trend-v1-study", "runs.json"), encoding="utf-8"))["runs"]
    assert len(runs) == 20
    for r in runs:
        c = C.TrendV1Config(mode=r["mode"], symbols=tuple(r["symbols"]), period=r["period"], r_earn=r["r_earn"], cost_mult=r["cost_mult"])
        assert c.hash() == r["config_hash"], r["id"]


def test_arm0_is_the_p2_config():
    runs = {r["id"]: r["config_hash"] for r in json.load(open(os.path.join(REPO, "reports", "trend-v1-study", "runs.json"), encoding="utf-8"))["runs"]}
    assert B.arm_config("A0", "B1", 0.01, 1.0).hash() == runs["P2:e0.000:x1.0"]
    assert B.arm_config("A0", "B2", 0.01, 1.5).hash() == runs["P2:e0.000:x1.5"]
    assert B.arm_config("A0", "B1", 0.02, 1.0).hash() != runs["P2:e0.000:x1.0"]


def test_arm_configs():
    a1, a2 = B.arm_config("A1", "B1", 0.01, 1.0), B.arm_config("A2", "B1", 0.01, 1.0)
    assert len(a1.symbols) == 8 and a1.capital == 40_000 and a1.max_open_slots == 4 and a1.heat_cap_r is None
    assert a2.max_open_slots == 6 and a2.heat_cap_r == 4.0
    assert a1.thin_symbols == ("UNIUSDT", "AAVEUSDT") and a1.w_max_for("UNIUSDT") == 0.08 and a1.w_max_for("NEARUSDT") == 0.25
    assert B.arm_config("A1", "B2", 0.01, 1.0).thin_symbols == ("UNIUSDT", "AAVEUSDT", "SUIUSDT")
    j = B.arm_config("A1", "B1", 0.01, 1.0, drop="UNIUSDT")
    assert len(j.symbols) == 7 and j.thin_symbols == ("AAVEUSDT",)
    assert len({B.arm_config(a, "B1", r, x).hash() for a in B.ARMS for r in B.RISKS for x in B.COSTS}) == 12


def test_config_validation():
    with pytest.raises(ValueError):
        C.TrendV1Config(mode="portfolio", symbols=SYMS, max_open_slots=2)          # extras need breadth mode
    with pytest.raises(ValueError):
        C.TrendV1Config(mode="breadth", symbols=SYMS)                               # capital_override missing
    with pytest.raises(ValueError):
        cfg(heat_cap_r=4.0)                                                         # heat needs a slot ceiling
    with pytest.raises(ValueError):
        cfg(max_open_slots=5)
    with pytest.raises(ValueError):
        cfg(w_max_thin=0.08)                                                        # thin symbols missing
    with pytest.raises(ValueError):
        cfg(symbols=("ETHUSDT", "BTCUSDT", "BNBUSDT", "SOLUSDT"))                   # wrong order


def test_position_open_risk():
    from grid_bot.strategy.trend_v1.sizing import SizingResult
    p = Position(0.001, 0.0002)
    assert p.open_risk() == 0.0
    p.fill(pd.Timestamp("2024-01-01"), SizingResult(False, qty=10.0, p_entry=100.0, delta_stop=10.0, stop_0=90.0, r_unit=100.0))
    exp = 10 * 100 * 1.001 - 10 * 90 * (1 - 0.0002) * (1 - 0.001)
    assert p.open_risk() == pytest.approx(exp)
    p.p_stop = 120.0                                     # stop ratcheted above the entry cost: no open risk
    assert p.open_risk() == 0.0


@pytest.fixture(scope="module")
def data():
    fr = frames()
    return fr, {s: daily_table(f) for s, f in fr.items()}


def run(data, c, **kw):
    fr, dl = data
    return TrendV1Session(c, **kw).run(fr, daily=dl)


def test_default_breadth_without_cap_matches_portfolio_rules(data):
    """No cap, w_max 0.25 everywhere: a breadth config with 4 coins behaves like the portfolio config (same trades)."""
    a = run(data, cfg())
    b = run(data, C.TrendV1Config(mode="portfolio", symbols=SYMS))
    assert [(s, t.entry_time, t.qty) for s, t in a.trades] == [(s, t.entry_time, t.qty) for s, t in b.trades]
    assert a.tel["e_total"].equals(b.tel["e_total"])
    assert a.rejects == {} and not a.errors


def test_slot_cap_ranks_by_er_then_symbol(data):
    fr, dl = data
    res = run(data, cfg(max_open_slots=2))
    assert not res.errors and res.tel["n_long"].max() <= 2
    rej = [e for e in res.events if e["type"] == "reject"]
    assert res.rejects.get("slot_full", 0) == len(rej) > 0
    entries = [e for e in res.events if e["type"] == "entry"]
    first_t = entries[0]["time"]
    first = [e["symbol"] for e in entries if e["time"] == first_t]
    day = first_t.normalize() - pd.Timedelta(days=1)
    cands = [s for s in SYMS if bool(dl[s].loc[day, "entry_signal"])]
    assert len(cands) >= 3, "fixture must produce a multi-coin breakout day"
    exp = sorted(cands, key=lambda s: (-dl[s].loc[day, "er_14d"], s))[:2]
    assert first == exp
    r0 = [e for e in rej if e["time"] == first_t]
    assert r0 and all(e["er"] <= min(dl[s].loc[day, "er_14d"] for s in exp) for e in r0)


def test_slot_cap_tie_breaks_by_symbol(data):
    fr, dl = data
    same = {s: fr["BTCUSDT"].copy() for s in SYMS}                  # identical coins: identical ER
    dls = {s: daily_table(f) for s, f in same.items()}
    res = TrendV1Session(cfg(max_open_slots=2), filters={s: C.exchange_filters("BTCUSDT") for s in SYMS}).run(same, daily=dls)
    first_t = [e for e in res.events if e["type"] == "entry"][0]["time"]
    assert [e["symbol"] for e in res.events if e["type"] == "entry" and e["time"] == first_t] == ["BNBUSDT", "BTCUSDT"]


def test_heat_cap_blocks_and_conserves(data):
    res = run(data, cfg(max_open_slots=4, heat_cap_r=1.5))
    assert not res.errors and res.rejects.get("heat_full", 0) > 0
    ev = [e for e in res.events if e["type"] == "reject" and e["reason"] == "heat_full"]
    assert all(e["heat"] + e["new_risk"] > 1.5 * 0.01 * e["e_op"] for e in ev)
    loose = run(data, cfg(max_open_slots=4, heat_cap_r=20.0))
    assert loose.rejects.get("heat_full", 0) == 0 and loose.tel["n_long"].max() >= res.tel["n_long"].max()


def test_heat_frees_when_stops_pass_breakeven(data):
    res = run(data, cfg(max_open_slots=4, heat_cap_r=4.0))
    assert not res.errors
    entries = [e for e in res.events if e["type"] == "entry"]
    assert len(entries) >= 4


def test_thin_cap_limits_notional(data):
    thin = run(data, cfg(w_max_thin=0.08, thin_symbols=("SOLUSDT",)))
    wide = run(data, cfg())
    e_thin = [e for e in thin.events if e["type"] == "entry" and e["symbol"] == "SOLUSDT"]
    assert e_thin
    for e in e_thin:
        assert e["qty"] * e["price"] <= 0.08 * e["e_op"] + 1e-6
    big = [e for e in wide.events if e["type"] == "entry" and e["symbol"] == "SOLUSDT"]
    assert max(e["qty"] * e["price"] / e["e_op"] for e in big) > 0.08


def test_slippage_overlay(data):
    base = run(data, cfg())
    same = run(data, cfg(), slip_mult={"SOLUSDT": 1.0})
    worse = run(data, cfg(), slip_mult={"SOLUSDT": 6.0})
    assert base.tel["e_total"].equals(same.tel["e_total"])
    assert worse.tel["e_total"].iloc[-1] < base.tel["e_total"].iloc[-1]
    assert not worse.errors


def test_bootstrap_deterministic_and_bounded():
    r = np.random.default_rng(1).normal(0.001, 0.02, 400)
    a, b = B.block_bootstrap_mdd(r, trials=300), B.block_bootstrap_mdd(r, trials=300)
    assert np.array_equal(a, b) and len(a) == 300 and (a >= 0).all() and (a < 1).all()
    assert not np.array_equal(a, B.block_bootstrap_mdd(r, trials=300, seed=1))
    with pytest.raises(ValueError):
        B.block_bootstrap_mdd(r[:10])


def test_mc_multipliers():
    m = B.mc_multipliers(2, 17)
    assert m == B.mc_multipliers(2, 17) and set(m) == set(B.ADDED) and all(2.0 <= v <= 6.0 for v in m.values())
    assert m != B.mc_multipliers(2, 18) and m != B.mc_multipliers(3, 17)


def _m(cagr=0.10, mdd=0.10, pf=2.0, tpy=10.0, util=0.3, iopmin=0.95, iopend=1.1):
    return dict(total_net_cagr=cagr, core_mdd=mdd, profit_factor=pf, trades_per_year=tpy, utilization=util, i_op_min=iopmin,
                i_op_end=iopend, max_book_gap=0.0, max_coin_gap=0.0, errors=0, calmar_ratio=cagr / mdd)


def test_gates_pass_and_each_fail():
    b0, s0 = _m(0.05, 0.10, tpy=10, util=0.2), _m(0.04, 0.10, tpy=10, util=0.2)
    b, s = _m(0.08, 0.12, pf=1.5, tpy=15, util=0.4), _m(0.07, 0.13, pf=1.4, tpy=15, util=0.4)
    jk = [dict(drop=x, b=b, s=s) for x in B.ADDED]
    g = B.arm_gates(b, s, b0, s0, 0.2, 0.25, 0.06, 0.05, jk)
    assert g["pass"] and all(g["hard"].values()) and all(g["uplift"].values())
    assert not B.arm_gates(_m(0.08, 0.21), s, b0, s0, 0.2, 0.25, 0.06, 0.05, jk)["hard"]["core_mdd"]
    assert not B.arm_gates(b, s, b0, s0, 0.26, 0.25, 0.06, 0.05, jk)["hard"]["bootstrap_mdd95"]
    assert not B.arm_gates(_m(0.08, 0.12, tpy=13.9), s, b0, s0, 0.2, 0.25, 0.06, 0.05, jk)["uplift"]["trades_per_year"]
    assert not B.arm_gates(_m(0.08, 0.12, util=0.2), s, b0, s0, 0.2, 0.25, 0.06, 0.05, jk)["uplift"]["utilization"]
    assert not B.arm_gates(b, s, b0, s0, 0.2, 0.25, 0.049, 0.05, jk)["uplift"]["mc_p25_cagr"]
    assert not B.arm_gates(b, s, b0, s0, 0.2, 0.25, 0.06, 0.039, jk)["uplift"]["mc_p25_cagr"]
    bad = _m(0.04, 0.12, tpy=15, util=0.4)
    assert B.arm_gates(b, s, b0, s0, 0.2, 0.25, 0.06, 0.05, [dict(drop=x, b=(bad if i < 2 else b), s=s) for i, x in enumerate(B.ADDED)])["uplift"]["jackknife_3_of_4"] is False
    assert B.arm_gates(b, s, b0, s0, 0.2, 0.25, 0.06, 0.05, [dict(drop=x, b=(bad if i < 1 else b), s=s) for i, x in enumerate(B.ADDED)])["uplift"]["jackknife_3_of_4"] is True
    assert B.arm_gates(b, s, b0, s0, 0.2, 0.25, 0.06, 0.05, jk)["pass"]
    assert B.pick_winner({}) is None and B.pick_winner({"A1": 1.0, "A2": 2.0}) == "A2" and B.pick_winner({"A1": 1.0, "A2": 1.0}) == "A1"


def test_extra_metrics_and_daily_returns(data):
    res = run(data, cfg(max_open_slots=3))
    from grid_bot.strategy.trend_v1 import metrics as M
    sf = res.tel["time"].iloc[48]
    m = M.run_metrics(res, None, sf)
    x = B.extra_metrics(res, m, sf)
    assert 0 <= x["utilization"] <= 1.0 + 1e-9 and x["max_concurrent"] <= 3 and x["trades_per_year"] >= 0
    r = B.daily_returns(res, sf)
    assert np.isfinite(r).all()
    sc = B.scored_slice(res, sf)
    start = float(res.tel["e_total"].iloc[47])
    assert start * np.prod(1 + r) == pytest.approx(float(sc["e_total"].iloc[-1]), rel=1e-9)
