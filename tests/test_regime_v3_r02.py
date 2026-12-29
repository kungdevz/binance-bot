"""Regime v3.0 R2: ladder, D2 upside lots, inventory skew, GridCycle (fills, freeze / re-arm, exit). Synthetic data only."""
import math

import numpy as np
import pytest

import grid_bot.strategy.pyramid.fills as FL
from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.regime_v3 import config as C
from grid_bot.strategy.regime_v3 import skew as SK
from grid_bot.strategy.regime_v3.cycle import ARMED_BUY, CANCELLED, HOLDING_BASE, HOLDING_LOT, SOLD, GridCycle
from grid_bot.strategy.regime_v3.ladder import (LadderError, build_ladder, c_alloc, check_order, delta_base, raw_levels,
                                                rung_notionals, rung_ratio, rung_weights, upside_targets)
from grid_bot.strategy.regime_v3.regime import CANCEL_BUYS, FREEZE, HARVEST, REARM_BUYS, WAIT, MacroRegimeController

BTC = F.Filters(step=1e-5, min_qty=1e-5, tick=0.01, min_notional=5.0)
OPEN, SLIP, ATR, C_OP = 50_000.0, 0.0005, 1_000.0, 10_000.0


def on_grid(x, step):
    r = x / step
    return abs(r - round(r)) < 1e-6


def started(cost_mult=1.0, flt=BTC, atr=ATR, open_=OPEN, mu=1.0):
    cy = GridCycle(flt, cost_mult=cost_mult)
    cy.start(0, open_, SLIP, mu, C_OP, atr, open_)
    return cy


def identity_gap(cy):
    return cy.cash + cy.cost_held() + cy.handed_out - (cy.alloc + cy.realized_total)


def coin_gap(cy):
    return cy.coin_in + cy.coin_carried - cy.coin_out - cy.coin_held()


def assert_quotes_valid(cy):
    f = cy.flt
    for r in cy.rungs:
        if r.state in (ARMED_BUY, CANCELLED):
            assert on_grid(r.price, f.tick) and on_grid(r.qty, f.step)
            assert r.qty >= f.min_qty and r.qty * r.price >= f.min_notional
        if r.state == HOLDING_LOT:
            assert on_grid(r.sell_price, f.tick) and on_grid(r.lot_coin, f.step)
    for u in cy.held_upside():
        assert on_grid(u.sell_price, f.tick) and on_grid(u.coin, f.step) and u.coin * u.sell_price >= f.min_notional
    quoted = [r.price for r in cy.rungs if r.state in (ARMED_BUY, CANCELLED)]
    assert all(a > b for a, b in zip(quoted, quoted[1:]))


def crash_bar(cy, bar, low_frac):
    """Down bar from just under P_0 to low_frac x P_0 (fills every rung above it)."""
    p0 = cy.p0
    return cy.on_bar(bar, p0 * 0.995, p0 * 0.996, p0 * low_frac, p0 * (low_frac + 0.002))


# ---- ladder math -----------------------------------------------------------------------------------------------
def test_constants_match_manual():
    assert (C.M_RUNGS, C.D_MAX, C.K_SLOPE, C.X_INIT_SHARE, C.N_UPSIDE_LOTS) == (9, 0.18, 0.5, 0.20, 3)
    assert (C.DELTA_BASE_MIN, C.DELTA_ATR_MULT, C.Q_SKEW, C.GAMMA_BUY, C.SELL_COMPRESS, C.DELTA_FLOOR) == (0.022, 0.60, 0.50, 0.25, 0.80, 0.010)


def test_geometric_levels():
    r = rung_ratio()
    assert r == pytest.approx(0.82 ** (1 / 9)) and 1 - r == pytest.approx(0.02181, abs=1e-5)
    lv = raw_levels(100.0)
    assert len(lv) == 9 and lv[-1] == pytest.approx(82.0) and lv[0] == pytest.approx(100 * r)
    assert all(b / a == pytest.approx(r) for a, b in zip(lv, lv[1:]))


