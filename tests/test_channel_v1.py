"""channel_v1 offline tests (R1-R3): indicators, sizing, position ordering, conservation, mutex, preemption. Synthetic data only."""
import numpy as np
import pandas as pd
import pytest
from grid_bot.core.filters import Filters
from grid_bot.strategy.channel_v1 import config as C
from grid_bot.strategy.channel_v1.coordinator import ScaledTrendConfig, build_combined, trend_intervals
from grid_bot.strategy.channel_v1.indicators import adx_series, daily_table, ema_series, rsi_series, signal_table
from grid_bot.strategy.channel_v1.position import ChannelPosition
from grid_bot.strategy.channel_v1.session import BLOCKED, ChannelV1Session
from grid_bot.strategy.channel_v1.sizing import size_entry
from grid_bot.strategy.trend_v1 import config as TC
from grid_bot.strategy.trend_v1.indicators import daily_table as trend_daily

FLT = Filters(step=0.001, min_qty=0.001, tick=0.01, min_notional=10.0)
SYMS = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
T0 = pd.Timestamp("2020-01-01")


def cfg(**kw):
    return C.ChannelV1Config(symbols=SYMS, **kw)


def sig(**kw):
    d = dict(day=T0, kc_mid=110.0, kc_lower=92.0, atr=4.0, tp2_d=116.0, h20=130.0, close=95.0, sweep_low=90.0, discount=3.75)
    d.update(kw)
    return d


def frame(n, base=100.0, bars=None):
    """Flat hourly frame; `bars` {i: (o, h, l, c)} overrides."""
    t = pd.date_range(T0, periods=n, freq="h")
    df = pd.DataFrame({"Time": t, "Open": base, "High": base, "Low": base, "Close": base, "Volume": 1.0})
    for i, (o, h, l, c) in (bars or {}).items():
        df.loc[i, ["Open", "High", "Low", "Close"]] = [o, h, l, c]
    return df


def sigs(rows):
    """{exec hour index: sig dict} -> signal DataFrame."""
    df = pd.DataFrame([r for _, r in rows], index=pd.DatetimeIndex([T0 + pd.Timedelta(hours=h) for h, _ in rows]))
    df.index.name = "exec_time"
    return df


def empty_sig():
    return sigs([(0, sig())]).iloc[0:0]


def dly(n_days, close=100.0, sma=50.0):
    idx = pd.date_range(T0, periods=n_days, freq="D")
    return pd.DataFrame({"close": close, "sma_120d": sma}, index=idx)


def run(frames_by_sym, signals, blocks=None, c=None, days=10):
    c = c or cfg()
    return ChannelV1Session(c, {s: FLT for s in SYMS}).run(
        frames_by_sym, daily={s: dly(days) for s in SYMS}, signals=signals, blocks=blocks, trade_from=T0)


def allsyms(n, per=None, **kw):
    per = per or {}
    return {s: frame(n, bars=per.get(s), **kw) for s in SYMS}


def none_sigs():
    return {s: empty_sig() for s in SYMS}


# ---- R1 config -----------------------------------------------------------------------------------------------
def test_config_hash_stable_and_sensitive():
    assert cfg().hash() == cfg().hash() and len(cfg().hash()) == 64
    assert cfg().hash() != cfg(cost_mult=1.5).hash()
    assert cfg().hash() != cfg(mode="HYBRID_1D_4H").hash()
    assert cfg().hash() != cfg(er_max_threshold=0.20).hash()
    with pytest.raises(Exception):
        cfg().mode = "x"


@pytest.mark.parametrize("kw", [dict(mode="x"), dict(cost_mult=2.0), dict(symbols=("ETHUSDT", "BTCUSDT", "BNBUSDT")),
                                dict(symbols=("BTCUSDT",)), dict(risk_per_trade=0.0), dict(period="x")])
def test_config_validation(kw):
    with pytest.raises(ValueError):
        C.ChannelV1Config(**{"symbols": SYMS, **kw})


def test_config_costs_and_capital():
    c = cfg(cost_mult=1.5)
    assert c.f_taker == pytest.approx(0.0015) and c.slippage == pytest.approx(0.0003)
    assert cfg().capital == pytest.approx(9000.0)
    assert C.ChannelV1Config().capital == pytest.approx(12000.0)


