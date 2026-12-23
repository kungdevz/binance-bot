"""Regression tests for the fixes found by the cash-flow check (design §2.7a: F18, F19, F20)."""
import types
import unittest

from grid_bot.datas.position import Position
from grid_bot.tools.backtest_report import _metrics
from tests.fakes import FakeStrategy

ROW = {"atr_14": 1.0, "ema_14": 80.0, "ema_50": 85.0, "ema_200": 90.0}


def pos(entry, qty=1.0, group="G1"):
    return Position(symbol="X", side="LONG", entry_price=entry, qty=qty, grid_price=entry, target_price=entry + 5, opened_at=0, group_id=group)


def with_hedge(s, price=90.0, qty=1.0):
    s._ensure_hedge_ratio(timestamp_ms=0, target_ratio=1.0, price=price, net_spot_qty=qty, reason="T")
    assert s.hedge_position is not None


class TestF18NakedHedge(unittest.TestCase):
    def test_f18_hedge_without_spot_is_closed(self):
        s = FakeStrategy()
        s.grid_prices, s.grid_filled = [80.0, 85.0, 90.0], {}
        s.positions = [pos(90.0)]
        with_hedge(s)
        s.pending_recenter = {"initiated_at": 0, "reason": "DOWN_TREND"}
        s.positions = []  # grid take-profits sold the last spot
        s._process_hedge(3_600_000, 95.0, ROW)
        self.assertIsNone(s.hedge_position)
        self.assertEqual([r["status"] for r in s.futures_db.rows], ["CLOSED"])
        self.assertAlmostEqual(s.futures_db.rows[0]["realized_pnl"], -5.0)  # short 1 @ 90, closed @ 95
        self.assertIsNone(s.pending_recenter)

    def test_f18_hedge_with_spot_is_kept(self):
        s = FakeStrategy()
        s.grid_prices, s.grid_filled = [80.0, 85.0, 90.0], {}
        s.positions = [pos(90.0)]
        with_hedge(s)
        s._process_hedge(3_600_000, 90.0, ROW)  # flat: no exit rule fires
        self.assertIsNotNone(s.hedge_position)


def downtrend_strategy(margin=10000.0):
    """Filled grid (fill ratio 1.0 → recenter trigger), price below all EMAs → trend 'down'."""
    s = FakeStrategy()
    s.futures_available_margin = margin
    s.grid_prices, s.grid_group_id, s.grid_spacing = [80.0, 85.0, 90.0], "G1", 5.0
    s.grid_filled = {80.0: True, 85.0: True, 90.0: True}
    s.positions = [pos(90.0), pos(85.0)]
    s.ohlcv_db.insert_ohlcv_data(symbol=s.symbol, timestamp=1000, open=79.0, high=79.0, low=79.0, close=79.0, volume=1.0, tr=1.0,
                                 atr_14=1.0, atr_28=1.0, ema_14=80.0, ema_28=80.0, ema_50=85.0, ema_100=88.0, ema_200=90.0)
    return s


class TestF19DowntrendAlwaysRebuilds(unittest.TestCase):
    def test_f19a_no_hedge_rebuilds_grid_and_sells_half_once(self):
        s = downtrend_strategy(margin=0.0)  # hedge cannot open
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertIsNone(s.hedge_position)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 1.0)  # half of 2.0 sold
        self.assertNotEqual(s.grid_group_id, "G1")
        self.assertTrue(all(p < 79.0 for p in s.grid_prices))
        s._maybe_recenter_grid(timestamp_ms=2000, price=78.9, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 1.0)  # no second half-sell

    def test_f19b_hedge_stop_drops_pending_and_rebuilds_grid(self):
        s = downtrend_strategy()
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertIsNotNone(s.pending_recenter)
        self.assertEqual(s.grid_group_id, "G1")  # waits for the hedge
        # next bar the short is stopped out (price up) → pending dropped → grid rebuilt at that price
        spot_unreal = sum((82.0 - p.entry_price) * p.qty for p in s.positions)
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=spot_unreal, ema_fast=80.0, ema_mid=85.0)
        self.assertIsNone(s.hedge_position)
        self.assertIsNone(s.pending_recenter)
        self.assertNotEqual(s.grid_group_id, "G1")
        self.assertTrue(all(p < 82.0 for p in s.grid_prices))
        qty = sum(p.qty for p in s.positions)
        s._maybe_recenter_grid(timestamp_ms=3000, price=81.0, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), qty)  # no repeated half-sell

    def test_f19b_fulfilled_pending_still_runs_full_recenter(self):
        s = downtrend_strategy()
        calls = []
        s._do_full_recenter = lambda **kw: calls.append(kw)
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        s._manage_hedge_exit(timestamp_ms=2000, price=75.0, spot_unrealized=-20.0, ema_fast=80.0, ema_mid=85.0)
        self.assertEqual(len(calls), 1)  # unchanged F3 path


