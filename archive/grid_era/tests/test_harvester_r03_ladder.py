"""Harvester R3 – ladder math and exchange precision: levels, notionals, base lots, rounding, validity, dust, drawdown bound."""
import math
import unittest

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester import ladder as L
from grid_bot.strategy.harvester.config import HarvesterConfig, candidates
from grid_bot.strategy.harvester.tiers import TIER_A, TIER_B

LOOSE = F.Filters(step=1e-8, min_qty=1e-8, tick=1e-8, min_notional=5.0)


class TestConfig(unittest.TestCase):
    def test_hash_and_validation(self):
        a = HarvesterConfig("BTCUSDT", 0.025)
        self.assertEqual(a.hash(), HarvesterConfig("BTCUSDT", 0.025).hash())
        self.assertNotEqual(a.hash(), HarvesterConfig("BTCUSDT", 0.025, 0.5).hash())
        self.assertIs(a.tier, TIER_A)
        self.assertEqual(a.capital, 10_000.0)
        for bad in (dict(symbol="ADAUSDT", step_pct=0.02), dict(symbol="BTCUSDT", step_pct=0.002), dict(symbol="BTCUSDT", step_pct=0.02, k=-1),
                    dict(symbol="BTCUSDT", step_pct=0.02, period="x")):
            with self.assertRaises((ValueError, KeyError)):
                HarvesterConfig(**bad)

    def test_candidates(self):
        a, b = candidates("BTCUSDT"), candidates("ETHUSDT")
        self.assertEqual(len(a), 6)
        self.assertEqual(sorted({c.step_pct for c in a}), [0.015, 0.025, 0.035])
        self.assertEqual(sorted({c.step_pct for c in b}), [0.025, 0.04, 0.055])
        self.assertEqual(sorted({c.k for c in b}), [0.0, 0.5])


class TestLevelsAndNotionals(unittest.TestCase):
    def test_levels(self):
        a, b = L.buy_levels(100.0, TIER_A), L.buy_levels(100.0, TIER_B)
        self.assertEqual((len(a), len(b)), (15, 12))
        self.assertAlmostEqual(a[-1], 65.0)
        self.assertAlmostEqual(b[-1], 50.0)
        self.assertAlmostEqual(L.spacing(TIER_A), 0.0283, 4)
        self.assertAlmostEqual(L.spacing(TIER_B), 0.0561, 4)
        for lv in (a, b):
            r = [lv[i + 1] / lv[i] for i in range(len(lv) - 1)]
            self.assertTrue(all(abs(x - r[0]) < 1e-12 for x in r))

    def test_notionals(self):
        self.assertTrue(all(abs(x - 300.0) < 1e-9 for x in L.rung_notionals(4500, 15, 0.0)))
        self.assertTrue(all(abs(x - 250.0) < 1e-9 for x in L.rung_notionals(3000, 12, 0.0)))
        a = L.rung_notionals(4500, 15, 0.5)
        b = L.rung_notionals(3000, 12, 0.5)
        self.assertAlmostEqual(a[0], 240.0)
        self.assertAlmostEqual(a[-1], 360.0)
        self.assertAlmostEqual(sum(a), 4500.0)
        self.assertAlmostEqual(b[0], 200.0)
        self.assertAlmostEqual(b[-1], 300.0)
        self.assertAlmostEqual(sum(b), 3000.0)
        self.assertTrue(all(a[i] < a[i + 1] for i in range(14)))


