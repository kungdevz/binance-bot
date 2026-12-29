"""v2.1 R4: organic sell-out with recycler lots, sinking-fund unlock (trigger, execution, deficit from reserve), compounding."""
import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester import recycler as RC
from grid_bot.strategy.harvester import sinkfund as SF
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.strategy.harvester.session import ACTIVE, WAIT, HarvesterSession, run

EXACT = F.Filters(step=1e-8, min_qty=1e-8, tick=1e-8, min_notional=5.0)
CFG = HarvesterConfig("BTCUSDT", 0.025, 0.0, version="2.1")


def frame(c, spread=0.002):
    c = np.asarray(c, float)
    n = len(c)
    o = np.r_[c[0], c[:-1]]
    v = np.full(n, 1e6)
    return pd.DataFrame({"Time": pd.date_range("2024-01-01", periods=n, freq="h"), "Open": o, "High": np.maximum(o, c) * (1 + spread),
                         "Low": np.minimum(o, c) * (1 - spread), "Close": c, "Volume": v, "QuoteVolume": v * c})


def ind(d, n, vwap=1e9):
    return pd.DataFrame({"d_atr": np.full(n, d, float) if np.isscalar(d) else np.asarray(d, float), "atr_1h": np.zeros(n),
                         "vwap_168": np.full(n, vwap, float)})


def ramp(*pts):
    out = [pts[0][0]]
    for p, n in pts[1:]:
        out += list(np.linspace(out[-1], p, n + 1)[1:])
    return np.asarray(out, float)


def session_with_lots(n_lots, reserve, cfg=CFG, p0=100.0):
    """An ACTIVE session at bar 10 whose only held lots are the first n_lots main rungs (bought at their rung price)."""
    s = HarvesterSession(cfg, EXACT)
    s.step(0, p0, p0, p0, p0, -1.0, 0.0, 1e6, True, None)                 # qualifying close -> entry at open 1
    s.step(1, p0, p0, p0, p0, 1.0, 0.0, 1e6, True, (0, 0.0, 1e6, p0))
    e = s.engine
    for b in e.base:                                                      # sell the base on paper: keep only the rung lots
        e.cash += b.cost
        b.coin, b.cost, b.state = 0.0, 0.0, "SOLD"
    e.coin_in = e.coin_out = 0.0
    e.dust.coin = e.dust.cost = 0.0
    for r in e.rungs[:n_lots]:
        r.state, r.lot_coin, r.lot_cost = "HOLDING_LOT", r.qty * 0.999, r.qty * r.buy_price
        e.cash -= r.lot_cost
        e.coin_in += r.lot_coin
    for r in e.rungs[n_lots:]:
        r.state = "OFF"                                                   # no further rung buys in these unit scenarios
    e.reserve = reserve
    return s


# ---- pure rules ---------------------------------------------------------------------------------------------------
def test_l_rem():
    assert SF.l_rem(1000.0, 10.0, 90.0, 0.001, 0.0005) == pytest.approx(1000 - 900 * 0.9985)
    assert SF.l_rem(1000.0, 10.0, 120.0, 0.001, 0.0) == 0.0


@pytest.mark.parametrize("d,n,loss,r,want", [(0.1, 4, 10.0, 11.0, True), (0.1, 5, 10.0, 100.0, False), (0.1, 1, 10.0, 11.0, True),
                                             (0.1, 0, 10.0, 11.0, False), (0.0, 2, 10.0, 100.0, False), (-0.5, 2, 10.0, 100.0, False),
                                             (0.1, 2, 10.0, 10.999, False), (0.1, 2, 0.0, 100.0, False), (float("nan"), 2, 1.0, 9.0, False)])
def test_fires_boundaries(d, n, loss, r, want):
    assert SF.fires(d, n, loss, r) is want


# ---- session decision and execution -------------------------------------------------------------------------------------
def _loss_at(s, close):
    held = s.engine.held_lots()
    return SF.l_rem(sum(h[3] for h in held), sum(h[2] for h in held), close, 0.001, 0.00015)