def test_pyramid_weights_and_notionals():
    w = rung_weights()
    assert sum(w) == pytest.approx(1.0) and w[-1] / w[0] == pytest.approx(1.5)
    assert np.allclose(np.diff(w), w[0] * 0.5 / 8)
    u = rung_notionals(4_500.0)
    assert sum(u) == pytest.approx(3_600.0) and np.mean(u) == pytest.approx(400.0)
    assert u[0] == pytest.approx(3_600 / 11.25)


def test_c_alloc_and_mayer():
    assert c_alloc(1.0, 10_000) == pytest.approx(4_500.0)
    assert c_alloc(0.5, 10_000) == pytest.approx(2_250.0)
    for bad in (0.7, float("nan")):
        with pytest.raises(ValueError):
            c_alloc(bad, 10_000)


def test_delta_base_floor_and_atr():
    assert delta_base(100.0, 50_000.0) == 0.022
    assert delta_base(2_500.0, 50_000.0) == pytest.approx(0.03)
    assert delta_base(1_833.3333333333333, 50_000.0) == pytest.approx(0.022)
    with pytest.raises(ValueError):
        delta_base(float("nan"), 50_000.0)


def test_build_ladder_rounding_and_order():
    lad = build_ladder(50_000.0, 4_500.0, BTC)
    raw, u = raw_levels(50_000.0), rung_notionals(4_500.0)
    for r, lv, uu in zip(lad.rungs, raw, u):
        assert on_grid(r.price, BTC.tick) and lv - BTC.tick < r.price <= lv
        assert on_grid(r.qty, BTC.step) and uu - BTC.step * r.price < r.notional <= uu
        assert r.notional >= BTC.min_notional
    assert all(a.price > b.price for a, b in zip(lad.rungs, lad.rungs[1:]))


def test_build_ladder_refuses_min_notional_and_coarse_tick():
    with pytest.raises(LadderError):
        build_ladder(50_000.0, 40.0, BTC)                  # ~3.6 USDT per rung < minNotional 5
    coarse = F.Filters(step=0.001, min_qty=0.001, tick=1.0, min_notional=5.0)
    with pytest.raises(LadderError):
        build_ladder(20.0, 4_500.0, coarse)                # 2.2% of 20 < one tick: rungs collide
    with pytest.raises(LadderError):
        check_order(0.0, 100.0, BTC, "x")


def test_committed_filters_and_temporal_bnb_tick():
    assert F.get("BNBUSDT", "temporal").tick == 0.0001 and F.get("BNBUSDT").tick == 0.1
    lad = build_ladder(5.0, 4_500.0, F.get("BNBUSDT", "temporal"))      # 2018-like BNB price
    assert len(lad.rungs) == 9 and all(on_grid(r.price, 0.0001) for r in lad.rungs)


# ---- D2 upside lots ----------------------------------------------------------------------------------------------
def test_upside_targets_ceil_geometric():
    t = upside_targets(50_025.0, 0.03, 0.01)
    for k, x in enumerate(t, 1):
        raw = 50_025.0 * 1.03 ** k
        assert on_grid(x, 0.01) and raw <= x < raw + 0.01


def test_start_base_buy_and_equal_lots():
    cy = started()
    px = OPEN * (1 + SLIP)
    assert cy.p0 == pytest.approx(px) and cy.alloc == pytest.approx(4_500.0)
    assert cy.delta0 == pytest.approx(max(0.022, 0.6 * ATR / OPEN))
    qty = math.floor(900.0 / px / BTC.step + 1e-9) * BTC.step
    net = qty * (1 - FL.TAKER_FEE)
    lots = [u.coin for u in cy.upside]
    assert len(lots) == 3 and len(set(lots)) == 1 and all(on_grid(x, BTC.step) for x in lots)
    assert sum(lots) + cy.dust.coin == pytest.approx(net, abs=1e-12) and 0 <= cy.dust.coin < BTC.step
    assert [u.sell_price for u in cy.upside] == upside_targets(px, cy.delta0, BTC.tick)
    assert cy.cost_held() == pytest.approx(qty * px, abs=1e-9) and cy.cash == pytest.approx(4_500.0 - qty * px)
    assert abs(coin_gap(cy)) < 1e-9 and abs(identity_gap(cy)) < 1e-9
    assert all(r.state == ARMED_BUY and r.since == 0 for r in cy.rungs)
    assert [r.base_price for r in cy.rungs] == [r.price for r in build_ladder(px, 4_500.0, BTC).rungs]
    assert_quotes_valid(cy)