class TestBuild(unittest.TestCase):
    def test_tier_a_unrounded_targets(self):
        cfg = HarvesterConfig("BTCUSDT", 0.025, 0.5)
        lad = L.build(cfg, 100_000.0, flt=LOOSE)
        self.assertEqual(len(lad.rungs), 15)
        self.assertEqual(len(lad.base_lots), 5)
        self.assertAlmostEqual(lad.x_init_usdt, 1500.0)
        self.assertAlmostEqual(lad.buffer_usdt, 4000.0)
        self.assertAlmostEqual(sum(r.q_usdt for r in lad.rungs), 4500.0)
        for r in lad.rungs:
            self.assertAlmostEqual(r.sell_price, r.buy_price * 1.025, delta=1e-6)
        for lot in lad.base_lots:
            self.assertAlmostEqual(lot.sell_price, 100_000 * (1 + lot.m * 0.025), delta=1e-6)
            self.assertAlmostEqual(lot.usdt, 300.0)

    def test_tier_b_split(self):
        lad = L.build(HarvesterConfig("ETHUSDT", 0.04), 3000.0, flt=LOOSE)
        self.assertEqual(len(lad.rungs), 12)
        self.assertAlmostEqual(lad.x_init_usdt, 1000.0)
        self.assertAlmostEqual(lad.buffer_usdt, 6000.0)
        self.assertAlmostEqual(lad.rungs[-1].buy_price, 1500.0, delta=1e-6)

    def test_real_filters_rounding(self):
        cfg = HarvesterConfig("BTCUSDT", 0.015, 0.5)
        f = F.get("BTCUSDT")
        lad = L.build(cfg, 87_654.321)
        for r, lv in zip(lad.rungs, L.buy_levels(87_654.321, TIER_A)):
            self.assertLessEqual(r.buy_price, lv)                          # buy price floors
            self.assertAlmostEqual(r.buy_price / f.tick, round(r.buy_price / f.tick), places=6)
            self.assertGreaterEqual(r.sell_price, r.buy_price * 1.015 - 1e-9)   # sell price ceils
            self.assertAlmostEqual(r.qty / f.step, round(r.qty / f.step), places=6)
            self.assertLessEqual(r.notional, r.q_usdt + 1e-9)              # never more cash than planned
            self.assertGreaterEqual(r.notional, 2 * f.min_notional)
        self.assertLessEqual(sum(r.notional for r in lad.rungs), 4500.0)

    def test_every_coin_valid_at_its_low(self):
        from grid_bot.strategy.harvester.tiers import ALL_COINS
        lows = {"SUIUSDT": 0.36, "XRPUSDT": 0.28, "NEARUSDT": 0.84, "UNIUSDT": 2.0}
        for s in ALL_COINS:
            for c in candidates(s):
                L.build(c, lows.get(s, 10.0))                               # raises LadderError if invalid

    def test_bnb_temporal_override(self):
        cur, tmp = F.get("BNBUSDT"), F.get("BNBUSDT", "temporal")
        self.assertEqual((cur.tick, tmp.tick), (0.1, 0.0001))
        self.assertEqual((cur.step, cur.min_notional), (tmp.step, tmp.min_notional))
        p0 = 4.12
        old = L.build(HarvesterConfig("BNBUSDT", 0.025), p0)
        new = L.build(HarvesterConfig("BNBUSDT", 0.025, period="temporal"), p0)
        err = lambda lad: max(abs(r.buy_price - lv) / lv for r, lv in zip(lad.rungs, L.buy_levels(p0, TIER_B)))  # noqa: E731
        self.assertGreater(err(old), 0.01)                                  # 0.1 tick distorts rungs by > 1%
        self.assertLess(err(new), 0.0001)
        self.assertEqual(F.get("BTCUSDT", "temporal"), F.get("BTCUSDT"))   # override only for BNB

    def test_too_small_capital_raises(self):
        with self.assertRaises(L.LadderError):
            L.build(HarvesterConfig("BTCUSDT", 0.025), 100_000.0, operating=100.0)   # rungs of 3 USDT < 2 x 5

    def test_operating_capital_scales(self):
        lad = L.build(HarvesterConfig("ETHUSDT", 0.025), 2000.0, operating=12_000.0, flt=LOOSE)
        self.assertAlmostEqual(sum(r.q_usdt for r in lad.rungs), 3600.0)
        self.assertAlmostEqual(lad.x_init_usdt, 1200.0)
        self.assertAlmostEqual(lad.buffer_usdt, 7200.0)


class TestDust(unittest.TestCase):
    def test_split_base_and_sell_qty(self):
        lots, dust = L.split_base(0.0149847, 5, 0.00001)
        self.assertEqual(lots, [0.00299] * 5)
        self.assertAlmostEqual(dust, 0.0149847 - 0.01495)
        q, d = L.sell_qty(0.0029970, 0.00001)
        self.assertEqual(q, 0.00299)
        self.assertAlmostEqual(d, 0.000007)

    def test_pool(self):
        p = L.DustPool()
        p.add(0.000004, 0.4)
        self.assertEqual(p.take(0.00001), (0.0, 0.0))
        p.add(0.000007, 0.7)
        q, cost = p.take(0.00001)
        self.assertEqual(q, 0.00001)
        self.assertAlmostEqual(cost, 1.1 * 0.00001 / 0.000011)
        self.assertAlmostEqual(p.coin, 0.000001)
        self.assertFalse(p.blocks_sellout(100_000.0, 5.0))                 # 0.1 USDT of dust
        p.add(1.0, 0.0)
        self.assertTrue(p.blocks_sellout(100_000.0, 5.0))


class TestDrawdownBound(unittest.TestCase):
    def test_table(self):
        cases = [(TIER_A, 0.0, 0.65, 0.132), (TIER_A, 0.5, 0.65, 0.126), (TIER_A, 0.0, 0.55, 0.204), (TIER_A, 0.5, 0.55, 0.199),
                 (TIER_B, 0.0, 0.50, 0.128), (TIER_B, 0.5, 0.50, 0.122), (TIER_B, 0.0, 0.35, 0.209), (TIER_B, 0.5, 0.35, 0.205)]
        for t, k, p, want in cases:
            self.assertAlmostEqual(L.worst_case_drawdown(t, k, p), want, delta=0.0006, msg=(t.name, k, p))

    def test_limits(self):
        self.assertAlmostEqual(L.worst_case_drawdown(TIER_A, 0.0, 0.0), 0.60)
        self.assertAlmostEqual(L.worst_case_drawdown(TIER_B, 0.0, 0.0), 0.40)
        self.assertAlmostEqual(L.worst_case_drawdown(TIER_A, 0.0, 1.0), 0.15 * 0.001, places=6)   # only the base fee at P0
        self.assertLess(L.worst_case_drawdown(TIER_A, 0.0, 0.9), L.worst_case_drawdown(TIER_A, 0.0, 0.8))

    def test_crash_for_25pct(self):
        a = L.crash_for_drawdown(TIER_A, 0.0, 0.25)
        b = L.crash_for_drawdown(TIER_B, 0.0, 0.25)
        self.assertAlmostEqual(1 - a, 0.51, delta=0.01)
        self.assertAlmostEqual(1 - b, 0.72, delta=0.01)
        self.assertAlmostEqual(L.worst_case_drawdown(TIER_A, 0.0, a), 0.25, places=6)
        self.assertGreater(L.worst_case_drawdown(TIER_A, 0.0, 0.16), 0.45)          # 2018 BTC -84% from a top anchor
        self.assertGreater(L.worst_case_drawdown(TIER_B, 0.0, 0.06), 0.35)          # 2018 ETH -94%


if __name__ == "__main__":
    unittest.main()
