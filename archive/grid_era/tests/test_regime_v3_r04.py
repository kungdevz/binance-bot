"""Regime v3.0 R4: house-money alpha pod (signals, sizing, stops, Chandelier, funding, +3R sweep, isolation, session wiring).

Synthetic data only (no market CSV). Perp klines are synthetic frames.
"""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester.session import taker_slippage
from grid_bot.strategy.regime_v3 import alpha_pod as AP
from grid_bot.strategy.regime_v3 import config as C
from grid_bot.strategy.regime_v3.alpha_pod import LONG, SHORT, AlphaPod, PerpFilters
from grid_bot.strategy.regime_v3.config import RegimeV3Config
from grid_bot.strategy.regime_v3.ledger import Ledger
from grid_bot.strategy.regime_v3.metrics import run_metrics
from grid_bot.strategy.regime_v3.regime import BEAR, WAIT
from grid_bot.strategy.regime_v3.session import RegimeV3Session
from tests.test_regime_v3_r01 import hourly_from_daily, noise_closes

PFLT = PerpFilters(step=0.001, min_qty=0.001, min_notional=5.0)
SFLT = F.Filters(step=0.001, min_qty=0.001, tick=0.01, min_notional=5.0)
START = pd.Timestamp("2022-01-03")                        # Monday 00:00 UTC
LONG_ROW = {"er_14d": 0.6, "close": 110.0, "sma_120d": 100.0, "donchian_h20": 105.0, "donchian_l20": 90.0}
SHORT_ROW = {"er_14d": 0.6, "close": 80.0, "sma_120d": 100.0, "donchian_h20": 105.0, "donchian_l20": 90.0}


def perp_frame(closes, spread=0.5, vol=1e9, start=START):
    c = np.asarray(closes, float)
    o = np.concatenate([[c[0]], c[:-1]])
    return pd.DataFrame({"Time": pd.date_range(start, periods=len(c), freq="h"), "Open": o,
                         "High": np.maximum(o, c) + spread, "Low": np.minimum(o, c) - spread, "Close": c, "Volume": vol})


def funded_ledger(v=1_000.0):
    lg = Ledger(10_000.0)
    lg.book_close(v / 0.15, 1.0)                              # V_alpha only ever comes from the split
    return lg


def harness(closes, v=1_000.0, cost_mult=1.0, funding=None, flt=PFLT):
    df = perp_frame(closes)
    t = pd.DatetimeIndex(df["Time"])
    sess = SimpleNamespace(ledger=funded_ledger(v), time=t, daily_rows={}, ctl=SimpleNamespace(state=WAIT))
    pod = AlphaPod(flt, "BTCUSDT", cost_mult)
    pod.prepare(t, df, funding)
    return pod, sess, df


def drive(pod, sess, rng, log=None):
    for i in rng:
        pod.on_open(sess, i)
        pod.on_intra(sess, i)
        pod.on_close(sess, i)
        if log is not None:
            log.append((i, None if pod.pos is None else pod.pos.stop))


def core(lg):
    return (lg.c_free, lg.r_op, lg.w_cf)


SIG = 24 * 5 - 1                                           # a 23:00 bar after 5 flat days (ATR_4h warmed up = 1.0)


def signal_at(sess, i, row, state=WAIT):
    sess.daily_rows = {sess.time[i].normalize(): row}
    sess.ctl.state = state


# ---- pure rules ------------------------------------------------------------------------------------------------------------
def test_signal_rules():
    assert AP.signal(LONG_ROW, WAIT) == LONG
    assert AP.signal(SHORT_ROW, BEAR) == SHORT and AP.signal(SHORT_ROW, WAIT) == 0
    assert AP.signal(LONG_ROW | {"er_14d": 0.45}, WAIT) == 0                  # ER must be > 0.45
    assert AP.signal(LONG_ROW | {"close": 105.0}, WAIT) == 0                  # close must break H20 strictly
    assert AP.signal(LONG_ROW | {"sma_120d": 111.0}, WAIT) == 0              # long also needs close > SMA120d
    assert AP.signal(SHORT_ROW | {"close": 90.0}, BEAR) == 0
    assert AP.signal(LONG_ROW | {"er_14d": float("nan")}, WAIT) == 0 and AP.signal(None, WAIT) == 0