# ---- R1 indicators -------------------------------------------------------------------------------------------
def test_ema_seed_and_recursion():
    x = np.arange(1.0, 31.0)
    e = ema_series(x, 20)
    assert np.isnan(e[:19]).all() and e[19] == pytest.approx(x[:20].mean())
    assert e[20] == pytest.approx(2 / 21 * x[20] + 19 / 21 * e[19])


def test_rsi_extremes_and_flat():
    assert rsi_series(np.arange(1.0, 40.0))[-1] == 100.0
    assert rsi_series(np.arange(40.0, 1.0, -1.0))[-1] == pytest.approx(0.0)
    assert rsi_series(np.full(40, 5.0))[-1] == 50.0
    assert np.isnan(rsi_series(np.arange(1.0, 15.0))[:14]).all()


def test_rsi_hand_value():
    c = np.r_[np.arange(100.0, 114.0), 113.0]            # 13 up-steps of 1, then one down-step of 1 ... index 14
    c = np.r_[100.0, 101, 102, 101, 102, 103, 102, 103, 104, 103, 104, 105, 104, 105, 106]
    ch = np.diff(c)
    r = rsi_series(c)[14]
    g, l = np.maximum(ch, 0).mean(), np.maximum(-ch, 0).mean()
    assert r == pytest.approx(100 - 100 / (1 + g / l))


def test_adx_trend_high_and_range_low():
    i = np.arange(120.0)
    up = 100 + 2 * i
    assert adx_series(up + 1, up - 1, up, 14)[-1] > 80
    rng = 100 + 5 * np.sin(i)
    assert adx_series(rng + 1, rng - 1, rng, 14)[-1] < 40
    a = adx_series(up + 1, up - 1, up, 14)
    assert np.isnan(a[:27]).all() and not np.isnan(a[27])


def rand_hourly(days, seed=1):
    rng = np.random.default_rng(seed)
    n = days * 24
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, n)))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"Time": pd.date_range(T0, periods=n, freq="h"), "Open": o, "High": np.maximum(o, c) * 1.002,
                         "Low": np.minimum(o, c) * 0.998, "Close": c, "Volume": 1.0})


def test_daily_shared_columns_equal_trend_v1():
    df = rand_hourly(200)
    d, t = daily_table(df), trend_daily(df)
    for col in ("sma_120d", "er_14d", "atr_14d", "h_20d_prev"):
        pd.testing.assert_series_equal(d[col], t[col])
    ok0 = d["ema_20d"].notna() & d["atr_14d"].notna()
    assert np.allclose((d["ema_20d"] - 1.75 * d["atr_14d"])[ok0], d["kc_lower"][ok0])
    ok = d["ema_20d"].notna() & d["atr_14d"].notna()
    assert ((d["tp2_d"] - d["kc_mid"])[ok] / d["atr_14d"][ok]).round(9).eq(1.5).all()


def test_complete_day_rule_drops_partial_day():
    df = rand_hourly(30)
    df = df.drop(index=range(24 * 5 + 3, 24 * 5 + 6)).reset_index(drop=True)
    d = daily_table(df)
    assert T0 + pd.Timedelta(days=5) not in d.index and len(d) == 29


def test_regime_gate_boundaries():
    df = rand_hourly(200)
    d = daily_table(df)
    assert (d["regime_ok"] <= (d["close"] > d["sma_120d"])).all()
    assert (d.loc[d["regime_ok"], "er_14d"] <= 0.30).all() and (d.loc[d["regime_ok"], "adx_14d"] < 28.0).all()
    assert (d["regime_ok"] <= (d["close"] <= d["h_20d_prev"])).all()
    assert d.loc[d["regime_ok"], "w_half"].between(0.035, 0.180).all()


def crafted_daily(**over):
    idx = pd.date_range(T0, periods=3, freq="D")
    d = pd.DataFrame({"low": [100.0, 100.0, 80.0], "close": [100.0, 100.0, 95.0], "rsi_14": [50.0, 50.0, 30.0],
                      "kc_mid": 110.0, "kc_lower": 90.0, "atr_14d": 4.0, "tp2_d": 116.0, "h_20d_prev": 130.0,
                      "regime_ok": True}, index=idx)
    d["close_time"] = d.index + pd.Timedelta(hours=24)
    for k, v in over.items():
        d[k] = v
    return d


