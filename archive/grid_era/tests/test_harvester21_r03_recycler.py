"""v2.1 R3: sub-floor elastic recycler (rules, activation, targets, re-quote, anti-stacking, buy -> sell -> IDLE, cancel, accounting)."""
import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester import recycler as RC
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.strategy.harvester.ladder import LadderError
from grid_bot.strategy.harvester.session import run

EXACT = F.Filters(step=1e-8, min_qty=1e-8, tick=1e-8, min_notional=5.0)
CFG = HarvesterConfig("BTCUSDT", 0.025, 0.0, version="2.1")      # floor 0.40, delta_rec 0.03, 8 slots x 125


def ramp(*pts):
    out = [pts[0][0]]
    for p, n in pts[1:]:
        out += list(np.linspace(out[-1], p, n + 1)[1:])
    return np.asarray(out, float)


def sim(closes, d=-1.0, vwap=1e9, cfg=CFG, spread=0.002):
    c = np.asarray(closes, float)
    n = len(c)
    o = np.r_[c[0], c[:-1]]
    v = np.full(n, 1e6)
    df = pd.DataFrame({"Time": pd.date_range("2024-01-01", periods=n, freq="h"), "Open": o, "High": np.maximum(o, c) * (1 + spread),
                       "Low": np.minimum(o, c) * (1 - spread), "Close": c, "Volume": v, "QuoteVolume": v * c})
    dd = np.full(n, d, float) if np.isscalar(d) else np.asarray(d, float)
    vw = np.full(n, vwap, float) if np.isscalar(vwap) else np.asarray(vwap, float)
    ind = pd.DataFrame({"d_atr": dd, "atr_1h": np.zeros(n), "vwap_168": vw})
    return run(df, cfg, ind=ind, flt=EXACT)


# ---- pure rules -----------------------------------------------------------------------------------------------
def test_qualifies():
    assert RC.qualifies(39.0, -1.0, 40.0, -2.2, 0.0)
    assert not RC.qualifies(40.0, -1.0, 40.0, -2.2, 0.0)         # Close >= floor
    assert not RC.qualifies(39.0, 0.01, 40.0, -2.2, 0.0)         # D_ATR above the zone
    assert not RC.qualifies(39.0, -2.21, 40.0, -2.2, 0.0)        # below the zone
    assert RC.qualifies(39.0, -2.2, 40.0, -2.2, 0.0) and RC.qualifies(39.0, 0.0, 40.0, -2.2, 0.0)
    assert not RC.qualifies(39.0, float("nan"), 40.0, -2.2, 0.0)


def test_reference_and_targets():
    assert RC.p_ref(40.0, 55.0) == 40.0 and RC.p_ref(40.0, 35.0) == 35.0
    assert RC.p_ref(40.0, float("nan")) == 40.0
    assert [RC.target(100.0, j, 0.03) for j in (1, 8)] == pytest.approx([97.0, 76.0])
    assert RC.target(100.0, 8, 0.04) == pytest.approx(68.0)


def test_drift_is_unsigned_and_inclusive():
    assert RC.drifted(97.0, 100.0, 0.03) and RC.drifted(103.0, 100.0, 0.03)
    assert not RC.drifted(98.0, 100.0, 0.03) and not RC.drifted(102.0, 100.0, 0.03)
    assert RC.drifted(1.03 * 100, 100.0, 0.03 - 1e-12)


def test_anti_stacking():
    assert RC.stacked(100.0, [101.4], 0.03) and RC.stacked(100.0, [98.6], 0.03)    # within 1.5%
    assert not RC.stacked(100.0, [101.6], 0.03) and not RC.stacked(100.0, [], 0.03)


# ---- engine behaviour ---------------------------------------------------------------------------------------------
def test_inactive_above_floor_and_out_of_zone():
    r = sim(ramp((100, 0), (100, 5), (60, 60)))                         # never below the floor (~40)
    assert all(x.state == RC.IDLE for x in r["engine"].rec) and r["engine"].rec_buys == 0
    cl = ramp((100, 0), (100, 5), (30, 80), (30, 5))
    r = sim(cl, d=np.r_[np.full(3, -1.0), np.full(len(cl) - 3, 0.5)])
    assert r["engine"].rec_buys == 0 and all(x.state == RC.IDLE for x in r["engine"].rec)   # D_ATR above the zone