def test_start_with_half_mu():
    cy = started(mu=0.5)
    assert cy.alloc == pytest.approx(2_250.0) and sum(r.usdt for r in cy.rungs) == pytest.approx(1_800.0)


def test_upside_lots_static_never_rebought_and_exempt():
    cy = started()
    crash_bar(cy, 1, 0.89)                                  # fill rungs 1..5 -> q > 0.5
    q = cy.on_close(1, ATR, cy.p0 * 0.89)
    assert q > 0.5
    assert [u.sell_price for u in cy.upside] == upside_targets(cy.p0, cy.delta0, BTC.tick)
    top = cy.upside[0].sell_price
    cy.on_bar(2, cy.p0 * 0.9, top * 1.001, cy.p0 * 0.9, top)    # spike sells upside lot 1 (and downside lots on the way)
    assert cy.upside[0].state == SOLD
    for b in range(3, 6):
        cy.on_bar(b, cy.p0 * 0.95, cy.p0 * 0.96, cy.p0 * 0.70, cy.p0 * 0.75)
    assert cy.upside[0].state == SOLD and cy.upside[0].coin == 0.0  # never re-bought
    assert abs(coin_gap(cy)) < 1e-9 and abs(identity_gap(cy)) < 1e-9


# ---- skew (pure) ---------------------------------------------------------------------------------------------------
def test_q_ratio_clamped():
    assert SK.q_ratio(2_250.0, 4_500.0) == 0.5
    assert SK.q_ratio(4_600.0, 4_500.0) == 1.0 and SK.q_ratio(-1.0, 4_500.0) == 0.0
    with pytest.raises(ValueError):
        SK.q_ratio(1.0, 0.0)


def test_q_exactly_half_is_unskewed():
    prices = [100.0, 97.82, 95.69]
    assert SK.skewed_buy_prices(prices, 0.5, 5.0, 100.0, 0.01) == prices
    assert SK.delta_eff(0.03, 0.5) == 0.03
    assert SK.sell_target(100.0, 0.03, 0.5, 0.01) == pytest.approx(103.0)
    assert SK.skewed_buy_prices(prices, 0.5001, 5.0, 100.0, 0.01) != prices
    assert SK.delta_eff(0.03, 0.5001) < 0.03


def test_buy_widening_formula():
    base = [r.price for r in build_ladder(50_000.0, 4_500.0, BTC).rungs]
    q, atr, p0 = 0.9, 2_000.0, 50_000.0
    f = 1 - 0.25 * 0.4 * atr / p0
    assert SK.buy_factor(q, atr, p0) == pytest.approx(0.996)
    out = SK.skewed_buy_prices(base, q, atr, p0, 0.01)
    for b, x in zip(base, out):
        assert on_grid(x, 0.01) and b * f - 0.01 < x <= b * f
    assert all(a > b for a, b in zip(out, out[1:]))


def test_buy_widening_keeps_strict_order_on_coarse_tick():
    out = SK.skewed_buy_prices([10.3, 10.2, 10.1], 1.0, 4.0, 10.0, 0.1)    # factor 0.95 -> 9.7850 / 9.69 / 9.595
    assert out == [9.7, 9.6, 9.5]
    out = SK.skewed_buy_prices([1.02, 1.01], 1.0, 0.0788, 1.0, 0.01)       # factor 0.99015: both floor to 1.00 -> second pushed down
    assert out == [1.0, 0.99]


