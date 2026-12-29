"""Trend v2 M2: position cycle, stops, two-vault ledger, union-timestamp session, metrics and gates. Synthetic data only."""
import math
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.trend_v2 import allocator as A
from grid_bot.strategy.trend_v2 import config as C
from grid_bot.strategy.trend_v2.indicators import daily_momentum_table
from grid_bot.strategy.trend_v2.ledger import Ledger
from grid_bot.strategy.trend_v2.metrics import benchmark, calmar, compute_metrics, gates, profit_factor, years_of
from grid_bot.strategy.trend_v2.position import ClosedCycle, Position
from grid_bot.strategy.trend_v2.session import run_session

S, F = C.SLIPPAGE, C.TAKER_FEE
T0 = pd.Timestamp("2024-01-01")      # a Monday; Sundays are Jan 7, 14, 21, 28


def ts(s):
    return pd.Timestamp(s)


def flat_frame(start="2024-01-01", days=28, price=100.0, drop=()):
    t = pd.date_range(ts(start), periods=days * 24, freq="h")
    df = pd.DataFrame({"Time": t, "Open": price, "High": price, "Low": price, "Close": price, "Volume": 1.0})
    if len(drop):
        df = df[~df["Time"].isin([ts(x) for x in drop])].reset_index(drop=True)
    return df


def set_bar(df, when, o=None, h=None, l=None, c=None):
    m = df["Time"] == ts(when)
    assert m.any()
    for col, v in (("Open", o), ("High", h), ("Low", l), ("Close", c)):
        if v is not None:
            df.loc[m, col] = v


def set_from(df, when, price):
    m = df["Time"] >= ts(when)
    df.loc[m, ["Open", "High", "Low", "Close"]] = price


def fake_table(df, m_fn, sigma_fn=lambda d: 0.5, atr=2.0):
    """Hand-made daily table for complete days: close > sma, warm_ready, chosen momentum and volatility."""
    cnt = df.groupby(df["Time"].dt.normalize())["Time"].count()
    days = pd.DatetimeIndex(cnt[cnt == 24].index, name="day")
    return pd.DataFrame({"close": 100.0, "m_score": [m_fn(d) for d in days], "sma_100d": 1.0,
                         "sigma_ann": [sigma_fn(d) for d in days], "atr_14d": atr, "warm_ready": True}, index=days)


def week(d):
    return (d - T0).days // 7


def cfg(*symbols, cost=1.0):
    return C.TrendV2Config(symbols=tuple(symbols), cost_mult=cost)


def run(frames, tables, *symbols, cost=1.0):
    res = run_session(frames, cfg(*symbols, cost=cost), tables)
    conserved(res)
    return res


def conserved(res):
    assert res.errors == []
    assert res.telemetry["book_gap"].max() <= 1e-9 and res.telemetry["coin_gap"].max() <= 1e-9
    assert res.telemetry["c_op"].min() >= -1e-9
    assert (res.telemetry["w_cf"].diff().dropna() >= 0).all()


def trades(res):
    return pd.DataFrame(res.trades)


# ---------------- position ----------------
def test_position_enter_and_stop_init():
    p = Position("BTCUSDT", F, S)
    cost = p.enter(ts("2024-01-08"), 100.0, 10.0, 2.0)
    assert cost == pytest.approx(10 * 100 * (1 + S) * (1 + F))
    assert p.p_peak == pytest.approx(100 * (1 + S)) and p.p_stop == pytest.approx(100 * (1 + S) - 6.0)
    assert p.remaining_cost_basis == pytest.approx(cost) and p.cycle_total_cost == pytest.approx(cost) and p.bars_held == 1
    with pytest.raises(ValueError):
        p.enter(ts("2024-01-08"), 100.0, 1.0, 2.0)