def test_size_risk_cap_and_leverage_cap():
    f = 0.0005
    assert AP.size(1_000.0, 100.0, 10.0, f, PFLT) == pytest.approx(4.0)       # 0.08 x 1000 / (2 x 10)
    q = AP.size(1_000.0, 100.0, 0.5, f, PFLT)                                 # risk size 80 > 3x cap
    assert q == pytest.approx(np.floor(3_000 / (100 * (1 + 3 * f)) / 0.001 + 1e-9) * 0.001)
    assert q * 100 / 3 + q * 100 * f <= 1_000.0                               # margin + entry fee <= V_entry
    assert AP.size(1_000.0, 100.0, 0.5, f, PerpFilters(0.001, 0.001, 5_000.0)) == 0.0    # below minNotional: skip
    assert AP.size(1_000.0, 100.0, 0.5, f, PerpFilters(100.0, 100.0, 5.0)) == 0.0        # below minQty after flooring
    assert AP.size(1_000.0, 100.0, float("nan"), f, PFLT) == 0.0


def test_stops_ratchet_liq_and_sweep_boundary():
    assert AP.initial_stop(LONG, 100.0, 1.5) == 97.0 and AP.initial_stop(SHORT, 100.0, 1.5) == 103.0
    assert AP.ratchet(LONG, 95.0, 110.0, 3.0) == 101.0 and AP.ratchet(LONG, 101.0, 105.0, 3.0) == 101.0
    assert AP.ratchet(SHORT, 105.0, 90.0, 3.0) == 99.0 and AP.ratchet(SHORT, 99.0, 95.0, 3.0) == 99.0
    assert AP.ratchet(LONG, 95.0, 110.0, float("nan")) == 95.0
    p = AP.liq_price(LONG, 100.0, 30.0, 1_000.0)
    assert 30 * (100 - p) == pytest.approx(1_000 - C.PERP_MAINT_MARGIN * 30 * p)
    p = AP.liq_price(SHORT, 100.0, 30.0, 1_000.0)
    assert 30 * (p - 100) == pytest.approx(1_000 - C.PERP_MAINT_MARGIN * 30 * p)
    r = 80.0
    assert AP.sweep_amount(3.0 * r, r) == pytest.approx(0.5 * 3.0 * r)        # exactly 3.0R sweeps 50%
    assert AP.sweep_amount(2.999 * r, r) == 0.0 and AP.sweep_amount(-500.0, r) == 0.0


def test_constants_match_manual():
    assert (C.ALPHA_MIN_V, C.ALPHA_ER, C.ALPHA_RISK, C.ALPHA_STOP_ATR, C.ALPHA_TRAIL_ATR, C.ALPHA_LEV_MAX) == (100.0, 0.45, 0.08, 2.0, 3.0, 3.0)
    assert (C.ALPHA_SWEEP_R, C.ALPHA_SWEEP_SHARE) == (3.0, 0.50)


def test_atr_4h_on_completed_4h_bars():
    pod, sess, df = harness(np.full(24 * 6, 100.0))
    assert pod.atr_4h[SIG] == pytest.approx(1.0)
    closes = np.flatnonzero(pod.is_4h_close)
    assert all(sess.time[i].hour % 4 == 3 for i in closes) and len(closes) == 6 * 6
    assert np.isnan(pod.atr_4h[: 4 * 15 - 1]).all() and pod.atr_4h[4 * 15 - 1] == pytest.approx(1.0)