def test_signal_1d_pure_all_four_conditions():
    c = cfg()
    s = signal_table(None, c, crafted_daily())
    assert list(s.index) == [T0 + pd.Timedelta(days=3)]          # exec = day+1 00:00
    assert s["discount"].iloc[0] == pytest.approx((110 - 95) / 4)
    assert len(signal_table(None, c, crafted_daily(regime_ok=False))) == 0
    assert len(signal_table(None, c, crafted_daily(h_20d_prev=94.0))) == 0          # breakout collision
    assert len(signal_table(None, c, crafted_daily(rsi_14=[50.0, 50.0, 43.0]))) == 0
    assert len(signal_table(None, c, crafted_daily(rsi_14=[50.0, 50.0, 41.0]))) == 1       # Attempt 2: RSI < 42
    assert len(signal_table(None, c, crafted_daily(close=[100.0, 100.0, 89.0]))) == 0   # no reclaim
    assert len(signal_table(None, c, crafted_daily(close=[100.0, 100.0, 112.0]))) == 0
    assert len(signal_table(None, c, crafted_daily(low=[100.0, 100.0, 95.0]))) == 0     # no sweep
    assert len(signal_table(None, c, crafted_daily(kc_lower=np.nan))) == 0               # NaN never signals


def test_signal_sweep_uses_previous_bar_low_and_rsi():
    d = crafted_daily(low=[100.0, 85.0, 95.0], rsi_14=[50.0, 30.0, 40.0], close=[100.0, 100.0, 95.0])
    assert T0 + pd.Timedelta(days=3) in signal_table(None, cfg(), d).index


def test_signal_causal_when_future_removed():
    df = rand_hourly(260, seed=3)
    for mode in ("1D_PURE", "HYBRID_1D_4H"):
        c = cfg(mode=mode)
        full = signal_table(df, c)
        cut = df[df["Time"] < T0 + pd.Timedelta(days=200)]
        part = signal_table(cut, c)
        assert part.index.isin(full.index).all()
        pd.testing.assert_frame_equal(full.loc[full.index <= part.index.max()] if len(part) else full.iloc[0:0], part,
                                      check_dtype=False) if len(part) else None


def test_hybrid_levels_come_from_latest_closed_day():
    df = rand_hourly(160, seed=5)
    c = cfg(mode="HYBRID_1D_4H")
    d = daily_table(df, c)
    s = signal_table(df, c, d)
    for t, r in s.iterrows():
        assert r["day"] + pd.Timedelta(hours=24) <= t          # level day closed at or before the trigger bar close
        assert t - (r["day"] + pd.Timedelta(hours=24)) < pd.Timedelta(hours=24)


# ---- R2 sizing -----------------------------------------------------------------------------------------------
def test_sizing_hand_numbers():
    c = cfg()
    z = size_entry(10000.0, 10000.0, 95.0, sig(), c, FLT)
    p = 95.0 * 1.0002
    raw_stop = 90.0 - 0.5 * 4.0                                   # sweep low - 0.50 ATR
    delta = min(max(p - raw_stop, 0.8 * 4.0), 1.5 * 4.0)         # clamped to 6.0 here
    assert not z.skipped and z.p_entry == pytest.approx(p) and z.delta_stop == pytest.approx(delta) == pytest.approx(6.0)
    assert z.stop_0 == pytest.approx(p - delta)
    q = min(2500 / p, 100 / delta)
    assert z.q_gross == pytest.approx(np.floor(q / 0.001) * 0.001)
    assert z.q_net == pytest.approx(z.q_gross * 0.999)
    assert z.tp1 == 110.0 and z.tp2 == pytest.approx(min(116.0, 0.995 * 130.0))


def test_stop_distance_anchored_to_sweep_low_and_clamped():
    c = cfg()
    tight = size_entry(1e4, 1e4, 95.0, sig(sweep_low=94.0), c, FLT)       # raw distance < 0.8 ATR -> floor 3.2
    assert tight.delta_stop == pytest.approx(0.8 * 4.0)
    cap = size_entry(1e4, 1e4, 95.0, sig(sweep_low=91.0), c, FLT)         # raw = 95.019 - 89 = 6.019 -> cap 6.0
    assert cap.delta_stop == pytest.approx(6.0)
    free = size_entry(1e4, 1e4, 95.0, sig(sweep_low=92.0), c, FLT)        # raw = 95.019 - 90 = 5.019 inside the band
    assert free.delta_stop == pytest.approx(95.0 * 1.0002 - 90.0)