def test_position_trim_topup_proportional_basis_and_pi():
    p = Position("BTCUSDT", F, S)
    c1 = p.enter(ts("2024-01-08"), 100.0, 10.0, 2.0)
    stop0 = p.p_stop
    net_t = p.trim(110.0, 4.0)
    assert net_t == pytest.approx(4 * 110 * (1 - S) * (1 - F))
    assert p.qty == pytest.approx(6.0) and p.remaining_cost_basis == pytest.approx(c1 * 0.6)
    assert p.cycle_total_cost == pytest.approx(c1) and p.p_stop == stop0       # trim leaves the stop alone
    c2 = p.top_up(120.0, 2.0, 50.0)                                           # huge ATR must not lower the stop
    assert c2 == pytest.approx(2 * 120 * (1 + S) * (1 + F)) and p.p_stop == stop0
    assert p.qty == pytest.approx(8.0) and p.cycle_total_cost == pytest.approx(c1 + c2)
    assert p.remaining_cost_basis == pytest.approx(c1 * 0.6 + c2) and p.p_peak == pytest.approx(120 * (1 + S))
    p.bars_held = 5
    net, cyc = p.close(ts("2024-01-15"), 130.0, "full_exit")
    assert net == pytest.approx(8 * 130 * (1 - S) * (1 - F))
    assert cyc.total_cost == pytest.approx(c1 + c2) and cyc.total_proceeds == pytest.approx(net_t + net)
    assert cyc.pi_cycle == pytest.approx(net_t + net - c1 - c2) and cyc.return_pct == pytest.approx(cyc.pi_cycle / (c1 + c2))
    assert cyc.bars_held == 5 and cyc.exit_reason == "full_exit" and cyc.entry_ts == ts("2024-01-08")
    assert not p.holding and p.qty == 0.0
    with pytest.raises(ValueError):
        p.close(ts("2024-01-16"), 1.0, "full_exit")


def test_position_trim_bounds():
    p = Position("BTCUSDT", F, S)
    p.enter(ts("2024-01-08"), 100.0, 10.0, 2.0)
    for q in (0.0, 10.0, 11.0, -1.0):
        with pytest.raises(ValueError):
            p.trim(100.0, q)


def test_position_ratchet_monotonic_and_hits():
    p = Position("BTCUSDT", F, S)
    p.enter(ts("2024-01-08"), 100.0, 1.0, 2.0)
    s0 = p.p_stop
    p.update_peak(120.0)
    p.ratchet(2.0)
    assert p.p_stop == pytest.approx(114.0)
    p.ratchet(20.0)                                  # lower candidate: ignored
    p.ratchet(float("nan"))
    assert p.p_stop == pytest.approx(114.0) and p.p_stop > s0
    assert p.gap_hit(114.0) and not p.gap_hit(114.01) and p.intrabar_hit(114.0) and not p.intrabar_hit(114.01)


# ---------------- ledger ----------------
def test_ledger_sweep_clamp():
    L = Ledger(10_000.0, 0.20)
    assert L.sweep(1000.0, 10_500.0) == pytest.approx(200.0)          # 20% of profit, room 500
    assert (L.c_op, L.w_cf) == (pytest.approx(9_800.0), pytest.approx(200.0))
    L = Ledger(10_000.0, 0.20)
    assert L.sweep(1000.0, 10_100.0) == pytest.approx(100.0)          # clamped by E_op - C_0
    assert Ledger(10_000.0, 0.20).sweep(1000.0, 10_000.0) == 0.0     # E_op == C_0
    assert Ledger(10_000.0, 0.20).sweep(1000.0, 9_000.0) == 0.0      # below C_0
    assert Ledger(10_000.0, 0.20).sweep(0.0, 12_000.0) == 0.0 and Ledger(10_000.0, 0.20).sweep(-5.0, 12_000.0) == 0.0


def test_ledger_book_and_guards():
    L = Ledger(10_000.0, 0.20)
    L.buy(4000.0)
    L.sell(1500.0)
    assert L.book_gap() == 0.0 and L.c_op == pytest.approx(7500.0)
    with pytest.raises(ValueError):
        L.buy(8000.0)
    with pytest.raises(ValueError):
        L.sell(-1.0)
    with pytest.raises(ValueError):
        Ledger(0.0, 0.2)