# ---- trades on the harness -------------------------------------------------------------------------------------------------
def trend_closes():
    up = 100 + np.arange(1, 49) * 1.0                       # +1 per hour for 48 h after the signal
    down = up[-1] - np.arange(1, 25) * 3.0                  # then -3 per hour
    return np.concatenate([np.full(SIG + 1, 100.0), up, down, np.full(24, down[-1])])


def test_long_breakout_entry_chandelier_and_3r_sweep():
    pod, sess, df = harness(trend_closes())
    lg = sess.ledger
    c0 = core(lg)
    drive(pod, sess, range(SIG))
    signal_at(sess, SIG, LONG_ROW)
    log = []
    drive(pod, sess, [SIG], log)
    assert pod.pending == {"side": LONG, "atr_4h": pytest.approx(1.0), "bar": SIG} and pod.pos is None
    v_entry = lg.v_alpha
    drive(pod, sess, [SIG + 1], log)
    p = pod.pos
    s = taker_slippage("BTCUSDT", p.qty, 1.0, 100.0, 1e9, 1.0)
    assert p.entry == pytest.approx(100.0 * (1 + s), rel=1e-6) and p.r_unit == pytest.approx(0.08 * v_entry)
    assert p.stop == pytest.approx(p.entry - 2.0) and p.qty * p.entry / 3 + p.entry_fee <= v_entry + 1e-9
    assert lg.v_alpha == pytest.approx(v_entry - p.entry_fee)
    drive(pod, sess, range(SIG + 2, len(df)), log)
    stops = [(i, x) for i, x in log if x is not None]
    vals = [x for _, x in stops]
    assert all(b >= a for a, b in zip(vals, vals[1:]))                        # monotonic ratchet
    changed = [stops[k][0] for k in range(1, len(stops)) if stops[k][1] != stops[k - 1][1]]
    assert changed and all(sess.time[i].hour % 4 == 3 for i in changed)       # only on completed 4h closes
    t = pod.trades[-1]
    assert pod.pos is None and t.reason in ("stop", "gap_stop") and t.net >= 3 * t.r_unit
    assert t.swept == pytest.approx(0.5 * t.net) and lg.alpha_swept == pytest.approx(t.swept)
    assert lg.w_cf == pytest.approx(c0[2] + t.swept) and core(lg)[:2] == c0[:2]   # C_op / R_op never touched
    assert lg.v_alpha == pytest.approx(v_entry + t.net - t.swept)
    assert t.net == pytest.approx(t.gross - t.fees + t.funding)


def test_initial_stop_protects_on_entry_bar():
    closes = np.full(SIG + 30, 100.0)
    pod, sess, df = harness(closes)
    drive(pod, sess, range(SIG))
    signal_at(sess, SIG, LONG_ROW)
    drive(pod, sess, [SIG])
    pod.pl[SIG + 1] = 90.0                                  # entry bar trades down through the 2 ATR stop
    drive(pod, sess, [SIG + 1])
    t = pod.trades[-1]
    s = taker_slippage("BTCUSDT", t.qty, 1.0, 100.0, 1e9, 1.0)
    assert t.reason == "stop" and t.bar_in == t.bar_out == SIG + 1
    assert t.exit == pytest.approx((t.entry - 2.0) * (1 - s)) and t.swept == 0.0 and t.net < 0


def test_short_breakout_and_gap_stop_fill():
    closes = np.full(SIG + 30, 100.0)
    pod, sess, df = harness(closes)
    drive(pod, sess, range(SIG))
    signal_at(sess, SIG, SHORT_ROW, state=BEAR)
    drive(pod, sess, [SIG, SIG + 1])
    p = pod.pos
    assert p.side == SHORT and p.stop == pytest.approx(p.entry + 2.0)
    pod.po[SIG + 2], pod.ph[SIG + 2] = 105.0, 106.0          # opens above the stop
    drive(pod, sess, [SIG + 2])
    t = pod.trades[-1]
    s = taker_slippage("BTCUSDT", t.qty, 1.0, 100.0, 1e9, 1.0)
    assert t.reason == "gap_stop" and t.exit == pytest.approx(105.0 * (1 + s)) and t.gross < 0