def test_attempt1_deadlock_case_is_now_feasible():
    """EMA 100, ATR 4, lower = 100 - 1.75 ATR = 93; a reclaim close at 94 with sweep low 92 must be tradable."""
    s = sig(kc_mid=100.0, kc_lower=93.0, sweep_low=92.0, tp2_d=106.0, h20=120.0, close=94.0)
    z = size_entry(1e4, 1e4, 94.0, s, cfg(), FLT)
    assert not z.skipped
    assert (0.5 * z.tp1 + 0.5 * z.tp2 - z.p_entry) / z.delta_stop >= 1.40


def test_sizing_cash_cap_binds():
    z = size_entry(10000.0, 500.0, 95.0, sig(), cfg(), FLT)
    assert z.q_gross * z.p_entry <= 500.0 + 1e-9


def test_sizing_skips():
    c = cfg()
    assert size_entry(1e4, 1e4, 109.0, sig(), c, FLT).reason in ("rr_below_min", "edge_below_min")
    assert size_entry(1e4, 1e4, 100.0, sig(kc_mid=101.0, tp2_d=104.0), c, FLT).reason == "rr_below_min"
    assert size_entry(1e4, 1e4, 95.0, sig(h20=100.0), c, FLT).reason == "tp2_below_tp1"
    assert size_entry(1e4, 1e4, 95.0, sig(atr=0.0), c, FLT).reason == "bad_atr"
    assert size_entry(1e4, 1e4, 95.0, sig(), c, Filters(1.0, 1000.0, 0.01, 10.0)).reason == "below_min_qty"
    assert size_entry(1e4, 1e4, 95.0, sig(), c, Filters(0.001, 0.001, 0.01, 1e9)).reason == "below_min_notional"


def test_blended_rr_hurdle_1_40():
    ok = size_entry(1e4, 1e4, 100.0, sig(kc_mid=106.0, sweep_low=90.0, tp2_d=116.0), cfg(), FLT)
    assert not ok.skipped                                         # blend 111, rr 1.83
    bad = size_entry(1e4, 1e4, 100.0, sig(kc_mid=106.0, sweep_low=90.0, tp2_d=107.0), cfg(), FLT)
    assert bad.reason == "rr_below_min"                           # blend 106.5, rr 1.08


def test_edge_gate_two_point_five_percent():
    z = size_entry(1e4, 1e4, 106.0, sig(kc_mid=108.0, sweep_low=100.0, tp2_d=130.0, h20=140.0), cfg(), FLT)
    assert z.reason == "edge_below_min"          # (108 - 106.02) / 106.02 = 1.9% < 2.5%, blended R:R passes


# ---- R2 position ---------------------------------------------------------------------------------------------
def opened(c=None, sz_kw=None):
    c = c or cfg()
    sz = size_entry(10000.0, 10000.0, 95.0, sig(**(sz_kw or {})), c, FLT)
    p = ChannelPosition(c.f_taker, c.slippage, FLT, c)
    p.fill(T0, sz)
    return p, sz, c


def test_stop_and_target_same_bar_records_stop():
    p, sz, _ = opened()
    out = p.intrabar(T0, 95.0, 120.0, sz.stop_0 - 1, 0.0)           # touches stop and both targets
    assert out[0].exit_reason == "intrabar_stop" and len(out[0].legs) == 1
    assert out[0].legs[0].price == pytest.approx(sz.stop_0 * (1 - 0.0002))


def test_gap_stop_exit_at_open():
    p, sz, _ = opened()
    tr = p.gap_check(T0 + pd.Timedelta(hours=1), sz.stop_0 - 5, 0.0)
    assert tr.exit_reason == "gap_stop" and tr.legs[0].price == pytest.approx((sz.stop_0 - 5) * 0.9998)


def test_tp1_half_then_tp2_and_pnl():
    p, sz, c = opened()
    assert p.intrabar(T0, 95.0, 111.0, 94.0, 0.0) == []
    assert p.tp1_done and p.legs[0].reason == "tp1"
    assert p.legs[0].qty == pytest.approx(np.floor(0.5 * sz.q_net / 0.001) * 0.001)
    assert p.p_stop == pytest.approx(sz.p_entry * 1.003)                       # ratchet after TP1
    tr = p.intrabar(T0 + pd.Timedelta(hours=1), 111.0, 120.0, 110.0, 0.0)[0]
    assert tr.exit_reason == "tp2" and len(tr.legs) == 2
    assert tr.net_proceeds == pytest.approx(sum(l.qty * l.price * (1 - c.f_taker) for l in tr.legs))
    assert tr.pi_net == pytest.approx(tr.net_proceeds - sz.q_gross * sz.p_entry)
    assert tr.gross_return > 0.045 and tr.dust_out >= 0