def test_sell_compression_and_floor():
    assert SK.delta_eff(0.022, 1.0) == pytest.approx(0.022 * 0.6)
    assert SK.delta_eff(0.03, 0.75) == pytest.approx(0.03 * 0.8)
    assert SK.delta_eff(0.015, 1.0) == 0.010                               # floor +1.0% binds
    assert SK.delta_eff(0.012, 0.9) == 0.010
    assert SK.sell_target(100.0, 0.015, 1.0, 0.01) == pytest.approx(101.0)
    assert SK.sell_target(100.001, 0.03, 0.75, 0.01) == pytest.approx(102.41)   # ceil(102.40102)
    assert SK.sell_target(100.0, 0.03, 1.0, 0.01, exempt=True) == pytest.approx(103.0)
    assert SK.delta_eff(C.DELTA_BASE_MIN, 1.0) > C.DELTA_FLOOR                # manual constants: the floor cannot bind


# ---- cycle: fills, re-quote --------------------------------------------------------------------------------------
def test_no_fill_in_start_bar():
    cy = started()
    assert crash_bar(cy, 0, 0.85) == [] and all(r.state == ARMED_BUY for r in cy.rungs)


def test_crash_fills_rungs_and_requote_skews():
    cy = started()
    fills = crash_bar(cy, 1, 0.89)
    held = cy.held_rungs()
    assert [r.m for r in held] == [1, 2, 3, 4, 5] and all(f.side == "buy" for f in fills)
    assert all(r.delta == cy.delta0 and r.sell_price == pytest.approx(math.ceil(r.fill_price * (1 + r.delta) / 0.01) * 0.01)
               for r in held)                                              # q_last = 0 at fill: baseline target
    atr2, close2 = 1_500.0, cy.p0 * 0.89
    q = cy.on_close(1, atr2, close2)
    assert q == pytest.approx(cy.cost_held() / cy.alloc) and 0.55 < q < 0.65
    base = [r.base_price for r in cy.rungs]
    expect = SK.skewed_buy_prices(base, q, atr2, cy.p0, BTC.tick)
    for r, e in zip(cy.rungs, expect):
        if r.state == ARMED_BUY:
            assert r.price == e < r.base_price
            assert r.qty == pytest.approx(math.floor(r.usdt / e / BTC.step + 1e-9) * BTC.step)
    for r in held:
        de = max(0.01, r.delta * (1 - 0.8 * (q - 0.5)))
        assert r.sell_price == pytest.approx(math.ceil(r.fill_price * (1 + de) / 0.01 - 1e-9) * 0.01)
        assert r.delta == cy.delta0                                        # lot delta locked at fill
    assert cy.delta_now == delta_base(atr2, close2)
    assert_quotes_valid(cy)


def test_skew_reverts_when_q_falls_to_half():
    cy = started()
    crash_bar(cy, 1, 0.89)
    cy.on_close(1, ATR, cy.p0 * 0.89)
    for r in cy.held_rungs():
        r.lot_cost *= 0.1                                                  # force q <= 0.5 (pure re-quote check)
    q = cy.on_close(2, ATR, cy.p0 * 0.89)
    assert q <= 0.5
    assert all(r.price == r.base_price for r in cy.rungs if r.state == ARMED_BUY)
    assert all(r.sell_price == SK.sell_target(r.fill_price, r.delta, 0.0, BTC.tick) for r in cy.held_rungs())


def test_no_same_bar_round_trip():
    cy = started()
    p0 = cy.p0
    r1 = cy.rungs[0]
    tgt = r1.price * (1 + cy.delta0) * 1.01
    fills = cy.on_bar(1, p0 * 0.99, tgt, r1.price * 0.99, r1.price * 0.995)   # down bar: O-H-L-C, buy at L, high came before
    fills2 = cy.on_bar(2, r1.price, r1.price * 1.001, r1.price * 0.995, r1.price)
    assert [f.side for f in fills] == ["buy"] and r1.state in (HOLDING_LOT,) and fills2 == []
    up = cy.on_bar(3, r1.price, r1.sell_price * 1.01, r1.price * 0.999, r1.sell_price)
    assert [f.side for f in up] == ["sell"] and r1.state == ARMED_BUY and r1.trips == 1 and r1.since == 3
    closes = cy.pop_closes()
    assert len(closes) == 1 and closes[0].kind == "rung" and closes[0].realized > 0 and cy.closes == []
    assert cy.handed_out == pytest.approx(closes[0].realized)
    assert abs(coin_gap(cy)) < 1e-9 and abs(identity_gap(cy)) < 1e-9