# ---------------- session: (1) staggered listing ----------------
def test_staggered_union_listing():
    btc, eth = flat_frame(), flat_frame(start="2024-01-09", days=20)
    tabs = {"BTCUSDT": fake_table(btc, lambda d: 2.0), "ETHUSDT": fake_table(eth, lambda d: 1.0)}
    res = run({"BTCUSDT": btc, "ETHUSDT": eth}, tabs, "BTCUSDT", "ETHUSDT")
    assert res.telemetry.index[0] == T0 and len(res.telemetry) == 28 * 24      # BTC history not truncated
    tr = trades(res)
    assert tr[tr.symbol == "BTCUSDT"].iloc[0]["ts"] == ts("2024-01-08 00:00")
    e = tr[tr.symbol == "ETHUSDT"]
    assert e.iloc[0]["ts"] == ts("2024-01-15 00:00")        # first Sunday evaluation after its first complete day
    assert res.telemetry.loc[ts("2024-01-08"):ts("2024-01-14 23:00"), "n_pos"].max() == 1


# ---------------- (2) sells fund same-open buys ----------------
def test_full_exit_funds_same_open_enter():
    fr = {s: flat_frame() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    m = {"BTCUSDT": lambda d: 3.0 if week(d) == 0 else -1.0, "ETHUSDT": lambda d: 2.0,
         "SOLUSDT": lambda d: -1.0 if week(d) == 0 else 1.0}
    tabs = {s: fake_table(fr[s], m[s], lambda d: 0.3125) for s in fr}              # w = 0.48 each
    res = run(fr, tabs, "BTCUSDT", "ETHUSDT", "SOLUSDT")
    tr = trades(res)
    mon = tr[tr.ts == ts("2024-01-15 00:00")]
    assert list(mon.kind) == ["FULL_EXIT", "ENTER"] and list(mon.symbol) == ["BTCUSDT", "SOLUSDT"]
    assert mon.iloc[1]["cash"] > 4500.0               # cash before the sale was about 4% of equity: the sale paid for it
    assert res.telemetry["c_op"].min() >= -1e-9
    assert not tr[(tr.symbol == "ETHUSDT") & (tr.ts == ts("2024-01-15"))].shape[0]    # ETH stays HOLD


def test_trim_funds_same_open_top_up_order():
    fr = {s: flat_frame() for s in ("BTCUSDT", "ETHUSDT")}
    tabs = {"BTCUSDT": fake_table(fr["BTCUSDT"], lambda d: 3.0, lambda d: 0.3125 if week(d) == 0 else 1.5),
            "ETHUSDT": fake_table(fr["ETHUSDT"], lambda d: 2.0, lambda d: 0.5 if week(d) == 0 else 0.3125)}
    res = run(fr, tabs, "BTCUSDT", "ETHUSDT")
    tr = trades(res)
    mon = tr[tr.ts == ts("2024-01-15 00:00")]
    assert list(mon.kind) == ["TRIM", "TOP_UP"] and list(mon.side) == ["SELL", "BUY"]
    assert mon.iloc[0]["qty"] == pytest.approx(0.38 * 9990 / 100, abs=0.3)
    assert mon.iloc[1]["qty"] == pytest.approx(0.18 * 9990 / 100, abs=0.3)
    last = res.telemetry.iloc[-1]
    assert last["n_pos"] == 2


def test_profit_close_sweeps_20_percent():
    a, b = flat_frame(), flat_frame()
    set_from(a, "2024-01-09", 130.0)
    tabs = {"BTCUSDT": fake_table(a, lambda d: 2.0 if week(d) == 0 else -1.0, lambda d: 0.3125),
            "ETHUSDT": fake_table(b, lambda d: -1.0)}
    res = run({"BTCUSDT": a, "ETHUSDT": b}, tabs, "BTCUSDT", "ETHUSDT")
    cyc = res.cycles[0]
    assert cyc.exit_reason == "full_exit" and cyc.pi_cycle > 1000
    tr = trades(res)
    sell = tr[tr.kind == "FULL_EXIT"].iloc[0]
    assert sell["sweep"] == pytest.approx(0.20 * cyc.pi_cycle)
    assert res.telemetry["w_cf"].iloc[-1] == pytest.approx(0.20 * cyc.pi_cycle)
    assert res.telemetry["e_op"].iloc[-1] > C.CAPITAL


def test_sweep_never_pushes_e_op_below_c0():
    a, b = flat_frame(), flat_frame()
    set_from(a, "2024-01-09", 103.0)             # small win: pi positive but E_op - C_0 below 20% of pi
    tabs = {"BTCUSDT": fake_table(a, lambda d: 2.0 if week(d) == 0 else -1.0, lambda d: 0.3125),
            "ETHUSDT": fake_table(b, lambda d: -1.0)}
    res = run({"BTCUSDT": a, "ETHUSDT": b}, tabs, "BTCUSDT", "ETHUSDT")
    sw = trades(res).query("kind == 'FULL_EXIT'").iloc[0]["sweep"]
    cyc = res.cycles[0]
    assert sw == pytest.approx(min(0.2 * cyc.pi_cycle, res.telemetry["e_op"].iloc[-1] + sw - C.CAPITAL))
    assert res.telemetry["e_op"].iloc[-1] >= C.CAPITAL - 1e-9 or sw == 0.0


# ---------------- (5) stops ----------------
def one_coin(setup, m_fn=lambda d: 2.0, sigma_fn=lambda d: 0.5, atr=2.0):
    a = flat_frame()
    setup(a)
    tabs = {"BTCUSDT": fake_table(a, m_fn, sigma_fn, atr)}
    return run({"BTCUSDT": a}, tabs, "BTCUSDT")


def test_gap_stop_cancels_queued_top_up_and_stays_flat():
    def setup(a):
        set_bar(a, "2024-01-15 00:00", o=90.0, h=90.0, l=90.0, c=90.0)
    res = one_coin(setup, sigma_fn=lambda d: 0.5 if week(d) == 0 else 0.3125)     # week 1 queues a TOP_UP
    tr = trades(res)
    assert list(tr.kind) == ["ENTER", "GAP_STOP", "ENTER"]
    assert tr.iloc[1]["ts"] == ts("2024-01-15 00:00") and tr.iloc[2]["ts"] == ts("2024-01-22 00:00")
    stop = tr.iloc[1]
    assert stop["raw_price"] == 90.0 and stop["cash"] == pytest.approx(stop["qty"] * 90 * (1 - S) * (1 - F))
    assert res.cycles[0].exit_reason == "gap_stop" and res.cycles[0].pi_cycle < 0
    assert res.telemetry.loc[ts("2024-01-15"):ts("2024-01-21 23:00"), "n_pos"].max() == 0


def test_intrabar_stop_price_and_flat_until_sunday():
    def setup(a):
        set_bar(a, "2024-01-10 10:00", l=90.0)
    res = one_coin(setup)
    tr = trades(res)
    st = tr[tr.kind == "INTRABAR_STOP"].iloc[0]
    p_stop = 100 * (1 + S) - 6.0
    assert st["ts"] == ts("2024-01-10 10:00") and st["raw_price"] == pytest.approx(p_stop)
    assert st["cash"] == pytest.approx(st["qty"] * p_stop * (1 - S) * (1 - F))
    assert res.cycles[0].exit_reason == "intrabar_stop"
    assert res.telemetry.loc[ts("2024-01-10 10:00"):ts("2024-01-14 23:00"), "n_pos"].max() == 0
    assert tr[tr.kind == "ENTER"].iloc[1]["ts"] == ts("2024-01-15 00:00")           # back in at the next Monday only


def test_ratchet_takes_effect_next_bar():
    def setup(a):
        set_bar(a, "2024-01-09 10:00", h=120.0)
        set_bar(a, "2024-01-10 00:00", o=110.0, h=110.0, l=110.0, c=110.0)
    res = one_coin(setup)
    tr = trades(res)
    assert list(tr.kind)[:2] == ["ENTER", "GAP_STOP"]
    g = tr.iloc[1]
    assert g["ts"] == ts("2024-01-10 00:00") and g["raw_price"] == 110.0           # stop was 120 - 3 x 2 = 114 after the 23:00 ratchet
    # same price move before the ratchet does not stop the position
    def setup2(a):
        set_bar(a, "2024-01-09 10:00", h=120.0)
        set_bar(a, "2024-01-09 20:00", o=110.0, h=110.0, l=110.0, c=110.0)
    r2 = one_coin(setup2)
    assert not (trades(r2).kind == "GAP_STOP").any() or trades(r2).query("kind == 'GAP_STOP'").iloc[0]["ts"] >= ts("2024-01-10")


# ---------------- (6) missing bars ----------------
def test_missing_bar_pending_executes_next_present_bar():
    btc = flat_frame()
    eth = flat_frame(drop=["2024-01-08 00:00"])
    tabs = {"BTCUSDT": fake_table(btc, lambda d: -1.0), "ETHUSDT": fake_table(eth, lambda d: 2.0)}
    res = run({"BTCUSDT": btc, "ETHUSDT": eth}, tabs, "BTCUSDT", "ETHUSDT")
    assert ts("2024-01-08 00:00") in res.telemetry.index                               # union keeps the bar
    assert trades(res).iloc[0]["ts"] == ts("2024-01-08 01:00")


def test_pending_order_superseded_by_next_sunday():
    btc = flat_frame()
    gone = [t for t in pd.date_range("2024-01-08", "2024-01-14 23:00", freq="h")]
    eth = flat_frame(drop=gone)
    tabs = {"BTCUSDT": fake_table(btc, lambda d: -1.0), "ETHUSDT": fake_table(eth, lambda d: 2.0)}
    res = run({"BTCUSDT": btc, "ETHUSDT": eth}, tabs, "BTCUSDT", "ETHUSDT")
    tr = trades(res)
    assert tr.iloc[0]["ts"] == ts("2024-01-22 00:00")          # Jan 7 order never ran; Jan 14 evaluation had no ETH row


def test_missing_bars_carry_forward_mark():
    btc = flat_frame(drop=pd.date_range("2024-01-10 10:00", "2024-01-10 14:00", freq="h"))
    set_from(btc, "2024-01-10 09:00", 105.0)
    eth = flat_frame()
    tabs = {"BTCUSDT": fake_table(btc, lambda d: 2.0), "ETHUSDT": fake_table(eth, lambda d: -1.0)}
    res = run({"BTCUSDT": btc, "ETHUSDT": eth}, tabs, "BTCUSDT", "ETHUSDT")
    q = trades(res).iloc[0]["qty"]
    row = res.telemetry.loc[ts("2024-01-10 12:00")]
    assert row["e_op"] == pytest.approx(row["c_op"] + q * 105.0)


def test_held_coin_without_row_is_sold():
    btc = flat_frame(drop=pd.date_range("2024-01-14 05:00", "2024-01-14 05:00", freq="h"))     # Jan 14 incomplete
    eth = flat_frame()
    tabs = {"BTCUSDT": fake_table(btc, lambda d: 2.0), "ETHUSDT": fake_table(eth, lambda d: -1.0)}
    res = run({"BTCUSDT": btc, "ETHUSDT": eth}, tabs, "BTCUSDT", "ETHUSDT")
    assert list(trades(res).kind)[:2] == ["ENTER", "FULL_EXIT"]


# ---------------- (7)(8) real indicators: truncation and conservation ----------------
def random_frame(days, seed, drift=0.006, vol=0.02, start="2023-09-01"):
    rng = np.random.default_rng(seed)
    c = 100.0 * np.cumprod(1 + rng.normal(drift, vol, days * 24) / 4.9)
    t = pd.date_range(ts(start), periods=days * 24, freq="h")
    o = np.concatenate([[100.0], c[:-1]])
    return pd.DataFrame({"Time": t, "Open": o, "High": np.maximum(o, c) * 1.002, "Low": np.minimum(o, c) * 0.998, "Close": c, "Volume": 1.0})


def real_run(frames, syms=("BTCUSDT", "ETHUSDT", "BNBUSDT")):
    return run_session(frames, cfg(*syms), None)


def test_truncation_no_lookahead_and_conservation():
    fr = {"BTCUSDT": random_frame(260, 1), "ETHUSDT": random_frame(260, 2), "BNBUSDT": random_frame(200, 3, start="2023-10-20")}
    full = real_run(fr)
    assert len(full.trades) > 2 and len(full.cycles) >= 1
    conserved(full)
    cut = ts("2023-09-01") + pd.Timedelta(days=210)
    cut_fr = {k: v[v["Time"] < cut].reset_index(drop=True) for k, v in fr.items()}
    part = real_run(cut_fr)
    conserved(part)
    cols = ["c_op", "w_cf", "e_op", "e_total", "n_pos"]
    pd.testing.assert_frame_equal(full.telemetry.loc[part.telemetry.index, cols], part.telemetry[cols])
    a = [t for t in full.trades if t["ts"] < cut]
    assert [(t["ts"], t["symbol"], t["kind"], t["qty"]) for t in a] == [(t["ts"], t["symbol"], t["kind"], t["qty"]) for t in part.trades]
    pert = {k: v.copy() for k, v in fr.items()}
    for v in pert.values():
        v.loc[v["Time"] >= cut, ["Open", "High", "Low", "Close"]] *= 3.0
    alt = real_run(pert)
    pd.testing.assert_frame_equal(full.telemetry.loc[part.telemetry.index, cols], alt.telemetry.loc[part.telemetry.index, cols])


def test_stress_costs_lower_equity():
    fr = {"BTCUSDT": random_frame(220, 4), "ETHUSDT": random_frame(220, 5)}
    a = run_session(fr, cfg("BTCUSDT", "ETHUSDT"), None)
    b = run_session(fr, cfg("BTCUSDT", "ETHUSDT", cost=1.5), None)
    assert a.config_hash != b.config_hash and b.telemetry["e_total"].iloc[-1] < a.telemetry["e_total"].iloc[-1]


def test_session_input_errors():
    with pytest.raises(ValueError):
        run_session({}, cfg("BTCUSDT"), None)
    with pytest.raises(ValueError):
        run_session({"BTCUSDT": flat_frame().drop(columns=["Volume"])}, cfg("BTCUSDT"), None)
    d = flat_frame()
    with pytest.raises(ValueError):
        run_session({"BTCUSDT": pd.concat([d, d.iloc[:1]])}, cfg("BTCUSDT"), None)


# ---------------- metrics ----------------
def fake_result(e_total, e_op=None, w_cf=None, cycles=(), start="2024-01-01", book=0.0, coin=0.0, errors=()):
    idx = pd.date_range(start, periods=len(e_total), freq="h")
    e_total = np.asarray(e_total, float)
    tel = pd.DataFrame({"c_op": 0.0, "w_cf": 0.0 if w_cf is None else w_cf, "e_op": e_total if e_op is None else e_op,
                        "e_total": e_total, "book_gap": book, "coin_gap": coin, "n_pos": 0}, index=idx)
    return SimpleNamespace(telemetry=tel, cycles=list(cycles), errors=list(errors))


def cyc(pi, exit_ts="2024-01-02"):
    return ClosedCycle("BTCUSDT", ts("2024-01-01"), ts(exit_ts), 100.0, 100.0 + pi, pi, pi / 100.0, 1, "full_exit")


def test_metric_formulas():
    e = [10_000.0, 11_000.0, 8_800.0, 9_900.0]
    r = fake_result(e, e_op=[10_000.0, 9_000.0, 8_800.0, 9_500.0], w_cf=[0.0, 0.0, 0.0, 100.0], cycles=[cyc(30.0), cyc(-10.0)])
    m = compute_metrics(r)
    yrs = (3 * 3600 + 3600) / (365 * 86400.0)
    assert m["years"] == pytest.approx(yrs)
    assert m["total_net_cagr"] == pytest.approx((9_900 / 10_000) ** (1 / yrs) - 1)
    assert m["core_mdd"] == pytest.approx((11_000 - 8_800) / 11_000)
    assert m["i_op_min"] == pytest.approx(0.88) and m["i_op_end"] == pytest.approx(0.95)
    assert m["profit_factor"] == pytest.approx(3.0) and m["calmar_ratio"] == pytest.approx(m["total_net_cagr"] / m["core_mdd"])
    assert m["wallet_end"] == 100.0 and m["annualized_wallet_yield"] == pytest.approx(100 / 10_000 / yrs)
    assert m["max_book_gap"] == 0.0 and m["n_cycles"] == 2


def test_score_from_start_equity_and_scored_cycles():
    e = [10_000.0, 12_000.0, 12_000.0, 13_200.0]
    r = fake_result(e, cycles=[cyc(50.0, "2024-01-01 00:00"), cyc(-20.0, "2024-01-01 02:00")], w_cf=[0.0, 0.0, 500.0, 500.0])
    m = compute_metrics(r, score_from=ts("2024-01-01 02:00"))
    assert m["e_start"] == 12_000.0 and m["n_cycles"] == 1 and m["profit_factor"] == 0.0
    assert m["years"] == pytest.approx(years_of(ts("2024-01-01 02:00"), ts("2024-01-01 03:00")))
    assert m["annualized_wallet_yield"] == pytest.approx((500.0 - 0.0) / 10_000 / m["years"])
    m0 = compute_metrics(r, score_from=ts("2024-01-01 00:00"))
    assert m0["e_start"] == C.CAPITAL
    with pytest.raises(ValueError):
        compute_metrics(r, score_from=ts("2025-01-01"))


def test_calmar_and_pf_edges():
    assert calmar(0.1, 0.0) == math.inf and calmar(0.0, 0.0) == 0.0 and calmar(-0.1, 0.0) == 0.0
    assert calmar(-0.1, 0.2) == pytest.approx(-0.5)
    assert profit_factor([5, 3]) == math.inf and profit_factor([-1, -2]) == 0.0 and profit_factor([]) == 0.0
    assert profit_factor([6, -2, -1]) == pytest.approx(2.0)


def test_never_below_peak_mdd_zero():
    m = compute_metrics(fake_result([10_000.0, 10_100.0, 10_200.0]))
    assert m["core_mdd"] == 0.0 and m["calmar_ratio"] == math.inf


def test_benchmark_equal_weight_listed_coins():
    a = flat_frame(days=2)
    a["Close"] = np.linspace(100, 148, 48)
    b = flat_frame(days=2)
    b["Close"] = 100.0
    late = flat_frame(start="2024-01-02", days=1)
    out = benchmark({"A": a, "B": b, "L": late}, a["Time"].iloc[0], a["Time"].iloc[-1])
    assert out["bh_coins"] == 2                                       # the late listing is excluded
    yrs = years_of(a["Time"].iloc[0], a["Time"].iloc[-1])
    assert out["bh_cagr"] == pytest.approx((0.5 * 1.48 + 0.5) ** (1 / yrs) - 1) and out["bh_mdd"] == 0.0


# ---------------- (9) gate boundaries ----------------
def R(**kw):
    d = dict(core_mdd=0.10, i_op_min=0.90, i_op_end=1.10, total_net_cagr=0.20, calmar_ratio=2.0, profit_factor=2.0,
             max_book_gap=0.0, max_coin_gap=0.0, n_errors=0)
    d.update(kw)
    return d


def test_gates_all_pass_and_exact_boundaries():
    assert gates(R(), R())["pass"]
    exact_base = R(core_mdd=0.20, i_op_min=0.80, i_op_end=1.00, total_net_cagr=0.15, calmar_ratio=1.00, profit_factor=1.50)
    exact_stress = R(core_mdd=0.22, total_net_cagr=0.12, profit_factor=1.35, max_book_gap=1e-9, max_coin_gap=1e-9)
    g = gates(exact_base, exact_stress)
    assert g == {"G1": True, "G2": True, "G3": True, "G4": True, "G5": True, "pass": True}


@pytest.mark.parametrize("base,stress,gate", [
    (dict(core_mdd=0.2001), {}, "G1"), ({}, dict(core_mdd=0.2201), "G1"),
    (dict(i_op_min=0.7999), {}, "G2"), (dict(i_op_end=0.9999), {}, "G2"),
    (dict(total_net_cagr=0.1499), {}, "G3"), ({}, dict(total_net_cagr=0.1199), "G3"),
    (dict(calmar_ratio=0.9999), {}, "G4"), (dict(profit_factor=1.4999), {}, "G4"), ({}, dict(profit_factor=1.3499), "G4"),
    (dict(max_book_gap=1.1e-9), {}, "G5"), ({}, dict(max_coin_gap=1.1e-9), "G5"), ({}, dict(n_errors=1), "G5"),
])
def test_gates_just_outside_fail_one_gate(base, stress, gate):
    g = gates(R(**base), R(**stress))
    assert not g[gate] and not g["pass"]
    assert all(g[k] for k in ("G1", "G2", "G3", "G4", "G5") if k != gate)


def test_g2_ignores_stress_run():
    assert gates(R(), R(i_op_min=0.1, i_op_end=0.1))["G2"]


def test_stop_levels_are_locked_constants():
    assert C.ATR_STOP_MULT == 3.0 and C.SWEEP_SHARE == 0.20