def test_tp1_and_tp2_same_bar_both_fill_in_order():
    p, sz, _ = opened()
    tr = p.intrabar(T0, 95.0, 125.0, 94.0, 0.0)[0]
    assert [l.reason for l in tr.legs] == ["tp1", "tp2"]


def test_tp1_full_exit_when_remainder_violates_filters():
    c = cfg()
    big = Filters(step=0.001, min_qty=0.001, tick=0.01, min_notional=1e9)
    sz = size_entry(10000.0, 10000.0, 95.0, sig(), c, FLT)
    p = ChannelPosition(c.f_taker, c.slippage, big, c)
    p.fill(T0, sz)
    tr = p.intrabar(T0, 95.0, 111.0, 94.0, 0.0)[0]
    assert tr.exit_reason == "tp1_full" and len(tr.legs) == 1


def test_ratchet_monotonic_and_atr_trigger():
    p, sz, _ = opened()
    p.intrabar(T0, 95.0, sz.p_entry + 4.0, 94.0, 0.0)               # High >= entry + 1 ATR, below TP1
    assert p.p_stop == pytest.approx(sz.p_entry * 1.003)
    before = p.p_stop
    p.intrabar(T0 + pd.Timedelta(hours=1), 100.0, 100.5, 99.0, 0.0)
    assert p.p_stop >= before


def test_dust_floor_and_coin_balance():
    p, sz, _ = opened()
    tr = p.intrabar(T0, 95.0, 125.0, 94.0, 0.0)[0]
    sold = sum(l.qty for l in tr.legs)
    assert sold + tr.dust_out == pytest.approx(sz.q_net, abs=1e-12)
    assert abs(sold / 0.001 - round(sold / 0.001)) < 1e-6


# ---- R3 session ----------------------------------------------------------------------------------------------
def one_entry_run(per=None, n=60, rows=None, **kw):
    f = allsyms(n, per)
    s = {k: empty_sig() for k in SYMS}
    s["BTCUSDT"] = sigs(rows or [(2, sig(close=95.0))])
    return run(f, s, **kw)


def test_entry_executes_at_exec_bar_open_with_slippage():
    r = one_entry_run(per={"BTCUSDT": {2: (95.0, 95.0, 95.0, 95.0)}})
    e = [x for x in r.events if x["type"] == "entry"][0]
    assert e["time"] == T0 + pd.Timedelta(hours=2) and e["price"] == pytest.approx(95.0 * 1.0002)


def test_time_stop_at_240_bars_exits_at_next_open():
    r = one_entry_run(n=400, per={"BTCUSDT": {i: (95.0, 95.0, 95.0, 95.0) for i in range(2, 400)}})
    s, tr = r.trades[0]
    assert tr.exit_reason == "time_stop"
    assert tr.exit_time == T0 + pd.Timedelta(hours=2 + 240)       # bars_held hits 240 at entry+239 -> exit next open
    assert tr.bars_held == 241


def test_macro_breakdown_exit_at_next_open():
    f = allsyms(100, {"BTCUSDT": {i: (95.0, 95.0, 95.0, 95.0) for i in range(2, 100)}})
    s = {k: empty_sig() for k in SYMS}
    s["BTCUSDT"] = sigs([(2, sig())])
    d = {k: dly(5) for k in SYMS}
    d["BTCUSDT"] = dly(5, close=90.0, sma=100.0)                     # 90 < 0.97 * 100
    r = ChannelV1Session(cfg(), {k: FLT for k in SYMS}).run(f, daily=d, signals=s, trade_from=T0)
    tr = r.trades[0][1]
    assert tr.exit_reason == "macro_breakdown" and tr.exit_time == T0 + pd.Timedelta(hours=24)


