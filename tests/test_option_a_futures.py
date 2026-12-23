"""
Option A (recenter modes) and backtest futures data (perp prices + funding). Fakes only.
"""
import unittest
from unittest import mock

from grid_bot.backtest_strategy import BacktestGridStrategy
from grid_bot.datas.position import Position
from tests.fakes import FakeStrategy


def pos(entry, qty=1.0, group="G1"):
    return Position(symbol="BTCUSDT", side="LONG", entry_price=entry, qty=qty, grid_price=entry, target_price=entry + 5, opened_at=0, group_id=group)


def make_backtest(**attrs) -> BacktestGridStrategy:
    bt = object.__new__(BacktestGridStrategy)
    bt.__dict__.update(FakeStrategy(mode="backtest").__dict__)
    bt.__dict__.update(attrs)
    return bt


def seed_row(strat, price, ts=0, ema_fast=None, ema_mid=None, ema_slow=None):
    strat.ohlcv_db.insert_ohlcv_data(
        symbol=strat.symbol, timestamp=ts, open=price, high=price, low=price, close=price, volume=1.0, tr=1.0, atr_14=1.0, atr_28=1.0,
        ema_14=price if ema_fast is None else ema_fast, ema_28=price, ema_50=price if ema_mid is None else ema_mid, ema_100=price,
        ema_200=price if ema_slow is None else ema_slow,
    )


class TestRecenterModes(unittest.TestCase):
    def _full(self, mode):
        s = FakeStrategy()
        s.recenter_mode = mode
        s.grid_prices, s.grid_group_id, s.grid_spacing = [80.0, 85.0, 90.0], "G1", 5.0
        s.available_capital = 0.0
        s.positions = [pos(110.0), pos(90.0)]  # at price 100: first loses, second wins
        s._do_full_recenter(timestamp_ms=1, price=100.0, atr_14=1.0, atr_28=1.0)
        return s

    def test_liquidate_sells_everything(self):
        s = self._full("liquidate")
        self.assertEqual(s.positions, [])
        self.assertAlmostEqual(s.available_capital, 2 * 100.0 * (1 - s.spot_fee_rate))

    def test_carry_keeps_losing_positions_and_sells_winners(self):
        s = self._full("carry")
        self.assertEqual([p.entry_price for p in s.positions], [110.0])
        self.assertEqual(s.positions[0].target_price, 115.0)  # keeps its own target
        self.assertAlmostEqual(s.available_capital, 100.0 * (1 - s.spot_fee_rate))
        self.assertNotEqual(s.grid_group_id, "G1")  # new grid built anyway

    def _down(self, mode):
        s = FakeStrategy()
        s.recenter_mode = mode
        s.grid_prices, s.grid_group_id, s.grid_spacing = [80.0, 85.0, 90.0], "G1", 5.0
        s.grid_filled = {80.0: True, 85.0: True, 90.0: True}
        s.positions = [pos(90.0), pos(85.0)]
        seed_row(s, 79.0, ts=1000, ema_fast=80.0, ema_mid=85.0, ema_slow=90.0)
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        return s

    def test_carry_keeps_downtrend_half_sell(self):
        s = self._down("carry")
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 1.0)

    def test_carry_all_downtrend_sells_nothing_and_hedges_all(self):
        s = self._down("carry_all")
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 2.0)
        self.assertAlmostEqual(s.hedge_position["qty"], 2.0)
        self.assertIsNotNone(s.pending_recenter)

    def test_invalid_mode_rejected(self):
        import grid_bot.base_strategy as bs

        with mock.patch.multiple(bs, GridState=mock.Mock(), OhlcvData=mock.Mock(), SpotOrders=mock.Mock(), FuturesOrders=mock.Mock(), AccountBalance=mock.Mock(), Logger=mock.Mock()):
            with self.assertRaises(ValueError):
                BacktestGridStrategy(symbol="X/USDT", symbol_future="X/USDT", initial_capital=100, grid_levels=3, atr_multiplier=1.0, reserve_ratio=0.3, logger=mock.Mock(), recenter_mode="hold")


class TestFuturesBacktestData(unittest.TestCase):
    def test_hedge_uses_perp_price(self):
        bt = make_backtest(_fut_close={1000: 101.0}, _bar_ts=1000, _funding=[], _funding_idx=0, funding_pnl=0.0, funding_events=0)
        self.assertEqual(bt._hedge_price(100.0), 101.0)
        bt.positions = [pos(110.0, qty=1.0)]
        bt._ensure_hedge_ratio(timestamp_ms=1000, target_ratio=0.5, price=100.0, net_spot_qty=1.0, reason="T")
        self.assertAlmostEqual(bt.hedge_position["entry"], 101.0)
        self.assertAlmostEqual(bt.futures_db.rows[0]["price"], 101.0)

        bt._fut_close[2000], bt._bar_ts = 96.0, 2000
        bt._close_hedge(timestamp_ms=2000, price=95.0, reason="TP")
        self.assertAlmostEqual(bt.futures_db.rows[0]["realized_pnl"], (101.0 - 96.0) * 0.5)

    def test_missing_perp_bar_falls_back_to_spot(self):
        bt = make_backtest(_fut_close={1000: 101.0}, _bar_ts=3000)
        self.assertEqual(bt._hedge_price(99.0), 99.0)

    def test_funding_short_receives_positive_pays_negative(self):
        bt = make_backtest(_fut_close={}, _bar_ts=None, _funding=[(500, 0.01), (1000, 0.0001), (2000, -0.0002)], _funding_idx=0, funding_pnl=0.0, funding_events=0)
        bt.futures_available_margin = 100.0
        bt._apply_funding(600, 100.0)  # no hedge at t=500 → skipped
        self.assertEqual(bt.funding_events, 0)
        bt.hedge_position = {"qty": 2.0, "entry": 100.0, "timestamp": 600, "order_ids": []}
        bt._apply_funding(1000, 100.0)
        self.assertAlmostEqual(bt.futures_available_margin, 100.0 + 2.0 * 100.0 * 0.0001)
        bt._apply_funding(2500, 50.0)
        self.assertAlmostEqual(bt.funding_pnl, 2.0 * 100.0 * 0.0001 - 2.0 * 50.0 * 0.0002)
        self.assertEqual(bt.funding_events, 2)


if __name__ == "__main__":
    unittest.main()