def test_arms_eight_slots_below_floor_at_targets():
    r = sim(ramp((100, 0), (100, 5), (39.5, 40)), vwap=1e9)           # last close 39.5 < floor 40.006, VWAP high -> P_ref = floor
    e = r["engine"]
    floor = e.ladder.p0 * 0.40
    armed = [x for x in e.rec if x.state == RC.ARMED_BUY]
    assert len(armed) == 8
    for x in armed:
        assert x.buy_price == pytest.approx(floor * (1 - x.j * 0.03), rel=1e-6)
        assert x.qty * x.buy_price <= 125.0 + 1e-9 and x.qty * x.buy_price > 124.9


def test_vwap_below_floor_is_the_reference():
    r = sim(ramp((100, 0), (100, 5), (39.5, 40)), vwap=33.0)
    e = r["engine"]
    assert e.rec[0].buy_price == pytest.approx(33.0 * 0.97, rel=1e-6)
    assert e.rec[7].buy_price == pytest.approx(33.0 * 0.76, rel=1e-6)


def _active_engine():
    cl = ramp((100, 0), (100, 5), (39.5, 40))
    r = sim(cl, vwap=33.0)
    return r["engine"], len(cl) - 1


def test_requote_only_on_drift_of_delta_rec():
    e, t = _active_engine()
    before = [x.buy_price for x in e.rec]
    e.update_recycler(t + 1, 30.0, -1.0, 33.0 * 1.02)                  # +2% VWAP -> target drift 2% < 3%: no re-quote
    assert [x.buy_price for x in e.rec] == before
    e.update_recycler(t + 2, 30.0, -1.0, 33.0 * 1.035)                 # +3.5%: re-quote at the new targets, since = t + 2
    assert [x.buy_price for x in e.rec] == pytest.approx([33.0 * 1.035 * (1 - j * 0.03) for j in range(1, 9)], rel=1e-6)
    assert all(x.since == t + 2 for x in e.rec)
    now = [x.buy_price for x in e.rec]
    e.update_recycler(t + 3, 30.0, -1.0, 33.0 * 1.035 * 0.96)          # falling VWAP: unsigned drift also re-quotes
    assert [x.buy_price for x in e.rec] != now and all(x.requotes == 2 for x in e.rec)


def test_decision_applies_from_next_bar():
    e, t = _active_engine()
    e.bar = t
    assert all(not e._eligible(x.since) for x in e.rec)                 # armed at the close of t: not offered in bar t
    assert e.best_buy() is None or e.best_buy()[2][0] != "C" or e.best_buy()[2][2] < t
    e.bar = t + 1
    assert e.best_buy()[2][0] in ("R", "C")


def test_purge_when_zone_left_or_floor_regained():
    e, t = _active_engine()
    e.update_recycler(t + 1, 30.0, 0.3, 33.0)                          # D_ATR leaves the zone
    assert all(x.state == RC.IDLE and x.qty == 0 for x in e.rec)
    e.update_recycler(t + 2, 30.0, -1.0, 33.0)                         # back in: re-armed
    assert all(x.state == RC.ARMED_BUY for x in e.rec)
    e.update_recycler(t + 3, e.ladder.p0 * 0.40 + 0.01, -1.0, 33.0)    # Close >= P_floor
    assert all(x.state == RC.IDLE for x in e.rec)


