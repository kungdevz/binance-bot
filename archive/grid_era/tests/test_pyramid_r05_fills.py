"""Pyramid grid R5 – fills: maker/gap, path walk, same-bar round trip, fees, bulk slippage, adverse path."""
import math
import unittest

from grid_bot.strategy.pyramid.fills import (
    Trigger, bar_path, bulk_fill, make_fill, maker_hit, slippage, walk_bar,
)


def fixed(b=None, s=None):  # triggers need keys: a keyed order fills once
    return lambda fills: (b, s)


class TestPath(unittest.TestCase):
    def test_up_bar(self):
        self.assertEqual(bar_path(10, 12, 9, 11), [10, 9, 12, 11])

    def test_down_bar(self):
        self.assertEqual(bar_path(10, 12, 9, 9.5), [10, 12, 9, 9.5])

    def test_doji_is_up(self):
        self.assertEqual(bar_path(10, 11, 9, 10), [10, 9, 11, 10])

    def test_adverse(self):
        self.assertEqual(bar_path(10, 12, 9, 11, adverse=True), [10, 12, 9, 11])
        self.assertEqual(bar_path(10, 12, 9, 9.5, adverse=True), [10, 9, 12, 9.5])


class TestMakerAndGap(unittest.TestCase):
    def test_touch_without_penetration(self):
        self.assertFalse(maker_hit("buy", 99.0, 101, 99.0))
        self.assertFalse(maker_hit("buy", 99.0 * (1 - 0.0003) + 1e-9, 101, 99.0))
        self.assertTrue(maker_hit("buy", 99.0 * (1 - 0.0003), 101, 99.0))
        self.assertFalse(maker_hit("sell", 90, 101.0, 101.0))
        self.assertTrue(maker_hit("sell", 90, 101.0 * 1.0003 + 1e-9, 101.0))

    def test_touch_gives_no_fill(self):
        fills = walk_bar(100, 101, 99.0, 100, fixed(b=Trigger(99.0, 1, key='B')))
        self.assertEqual(fills, [])

    def test_buy_at_trigger_price(self):
        fills = walk_bar(100, 101, 98.9, 100, fixed(b=Trigger(99.0, 1, key='B')))
        self.assertEqual([(f.side, f.kind, f.price) for f in fills], [("buy", "maker", 99.0)])

    def test_gap_down_fills_at_open_taker(self):
        fills = walk_bar(97, 98, 96, 97.5, fixed(b=Trigger(99.0, 1, key='B')))
        self.assertEqual(len(fills), 1)
        self.assertEqual((fills[0].kind, fills[0].price), ("gap", 97))

    def test_gap_up_sell(self):
        fills = walk_bar(105, 106, 104, 105, fixed(s=Trigger(101.0, 1, key='S')))
        self.assertEqual((fills[0].side, fills[0].kind, fills[0].price), ("sell", "gap", 105))

    def test_open_equal_trigger_is_gap(self):
        fills = walk_bar(99.0, 100, 98, 99, fixed(b=Trigger(99.0, 1, key='B')))
        self.assertEqual(fills[0].kind, "gap")


class TestFees(unittest.TestCase):
    def test_buy_fee_in_coin(self):
        f = make_fill("buy", "maker", 100.0, 2.0)
        self.assertAlmostEqual(f.coin_delta, 2.0 * 0.999)
        self.assertAlmostEqual(f.cash_delta, -200.0)
        self.assertAlmostEqual(f.fee, 0.002)

    def test_sell_fee_in_cash(self):
        f = make_fill("sell", "maker", 100.0, 2.0)
        self.assertAlmostEqual(f.coin_delta, -2.0)
        self.assertAlmostEqual(f.cash_delta, 199.8)

    def test_cost_multiplier(self):
        self.assertAlmostEqual(make_fill("sell", "maker", 100.0, 1.0, cost_mult=1.5).cash_delta, 100 * (1 - 0.0015))


