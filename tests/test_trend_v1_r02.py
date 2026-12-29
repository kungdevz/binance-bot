"""Trend v1 T2 – sizing and trailing-stop position. Synthetic numbers only (no file is opened)."""
import dataclasses
import math

import pytest

from grid_bot.strategy.harvester.filters import Filters
from grid_bot.strategy.trend_v1 import position as P
from grid_bot.strategy.trend_v1.sizing import SizingResult, floor_step, size_entry

F, S = 0.001, 0.0002
FLT = Filters(step=0.001, min_qty=0.001, tick=0.01, min_notional=5.0)


def size(e_op=10_000.0, c_free=10_000.0, open_next=100.0, atr=2.0, w_max=0.95, flt=FLT):
    return size_entry(e_op, c_free, open_next, atr, w_max, F, S, flt)


def hand(qty=10.0, p_entry=100.02, delta=9.0, r_unit=100.0):
    return SizingResult(skipped=False, qty=qty, p_entry=p_entry, delta_stop=delta, stop_0=p_entry - delta, r_unit=r_unit)


def long_pos(sz=None):
    pos = P.Position(F, S)
    assert pos.enter("t0", 100.0, 101.0, 99.0, sz or hand()) is None
    return pos


T = "t"


# ---- floor_step ----------------------------------------------------------------------------------------------
def test_floor_step_exact():
    assert floor_step(0.3, 0.1) == 0.3
    assert floor_step(1.2349, 0.001) == 1.234
    assert floor_step(0.0009, 0.001) == 0.0
    assert floor_step(16.6666, 1.0) == 16.0
    assert floor_step(float("nan"), 0.1) == 0.0 and floor_step(1.0, 0.0) == 0.0 and floor_step(-1.0, 0.1) == 0.0


# ---- sizing --------------------------------------------------------------------------------------------------
def test_sizing_basic_values():
    r = size()
    assert not r.skipped and r.reason == ""
    assert r.p_entry == pytest.approx(100.02)
    assert r.delta_stop == pytest.approx(6.0) and r.r_unit == pytest.approx(100.0)
    assert r.stop_0 == pytest.approx(100.02 - 6.0)
    assert r.qty == 16.666                                                # 100 / 6 floored to 0.001


def test_sizing_risk_is_one_percent_across_volatility():
    lo, hi = size(atr=1.0), size(atr=4.0)
    assert lo.qty == pytest.approx(4 * hi.qty, abs=0.004)                 # 4x ATR -> 1/4 size
    for r in (lo, hi):
        assert r.qty * r.delta_stop <= r.r_unit + 1e-9                    # loss at the initial stop <= 1% of E_op
        assert r.qty * r.delta_stop > r.r_unit - r.delta_stop * 0.001 - 1e-9   # within one step of it
    assert size(e_op=20_000.0, c_free=20_000.0).qty == pytest.approx(2 * size().qty, abs=0.002)


def test_sizing_w_max_cap_binds():
    r = size(atr=0.05)                                                    # risk size 666 coins, cap far lower
    cost = r.qty * r.p_entry * (1 + F)
    assert cost <= 9_500.0 and cost + FLT.step * r.p_entry * (1 + F) > 9_500.0
    assert size(atr=0.05, w_max=0.25).qty < r.qty
    assert size(atr=0.05, w_max=0.25).qty * 100.02 * (1 + F) <= 2_500.0


def test_sizing_free_cash_cap_binds():
    r = size(atr=0.05, c_free=1_000.0)                                    # E_op * w_max = 9500 > 1000
    assert r.qty * r.p_entry * (1 + F) <= 1_000.0
    assert r.qty * r.p_entry * (1 + F) + FLT.step * r.p_entry * (1 + F) > 1_000.0
    assert size(atr=0.05, c_free=50_000.0).qty * 100.02 * 1.001 <= 9_500.0   # the w_max cap wins when cash is plentiful


def test_sizing_step_floor_and_never_above_caps():
    flt = Filters(step=0.5, min_qty=0.5, tick=0.01, min_notional=5.0)
    r = size(flt=flt)
    assert r.qty == 16.5 and r.qty % 0.5 == 0


@pytest.mark.parametrize("atr", [float("nan"), 0.0, -1.0, float("inf")])
def test_sizing_skips_bad_atr(atr):
    r = size(atr=atr)
    assert r.skipped and r.reason == "bad_atr" and r.qty == 0.0


@pytest.mark.parametrize("kw", [{"e_op": 0.0}, {"e_op": float("nan")}, {"c_free": 0.0}, {"c_free": -5.0},
                                {"open_next": 0.0}, {"open_next": float("nan")}])
def test_sizing_skips_bad_inputs(kw):
    r = size(**kw)
    assert r.skipped and r.reason == "bad_input" and r.qty == 0.0