class TestF21FailedHedgeClose(unittest.TestCase):
    def test_f21_failed_close_keeps_hedge_pending_and_grid(self):
        s = downtrend_strategy()
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertIsNotNone(s.pending_recenter)
        s._io_close_hedge = lambda **kw: None  # exchange rejects the close (live)
        qty = sum(p.qty for p in s.positions)
        spot_unreal = sum((82.0 - p.entry_price) * p.qty for p in s.positions)
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=spot_unreal, ema_fast=80.0, ema_mid=85.0)
        self.assertIsNotNone(s.hedge_position)  # still open on the exchange
        self.assertIsNotNone(s.pending_recenter)  # still blocks a second downtrend recenter
        self.assertEqual(s.grid_group_id, "G1")
        s._maybe_recenter_grid(timestamp_ms=3000, price=81.0, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), qty)  # no repeated half-sell

    def test_f21_failed_take_profit_close_does_not_rebalance_spot(self):
        s = FakeStrategy()
        s.grid_prices, s.grid_filled = [80.0, 85.0, 90.0], {}
        s.positions = [pos(100.0), pos(95.0)]
        with_hedge(s, price=90.0, qty=2.0)
        s._io_close_hedge = lambda **kw: None
        s._manage_hedge_exit(timestamp_ms=3_600_000, price=70.0, spot_unrealized=-55.0, ema_fast=80.0, ema_mid=85.0)
        self.assertIsNotNone(s.hedge_position)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 2.0)  # no spot sold against an unrealized hedge profit


class TestF20CashflowReport(unittest.TestCase):
    def test_f20_open_hedge_closes_the_cashflow_gap(self):
        # 1000 capital: realized +10 (TP +4, forced +6), buy fees 1, spot unrealized -3, open short -5 → equity 1001
        bt = types.SimpleNamespace(
            curve=[(0, 100.0, 1000.0, False), (3_600_000, 100.0, 1001.0, True)],
            positions=[types.SimpleNamespace(entry_price=103.0, qty=1.0)],
            realized_grid_profit=10.0,
            hedge_position={"qty": 1.0, "entry": 95.0},
            _hedge_unrealized=lambda px: -5.0,
            funding_pnl=0.0,
            naked_hedge_bars=2,
        )
        lg = types.SimpleNamespace(lines=[
            ("INFO", "Grid BUY filled @ 100 qty=1 fee=1.0 x"),
            ("INFO", "[PAPER] Grid SELL: entry=96 sell=100 pnl=4.0 total"),
        ])
        p = {"initial_capital": 1000.0, "reserve_ratio": 0.3}
        r = _metrics("x.csv", p, bt, lg, 0.0)
        self.assertEqual((r["grid_tp_pnl"], r["forced_exit_pnl"], r["hedge_pnl"], r["hedge_open_pnl"]), (4.0, 6.0, 0.0, -5.0))
        self.assertEqual(r["cashflow_gap"], 0.0)
        self.assertEqual(r["hedge_naked_bars"], 2)


if __name__ == "__main__":
    unittest.main()