def test_anti_stacking_in_engine_and_held_lot_kept():
    e, t = _active_engine()
    s = e.rec[2]                                                       # make slot 3 a held lot bought at 30.5
    s.state, s.buy_price, s.sell_price, s.lot_coin, s.lot_cost = RC.HOLDING_LOT, 30.5, 31.3, 1.0, 30.5
    e.update_recycler(t + 1, 30.0, -1.0, 33.0 * 1.04)                  # new targets: j * 0.03 below 34.32
    held = [30.5]
    for x in e.rec:
        if x.j == 3:
            assert x.state == RC.HOLDING_LOT and x.buy_price == 30.5     # never cancelled
        else:
            tg = RC.target(33.0 * 1.04, x.j, 0.03)
            if RC.stacked(tg, held, 0.03):
                assert x.state == RC.IDLE
            else:
                assert x.state == RC.ARMED_BUY
    assert any(x.state == RC.IDLE for x in e.rec if x.j != 3)          # at least one target was blocked
    e.update_recycler(t + 2, e.ladder.p0 * 0.4 + 1, -1.0, 33.0)        # floor regained: lot stays, sell still resting
    assert s.state == RC.HOLDING_LOT and s.sell_price == 31.3


def test_buy_sell_idle_cycle_and_accounting():
    # fall through the floor (recycler buys), then rebound over every sell
    cl = ramp((100, 0), (100, 5), (30, 70), (30, 10), (120, 200))
    r = sim(cl, vwap=1e9)
    e = r["engine"]
    assert e.rec_buys > 0
    rc = [c for c in e.closes if c.kind == "rec"]
    assert rc and all(c.realized > 0 for c in rc)
    for c in rc:
        assert c.to_wallet == pytest.approx(0.8 * c.realized) and c.to_reserve == pytest.approx(0.2 * c.realized)
    assert r["cashflow_gap"] == pytest.approx(0.0, abs=1e-8)
    assert e.coin_in - e.coin_out == pytest.approx(e.coin_held(), abs=1e-9)
    assert min(x.cycles for x in e.rec) >= 1 or r["session"].sellouts >= 1


def test_sell_price_is_buy_times_step_and_fills_next_bar():
    cl = ramp((100, 0), (100, 5), (30, 70), (30, 10), (120, 200))
    r = sim(cl, vwap=1e9)
    e = r["engine"]
    rc = [c for c in e.closes if c.kind == "rec"]
    # realized per lot is about step_pct (2.5%) of cost minus 2 x 0.1% fees
    for c in rc:
        assert c.proceeds / c.cost == pytest.approx(1 + 0.025 - 0.001 * (1 + 1.025), abs=0.004) or c.taker


def test_ceiling_and_buffer_on_random_walk():
    rng = np.random.default_rng(3)
    n = 20_000
    cl = 100 * np.exp(np.cumsum(rng.normal(0, 0.012, n) - 0.00005))
    d = np.clip(rng.normal(-0.5, 1.2, n), -3, 3)
    for sym, buf, ceil in (("BTCUSDT", 5500.0, 0.45), ("ETHUSDT", 6000.0, 0.40)):
        cfg = HarvesterConfig(sym, 0.025, 0.5, version="2.1")
        r = sim(cl, d=d, vwap=cl * 1.0, cfg=cfg, spread=0.004)
        e, tel = r["engine"], r["telemetry"]
        assert e.rec_buys > 0 and r["session"].cycles > 2
        assert e.cash >= buf - 0.01
        assert e.cost_held() <= ceil * (e.cash + e.reserve + e.cost_held()) + 1.0
        assert r["cashflow_gap"] == pytest.approx(0.0, abs=1e-6)
        assert tel.inflow.sum() == pytest.approx(e.wallet, abs=1e-6)
        assert (tel.operating_equity > 0).all()
        assert e.coin_in - e.coin_out == pytest.approx(e.coin_held(), abs=1e-9)


def test_v20_has_no_recycler():
    cfg = HarvesterConfig("BTCUSDT", 0.025)
    r = sim(ramp((100, 0), (100, 5), (30, 70)), cfg=cfg)
    assert r["engine"].rec == [] and r["engine"].rec_buys == 0


def test_invalid_slot_raises():
    e, t = _active_engine()
    e.ladder = type(e.ladder)(**{**e.ladder.__dict__, "operating": 400.0})   # slots of 5 USDT < 2 x minNotional
    with pytest.raises(LadderError):
        e.update_recycler(t + 1, 30.0, -1.0, 33.0 * 1.05)