def test_lot_delta_from_last_close_before_fill():
    cy = started()
    cy.on_close(0, 3_000.0, OPEN)                                          # delta_now = 0.036 from close of bar 0
    r1 = cy.rungs[0]
    cy.on_bar(1, cy.p0 * 0.99, cy.p0 * 0.99, r1.price * 0.99, r1.price * 0.995)
    assert r1.state == HOLDING_LOT and r1.delta == pytest.approx(0.036)
    cy.on_close(1, 100.0, OPEN)                                            # later ATR does not move the locked lot delta
    assert r1.delta == pytest.approx(0.036)


@pytest.mark.parametrize("cost_mult", [1.0, 1.5])
def test_random_walk_conservation_and_filters(cost_mult):
    rng = np.random.default_rng(11)
    cy = started(cost_mult=cost_mult)
    p = cy.p0
    for bar in range(1, 600):
        o = p
        p = max(p * math.exp(rng.normal(0, 0.012)), cy.p0 * 0.6)
        h, l = max(o, p) * (1 + abs(rng.normal(0, 0.004))), min(o, p) * (1 - abs(rng.normal(0, 0.004)))
        cy.on_bar(bar, o, h, l, p)
        cy.on_close(bar, ATR * (1 + 0.5 * rng.random()), p)
        assert abs(coin_gap(cy)) < 1e-9 and abs(identity_gap(cy)) < 1e-9
        assert -1e-9 <= cy.cash and 0 <= cy.q_last <= 1
        assert_quotes_valid(cy)
        if cy.sold_out:
            break
    assert sum(r.trips for r in cy.rungs) > 0 and cy.realized_total > 0
    for c in cy.closes:
        assert c.taker or c.realized > 0                                   # maker closes always above cost


def test_fees_scale_with_cost_mult():
    a, b = started(1.0), started(1.5)
    assert b.fees == pytest.approx(1.5 * a.fees) and sum(u.coin for u in b.upside) <= sum(u.coin for u in a.upside)


# ---- freeze / re-arm ----------------------------------------------------------------------------------------------
def test_freeze_cancels_buys_keeps_sells_and_rearms():
    cy = started()
    r1 = cy.rungs[0]
    cy.on_bar(1, cy.p0 * 0.99, cy.p0 * 0.99, r1.price * 0.99, r1.price * 0.995)
    assert r1.state == HOLDING_LOT
    cy.cancel_buys(2)
    assert cy.frozen and cy.armed_notional() == 0.0
    assert all(r.state == CANCELLED for r in cy.rungs if r is not r1)
    fills = cy.on_bar(2, r1.price * 0.99, r1.sell_price * 1.01, cy.p0 * 0.80, r1.sell_price)   # crash then rally
    assert [f.side for f in fills] == ["sell"] and r1.state == CANCELLED                       # sold, not re-armed
    cy.on_close(2, ATR, r1.sell_price)
    assert_quotes_valid(cy)
    cy.rearm_buys(3)
    assert not cy.frozen and all(r.state == ARMED_BUY and r.since == 3 for r in cy.rungs)
    assert cy.on_bar(3, cy.p0 * 0.9, cy.p0 * 0.9, cy.p0 * 0.85, cy.p0 * 0.86) == []           # re-armed orders: from next bar
    assert len(cy.on_bar(4, cy.p0 * 0.99, cy.p0 * 0.99, cy.p0 * 0.95, cy.p0 * 0.96)) >= 1
    assert abs(coin_gap(cy)) < 1e-9 and abs(identity_gap(cy)) < 1e-9


def _dispatch(cy, decisions, bar):
    for d in decisions:
        for a in d.actions:
            {CANCEL_BUYS: cy.cancel_buys, REARM_BUYS: cy.rearm_buys}[a](bar)


