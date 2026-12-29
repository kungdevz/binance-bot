"""v2.1 R2: ladder tables, recycler slots, min-notional for every coin, analytic drawdown bound, exposure/buffer invariants."""
import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester import ladder as L
from grid_bot.strategy.harvester.config import HarvesterConfig, candidates
from grid_bot.strategy.harvester.session import run
from grid_bot.strategy.harvester.tiers import ALL_COINS, TIER_A_V21, TIER_B_V21

EXACT = F.Filters(step=1e-8, min_qty=1e-8, tick=1e-8, min_notional=5.0)


@pytest.mark.parametrize("sym,k,n,q1,qn", [("BTCUSDT", 0.5, 25, 80.0, 120.0), ("BTCUSDT", 0.0, 25, 100.0, 100.0),
                                           ("ETHUSDT", 0.5, 22, 80.0, 120.0), ("ETHUSDT", 0.0, 22, 100.0, 100.0)])
def test_ladder_tables(sym, k, n, q1, qn):
    cfg = HarvesterConfig(sym, 0.025, k, version="2.1")
    lad = L.build(cfg, 1000.0, flt=EXACT)
    assert len(lad.rungs) == n
    assert lad.rungs[0].q_usdt == pytest.approx(q1)
    assert lad.rungs[-1].q_usdt == pytest.approx(qn)
    assert sum(r.q_usdt for r in lad.rungs) == pytest.approx(cfg.tier.grid * 10_000)
    assert lad.rungs[-1].buy_price == pytest.approx(1000.0 * cfg.tier.floor)
    assert len(lad.base_lots) == cfg.tier.base_lots
    assert all(b.usdt == pytest.approx(200.0) for b in lad.base_lots)
    assert [b.sell_price for b in lad.base_lots] == pytest.approx([1000.0 * (1 + m * 0.025) for m in range(1, cfg.tier.base_lots + 1)])


def test_spacing_and_partition():
    assert L.spacing(TIER_A_V21) == pytest.approx(0.0360, abs=5e-5)
    assert L.spacing(TIER_B_V21) == pytest.approx(0.0533, abs=5e-5)
    for sym, buf in (("BTCUSDT", 5500.0), ("ETHUSDT", 6000.0)):
        cfg = HarvesterConfig(sym, 0.025, version="2.1")
        lad = L.build(cfg, 1000.0, flt=EXACT)
        assert lad.rec_usdt == pytest.approx(1000.0)
        assert lad.buffer_usdt == pytest.approx(buf)
        assert lad.x_init_usdt + sum(r.q_usdt for r in lad.rungs) + lad.rec_usdt + lad.buffer_usdt == pytest.approx(10_000.0)
        assert L.rec_slots(cfg) == [125.0] * 8
    assert L.rec_slots(HarvesterConfig("BTCUSDT", 0.025)) == []                  # v2.0 has no recycler
    assert L.build(HarvesterConfig("BTCUSDT", 0.025), 1000.0, flt=EXACT).rec_usdt == 0.0


def test_v20_ladder_unchanged():
    lad = L.build(HarvesterConfig("ETHUSDT", 0.025), 2000.0, operating=12_000.0, flt=EXACT)
    assert lad.buffer_usdt == pytest.approx(7200.0)


def test_every_coin_valid_at_its_low():
    lows = {"SUIUSDT": 0.36, "XRPUSDT": 0.28, "NEARUSDT": 0.84, "UNIUSDT": 2.0}
    for s in ALL_COINS:
        for c in candidates(s, version="2.1"):
            p0 = lows.get(s, 10.0)
            L.build(c, p0)                                                       # 80 USDT rung >= 2 x 5
            L.check_rec_slot(c, p0 * c.tier.floor * 0.5)                         # recycler slot far below the floor


def test_too_small_raises():
    with pytest.raises(L.LadderError):
        L.build(HarvesterConfig("BTCUSDT", 0.025, version="2.1"), 100_000.0, operating=100.0)
    with pytest.raises(L.LadderError):
        L.check_rec_slot(HarvesterConfig("BTCUSDT", 0.025, version="2.1"), 50_000.0, c_op=500.0)   # slot 6.25 < 2 x 5


@pytest.mark.parametrize("tier,crash,want", [(TIER_A_V21, 0.27, 0.228), (TIER_B_V21, 0.18, 0.233)])
def test_worst_case_bound(tier, crash, want):
    assert L.worst_case_drawdown(tier, 0.5, crash) == pytest.approx(want, abs=0.0006)
    assert L.worst_case_drawdown(tier, 0.5, crash) <= 0.25


@pytest.mark.parametrize("tier,want", [(TIER_A_V21, 0.757), (TIER_B_V21, 0.838)])
def test_crash_level_for_25pct(tier, want):
    c = L.crash_for_drawdown(tier, 0.5, 0.25)
    assert 1 - c == pytest.approx(want, abs=0.002)
    assert L.worst_case_drawdown(tier, 0.5, c) == pytest.approx(0.25, abs=1e-6)


def test_limits_and_ceiling():
    assert L.worst_case_drawdown(TIER_A_V21, 0.5, 0.0) == pytest.approx(0.45)    # price -> 0 loses the exposure ceiling
    assert L.worst_case_drawdown(TIER_B_V21, 0.5, 0.0) == pytest.approx(0.40)
    assert L.worst_case_drawdown(TIER_A_V21, 0.0, 1.0) == pytest.approx(0.10 * 0.001, abs=1e-6)
    assert L.worst_case_drawdown(TIER_A_V21, 0.5, 0.15) > 0.25                   # 2018-like -84% from the top


def test_random_walk_invariants():
    rng = np.random.default_rng(5)
    n = 15_000
    cl = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    o = np.r_[cl[0], cl[:-1]]
    v = np.full(n, 1e6)
    df = pd.DataFrame({"Time": pd.date_range("2024-01-01", periods=n, freq="h"), "Open": o, "High": np.maximum(o, cl) * 1.004,
                       "Low": np.minimum(o, cl) * 0.996, "Close": cl, "Volume": v, "QuoteVolume": v * cl})
    ind = pd.DataFrame({"d_atr": np.clip(rng.normal(0, 1.5, n), -3, 3), "atr_1h": np.full(n, 0.5)})
    for sym, buf in (("BTCUSDT", 5500.0), ("SOLUSDT", 6000.0)):
        r = run(df, HarvesterConfig(sym, 0.025, 0.5, version="2.1"), ind=ind, flt=EXACT)
        e, tel = r["engine"], r["telemetry"]
        assert r["session"].cycles > 3
        assert e.cash >= buf - 0.01
        assert e.cost_held() <= (1 - buf / 10_000) * (e.cash + e.reserve + e.cost_held()) + 1.0
        assert (tel.operating_equity > 0).all()
        assert r["cashflow_gap"] == pytest.approx(0.0, abs=1e-6)
