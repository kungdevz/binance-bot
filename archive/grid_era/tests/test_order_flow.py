import json
import unittest

from grid_bot.datas.position import Position
from grid_bot.live_runner import KlineHandler
from grid_bot.strategy.order_flow import GateReading, OrderFlowGate, pressure, volume_profile
from tests.fakes import FakeStrategy


class TestVolumeProfile(unittest.TestCase):
    def test_poc_and_value_area_around_dense_zone(self):
        # 90 candles trading 99-101, 10 candles spread 90-110 → value area hugs 100
        highs = [101.0] * 90 + [110.0] * 10
        lows = [99.0] * 90 + [90.0] * 10
        vols = [10.0] * 100
        val, poc, vah = volume_profile(highs, lows, vols, bins=40)
        self.assertTrue(99.0 <= poc <= 101.0)
        self.assertTrue(val <= 99.5 and vah >= 100.5)
        self.assertLess(vah - val, 20.0)  # narrower than the full 90-110 range

    def test_flat_candle(self):
        self.assertEqual(volume_profile([100.0], [100.0], [5.0])[0], 100.0)

    def test_pressure(self):
        self.assertAlmostEqual(pressure([10, 10], [10, 10]), 1.0)
        self.assertAlmostEqual(pressure([10, 10], [5, 5]), 0.0)
        self.assertAlmostEqual(pressure([10], [2]), -0.6)
        self.assertEqual(pressure([0], [0]), 0.0)


class TestGate(unittest.TestCase):
    def _gate(self, tb_ratio, n=20):
        g = OrderFlowGate(profile_bars=n, pressure_bars=3)
        for _ in range(n):
            g.update(101.0, 99.0, 10.0, 10.0 * tb_ratio)
        return g

    def test_states(self):
        self.assertEqual(OrderFlowGate(profile_bars=5).read(100.0).state, "warmup")
        self.assertEqual(self._gate(0.5).read(100.0).state, "balanced")
        self.assertEqual(self._gate(0.3).read(98.0).state, "breakdown")  # p = -0.4, below VAL
        self.assertEqual(self._gate(0.7).read(102.0).state, "breakout")
        self.assertEqual(self._gate(0.7).read(100.0).state, "outside")  # in range, pressure not balanced
        self.assertEqual(self._gate(0.5).read(98.0).state, "outside")  # below range, no selling pressure

    def test_no_taker_data_is_range_only(self):
        g = OrderFlowGate(profile_bars=5, pressure_bars=3)
        for _ in range(5):
            g.update(101.0, 99.0, 10.0, None)
        r = g.read(100.0)
        self.assertEqual((r.state, r.pressure), ("balanced", 0.0))


def pos(entry, qty=1.0):
    return Position(symbol="BTCUSDT", side="LONG", entry_price=entry, qty=qty, grid_price=entry, target_price=entry + 5, opened_at=0, group_id="G1")


class TestStrategyGate(unittest.TestCase):
    def test_buy_blocked_unless_balanced(self):
        s = FakeStrategy()
        s.of_gate = "buy"
        s.grid_prices, s.grid_filled = [100.0], {100.0: False}
        s._of_reading = GateReading("outside")
        s._process_buy_grid(timestamp_ms=0, price=99.0)
        self.assertEqual((len(s.positions), s.of_blocked_bars), (0, 1))
        s._of_reading = GateReading("balanced")
        s._process_buy_grid(timestamp_ms=0, price=99.0)
        self.assertEqual(len(s.positions), 1)

    def test_gate_off_never_blocks(self):
        s = FakeStrategy()
        s.grid_prices, s.grid_filled = [100.0], {100.0: False}
        s._of_reading = GateReading("breakdown")
        s._process_buy_grid(timestamp_ms=0, price=99.0)
        self.assertEqual(len(s.positions), 1)

    def test_exit_sells_all_and_frees_levels(self):
        s = FakeStrategy()
        s.of_gate = "exit"
        s.available_capital = 0.0
        s.positions = [pos(100.0), pos(95.0)]
        s.grid_filled = {100.0: True, 95.0: True}
        s._of_reading = GateReading("breakdown", val=96.0, poc=98.0, vah=101.0, pressure=-0.3)
        s._of_exit(timestamp_ms=0, price=90.0)
        self.assertEqual(s.positions, [])
        self.assertEqual(s.of_exits, 1)
        self.assertFalse(any(s.grid_filled.values()))
        self.assertAlmostEqual(s.available_capital, 180.0 * (1 - s.spot_fee_rate))


class TestRunnerPassesTakerVolume(unittest.TestCase):
    def test_kline_V_forwarded(self):
        got = {}

        class S:
            def on_bar(self, ts, o, h, l, c, v, taker_buy_volume=None):
                got["tbv"] = taker_buy_volume

        h = KlineHandler(S(), "1h", gap_fill=lambda a, b: None)
        h.handle(json.dumps({"k": {"t": 3600000, "x": True, "o": "1", "h": "2", "l": "0.5", "c": "1.5", "v": "10", "V": "6.5"}}))
        self.assertEqual(got["tbv"], 6.5)


if __name__ == "__main__":
    unittest.main()