def test_sizing_skips_below_min_qty_and_min_notional():
    r = size(e_op=100.0, c_free=100.0, flt=Filters(0.001, 0.5, 0.01, 5.0))   # qty 0.166 < minQty 0.5
    assert r.skipped and r.reason == "below_min_qty" and r.qty == 0.0
    r = size(e_op=100.0, c_free=100.0, flt=Filters(0.001, 0.001, 0.01, 20.0))  # 0.166 * 100.02 = 16.6 < 20
    assert r.skipped and r.reason == "below_min_notional"
    r = size(e_op=100.0, c_free=100.0, atr=1000.0)                        # floors to 0
    assert r.skipped and r.reason == "below_min_qty"
    assert not size(e_op=100.0, c_free=100.0, flt=Filters(0.001, 0.001, 0.01, 16.0)).skipped   # 16.6 >= 16


def test_sizing_result_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        size().qty = 1.0


# ---- entry and entry-bar protection --------------------------------------------------------------------------
def test_entry_records():
    pos = P.Position(F, S)
    assert pos.state == P.FLAT_EARN and pos.on_bar(T, 1, 1, 1, 1) is None
    assert pos.enter("t0", 100.0, 101.0, 99.0, hand()) is None
    assert pos.state == P.LONG_TREND
    assert pos.p_entry == 100.02 and pos.qty == 10.0
    assert pos.entry_notional == pytest.approx(1000.2)
    assert pos.entry_fee == pytest.approx(1.0002)
    assert pos.total_entry_cost == pytest.approx(1001.2002)
    assert pos.r_unit == 100.0 and pos.p_stop == pytest.approx(91.02) and pos.p_peak == pytest.approx(101.0)
    assert pos.bars_held == 1


def test_entry_bar_peak_is_max_of_entry_and_high():
    pos = P.Position(F, S)
    pos.enter("t0", 100.0, 100.0, 99.0, hand())                           # High below P_entry
    assert pos.p_peak == pytest.approx(100.02)


def test_entry_bar_intrabar_stop():
    pos = P.Position(F, S)
    sz = hand(p_entry=100.0, delta=10.0)                                  # stop 90.0, exactly representable
    tr = pos.enter("t0", 100.0, 101.0, 90.0, sz)                          # Low == stop counts as hit
    assert tr is not None and tr.exit_reason == P.INTRABAR_STOP and tr.bars_held == 1
    assert tr.exit_price == pytest.approx(90.0 * (1 - S))
    assert pos.state == P.FLAT_EARN and pos.qty == 0.0
    tr2 = P.Position(F, S).enter("t0", 100.0, 101.0, 90.01, sz)           # just above the stop: survives
    assert tr2 is None


def test_entry_bar_has_no_gap_test():
    pos = P.Position(F, S)
    tr = pos.enter("t0", 80.0, 101.0, 95.0, hand())                       # Open far below the stop, but the fill is the open
    assert tr is None and pos.state == P.LONG_TREND


def test_enter_misuse_raises():
    pos = long_pos()
    with pytest.raises(ValueError):
        pos.enter("t1", 100.0, 101.0, 99.0, hand())
    with pytest.raises(ValueError):
        P.Position(F, S).enter("t0", 100.0, 101.0, 99.0, size(atr=float("nan")))


# ---- gap vs intra-bar fills ----------------------------------------------------------------------------------
def test_gap_down_open_fills_at_open():
    pos = long_pos()
    tr = pos.on_bar("t1", 90.0, 91.0, 85.0, 86.0)
    assert tr.exit_reason == P.GAP_STOP and tr.exit_price == pytest.approx(90.0 * (1 - S)) and tr.bars_held == 2


def test_open_equal_stop_is_gap_stop():
    tr = long_pos(hand(p_entry=100.0, delta=10.0)).on_bar("t1", 90.0, 95.0, 89.0, 92.0)   # stop 90.0
    assert tr.exit_reason == P.GAP_STOP and tr.exit_price == pytest.approx(90.0 * (1 - S))


def test_intrabar_stop_fills_at_stop_not_low():
    tr = long_pos().on_bar("t1", 95.0, 96.0, 80.0, 85.0)
    assert tr.exit_reason == P.INTRABAR_STOP and tr.exit_price == pytest.approx(91.02 * (1 - S))


def test_survivor_updates_peak_only():
    pos = long_pos()
    assert pos.on_bar("t1", 100.0, 110.0, 95.0, 105.0) is None
    assert pos.p_peak == 110.0 and pos.p_stop == pytest.approx(91.02)    # no ratchet without a daily row
    pos.on_bar("t2", 105.0, 108.0, 100.0, 101.0)
    assert pos.p_peak == 110.0 and pos.bars_held == 3