def test_controller_day1_crash_freeze_and_unfreeze_drive_the_cycle():
    import pandas as pd
    ctl = MacroRegimeController(state=HARVEST)
    cy = started()
    day = pd.Timestamp("2022-05-10")
    crash = {"close": 91.0, "sma_120d": 100.0, "er_14d": 0.30, "d_atr_1d": -2.5, "d_atr_1w": -1.5, "ready": True}
    d = ctl.on_bar_close(day + pd.Timedelta(hours=23), crash)                   # day 1 of a crash: bear not confirmed
    assert d.state == FREEZE and d.actions == (CANCEL_BUYS,) and d.bear_count == 1
    assert cy.armed_notional() > 0
    _dispatch(cy, ctl.due(day + pd.Timedelta(days=1)), 24)
    assert cy.frozen and cy.armed_notional() == 0.0
    calm = {"close": 99.0, "sma_120d": 100.0, "er_14d": 0.35, "d_atr_1d": -1.8, "d_atr_1w": -0.5, "ready": True}
    d = ctl.on_bar_close(day + pd.Timedelta(days=1, hours=23), calm)
    assert d.state == HARVEST and d.actions == (REARM_BUYS,)
    _dispatch(cy, ctl.due(day + pd.Timedelta(days=2)), 48)
    assert not cy.frozen and cy.armed_notional() > 0


def test_sell_out_while_frozen_returns_to_wait():
    ctl = MacroRegimeController(state=FREEZE)
    cy = started()
    cy.cancel_buys(1)
    top = cy.upside[-1].sell_price
    cy.on_bar(1, cy.p0, top * 1.01, cy.p0 * 0.999, top)                    # all 3 upside lots sell
    assert cy.sold_out and all(u.state == SOLD for u in cy.upside)
    ctl.cycle_closed()
    assert ctl.state == WAIT
    gap = identity_gap(cy)
    cash = cy.end()
    assert not cy.active and abs(gap) < 1e-9
    assert cash + cy.dust.cost + cy.handed_out == pytest.approx(cy.alloc + cy.realized_total)


# ---- taker exit (LIQUIDATE / unlock execution) --------------------------------------------------------------------
@pytest.mark.parametrize("cost_mult", [1.0, 1.5])
def test_exit_all_taker_fill(cost_mult):
    cy = started(cost_mult)
    crash_bar(cy, 1, 0.89)
    cost = cy.cost_held()
    qty = sum(r.lot_coin for r in cy.held_rungs()) + sum(u.coin for u in cy.upside) + math.floor(cy.dust.coin / BTC.step + 1e-9) * BTC.step
    o, s = cy.p0 * 0.86, 0.001
    res = cy.exit_all(30, o, s)
    assert res.qty == pytest.approx(qty) and res.price == pytest.approx(o * (1 - s))
    assert res.proceeds == pytest.approx(qty * o * (1 - s) * (1 - FL.TAKER_FEE * cost_mult))
    assert res.loss == pytest.approx(res.cost - res.proceeds) and res.loss > 0
    assert res.cost == pytest.approx(cost - cy.dust.cost)
    assert not cy.active and cy.n_lots_held() == 0 and cy.armed_notional() == 0.0 and cy.dust.coin < BTC.step
    assert cy.closes[-1].kind == "exit" and cy.closes[-1].taker and cy.handed_out == 0.0
    assert abs(coin_gap(cy)) < 1e-9 and abs(identity_gap(cy)) < 1e-9


def test_exit_with_nothing_held():
    cy = started()
    for u in cy.upside:
        u.state, u.coin, u.cost = SOLD, 0.0, 0.0
    res = cy.exit_all(5, OPEN, 0.001)
    assert res.qty == 0.0 and res.proceeds == 0.0 and not cy.active


def test_states_exported():
    assert {ARMED_BUY, HOLDING_LOT, CANCELLED, HOLDING_BASE, SOLD} == {"ARMED_BUY", "HOLDING_LOT", "CANCELLED", "HOLDING_BASE", "SOLD"}
