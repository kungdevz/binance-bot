"""Spot-only mode (no hedge), value-area grid spacing (no ATR) and take-profit distance."""
import unittest
from unittest import mock

from grid_bot.backtest_strategy import BacktestGridStrategy
from grid_bot.datas.position import Position
from grid_bot.strategy.order_flow import GateReading
from grid_bot.tools.backtest_report import parse_variant, variant_name
from tests.fakes import FakeStrategy


def make(**kw):
    import grid_bot.base_strategy as bs

    with mock.patch.multiple(bs, GridState=mock.Mock(), OhlcvData=mock.Mock(), SpotOrders=mock.Mock(), FuturesOrders=mock.Mock(), AccountBalance=mock.Mock(), Logger=mock.Mock()):
        return BacktestGridStrategy(symbol="X/USDT", symbol_future="X/USDT", initial_capital=1000, grid_levels=10, atr_multiplier=1.0, reserve_ratio=0.3, logger=mock.Mock(), **kw)


class TestSpotOnly(unittest.TestCase):
    def test_capital_split_without_hedge(self):
        on, off = make(), make(hedge_enabled=False)
        self.assertAlmostEqual((on.available_capital, on.futures_available_margin), (400.0, 300.0))
        self.assertAlmostEqual((off.available_capital, off.futures_available_margin), (700.0, 0.0))
        self.assertAlmostEqual(off._calc_equity(100.0), 1000.0)

    def test_no_hedge_is_ever_opened(self):
        s = FakeStrategy()
        s.hedge_enabled = False
        s.positions = [Position(symbol="X", side="LONG", entry_price=100.0, qty=1.0, grid_price=100.0, target_price=105.0, opened_at=0, group_id="G1")]
        s._ensure_hedge_ratio(timestamp_ms=0, target_ratio=1.0, price=90.0, net_spot_qty=1.0, reason="T")
        s.grid_prices = [80.0, 85.0, 90.0]
        s._process_hedge(0, 79.0, {"atr_14": 1.0, "ema_14": 80.0, "ema_50": 85.0, "ema_200": 90.0})
        self.assertIsNone(s.hedge_position)
        self.assertEqual(s.futures_db.rows, [])

    def test_invalid_options_rejected(self):
        with self.assertRaises(ValueError):
            make(spacing_mode="fib")
        with self.assertRaises(ValueError):
            make(tp_spacings=0)


class TestValueAreaGrid(unittest.TestCase):
    def _vp(self, price=104.0):
        s = FakeStrategy()
        s.spacing_mode = "vp"
        s.grid_levels = 5
        s._of_reading = GateReading("balanced", val=100.0, poc=103.0, vah=110.0, pressure=0.0)
        s._init_lower_grid(timestamp_ms=0, base_price=price, atr=50.0)  # ATR ignored
        return s

    def test_levels_inside_value_area_below_price(self):
        s = self._vp(104.0)
        self.assertAlmostEqual(s.grid_spacing, 2.0)  # (110 - 100) / 5
        self.assertEqual(s.grid_prices, [100.0, 102.0])  # VAL + k*2 strictly below 104
        self.assertEqual(s._grid_va, (100.0, 110.0))

    def test_no_levels_below_val_and_atr_fallback_in_warmup(self):
        self.assertEqual(self._vp(99.0).grid_prices, [])
        s = FakeStrategy()
        s.spacing_mode = "vp"
        s._of_reading = GateReading("warmup")
        s._init_lower_grid(timestamp_ms=0, base_price=100.0, atr=2.0)
        self.assertEqual(s.grid_prices, [94.0, 96.0, 98.0])  # ATR fallback, 3 levels

    def test_recenter_when_value_area_moves(self):
        s = self._vp(104.0)
        self.assertFalse(s._vp_moved(2.0))
        s._of_reading = GateReading("balanced", val=101.5, poc=104.0, vah=111.0, pressure=0.0)
        self.assertFalse(s._vp_moved(2.0))  # moved 1.5 < 1 spacing
        s._of_reading = GateReading("balanced", val=103.0, poc=106.0, vah=113.0, pressure=0.0)
        self.assertTrue(s._vp_moved(2.0))

    def test_tp_spacings(self):
        s = FakeStrategy()
        s.tp_spacings = 2.0
        s.grid_prices, s.grid_filled, s.grid_spacing = [100.0], {100.0: False}, 5.0
        s._process_buy_grid(timestamp_ms=0, price=99.0)
        self.assertEqual(s.positions[0].target_price, 110.0)


class TestSpotOnlyDowntrend(unittest.TestCase):
    def test_downtrend_recenter_rebuilds_grid_once(self):
        s = FakeStrategy()
        s.hedge_enabled = False
        s.grid_prices, s.grid_group_id, s.grid_spacing = [80.0, 85.0, 90.0], "G1", 5.0
        s.grid_filled = {80.0: True, 85.0: True, 90.0: True}
        s.positions = [Position(symbol="X", side="LONG", entry_price=e, qty=1.0, grid_price=e, target_price=e + 5, opened_at=0, group_id="G1") for e in (90.0, 85.0)]
        s.ohlcv_db.insert_ohlcv_data(symbol=s.symbol, timestamp=1000, open=79.0, high=79.0, low=79.0, close=79.0, volume=1.0, tr=1.0, atr_14=1.0, atr_28=1.0, ema_14=80.0, ema_28=80.0, ema_50=85.0, ema_100=88.0, ema_200=90.0)
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 1.0)  # half sold once
        self.assertNotEqual(s.grid_group_id, "G1")  # new grid below the current price
        self.assertTrue(all(p < 79.0 for p in s.grid_prices))
        s._maybe_recenter_grid(timestamp_ms=2000, price=78.9, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 1.0)  # no second half-sell next bar


class TestVariantSpec(unittest.TestCase):
    def test_parse_and_name(self):
        v = parse_variant("carry_all:buy:vp:off:2")
        self.assertEqual(v, {"recenter_mode": "carry_all", "of_gate": "buy", "spacing_mode": "vp", "hedge": False, "tp_spacings": 2.0})
        self.assertEqual(variant_name(v), "carry_all+gate:buy+vp+nohedge+tp2")
        self.assertEqual(variant_name(parse_variant("liquidate:off")), "liquidate")


if __name__ == "__main__":
    unittest.main()