def test_four_lots_fire_five_do_not():
    for n, want in ((4, True), (5, False)):
        s = session_with_lots(n, reserve=1000.0)
        s.step(2, 85.0, 85.0, 85.0, 85.0, 0.5, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
        assert (s.pending_unlock == 2) is want


def test_reserve_margin_exactly_110pct():
    s = session_with_lots(3, reserve=0.0)
    loss = _loss_at(s, 85.0)
    s.engine.reserve = 1.10 * loss * (1 + 1e-12)                          # exactly 110% (float noise absorbed)
    s.step(2, 85.0, 85.0, 85.0, 85.0, 0.5, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
    assert s.pending_unlock == 2
    s = session_with_lots(3, reserve=1.10 * loss * 0.999)
    s.step(2, 85.0, 85.0, 85.0, 85.0, 0.5, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
    assert s.pending_unlock is None


def test_negative_d_atr_or_profitable_lots_do_nothing():
    s = session_with_lots(2, reserve=1000.0)
    s.step(2, 85.0, 85.0, 85.0, 85.0, -0.1, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
    assert s.pending_unlock is None
    s = session_with_lots(2, reserve=1000.0)                              # lots bought at ~96.4 / 92.9, close 97.5: L_rem = 0
    s.step(2, 97.5, 97.5, 97.5, 97.5, 0.5, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
    assert s.pending_unlock is None and s.phase == ACTIVE


def test_v20_never_unlocks():
    s = session_with_lots(2, reserve=1000.0, cfg=HarvesterConfig("BTCUSDT", 0.025))
    s.step(2, 85.0, 85.0, 85.0, 85.0, 0.5, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
    assert s.pending_unlock is None


def test_execution_at_next_open_wallet_untouched_and_compounding():
    s = session_with_lots(3, reserve=500.0)
    e = s.engine
    e.wallet = 777.0
    s.step(2, 85.0, 85.0, 85.0, 85.0, 0.5, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
    cost, qty = e.cost_held(), e.coin_held()
    c_prev = e.cash + e.cost_held()                                        # operating principal before the unlock
    s.step(3, 84.0, 90.0, 80.0, 86.0, 0.5, 0.0, 1e6, True, (2, 0.0, 1e6, 85.0))
    u = e.closes[-1]
    assert u.kind == "unlock" and u.taker and u.bar == 3
    px = 84.0 * (1 - 0.00015)                                              # next open with BTC half spread (ATR 0)
    assert u.proceeds == pytest.approx(qty * px * (1 - 0.001))
    assert u.realized == pytest.approx(u.proceeds - cost) and u.realized < 0
    assert e.wallet == 777.0 and u.to_wallet == 0.0
    assert s.phase == WAIT and s.sinking_unlocks == 1 and s.sellouts == 0
    assert e.lots_held() == 0 and e.coin_held() == 0.0 and e.rungs == [] and e.rec == [] and e.base == []
    assert e.reserve == 0.0
    assert e.cash == pytest.approx(c_prev + 500.0 + u.realized)            # C_op,next = C_op,prev + R_op - L
    assert s.deficit_paid == pytest.approx(-u.realized) and s.unamortized_deficit == 0.0


def test_gap_deficit_above_reserve_is_reported():
    s = session_with_lots(4, reserve=0.0)
    loss = _loss_at(s, 85.0)
    s.engine.reserve = 1.2 * loss
    s.step(2, 85.0, 85.0, 85.0, 85.0, 0.5, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
    s.step(3, 60.0, 60.0, 60.0, 60.0, 0.5, 0.0, 1e6, True, (2, 0.0, 1e6, 85.0))   # gap down at the open
    u = s.engine.closes[-1]
    assert s.deficit_paid == pytest.approx(1.2 * loss)
    assert s.unamortized_deficit == pytest.approx(-u.realized - 1.2 * loss)


def test_recycler_lot_counts_and_blocks_organic_sellout():
    s = session_with_lots(0, reserve=1000.0)
    e = s.engine
    x = e.rec[0]
    x.state, x.buy_price, x.sell_price, x.lot_coin, x.lot_cost = RC.HOLDING_LOT, 99.0, 101.5, 1.0, 99.0
    e.cash -= 99.0
    e.coin_in += 1.0
    assert e.lots_held() == 1
    s.step(2, 99.5, 99.5, 99.5, 99.5, -0.5, 0.0, 1e6, True, (1, 0.0, 1e6, 100.0))
    assert s.phase == ACTIVE                                               # recycler lot held: no sell-out
    s.step(3, 99.5, 102.0, 99.5, 102.0, -0.5, 0.0, 1e6, True, (2, 0.0, 1e6, 99.5))
    assert e.closes[-1].kind == "rec" and s.phase == WAIT and s.sellouts == 1


def test_full_run_unlock_then_resume():
    # entry 100; rally to 108 sells base lots 1-3; 80 swings 95.5 <-> 99.5 harvest rung 1 into the reserve;
    # drop to 93.5 leaves 3 lots (base 4, 5 and rung 1) under water; D_ATR > 0 then unlocks them from the reserve
    pts = [(100, 0), (100, 5), (108.5, 20), (99.5, 20)]
    for _ in range(80):
        pts += [(95.5, 3), (99.5, 3)]
    pts += [(93.5, 20), (93.5, 60)]
    cl = ramp(*pts)
    n = len(cl)
    d = np.full(n, -0.5)
    d[n - 50:] = 0.5
    d[n - 5] = -0.5                                                        # re-entry signal after the unlock
    r = run(frame(cl, 0.001), CFG, ind=ind(d, n), flt=EXACT)
    s, e = r["session"], r["engine"]
    ev = [x for x in s.events if x[1] == "UNLOCK"]
    assert s.sinking_unlocks == 1 and ev[0][0] == n - 49                    # first D_ATR > 0 close is n - 50, executed at the next open
    assert s.cycles == 2 and s.events[-1][1] == "ENTER" and s.phase == ACTIVE
    assert s.deficit_paid > 0 and s.unamortized_deficit == 0.0
    assert r["cashflow_gap"] == pytest.approx(0.0, abs=1e-8)
    assert e.coin_in - e.coin_out == pytest.approx(e.coin_held(), abs=1e-9)


def test_random_walk_conservation_with_unlocks():
    rng = np.random.default_rng(21)
    n = 20_000
    cl = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    d = np.clip(rng.normal(0, 1.5, n), -3, 3)
    for sym in ("BTCUSDT", "ETHUSDT"):
        r = run(frame(cl, 0.004), HarvesterConfig(sym, 0.025, 0.5, version="2.1"), ind=ind(d, n, vwap=1e9), flt=EXACT)
        s, e, tel = r["session"], r["engine"], r["telemetry"]
        assert s.sinking_unlocks > 0
        assert r["cashflow_gap"] == pytest.approx(0.0, abs=1e-6)
        assert tel.inflow.sum() == pytest.approx(e.wallet, abs=1e-6)
        assert all(c.to_wallet == 0.0 for c in e.closes if c.kind == "unlock")
        assert e.coin_in - e.coin_out == pytest.approx(e.coin_held(), abs=1e-9)
        assert (tel.operating_equity > 0).all()