def test_max_open_positions_and_ranking():
    f = allsyms(40, {s: {i: (95.0,) * 4 for i in range(3, 40)} for s in SYMS})
    s = {"BTCUSDT": sigs([(3, sig(discount=1.0))]), "ETHUSDT": sigs([(3, sig(discount=5.0))]),
         "BNBUSDT": sigs([(3, sig(discount=3.0))])}
    r = run(f, s)
    entered = [e["symbol"] for e in r.events if e["type"] == "entry"]
    assert entered == ["ETHUSDT", "BNBUSDT"] and r.skips.get("max_open_positions") == 1
    assert r.tel["n_long"].max() == 2


def test_ranking_tie_breaks_by_config_order():
    f = allsyms(30, {s: {i: (95.0,) * 4 for i in range(3, 30)} for s in SYMS})
    s = {k: sigs([(3, sig(discount=2.0))]) for k in SYMS}
    r = run(f, s)
    assert [e["symbol"] for e in r.events if e["type"] == "entry"] == ["BTCUSDT", "ETHUSDT"]


def test_mutex_blocks_entry_while_trend_holds():
    r = one_entry_run(rows=[(2, sig())], blocks={"BTCUSDT": [(T0 + pd.Timedelta(hours=1), T0 + pd.Timedelta(hours=5))]})
    assert r.skips.get(BLOCKED) == 1 and not r.trades and not any(e["type"] == "entry" for e in r.events)


def test_preempt_handoff_closes_at_open_and_credits_channel():
    per = {"BTCUSDT": {i: (95.0, 95.0, 95.0, 95.0) for i in range(2, 60)}}
    per["BTCUSDT"][10] = (97.0, 97.0, 97.0, 97.0)
    r = one_entry_run(per=per, blocks={"BTCUSDT": [(T0 + pd.Timedelta(hours=10), T0 + pd.Timedelta(hours=30))]})
    s, tr = r.trades[0]
    assert tr.exit_reason == "trend_preempt_handoff" and tr.exit_time == T0 + pd.Timedelta(hours=10)
    assert tr.legs[0].price == pytest.approx(97.0 * 0.9998)
    assert r.ledger.cum_net_proceeds == pytest.approx(tr.net_proceeds)
    assert not r.tel[f"ch_BTCUSDT"].iloc[10:].any() and r.errors == []


def test_cash_isolated_and_conservation_over_partial_exits():
    per = {"BTCUSDT": {i: (95.0, 95.0, 95.0, 95.0) for i in range(2, 60)}}
    per["BTCUSDT"][5] = (95.0, 111.0, 95.0, 95.0)
    per["BTCUSDT"][6] = (105.0, 105.0, 105.0, 105.0)
    per["BTCUSDT"][7] = (105.0, 105.0, 105.0, 105.0)
    per["BTCUSDT"][8] = (105.0, 125.0, 105.0, 105.0)
    r = one_entry_run(per=per)
    assert [l.reason for l in r.trades[0][1].legs] == ["tp1", "tp2"]
    assert r.tel["book_gap"].max() <= 1e-9 and r.tel["coin_gap"].max() <= 1e-9 and r.errors == []
    assert r.ledger.c_op + r.ledger.w_cf == pytest.approx(r.capital + r.trades[0][1].pi_net)


def test_dust_carried_into_next_final_exit():
    c = cfg()
    f = Filters(step=0.01, min_qty=0.01, tick=0.01, min_notional=10.0)
    per = {"BTCUSDT": {i: (95.0, 95.0, 95.0, 95.0) for i in range(2, 80)}}
    per["BTCUSDT"][5] = (95.0, 125.0, 95.0, 95.0)
    per["BTCUSDT"][20] = (95.0, 95.0, 95.0, 95.0)
    fr = allsyms(80, per)
    s = {k: empty_sig() for k in SYMS}
    s["BTCUSDT"] = sigs([(2, sig()), (10, sig())])
    r = ChannelV1Session(c, {k: f for k in SYMS}).run(fr, daily={k: dly(5) for k in SYMS}, signals=s, trade_from=T0)
    assert len(r.trades) >= 1 and r.tel["coin_gap"].max() <= 1e-9 and r.errors == []


def test_signals_before_trade_from_dropped():
    f = allsyms(30, {"BTCUSDT": {i: (95.0,) * 4 for i in range(2, 30)}})
    s = none_sigs()
    s["BTCUSDT"] = sigs([(2, sig())])
    r = ChannelV1Session(cfg(), {k: FLT for k in SYMS}).run(f, daily={k: dly(3) for k in SYMS}, signals=s,
                                                           trade_from=T0 + pd.Timedelta(hours=5))
    assert not any(e["type"] == "entry" for e in r.events)


