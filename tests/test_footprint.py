import unittest

import numpy as np

from grid_bot.datas.position import Position
from grid_bot.strategy.order_flow import GateReading
from grid_bot.tools.footprint import candle_features
from tests.fakes import FakeStrategy


def trades(levels):
    """levels: list of (price, buy_qty, sell_qty) → arrays (price, qty, seller_aggressor) in level order."""
    p, q, m = [], [], []
    for price, b, s in levels:
        if b:
            p.append(price), q.append(b), m.append(False)
        if s:
            p.append(price), q.append(s), m.append(True)
    return np.array(p, float), np.array(q, float), np.array(m, bool)


class TestCandleFeatures(unittest.TestCase):
    def test_stacked_buy_imbalance(self):
        # bucket = 0.05% of 100 = 0.05; levels 100.00 .. 100.25, aggressive buying dominates upward
        lv = [(100.00, 1, 10), (100.05, 40, 1), (100.10, 40, 1), (100.15, 40, 1), (100.20, 40, 1), (100.25, 1, 1)]
        f = candle_features(*trades(lv))
        self.assertGreaterEqual(f["fp_stack_buy"], 3)
        self.assertLess(f["fp_stack_sell"], 3)

    def test_stacked_sell_imbalance(self):
        lv = [(100.00, 1, 1), (100.05, 1, 40), (100.10, 1, 40), (100.15, 1, 40), (100.20, 1, 40), (100.25, 10, 1)]
        f = candle_features(*trades(lv))
        self.assertGreaterEqual(f["fp_stack_sell"], 3)
        self.assertLess(f["fp_stack_buy"], 3)

    def test_bull_absorption(self):
        # heavy market selling at the lows, but the candle closes high
        p = np.array([100.5, 100.0, 100.02, 100.04, 100.0, 100.6])
        q = np.array([1.0, 30.0, 30.0, 30.0, 20.0, 1.0])
        m = np.array([False, True, True, True, True, False])
        f = candle_features(p, q, m)
        self.assertEqual(f["fp_bull_absorb"], 1)
        self.assertEqual(f["fp_bear_absorb"], 0)

    def test_volume_split(self):
        f = candle_features(*trades([(100.0, 3, 2), (100.05, 1, 4)]))
        self.assertAlmostEqual(f["fp_buy_vol"], 4.0)
        self.assertAlmostEqual(f["fp_sell_vol"], 6.0)


def pos(entry):
    return Position(symbol="BTCUSDT", side="LONG", entry_price=entry, qty=1.0, grid_price=entry, target_price=entry + 5, opened_at=0, group_id="G1")


class TestFootprintGate(unittest.TestCase):
    def _s(self, gate="fp_buy"):
        s = FakeStrategy()
        s.of_gate = gate
        s._of_reading = GateReading("balanced", val=95.0, poc=100.0, vah=105.0, pressure=0.0)
        return s

    def test_activates_on_absorption_near_val_only(self):
        s = self._s()
        s._fp_update(0, 100.0, {"fp_bull_absorb": 1})  # mid-range → no
        self.assertFalse(s._fp_active)
        s._fp_update(0, 96.0, {"fp_bull_absorb": 1})  # within 25% of width (2.5) from VAL → yes
        self.assertTrue(s._fp_active)
        self.assertEqual(s.fp_activations, 1)

    def test_deactivates_on_stacked_imbalances_and_range_exit(self):
        s = self._s()
        s._fp_active = True
        s._fp_update(0, 104.0, {"fp_stack_buy": 3})  # breakout warning near VAH
        self.assertFalse(s._fp_active)
        self.assertFalse(s._fp_breakdown)
        s._fp_active = True
        s._fp_update(0, 95.5, {"fp_stack_sell": 4})  # breakdown near VAL
        self.assertFalse(s._fp_active)
        self.assertTrue(s._fp_breakdown)
        s._fp_active = True
        s._fp_update(0, 110.0, {})  # left the range by more than the edge
        self.assertFalse(s._fp_active)

    def test_nan_features_are_ignored(self):
        s = self._s()
        s._fp_update(0, 96.0, {"fp_bull_absorb": float("nan")})
        self.assertFalse(s._fp_active)

    def test_buy_blocked_until_active(self):
        s = self._s()
        s.grid_prices, s.grid_filled = [100.0], {100.0: False}
        s._process_buy_grid(timestamp_ms=0, price=99.0)
        self.assertEqual(len(s.positions), 0)
        s._fp_active = True
        s._process_buy_grid(timestamp_ms=0, price=99.0)
        self.assertEqual(len(s.positions), 1)

    def test_live_rejects_footprint_modes(self):
        from grid_bot.live_strategy import LiveGridStrategy

        with self.assertRaises(ValueError):
            LiveGridStrategy(symbol_spot="X/USDT", symbol_future="X/USDT", initial_capital=100, grid_levels=3, atr_multiplier=1.0, order_size_usdt=10, reserve_ratio=0.3, of_gate="fp_buy")


if __name__ == "__main__":
    unittest.main()