class TestWalk(unittest.TestCase):
    def ladder(self, step=0.01):
        """Trailing ladder: one resting buy and one resting sell around the last fill (start 100)."""
        def triggers(fills):
            last = fills[-1].price if fills else 100.0
            k = len(fills)
            return (Trigger(round(last * (1 - step), 6), 1, key=("b", k), origin=None),
                    Trigger(round(last * (1 + step), 6), 1, key=("s", k), origin=None))
        return triggers

    def test_several_fills_in_one_down_bar(self):
        fills = walk_bar(100, 100.2, 96.5, 97, self.ladder())
        self.assertEqual([f.side for f in fills], ["buy", "buy", "buy"])
        self.assertEqual([round(f.price, 4) for f in fills], [99.0, 98.01, 97.0299])

    def test_up_bar_buy_then_sell_on_pre_existing_lot(self):
        # engine: lot bought earlier at 98 -> sell at 99 (origin "old"); resting buy at 99.
        def triggers(fills):
            return Trigger(99.0, 1, key="B"), Trigger(101.0, 1, key="S1", origin="old")
        fills = walk_bar(100, 102, 98.5, 101.5, triggers)
        self.assertEqual([f.side for f in fills], ["buy", "sell"])

    def test_no_round_trip_same_bar(self):
        # sell trigger closes the lot bought in this bar (origin "B"): must not fill in the same bar
        def triggers(fills):
            bought = any(f.key == "B" for f in fills)
            sell = Trigger(100.0, 1, key="S", origin="B") if bought else None
            return Trigger(98.0, 1, key="B"), sell
        fills = walk_bar(99, 103, 97, 102, triggers)
        self.assertEqual([f.side for f in fills], ["buy"])

    def test_no_rebuy_of_level_sold_in_same_bar(self):
        def triggers(fills):
            sold = any(f.key == "S" for f in fills)
            buy = Trigger(100.0, 1, key="B2", origin="S") if sold else None
            return buy, Trigger(102.0, 1, key="S")
        fills = walk_bar(101, 103, 99, 100, triggers)  # down bar: O-H-L-C
        self.assertEqual([f.side for f in fills], ["sell"])

    def test_adverse_one_fill_per_side(self):
        fills = walk_bar(100, 100.2, 96.5, 97, self.ladder(), adverse=True)
        self.assertEqual([f.side for f in fills].count("buy"), 1)
        self.assertLessEqual([f.side for f in fills].count("sell"), 1)

    def test_path_order_decides_first_fill(self):
        # up bar reaches the low first: buy fills before the sell
        up = walk_bar(100, 102, 98, 101, self.ladder())
        self.assertEqual(up[0].side, "buy")
        down = walk_bar(100, 102, 98, 99, self.ladder())
        self.assertEqual(down[0].side, "sell")


class TestBulk(unittest.TestCase):
    ARGS = dict(atr_1h=60.0, close=2500.0, volume_1h=6000.0)

    def test_formula(self):
        atr_1m = 60.0 / math.sqrt(60)
        v_1m = 100.0
        want = 0.00015 + 0.10 * atr_1m / 2500 + 0.20 * atr_1m / 2500 * math.sqrt(1.0 / v_1m)
        self.assertAlmostEqual(slippage("ETHUSDT", 1.0, **self.ARGS), want)

    def test_grows_with_size(self):
        self.assertGreater(slippage("ETHUSDT", 50, **self.ARGS), slippage("ETHUSDT", 1, **self.ARGS))

    def test_bnb_wider_spread(self):
        self.assertGreater(slippage("BNBUSDT", 1, **self.ARGS), slippage("ETHUSDT", 1, **self.ARGS))

    def test_prices_and_taker_fee(self):
        s = slippage("ETHUSDT", 1, **self.ARGS)
        b = bulk_fill("buy", "ETHUSDT", 2400.0, 1, **self.ARGS)
        self.assertAlmostEqual(b.price, 2400 * (1 + s))
        self.assertAlmostEqual(b.fee, 0.001)
        sl = bulk_fill("sell", "ETHUSDT", 2600.0, 1, **self.ARGS)
        self.assertAlmostEqual(sl.price, 2600 * (1 - s))
        self.assertAlmostEqual(sl.fee, sl.price * 0.001)

    def test_stress_multiplier(self):
        self.assertAlmostEqual(slippage("ETHUSDT", 1, cost_mult=1.5, **self.ARGS), 1.5 * slippage("ETHUSDT", 1, **self.ARGS))
        self.assertAlmostEqual(bulk_fill("buy", "ETHUSDT", 2400.0, 1, cost_mult=1.5, **self.ARGS).fee, 0.0015)


class TestAdverseNotBetter(unittest.TestCase):
    def run_series(self, adverse):
        bars = [(100, 101.5, 98.5, 99), (99, 100.5, 97.5, 100), (100, 102.5, 99.5, 102), (102, 103, 100.5, 101),
                (101, 101.8, 98.8, 100), (100, 102.2, 99.2, 101.8), (101.8, 102, 99.9, 100.2)]
        cash, coin, anchor = 0.0, 10.0, 100.0
        for o, h, l, c in bars:
            def triggers(fills, anchor=anchor):
                last = fills[-1].price if fills else anchor
                return Trigger(last * 0.99, 1.0), Trigger(last * 1.01, 1.0)
            for f in walk_bar(o, h, l, c, triggers, adverse=adverse):
                cash += f.cash_delta
                coin += f.coin_delta
                anchor = f.price
        return cash + coin * 100.0

    def test_adverse_le_default(self):
        self.assertLessEqual(self.run_series(True), self.run_series(False))


if __name__ == "__main__":
    unittest.main()
