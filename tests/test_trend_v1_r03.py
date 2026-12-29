"""Trend v1 T3 – ledger, session, metrics and gates. Synthetic data only (no file is opened)."""
import math
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.trend_v1 import config as C
from grid_bot.strategy.trend_v1 import metrics as M
from grid_bot.strategy.trend_v1.ledger import Ledger
from grid_bot.strategy.trend_v1.session import TrendV1Session, align_frames

F, S = 0.001, 0.0002
NAN = float("nan")
TRI = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
PLAN = [(130, 0.0003), (40, -0.0010), (70, 0.0008), (40, -0.0010), (70, 0.0008), (40, -0.0010), (70, 0.0008)]


# ---- synthetic data --------------------------------------------------------------------------------------------
def walk(seed, plan=PLAN, vol=0.004, p0=100.0, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    mu = np.concatenate([np.full(d * 24, m) for d, m in plan])
    c = p0 * np.exp(np.cumsum(mu + rng.normal(0, vol, len(mu))))
    o = np.r_[p0, c[:-1]]
    u, v = rng.uniform(0, 0.002, len(c)), rng.uniform(0, 0.002, len(c))
    return pd.DataFrame({"Time": pd.date_range(start, periods=len(c), freq="h"), "Open": o,
                         "High": np.maximum(o, c) * (1 + u), "Low": np.minimum(o, c) * (1 - v), "Close": c, "Volume": 1.0})


def flat(start, days, px=100.0):
    t = pd.date_range(start, periods=24 * days, freq="h")
    return pd.DataFrame({"Time": t, "Open": px, "High": px, "Low": px, "Close": px, "Volume": 1.0})


def set_bar(df, time, o, h, l, c):
    i = df.index[df["Time"] == pd.Timestamp(time)][0]
    df.loc[i, ["Open", "High", "Low", "Close"]] = [o, h, l, c]


def set_from(df, time, px):
    df.loc[df["Time"] >= pd.Timestamp(time), ["Open", "High", "Low", "Close"]] = px


def dtab(rows):
    """Scripted daily rows {day: (atr, l10, signal)} in the shape of daily_table (only the columns the session reads)."""
    idx = pd.DatetimeIndex([pd.Timestamp(d) for d in rows], name="day")
    return pd.DataFrame({"atr_14d": [r[0] for r in rows.values()], "l_10d_prev": [r[1] for r in rows.values()],
                         "entry_signal": [r[2] for r in rows.values()]}, index=idx)


def single(**kw):
    kw.setdefault("r_earn", 0.035)                                        # the Earn engine tests need a non-zero rate
    return C.TrendV1Config(symbols=("BTCUSDT",), **kw)


def tri(**kw):
    kw.setdefault("r_earn", 0.035)
    return C.TrendV1Config(mode="portfolio", symbols=TRI, **kw)


def quad(**kw):
    kw.setdefault("r_earn", 0.035)
    return C.TrendV1Config(mode="portfolio", symbols=C.PORTFOLIO_SYMBOLS, **kw)


def trade(net, cost, qty=10.0, r_unit=100.0):
    return NS(net_proceeds=net, qty=qty, pi_net=net - cost, r_unit=r_unit)


# ---- config (3-coin portfolio) -------------------------------------------------------------------------------
def test_three_coin_config():
    c = tri()
    assert (c.capital, c.w_max, c.symbols) == (30_000.0, 0.25, TRI)
    assert quad().capital == 40_000.0 and C.TrendV1Config().capital == 10_000.0
    assert c.hash() != quad().hash()
    for bad in (("ETHUSDT", "BTCUSDT", "BNBUSDT"), ("BTCUSDT", "ETHUSDT"), ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT")):
        with pytest.raises(ValueError):
            C.TrendV1Config(mode="portfolio", symbols=bad)


# ---- ledger ----------------------------------------------------------------------------------------------------
def test_ledger_accrual():
    led = Ledger(10_000.0, 0.035)
    assert led.accrue_hour() == pytest.approx(10_000 * 0.035 / 8760)
    led.open_trade("X", 10.0, 4_000.0)
    assert led.accrue_hour() == pytest.approx(6_000 * 0.035 / 8760)       # only uninvested cash earns
    assert led.pending == pytest.approx(10_000 * 0.035 / 8760 + 6_000 * 0.035 / 8760)
    z = Ledger(10_000.0, 0.0)
    z.accrue_hour()
    assert z.pending == 0.0 and z.earn_accrued == 0.0


def test_month_end_at_or_above_watermark_is_exact_70_30():
    led = Ledger(10_000.0, 0.035)
    led.c_op, led.pending, led.earn_accrued = 10_100.0, 10.0, 10.0
    sweep = led.settle_month(0.0)
    assert sweep == pytest.approx(7.0) and led.w_cf == pytest.approx(7.0)
    assert led.c_op == pytest.approx(10_103.0) and led.pending == 0.0 and led.earn_swept == pytest.approx(7.0)


def test_month_end_clamped_so_e_op_never_below_c0():
    led = Ledger(10_000.0, 0.035)
    led.c_op, led.pending, led.earn_accrued = 9_995.0, 10.0, 10.0         # E_op < C_0 but E_pre = 10,005 > C_0
    led.settle_month(0.0)
    assert led.w_cf == pytest.approx(5.0) and led.c_op == pytest.approx(10_000.0)   # sweep = E_pre - C_0 < 0.7 * I


def test_month_end_below_or_at_watermark_compounds_everything():
    led = Ledger(10_000.0, 0.035)
    led.c_op, led.pending = 9_900.0, 10.0
    assert led.settle_month(0.0) == 0.0 and led.w_cf == 0.0 and led.c_op == pytest.approx(9_910.0)
    led = Ledger(10_000.0, 0.035)
    led.c_op, led.pending = 9_990.0, 10.0                                 # E_pre == C_0 exactly: not above
    assert led.settle_month(0.0) == 0.0 and led.c_op == pytest.approx(10_000.0)
    led = Ledger(10_000.0, 0.035)                                         # open positions count in E_op
    led.c_op, led.pending = 5_000.0, 10.0
    led.settle_month(5_050.0)                                             # E_pre = 10,060 > C_0
    assert led.w_cf == pytest.approx(7.0)


def _closed(c_op_before, net, cost, r_unit=100.0, held=0.0):
    led = Ledger(10_000.0, 0.035)
    led.c_op = c_op_before
    led.open_trade("X", 10.0, cost)
    t = trade(net, cost, r_unit=r_unit)
    return led, t, led.close_trade("X", t, held)


def test_bonus_3r_boundary_and_clamp():
    led, t, sw = _closed(9_800.0, 1_300.0, 1_000.0)                       # pi 300 = 3R, E_op - C_0 = 100 < 150
    assert sw == pytest.approx(100.0) and led.c_op == pytest.approx(10_000.0) and led.w_cf == pytest.approx(100.0)
    assert led.e_op(0.0) >= led.c0                                        # never pulled below C_0
    led, t, sw = _closed(10_000.0, 1_300.0, 1_000.0)                      # E_op after = 10,300: 0.5 * 300 = 150 binds
    assert sw == pytest.approx(150.0) and led.w_cf == pytest.approx(150.0) and led.bonus_swept == pytest.approx(150.0)
    led, t, sw = _closed(10_000.0, 1_299.0, 1_000.0)                      # pi 299 < 3R
    assert sw == 0.0 and led.w_cf == 0.0
    led, t, sw = _closed(9_000.0, 1_300.0, 1_000.0)                       # E_op = 9,300 <= C_0
    assert sw == 0.0
    led, t, sw = _closed(9_000.0, 3_500.0, 1_000.0, held=1_000.0)         # E_op = 9,000 - 1,000 + 3,500 + 1,000 = 12,500
    assert sw == pytest.approx(1_250.0)                                   # 0.5 * 2,500 < 2,500 headroom


def test_ledger_conservation_and_w_cf_monotonic():
    led = Ledger(10_000.0, 0.035)
    seen = []
    for _ in range(100):
        led.accrue_hour()
        seen.append(led.w_cf)
    led.open_trade("X", 10.0, 1_001.2)
    assert led.coin_gap({"X": 10.0}) == 0.0 and led.coin_gap({}) == 10.0
    led.close_trade("X", trade(2_000.0, 1_001.2), 0.0)
    seen.append(led.w_cf)
    led.settle_month(0.0)
    seen.append(led.w_cf)
    assert led.book_gap() <= 1e-9 and led.coin_gap({}) == 0.0
    assert all(b >= a for a, b in zip(seen, seen[1:]))


# ---- session: scripted scenarios -----------------------------------------------------------------------------
def test_signal_executes_next_open_and_month_end_below_watermark():
    f = flat("2024-01-30", 3)                                             # Jan 30, Jan 31, Feb 1
    res = TrendV1Session(single()).run({"BTCUSDT": f}, daily={"BTCUSDT": dtab({"2024-01-30": (2.0, NAN, True)})})
    ent = [e for e in res.events if e["type"] == "entry"]
    assert len(ent) == 1 and ent[0]["time"] == pd.Timestamp("2024-01-31 00:00")       # never on the signal day
    assert (res.tel.set_index("time")["n_long"].loc[pd.Timestamp("2024-01-30 23:00")], res.tel.set_index("time")["n_long"].loc[pd.Timestamp("2024-01-31 00:00")]) == (0, 1)
    assert ent[0]["qty"] == 16.66666 and ent[0]["price"] == pytest.approx(100.02)
    tel = res.tel.set_index("time")
    assert tel.loc[pd.Timestamp("2024-01-31 22:00"), "pending"] > 0 and tel.loc[pd.Timestamp("2024-01-31 23:00"), "pending"] == 0.0   # settled
    assert tel["w_cf"].iloc[-1] == 0.0 and res.ledger.earn_swept == 0.0   # E_pre < C_0: everything compounds
    assert tel.loc[pd.Timestamp("2024-01-31 23:00"), "i_op"] < 1.0 and res.errors == []


def test_month_end_70_30_when_flat():
    res = TrendV1Session(single()).run({"BTCUSDT": flat("2024-01-30", 3)},
                                       daily={"BTCUSDT": dtab({"2024-01-30": (2.0, NAN, False)})})
    pend = 48 * 10_000 * 0.035 / 8760                                     # accrued Jan 30 00:00 .. Jan 31 23:00
    tel = res.tel.set_index("time")
    assert tel.loc[pd.Timestamp("2024-01-31 23:00"), "w_cf"] == pytest.approx(0.7 * pend)
    assert tel.loc[pd.Timestamp("2024-01-31 23:00"), "c_op"] == pytest.approx(10_000 + 0.3 * pend)
    assert tel.loc[pd.Timestamp("2024-01-31 23:00"), "pending"] == 0.0
    assert res.ledger.pending == pytest.approx(24 * 10_000.3 * 0.035 / 8760, rel=1e-3)   # Feb 1 accrual stays pending
    assert res.ledger.book_gap() <= 1e-9 and res.errors == []


def test_entry_bar_stop_in_session():
    f = flat("2024-01-01", 3)
    set_bar(f, "2024-01-02 00:00", 100.0, 100.0, 90.0, 95.0)              # low 90 < stop 94.02
    set_from(f, "2024-01-02 01:00", 95.0)
    res = TrendV1Session(single()).run({"BTCUSDT": f}, daily={"BTCUSDT": dtab({"2024-01-01": (2.0, NAN, True)})})
    (_, tr), = res.trades
    assert tr.exit_reason == "intrabar_stop" and tr.bars_held == 1 and tr.entry_time == tr.exit_time
    assert res.tel["n_long"].max() == 0
    assert res.errors == [] and res.ledger.book_gap() <= 1e-9


def test_ratchet_applies_from_next_bar_only():
    f = flat("2024-01-01", 4)
    set_bar(f, "2024-01-02 05:00", 100.0, 130.0, 100.0, 100.0)            # peak 130
    set_from(f, "2024-01-03 00:00", 123.0)                                # opens below the ratcheted stop 124
    res = TrendV1Session(single()).run({"BTCUSDT": f}, daily={"BTCUSDT": dtab({
        "2024-01-01": (2.0, NAN, True), "2024-01-02": (2.0, NAN, False)})})
    ex = [e for e in res.events if e["type"] in ("gap_stop", "intrabar_stop")]
    assert len(ex) == 1 and ex[0]["type"] == "gap_stop" and ex[0]["time"] == pd.Timestamp("2024-01-03 00:00")
    assert ex[0]["price"] == pytest.approx(123.0 * (1 - S))
    tel = res.tel.set_index("time")
    assert tel.loc[pd.Timestamp("2024-01-02 23:00"), "n_long"] == 1                     # the 23:00 bar itself did not exit


def _three_coin_gap_scenario():
    btc, eth, bnb = (flat("2024-01-01", 4) for _ in range(3))
    set_from(btc, "2024-01-03 00:00", 80.0)                               # BTC gaps down at the same open ETH enters
    daily = {"BTCUSDT": dtab({"2024-01-01": (2.0, NAN, True), "2024-01-02": (2.0, NAN, False)}),
             "ETHUSDT": dtab({"2024-01-02": (2.0, NAN, True)}), "BNBUSDT": dtab({"2024-01-01": (2.0, NAN, False)})}
    return {"BTCUSDT": btc, "ETHUSDT": eth, "BNBUSDT": bnb}, daily


def test_gap_exit_frees_cash_before_queued_entry():
    frames, daily = _three_coin_gap_scenario()
    res = TrendV1Session(tri()).run(frames, daily=daily)
    at = [e for e in res.events if e["time"] == pd.Timestamp("2024-01-03 00:00")]
    assert [(e["symbol"], e["type"]) for e in at] == [("BTCUSDT", "gap_stop"), ("ETHUSDT", "entry")]
    assert at[1]["c_free"] == pytest.approx(at[0]["c_op"])                # ETH sees the cash the BTC exit just freed
    assert at[0]["pi_net"] < 0 and res.errors == []


def test_multi_coin_entries_in_config_order_sized_sequentially():
    frames = {s: flat("2024-01-01", 3) for s in C.PORTFOLIO_SYMBOLS}
    daily = {s: dtab({"2024-01-01": (2.0, NAN, True)}) for s in C.PORTFOLIO_SYMBOLS}
    rev = {s: frames[s] for s in reversed(C.PORTFOLIO_SYMBOLS)}           # dict order must not matter
    res = TrendV1Session(quad()).run(rev, daily=daily)
    ent = [e for e in res.events if e["type"] == "entry"]
    assert [e["symbol"] for e in ent] == list(C.PORTFOLIO_SYMBOLS)
    assert all(a["c_free"] > b["c_free"] and a["e_op"] > b["e_op"] for a, b in zip(ent, ent[1:]))   # remaining cash, marked E_op
    assert ent[0]["e_op"] == pytest.approx(40_000.0)
    for e in ent:
        assert e["qty"] * e["price"] * (1 + F) <= 0.25 * e["e_op"] + 1e-9
    assert res.errors == []


def test_skipped_entry_is_counted_not_raised():
    f = flat("2024-01-01", 3)
    res = TrendV1Session(single()).run({"BTCUSDT": f}, daily={"BTCUSDT": dtab({"2024-01-01": (NAN, NAN, True)})})
    assert res.skips == {"bad_atr": 1} and res.trades == [] and res.tel["n_long"].max() == 0


def test_missing_midnight_bar_drops_the_queue():
    f = flat("2024-01-01", 3)
    f = f[f["Time"] != pd.Timestamp("2024-01-02 00:00")].reset_index(drop=True)
    res = TrendV1Session(single()).run({"BTCUSDT": f}, daily={"BTCUSDT": dtab({"2024-01-01": (2.0, NAN, True)})})
    assert [e for e in res.events if e["type"] == "entry"] == []


def test_input_validation_and_align():
    f = flat("2024-01-01", 2)
    with pytest.raises(ValueError):
        TrendV1Session(tri()).run({"BTCUSDT": f}, daily={})
    g = f.iloc[1:].reset_index(drop=True)
    with pytest.raises(ValueError, match="differs"):
        TrendV1Session(C.TrendV1Config(mode="portfolio", symbols=TRI)).run(
            {"BTCUSDT": f, "ETHUSDT": g, "BNBUSDT": f}, daily={s: dtab({"2024-01-01": (1.0, 1.0, False)}) for s in TRI})
    a = align_frames({"A": f, "B": g})
    assert len(a["A"]) == len(a["B"]) == 47 and a["A"]["Time"].equals(a["B"]["Time"])


# ---- session: indicator path (single and 4 coins) --------------------------------------------------------------
def test_single_coin_conservation_and_invariants():
    res = TrendV1Session(single()).run({"BTCUSDT": walk(3)})
    tel = res.tel
    assert len(res.trades) >= 2 and res.ledger.bonus_swept > 0
    assert tel["book_gap"].max() <= 1e-9 and tel["coin_gap"].max() <= 1e-9 and res.errors == []
    assert (tel["c_op"] >= 0).all() and (tel["w_cf"].diff().dropna() >= 0).all()
    assert tel["e_total"].iloc[-1] == pytest.approx(tel["e_op"].iloc[-1] + tel["w_cf"].iloc[-1])
    assert res.config_hash == single().hash()


def test_four_coin_shared_pool_conservation():
    frames = {s: walk(i) for i, s in enumerate(C.PORTFOLIO_SYMBOLS)}
    res = TrendV1Session(quad()).run(frames)
    tel = res.tel
    assert res.capital == 40_000.0 and len(res.trades) >= 4
    assert tel["book_gap"].max() <= 1e-9 and tel["coin_gap"].max() <= 1e-9 and res.errors == []
    assert tel["n_long"].max() >= 2                                       # positions overlap on the shared pool
    assert (tel["c_op"] >= 0).all() and (tel["w_cf"].diff().dropna() >= 0).all()
    for e in (x for x in res.events if x["type"] == "entry"):
        assert e["qty"] * e["price"] * (1 + F) <= 0.25 * e["e_op"] + 1e-9 and e["qty"] * e["price"] * (1 + F) <= e["c_free"] + 1e-9


@pytest.mark.parametrize("days", [200, 300])
def test_no_lookahead_truncation(days):
    frames = {s: walk(i + 5) for i, s in enumerate(TRI)}
    cut = pd.Timestamp("2024-01-01") + pd.Timedelta(days=days)
    full = TrendV1Session(tri()).run(frames)
    part = TrendV1Session(tri()).run({s: f[f["Time"] < cut].reset_index(drop=True) for s, f in frames.items()})
    n = len(part.tel)
    assert n == 24 * days
    pd.testing.assert_frame_equal(part.tel, full.tel.iloc[:n])
    assert part.trades == [(s, t) for s, t in full.trades if t.exit_time < cut]
    assert part.events == [e for e in full.events if e["time"] < cut]


# ---- metrics ---------------------------------------------------------------------------------------------------
def fake_result(e_total, n_long=None, trades=(), w_cf=None, cap=10_000.0, errors=()):
    n = len(e_total)
    t = pd.date_range("2024-01-01", periods=n, freq="h")
    e_op = np.asarray(e_total, float) - (np.zeros(n) if w_cf is None else np.asarray(w_cf, float))
    tel = pd.DataFrame({"time": t, "e_op": e_op, "i_op": e_op / cap, "w_cf": np.zeros(n) if w_cf is None else w_cf,
                        "e_total": np.asarray(e_total, float), "n_long": np.zeros(n, int) if n_long is None else n_long,
                        "book_gap": 1e-12, "coin_gap": 0.0, "earn_swept_cum": np.arange(n) * 0.01,
                        "bonus_swept_cum": np.arange(n) * 0.5})
    tr = [("BTCUSDT", NS(pi_net=p, r_multiple=r, exit_time=t[i])) for i, (p, r) in enumerate(trades)]
    return NS(tel=tel, trades=tr, capital=cap, cost_mult=1.0, r_earn=0.0, config_hash="h", errors=list(errors))


def year_path():
    return np.interp(np.arange(8760), [0, 4000, 6000, 8759], [10_000.0, 12_000.0, 10_800.0, 11_000.0])


def test_metrics_values():
    nl = np.zeros(8760, int)
    nl[:2190] = 1
    r = fake_result(year_path(), n_long=nl, trades=[(300, 3.0), (100, 1.0), (-100, -1.0), (-50, -0.5)])
    m = M.run_metrics(r)
    assert m["years"] == pytest.approx(1.0)
    assert m["total_net_cagr"] == pytest.approx(0.10) and m["core_mdd"] == pytest.approx(0.10)
    assert m["calmar_ratio"] == pytest.approx(1.0)
    assert m["i_op_min"] == pytest.approx(1.0) and m["i_op_end"] == pytest.approx(1.1)
    assert m["profit_factor"] == pytest.approx(400 / 150) and m["win_rate"] == 0.5 and m["trade_count"] == 4
    assert m["avg_win_r"] == pytest.approx(2.0) and m["avg_loss_r"] == pytest.approx(-0.75)
    assert m["payoff_ratio"] == pytest.approx(2.0 / 0.75)
    assert m["time_in_market_pct"] == pytest.approx(25.0)
    assert m["max_book_gap"] == pytest.approx(1e-12) and m["max_coin_gap"] == 0.0 and m["errors"] == 0
    assert m["earn_swept"] == pytest.approx(8759 * 0.01) and m["bonus_3r_swept"] == pytest.approx(8759 * 0.5)
    assert m["buy_and_hold_cagr"] is None


def test_metrics_wallet_and_score_from():
    w = np.zeros(8760)
    w[4000:] = 500.0
    path = year_path()
    r = fake_result(path, w_cf=w)
    m = M.run_metrics(r)
    assert m["wallet_end"] == 500.0 and m["annualized_wallet_yield"] == pytest.approx(500 / 10_000 / 1.0)
    sf = r.tel["time"].iloc[4000]
    m2 = M.run_metrics(r, score_from=sf)
    years = 4760 / 8760
    assert m2["years"] == pytest.approx(years)
    assert m2["total_net_cagr"] == pytest.approx((11_000 / path[3999]) ** (1 / years) - 1)
    assert m2["core_mdd"] == pytest.approx((12_000 - 10_800) / 12_000)
    assert m2["bonus_3r_swept"] == pytest.approx((8759 - 3999) * 0.5)
    with pytest.raises(ValueError):
        M.run_metrics(r, score_from="2030-01-01")


def test_metrics_edge_cases():
    r = fake_result(np.full(100, 10_000.0))
    m = M.run_metrics(r)
    assert m["profit_factor"] == 0.0 and m["win_rate"] == 0.0 and m["payoff_ratio"] == 0.0 and m["calmar_ratio"] == 0.0
    assert m["trade_count"] == 0 and m["core_mdd"] == 0.0
    up = fake_result(np.linspace(10_000, 10_500, 100), trades=[(50, 1.0), (30, 0.6)])
    m = M.run_metrics(up)
    assert m["core_mdd"] == 0.0 and m["calmar_ratio"] == math.inf and m["profit_factor"] == math.inf
    assert m["payoff_ratio"] == math.inf and m["avg_loss_r"] == 0.0
    dn = fake_result(np.linspace(10_000, 9_500, 100), trades=[(-50, -1.0)])
    m = M.run_metrics(dn)
    assert m["profit_factor"] == 0.0 and m["total_net_cagr"] < 0 and m["calmar_ratio"] < 0 and m["avg_win_r"] == 0.0
    assert M.run_metrics(fake_result(np.full(10, 10_000.0), errors=["x"]))["errors"] == 1


def test_buy_and_hold():
    n = 8760
    t = pd.date_range("2024-01-01", periods=n, freq="h")
    a = np.interp(np.arange(n), [0, 4000, n - 1], [100.0, 50.0, 200.0])
    frames = {}
    for sym, close in (("A", a), ("B", np.full(n, 100.0))):
        o = np.r_[100.0, close[:-1]]
        frames[sym] = pd.DataFrame({"Time": t, "Open": o, "High": close, "Low": close, "Close": close, "Volume": 1.0})
    cagr, mdd = M.buy_and_hold(frames, 2_000.0)
    assert cagr == pytest.approx(3_000 / 2_000 - 1) and mdd == pytest.approx(0.25)
    cagr2, _ = M.buy_and_hold({"A": frames["A"]}, 1_000.0)
    assert cagr2 == pytest.approx(1.0)
    res = fake_result(year_path())
    assert M.run_metrics(res, frames=frames)["buy_and_hold_mdd"] == pytest.approx(0.25)


# ---- gates -----------------------------------------------------------------------------------------------------
def gm(cost=1.0, **kw):
    d = dict(cost_mult=cost, r_earn=0.0, core_mdd=0.10, i_op_min=0.95, i_op_end=1.10, total_net_cagr=0.20,
             calmar_ratio=2.0, profit_factor=2.0, max_book_gap=1e-12, max_coin_gap=0.0, errors=0)
    d.update(kw)
    return d


def verdict(base=None, stress=None):
    return M.gates(gm(1.0, **(base or {})), gm(1.5, **(stress or {})))


def test_gates_all_pass_and_go():
    g = verdict()
    assert g == {"g1_mdd": True, "g2_iop": True, "g3_cagr": True, "g4_calmar_pf": True, "g5_conservation": True, "go": True}


@pytest.mark.parametrize("gate,side,key,ok,bad", [
    ("g1_mdd", "base", "core_mdd", 0.20, 0.2000001),
    ("g1_mdd", "stress", "core_mdd", 0.22, 0.2200001),
    ("g2_iop", "base", "i_op_min", 0.85, 0.8499999),
    ("g2_iop", "base", "i_op_end", 1.00, 0.9999999),
    ("g3_cagr", "base", "total_net_cagr", 0.15, 0.1499999),
    ("g3_cagr", "stress", "total_net_cagr", 0.12, 0.1199999),
    ("g4_calmar_pf", "base", "calmar_ratio", 1.00, 0.9999999),
    ("g4_calmar_pf", "base", "profit_factor", 1.60, 1.5999999),
    ("g4_calmar_pf", "stress", "profit_factor", 1.40, 1.3999999),
    ("g5_conservation", "base", "max_book_gap", 1e-9, 1.0000001e-9),
    ("g5_conservation", "base", "max_coin_gap", 1e-9, 1.0000001e-9),
    ("g5_conservation", "stress", "max_book_gap", 1e-9, 1.0000001e-9),
    ("g5_conservation", "stress", "max_coin_gap", 1e-9, 1.0000001e-9),
    ("g5_conservation", "base", "errors", 0, 1),
    ("g5_conservation", "stress", "errors", 0, 1)])
def test_gate_boundaries(gate, side, key, ok, bad):
    g_ok = verdict(**{side: {key: ok}})
    assert g_ok[gate] and g_ok["go"]
    g_bad = verdict(**{side: {key: bad}})
    assert not g_bad[gate] and not g_bad["go"]
    assert sum(not v for k, v in g_bad.items() if k != "go") == 1          # only that gate flips


def test_gate_scope_per_cost():
    # gate 2 is judged on the base run only; stress calmar is not a gate; stress MDD / CAGR / PF are
    assert verdict(stress={"i_op_min": 0.5, "i_op_end": 0.5, "calmar_ratio": 0.0})["go"]
    assert not verdict(stress={"profit_factor": 1.3})["go"]
    assert verdict(base={"core_mdd": 0.0, "calmar_ratio": math.inf, "profit_factor": math.inf})["go"]


def test_gates_reject_wrong_runs():
    with pytest.raises(ValueError):
        M.gates(gm(1.5), gm(1.5))
    with pytest.raises(ValueError):
        M.gates(gm(1.0), gm(1.0))
    with pytest.raises(ValueError):
        M.gates(gm(1.0, r_earn=0.035), gm(1.5))


def test_end_to_end_gates_on_synthetic_runs():
    frames = {"BTCUSDT": walk(3)}
    base = M.run_metrics(TrendV1Session(single(r_earn=0.0)).run(frames), frames)
    stress = M.run_metrics(TrendV1Session(single(cost_mult=1.5, r_earn=0.0)).run(frames), frames)
    assert base["max_book_gap"] <= 1e-9 and stress["errors"] == 0
    assert stress["total_net_cagr"] < base["total_net_cagr"]              # higher costs reduce the return
    g = M.gates(base, stress)
    assert set(g) == {"g1_mdd", "g2_iop", "g3_cagr", "g4_calmar_pf", "g5_conservation", "go"} and g["g5_conservation"]