def test_funding_accrues_on_held_position():
    closes = np.full(SIG + 30, 100.0)
    fund = pd.DataFrame({"Time": pd.date_range(START, periods=(SIG + 30) // 8 + 1, freq="8h"), "Rate": 0.0001})
    for side, row, state in ((LONG, LONG_ROW, WAIT), (SHORT, SHORT_ROW, BEAR)):
        pod, sess, df = harness(closes, funding=fund)
        drive(pod, sess, range(SIG))
        signal_at(sess, SIG, row, state)
        drive(pod, sess, [SIG, SIG + 1])                     # entry at 00:00: the 00:00 funding is not charged
        v0 = sess.ledger.v_alpha
        drive(pod, sess, range(SIG + 2, SIG + 18))           # 08:00 and 16:00 funding
        p = pod.pos
        expect = -side * 0.0001 * p.qty * 100.0 * 2
        assert p.funding == pytest.approx(expect) and sess.ledger.v_alpha == pytest.approx(v0 + expect)


def test_v_alpha_below_100_blocks_entry():
    pod, sess, df = harness(np.full(SIG + 5, 100.0), v=99.99)
    drive(pod, sess, range(SIG))
    signal_at(sess, SIG, LONG_ROW)
    drive(pod, sess, range(SIG, SIG + 5))
    assert pod.pos is None and pod.trades == [] and pod.blocked_low_v == 1 and pod.signals == 1


def test_isolated_wipeout_never_touches_core():
    pod, sess, df = harness(np.full(SIG + 5, 100.0))
    lg = sess.ledger
    c0 = core(lg)
    drive(pod, sess, range(SIG))
    signal_at(sess, SIG, LONG_ROW)
    drive(pod, sess, [SIG, SIG + 1])
    p = pod.pos
    assert p.liq == pytest.approx(AP.liq_price(LONG, p.entry, p.qty, p.margin))
    pod.po[SIG + 2], pod.pl[SIG + 2] = 50.0, 49.0           # gap far below the liquidation price
    drive(pod, sess, [SIG + 2])
    t = pod.trades[-1]
    assert t.reason == "liquidation" and t.gross == pytest.approx(-p.margin)
    assert lg.v_alpha >= 0.0 and lg.v_alpha == pytest.approx(1_000.0 - p.entry_fee - p.margin)
    assert core(lg) == c0
    pod._book(lg, -1e6)                                      # any further loss is floored by isolation
    assert lg.v_alpha == 0.0 and pod.absorbed > 0 and core(lg) == c0
    assert abs(lg.book_gap(0.0, 0.0)) < 1e-9


def test_cost_mult_scales_fees():
    a, sa, _ = harness(np.full(SIG + 5, 100.0))
    b, sb, _ = harness(np.full(SIG + 5, 100.0), cost_mult=1.5)
    for pod, sess in ((a, sa), (b, sb)):
        drive(pod, sess, range(SIG))
        signal_at(sess, SIG, LONG_ROW)
        drive(pod, sess, [SIG, SIG + 1])
    assert b.pos.entry_fee / (b.pos.qty * b.pos.entry) == pytest.approx(1.5 * a.pos.entry_fee / (a.pos.qty * a.pos.entry))


def test_missing_perp_bar_drops_the_entry():
    pod, sess, df = harness(np.full(SIG + 5, 100.0))
    drive(pod, sess, range(SIG))
    signal_at(sess, SIG, LONG_ROW)
    drive(pod, sess, [SIG])
    pod.po[SIG + 1] = np.nan
    drive(pod, sess, [SIG + 1, SIG + 2])
    assert pod.pos is None and pod.skipped_no_bar == 1


# ---- session wiring -----------------------------------------------------------------------------------------------------------
def breakout_df():
    closes = np.concatenate([noise_closes(140, amp=0.6, seed=7), 100 * 1.015 ** np.arange(1, 41), 181 * 0.97 ** np.arange(1, 21),
                             100 + noise_closes(30, base=0, amp=0.5, seed=8)])
    return hourly_from_daily(closes, seed=9)


def session_run(df, alpha=True, seed_v=0.0, drop_pod=False, funding=None):
    s = RegimeV3Session(RegimeV3Config("BTCUSDT", alpha_enabled=alpha), flt=SFLT, perp_flt=PFLT)
    rng = s.prepare(df, perp=df if alpha else None, funding=funding)
    if seed_v:
        s.ledger.book_close(seed_v / 0.15, 1.0)              # seed V_alpha through the split (book kept)
    if drop_pod:
        s.pod = None
    for i in rng:
        s.step(i)
    return s, s.telemetry()


def test_alpha_enabled_needs_perp_data():
    with pytest.raises(ValueError):
        RegimeV3Session(RegimeV3Config("BTCUSDT"), flt=SFLT, perp_flt=PFLT).run(breakout_df())
    with pytest.raises(ValueError):
        RegimeV3Session(RegimeV3Config("BTCUSDT"), flt=SFLT).run(breakout_df(), perp=breakout_df())


def test_alpha_disabled_parity():
    s, tel = session_run(breakout_df(), alpha=False)
    assert s.pod is None and (tel["v_alpha"] == 0).all() and (tel["alpha_equity"] == 0).all()
    assert np.allclose(tel["combined_equity"], tel["equity_core"]) and not tel["alpha_open"].any()
    m = run_metrics(tel, 10_000.0)
    assert m["alpha_trades"] == 0 and m["alpha_swept_to_wallet"] == 0.0 and m["v_alpha_end"] == 0.0


@pytest.fixture(scope="module")
def pod_runs():
    df = breakout_df()
    return session_run(df, seed_v=2_000.0), session_run(df, seed_v=2_000.0, drop_pod=True)


def test_session_pod_trades_and_core_isolation(pod_runs):
    (s, tel), (s0, tel0) = pod_runs
    assert s.pod.trades and s.pod.signals >= 1
    assert tel["book_gap"].abs().max() < 1e-9 and tel["coin_gap"].abs().max() < 1e-9 and (tel["inflow"] >= 0).all()
    for col in ("c_op", "r_op", "coin", "cost_held", "state"):
        assert (tel[col] == tel0[col]).all(), col                              # the pod never moves core vaults or the grid
    assert tel["w_cf"].iloc[-1] - tel0["w_cf"].iloc[-1] == pytest.approx(s.ledger.alpha_swept)
    assert (tel["w_cf"] - tel0["w_cf"] >= -1e-9).all()
    assert (tel["v_alpha"] >= 0).all()
    for t in s.pod.trades:
        assert s.time[t.bar_in].hour == 0                                     # entries at the 00:00 open after a 23:00 signal


def test_session_metrics_report_alpha(pod_runs):
    (s, tel), _ = pod_runs
    m = run_metrics(tel, 10_000.0, s.pod)
    st = s.pod.stats()
    for k in ("alpha_trades", "alpha_win_rate", "alpha_net_pnl", "alpha_swept_to_wallet"):
        assert m[k] == st[k] or (np.isnan(m[k]) and np.isnan(st[k]))
    assert m["alpha_trades"] == len(s.pod.trades) and m["v_alpha_end"] == pytest.approx(tel["v_alpha"].iloc[-1])
    assert m["alpha_net_pnl"] == pytest.approx(sum(t.net for t in s.pod.trades))
    assert m["combined_equity_end"] == pytest.approx(tel["equity_core"].iloc[-1] + tel["alpha_equity"].iloc[-1])
    assert 0 <= m["combined_mdd"] < 1 and m["mdd"] == pytest.approx(run_metrics(tel, 10_000.0)["mdd"])
