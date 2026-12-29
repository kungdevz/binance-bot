"""Pyramid grid R4 – grid math: manual Case 2 (formula values), K=0, rounding, widening, fee floor."""
import math
import unittest

from grid_bot.strategy.pyramid.grid_math import (
    build_plan, buy_schedule, floor_to, grid_range, layer_counts, sell_schedule, spacing,
)

ETH = dict(step=0.0001, tick=0.01, min_notional=5.0)


class TestFormulas(unittest.TestCase):
    def test_range(self):
        r, t, d = grid_range(2500, 0.08, 2 * 1.0)  # k/2*natr = 0.08
        self.assertAlmostEqual(r, 0.08)
        self.assertAlmostEqual(t, 2717.39, 2)
        self.assertAlmostEqual(d, 2300.0)

    def test_fee_floor(self):
        self.assertEqual(spacing(1.0, 2500), 0.008)
        self.assertAlmostEqual(spacing(100.0, 2500), 0.65 * 100 / 2500)

    def test_counts_case2(self):
        _, t, d = grid_range(2500, 0.08, 2.0)
        self.assertEqual(layer_counts(2500, d, t, 0.016), (5, 5))

    def test_low_p0_more_sell_layers(self):
        _, t, d = grid_range(2500, 0.08, 2.0)
        nb, ns = layer_counts(2400, d, t, 0.016)
        self.assertGreater(ns, nb)

    def test_no_layers_when_n_below_one(self):
        _, t, d = grid_range(2500, 0.08, 2.0)
        self.assertEqual(layer_counts(2300.0, d, t, 0.016)[0], 0)  # P0 at the bottom
        self.assertEqual(layer_counts(2800, d, t, 0.016)[1], 0)  # P0 above the top
        self.assertEqual(buy_schedule(500, 2300, 0.016, 0, 0.2), [])
        self.assertEqual(sell_schedule(0.2, 2800, 0.016, 0, 0.2), [])


class TestCase2(unittest.TestCase):
    def test_sell_schedule(self):
        s = sell_schedule(0.2, 2500, 0.016, 5, 0.2)
        self.assertEqual([round(q, 6) for _, q in s], [0.03, 0.035, 0.04, 0.045, 0.05])
        self.assertAlmostEqual(sum(q for _, q in s), 0.2)

    def test_buy_schedule(self):
        b = buy_schedule(500, 2500, 0.016, 5, 0.2)
        denom = sum((1 + 0.2 * j) * p for j, (p, _) in enumerate(b, 1))
        self.assertAlmostEqual(denom, 18983.39, 1)
        self.assertAlmostEqual(b[0][1] / 1.2, 0.02634, 5)
        self.assertAlmostEqual(sum(q for _, q in b), 0.2107, 4)
        self.assertAlmostEqual(b[0][0] * b[0][1], 77.75, 2)
        self.assertAlmostEqual(b[4][0] * b[4][1], 121.49, 2)
        self.assertAlmostEqual(sum(p * q for p, q in b), 500.0)

    def test_k0_equal_sizes(self):
        for sched in (sell_schedule(0.2, 2500, 0.016, 5, 0.0), buy_schedule(500, 2500, 0.016, 5, 0.0)):
            qs = [q for _, q in sched]
            self.assertAlmostEqual(max(qs), min(qs))


class TestRounding(unittest.TestCase):
    def test_floor_to(self):
        self.assertEqual(floor_to(0.0316789, 0.0001), 0.0316)
        self.assertEqual(floor_to(0.3, 0.1), 0.3)  # no float drift below the step

    def plan(self, **kw):
        a = dict(p0=2500, p_mid=2500, natr_w=0.08, atr_4h=0.016 * 2500 / 0.65, k=2.0, k_buy=0.2, k_sell=0.2,
                 inventory=0.2, cash=500, **ETH)
        a.update(kw)
        return build_plan(**a)

    def test_case2_plan_rounded(self):
        p = self.plan()
        self.assertEqual((p.n_buy, p.n_sell, p.widenings), (5, 5, 0))
        self.assertLessEqual(sum(x.qty for x in p.sell), 0.2 + 1e-12)
        self.assertLessEqual(sum(x.notional for x in p.buy), 500 + 1e-9)
        self.assertGreater(sum(x.notional for x in p.buy), 499)
        self.assertEqual(p.skipped_small, 0)

    def test_rounded_totals_never_exceed(self):
        for cash, inv, p0 in [(333.33, 0.1234567, 2481.37), (1000, 1.0, 2399.99), (77.7, 0.0333, 2512.5)]:
            p = self.plan(cash=cash, inventory=inv, p0=p0)
            self.assertLessEqual(sum(x.notional for x in p.buy), cash + 1e-9)
            self.assertLessEqual(sum(x.qty for x in p.sell), inv + 1e-12)

    def test_widen_when_layer1_small(self):
        p = self.plan(cash=20, inventory=0.05)
        self.assertGreater(p.widenings, 0)
        self.assertAlmostEqual(p.m, 0.016 * 1.25 ** p.widenings, 12)
        self.assertTrue(p.buy[0].notional >= 5 or p.buy_side_dropped)

    def test_side_dropped_when_still_too_small(self):
        p = self.plan(cash=3, inventory=0.2)
        self.assertEqual(p.widenings, 4)
        self.assertTrue(p.buy_side_dropped)
        self.assertEqual(p.buy, [])

    def test_p0_below_mid_more_sells(self):
        p = self.plan(p0=2400)
        self.assertGreater(p.n_sell, p.n_buy)

    def test_no_layers_not_dropped(self):
        p = self.plan(p0=2800)
        self.assertEqual(p.n_sell, 0)
        self.assertFalse(p.sell_side_dropped)
        self.assertEqual(p.sell, [])


if __name__ == "__main__":
    unittest.main()