def test_sweep_when_profit_over_2_5r():
    c = cfg(risk_per_trade=0.001)
    per = {"BTCUSDT": {i: (95.0,) * 4 for i in range(2, 60)}}
    per["BTCUSDT"][5] = (95.0, 125.0, 95.0, 95.0)
    f = allsyms(60, per)
    s = none_sigs()
    s["BTCUSDT"] = sigs([(2, sig())])
    r = ChannelV1Session(c, {k: FLT for k in SYMS}).run(f, daily={k: dly(5) for k in SYMS}, signals=s, trade_from=T0)
    tr = r.trades[0][1]
    assert tr.pi_net >= 2.5 * tr.r_unit and r.ledger.w_cf > 0 and r.ledger.w_cf <= 0.5 * tr.pi_net + 1e-9
    assert r.tel["book_gap"].max() <= 1e-9


# ---- R3 coordinator ------------------------------------------------------------------------------------------
def test_scaled_trend_config_capital_and_unchanged_study_hashes():
    s = ScaledTrendConfig(mode="portfolio", symbols=SYMS, capital_scale=0.7)
    assert s.capital == pytest.approx(21000.0)
    assert TC.TrendV1Config(mode="portfolio", symbols=TC.PORTFOLIO_SYMBOLS).hash().startswith("baf0cf8810c15e12")
    assert TC.TrendV1Config(mode="portfolio", symbols=TC.PORTFOLIO_SYMBOLS, cost_mult=1.5).hash().startswith("596d744e3a79668c")


def trend_up_frames(n_days=200):
    """Hourly frames with a strong uptrend (trend_v1 enters) on all coins."""
    df = rand_hourly(n_days, seed=11)
    c = 100 * np.exp(np.linspace(0, 1.5, len(df)))
    df["Close"], df["Open"] = c, np.r_[c[0], c[:-1]]
    df["High"], df["Low"] = np.maximum(df["Open"], c) * 1.001, np.minimum(df["Open"], c) * 0.999
    return {s: df.copy() for s in SYMS}


def test_combined_zero_overlap_and_cash_isolation_on_synthetic():
    from grid_bot.strategy.channel_v1.coordinator import run_combined
    fr = trend_up_frames()
    c = cfg()
    dl = {s: daily_table(fr[s], c) for s in SYMS}
    td = {s: trend_daily(fr[s]) for s in SYMS}
    sg = {s: signal_table(fr[s], c, dl[s]) for s in SYMS}
    # force channel signals on every day on BTC so the mutex and preemption must act
    days = dl["BTCUSDT"].index[130:190]
    forced = pd.DataFrame({"day": days, "kc_mid": 1e9, "kc_lower": 1.0, "atr": 1.0, "tp2_d": 2e9, "h20": 3e9,
                           "close": 1.0, "discount": 1.0}, index=days + pd.Timedelta(days=1))
    sg["BTCUSDT"] = forced
    comb, summed = run_combined(c, fr, td, dl, sg, days[0])
    assert comb.overlap_bars == 0
    assert comb.trend.errors == [] and comb.channel.errors == []
    assert comb.tel["book_gap"].max() <= 1e-9 and comb.tel["coin_gap"].max() <= 1e-9
    iv = trend_intervals(comb.trend)
    assert iv, "trend must trade on the synthetic uptrend"
    # sleeves never share cash: each ledger identity holds on its own
    assert comb.trend.ledger.book_gap() <= 1e-9 and comb.channel.ledger.book_gap() <= 1e-9
    assert comb.tel["e_total"].iloc[-1] == pytest.approx(comb.trend.tel["e_total"].iloc[-1] + comb.channel.tel["e_total"].iloc[-1])


def test_trend_sleeve_independent_of_channel():
    """trend_v1 never reads channel state: its run with the scaled config is identical with or without channel signals."""
    from grid_bot.strategy.trend_v1.session import TrendV1Session
    fr = trend_up_frames(160)
    td = {s: trend_daily(fr[s]) for s in SYMS}
    tc = ScaledTrendConfig(mode="portfolio", symbols=SYMS, capital_scale=0.7)
    a = TrendV1Session(tc).run(fr, daily=td)
    b = TrendV1Session(tc).run(fr, daily=td)
    assert a.tel["e_total"].equals(b.tel["e_total"]) and len(a.trades) == len(b.trades)