# ---- ratchet -------------------------------------------------------------------------------------------------
def test_ratchet_chandelier_then_l10_handoff_monotonic():
    pos = long_pos()
    assert pos.on_bar("t1", 126.0, 130.0, 125.0, 128.0, daily={"atr_14d": 2.0, "l_10d_prev": 120.0}) is None
    assert pos.p_stop == pytest.approx(124.0)                             # Chandelier 130 - 6 beats L10 120 and 91.02
    pos.on_bar("t2", 127.5, 128.0, 126.0, 127.0, daily={"atr_14d": 1.0, "l_10d_prev": 120.0})
    assert pos.p_stop == pytest.approx(127.0)                             # tighter ATR raises it (peak stays 130)
    pos.on_bar("t3", 129.0, 129.5, 128.0, 129.0, daily={"atr_14d": 10.0, "l_10d_prev": 128.5})
    assert pos.p_stop == pytest.approx(128.5)                             # L10 now beats Chandelier 100
    pos.on_bar("t4", 129.0, 129.5, 128.6, 129.0, daily={"atr_14d": 20.0, "l_10d_prev": 100.0})
    assert pos.p_stop == pytest.approx(128.5)                             # never moves down
    pos.on_bar("t5", 129.0, 129.5, 128.6, 129.0, daily={"atr_14d": float("nan"), "l_10d_prev": float("nan")})
    assert pos.p_stop == pytest.approx(128.5)                             # NaN ignored
    tr = pos.on_bar("t6", 129.0, 129.0, 128.0, 128.2)
    assert tr.exit_reason == P.INTRABAR_STOP and tr.exit_price == pytest.approx(128.5 * (1 - S))


def test_ratchet_values_only_nan_atr_or_l10():
    pos = long_pos()
    pos.on_bar("t1", 100.0, 120.0, 99.0, 110.0)
    assert pos.ratchet(float("nan"), 105.0) == 105.0
    assert pos.ratchet(2.0, float("nan")) == pytest.approx(114.0)
    assert pos.ratchet(None, None) == pytest.approx(114.0)


def test_ratchet_takes_effect_next_bar_and_not_after_exit():
    pos = long_pos()
    # the 23:00 bar itself is tested with the OLD stop (91.02): low 95 survives although the new stop would be 124
    assert pos.on_bar("t1", 126.0, 130.0, 95.0, 128.0, daily={"atr_14d": 2.0, "l_10d_prev": 120.0}) is None
    assert pos.p_stop == pytest.approx(124.0)
    tr = long_pos().on_bar("t1", 90.0, 95.0, 85.0, 90.0, daily={"atr_14d": 1.0, "l_10d_prev": 200.0})
    assert tr.exit_reason == P.GAP_STOP                                   # exit wins; daily row ignored


# ---- accounting ----------------------------------------------------------------------------------------------
def test_exact_pnl_and_r_multiple_loss():
    pos = long_pos()
    tr = pos.on_bar("t1", 95.0, 96.0, 80.0, 85.0)
    assert tr.exit_price == pytest.approx(91.001796)
    assert tr.gross_proceeds == pytest.approx(910.01796)
    assert tr.exit_fee == pytest.approx(0.91001796)
    assert tr.net_proceeds == pytest.approx(909.10794204)
    assert tr.total_entry_cost == pytest.approx(1001.2002)
    assert tr.pi_net == pytest.approx(-92.09225796)
    assert tr.r_multiple == pytest.approx(-0.9209225796)
    assert (tr.qty, tr.r_unit, tr.entry_time, tr.exit_time) == (10.0, 100.0, "t0", "t1")
    assert tr.stop_0 == pytest.approx(91.02) and tr.stop_at_exit == pytest.approx(91.02)
    assert pos.state == P.FLAT_EARN


def test_exact_pnl_and_r_multiple_win():
    pos = long_pos()
    pos.on_bar("t1", 126.0, 130.0, 125.0, 128.0, daily={"atr_14d": 2.0, "l_10d_prev": 120.0})
    tr = pos.on_bar("t2", 126.0, 127.0, 120.0, 121.0)                     # stop 124 hit intra-bar
    px = 124.0 * (1 - S)
    gross = 10.0 * px
    net = gross * (1 - F)
    assert tr.exit_price == pytest.approx(px) and tr.gross_proceeds == pytest.approx(gross)
    assert tr.pi_net == pytest.approx(net - 1001.2002) and tr.r_multiple == pytest.approx((net - 1001.2002) / 100.0)
    assert tr.p_peak == 130.0 and tr.bars_held == 3 and tr.stop_at_exit == pytest.approx(124.0)
    assert tr.pi_net > 0 and tr.r_multiple > 2.0


def test_sized_trade_loses_about_one_r_at_initial_stop():
    sz = size()
    pos = P.Position(F, S)
    assert pos.enter("t0", 100.0, 101.0, 99.0, sz) is None
    tr = pos.on_bar("t1", 99.0, 99.5, 50.0, 60.0)                         # collapses through the stop
    assert tr.exit_reason == P.INTRABAR_STOP
    assert -1.1 < tr.r_multiple < -1.0                                    # 1R plus ~3.5% of R in fees and slippage
    assert tr.qty == sz.qty and tr.r_unit == sz.r_unit


def test_can_reenter_after_close():
    pos = long_pos()
    pos.on_bar("t1", 90.0, 91.0, 85.0, 86.0)
    assert pos.enter("t2", 100.0, 101.0, 99.0, hand(qty=5.0)) is None
    assert pos.state == P.LONG_TREND and pos.qty == 5.0 and pos.bars_held == 1 and pos.p_peak == 101.0


def test_money_fields_finite():
    tr = long_pos().on_bar("t1", 95.0, 96.0, 80.0, 85.0)
    assert all(math.isfinite(v) for v in dataclasses.astuple(tr) if isinstance(v, float))
