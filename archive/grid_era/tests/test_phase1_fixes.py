"""
Regression tests for Phase 1 fixes (see .kiro/specs/stabilize-and-deploy/design.md, F1-F16).
All tests use fakes: no DB, no network.
"""
import os
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

import pandas as pd

from grid_bot.backtest_strategy import BacktestGridStrategy
from grid_bot.live_strategy import LiveGridStrategy
from grid_bot.datas.position import Position
from tests.fakes import FakeStrategy


def make_backtest() -> BacktestGridStrategy:
    """BacktestGridStrategy with FakeStrategy's in-memory fakes (skips DB-backed __init__)."""
    bt = object.__new__(BacktestGridStrategy)
    bt.__dict__.update(FakeStrategy(mode="backtest").__dict__)
    return bt


def make_live() -> LiveGridStrategy:
    live = object.__new__(LiveGridStrategy)
    live.__dict__.update(FakeStrategy(mode="live").__dict__)
    return live


def pos(entry: float, qty: float = 1.0, group: str = "G1") -> Position:
    return Position(symbol="BTCUSDT", side="LONG", entry_price=entry, qty=qty, grid_price=entry, target_price=entry + 5, opened_at=0, group_id=group)


def seed_row(strat, price: float, ts: int = 0, ema_fast=None, ema_mid=None, ema_slow=None):
    strat.ohlcv_db.insert_ohlcv_data(
        symbol=strat.symbol, timestamp=ts, open=price, high=price, low=price, close=price, volume=1.0,
        tr=1.0, atr_14=1.0, atr_28=1.0,
        ema_14=price if ema_fast is None else ema_fast, ema_28=price,
        ema_50=price if ema_mid is None else ema_mid, ema_100=price,
        ema_200=price if ema_slow is None else ema_slow,
    )


class TestIndicatorFixes(unittest.TestCase):
    def test_f1_backtest_history_window_rolls(self):
        bt = make_backtest()
        seen = []
        bt.on_bar = lambda ts, o, h, l, c, v, hist, **kw: seen.append((ts, len(hist), int(hist.index[-1].value // 10**6)))

        times = pd.date_range("2026-01-01", periods=400, freq="h")
        df = pd.DataFrame({"Time": times, "Open": 1.0, "High": 2.0, "Low": 0.5, "Close": 1.0, "Volume": 1.0})
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            df.to_csv(f.name, index=False)
        try:
            with mock.patch.dict(os.environ, {"BACKTEST_HISTORY_BARS": "250"}):
                bt._run(f.name)
        finally:
            os.unlink(f.name)

        self.assertEqual(len(seen), 300)
        self.assertEqual(seen[0][1], 100)  # first traded bar: 100 warm-up rows
        self.assertEqual(seen[-1][1], 250)  # later bars: rolling window capped at 250
        # history always ends at the previous bar
        for ts, _, last_hist_ts in seen:
            self.assertEqual(ts - last_hist_ts, 3600 * 1000)

    def test_f2_db_history_sorted_oldest_first(self):
        strat = FakeStrategy()
        closes = [float(c) for c in range(100, 130)]
        for i, c in enumerate(closes):
            seed_row(strat, c, ts=(i + 1) * 1000)
        current_ts, current_close = 31 * 1000, 130.0

        strat._calc_atr_ema(timestamp=current_ts, open=current_close, close=current_close, high=current_close, low=current_close, volume=1.0, hist_df=None)
        got = strat.ohlcv_db.rows[-1]

        expected = pd.Series(closes + [current_close]).ewm(span=14, adjust=False).mean().iloc[-1]
        self.assertAlmostEqual(got["ema_14"], float(expected), places=8)

    def test_f2_ignores_stored_copy_of_current_bar(self):
        strat = FakeStrategy()
        for i, c in enumerate([100.0, 101.0, 102.0]):
            seed_row(strat, c, ts=(i + 1) * 1000)
        seed_row(strat, 999.0, ts=4000)  # stale stored copy of the bar being processed
        strat._calc_atr_ema(timestamp=4000, open=103.0, close=103.0, high=103.0, low=103.0, volume=1.0, hist_df=None)
        expected = pd.Series([100.0, 101.0, 102.0, 103.0]).ewm(span=14, adjust=False).mean().iloc[-1]
        self.assertAlmostEqual(strat.ohlcv_db.rows[-1]["ema_14"], float(expected), places=8)


class TestRecenterFixes(unittest.TestCase):
    def _downtrend_strategy(self):
        strat = FakeStrategy()
        strat.grid_prices = [80.0, 85.0, 90.0]
        strat.grid_filled = {80.0: True, 85.0: True, 90.0: True}  # fill ratio 1.0 → recenter trigger
        strat.grid_group_id = "G1"
        strat.grid_spacing = 5.0
        strat.positions = [pos(90.0), pos(85.0)]
        # price < ema_fast < ema_mid < ema_slow → "down"
        seed_row(strat, 79.0, ts=1000, ema_fast=80.0, ema_mid=85.0, ema_slow=90.0)
        return strat

    def test_f3_pending_recenter_not_fulfilled_on_opening_bar(self):
        strat = self._downtrend_strategy()
        calls = []
        strat._do_full_recenter = lambda **kw: calls.append(kw)

        strat._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertIsNotNone(strat.hedge_position)
        self.assertIsNotNone(strat.pending_recenter)

        # same bar, hedge pnl == 0 → must not recenter
        strat._manage_hedge_exit(timestamp_ms=1000, price=79.0, spot_unrealized=-15.0, ema_fast=80.0, ema_mid=85.0)
        self.assertEqual(calls, [])
        self.assertIsNotNone(strat.pending_recenter)

        # later bar, hedge in profit → recenter
        strat._manage_hedge_exit(timestamp_ms=2000, price=75.0, spot_unrealized=-20.0, ema_fast=80.0, ema_mid=85.0)
        self.assertEqual(len(calls), 1)
        self.assertIsNone(strat.pending_recenter)

    def test_f4_no_second_recenter_while_pending(self):
        strat = self._downtrend_strategy()
        strat._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        qty_after_first = sum(p.qty for p in strat.positions)
        self.assertAlmostEqual(qty_after_first, 1.0)  # half of 2.0 sold once

        strat._maybe_recenter_grid(timestamp_ms=2000, price=78.0, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in strat.positions), qty_after_first)

    def test_d1_no_pending_when_no_hedge_opened(self):
        strat = self._downtrend_strategy()
        strat.futures_available_margin = 0.0  # hedge cannot open
        strat._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertIsNone(strat.hedge_position)
        self.assertIsNone(strat.pending_recenter)

    def test_close_hedge_clears_pending_recenter(self):
        strat = FakeStrategy()
        strat.positions = [pos(100.0)]
        strat._ensure_hedge_ratio(timestamp_ms=0, target_ratio=0.5, price=90.0, net_spot_qty=1.0, reason="T")
        strat.pending_recenter = {"initiated_at": 0, "reason": "DOWN_TREND"}
        strat._close_hedge(timestamp_ms=1000, price=95.0, reason="SL")
        self.assertIsNone(strat.pending_recenter)


class TestHedgeFixes(unittest.TestCase):
    def test_f5_f6_one_row_per_leg_and_all_legs_closed_with_pnl(self):
        bt = make_backtest()
        bt.positions = [pos(100.0, qty=1.0)]
        bt._ensure_hedge_ratio(timestamp_ms=0, target_ratio=0.3, price=90.0, net_spot_qty=1.0, reason="DANGER_ZONE")
        bt._ensure_hedge_ratio(timestamp_ms=1000, target_ratio=0.5, price=80.0, net_spot_qty=1.0, reason="BREAK_LOWEST")
        rows = bt.futures_db.rows
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["side"] == "SELL" and r["status"] == "OPEN" for r in rows))

        bt._close_hedge(timestamp_ms=2000, price=70.0, reason="TP")
        self.assertTrue(all(r["status"] == "CLOSED" for r in rows))
        self.assertAlmostEqual(rows[0]["realized_pnl"], (90.0 - 70.0) * 0.3)
        self.assertAlmostEqual(rows[1]["realized_pnl"], (80.0 - 70.0) * 0.2)

    def test_f7_hedge_pnl_goes_to_futures_wallet_only(self):
        strat = FakeStrategy()
        strat.positions = [pos(100.0)]
        strat.futures_available_margin = 1000.0
        strat.available_capital = 500.0
        strat._ensure_hedge_ratio(timestamp_ms=0, target_ratio=0.5, price=100.0, net_spot_qty=1.0, reason="T")
        self.assertAlmostEqual(strat.futures_available_margin, 1000.0 - 25.0)  # 0.5*100/2x
        strat._close_hedge(timestamp_ms=1000, price=90.0, reason="TP")
        self.assertAlmostEqual(strat.available_capital, 500.0)  # spot wallet untouched
        self.assertAlmostEqual(strat.futures_available_margin, 1000.0 + 5.0)  # margin back + pnl 5

    def test_f8_equity_includes_futures_wallet(self):
        strat = FakeStrategy()
        strat.available_capital = 400.0
        strat.reserve_capital = 300.0
        strat.futures_available_margin = 300.0
        self.assertAlmostEqual(strat._calc_equity(100.0), 1000.0)

        strat.positions = [pos(100.0)]
        strat.available_capital -= 100.0
        strat._ensure_hedge_ratio(timestamp_ms=0, target_ratio=0.5, price=100.0, net_spot_qty=1.0, reason="T")
        # price 90: spot value 90, hedge unrealized +5, locked margin 25 counted back
        self.assertAlmostEqual(strat._calc_equity(90.0), 300.0 + 300.0 + 90.0 + (275.0 + 25.0 + 5.0))

    def test_f9_rebalance_settles_paper_cash(self):
        strat = FakeStrategy()
        strat.available_capital = 0.0
        strat.positions = [pos(100.0), pos(95.0)]
        strat._rebalance_spot_after_hedge(timestamp_ms=0, hedge_pnl=12.0, price=90.0)
        # buffer 12 covers the 100-entry loss (10) only; paper sell fee 0.1% of 90 = 0.09
        self.assertEqual([p.entry_price for p in strat.positions], [95.0])
        self.assertAlmostEqual(strat.available_capital, 90.0 - 0.09)
        self.assertAlmostEqual(strat.realized_grid_profit, -10.0 - 0.09)

    def test_paper_sell_fee_charged(self):
        strat = FakeStrategy()
        strat.available_capital = 0.0
        strat.positions = [pos(100.0, qty=2.0)]
        strat.grid_filled = {100.0: True}
        strat._process_sell_grid(timestamp_ms=0, price=110.0)
        fee = 2.0 * 110.0 * strat.spot_fee_rate
        self.assertAlmostEqual(strat.available_capital, 220.0 - fee)
        self.assertAlmostEqual(strat.realized_grid_profit, 20.0 - fee)

    def test_f10_backtest_mock_hedge_sides(self):
        bt = make_backtest()
        sides = []
        real = bt.util._mock_futures_order

        def spy(symbol, side, price, qty, leverage):
            sides.append(side)
            return real(symbol, side, price, qty, leverage)

        bt.util._mock_futures_order = spy
        self.assertEqual(bt._io_open_hedge_short(timestamp_ms=0, qty=1.0, price=90.0, reason="T"), 90.0)
        bt._io_close_hedge(timestamp_ms=0, qty=1.0, price=80.0, reason="T")
        self.assertEqual(sides, ["SELL", "BUY"])
        self.assertEqual(bt.futures_db.rows, [])  # _io_* does not persist

        def boom(*a, **k):
            raise RuntimeError("x")

        bt.util._mock_futures_order = boom
        self.assertIsNone(bt._io_open_hedge_short(timestamp_ms=0, qty=1.0, price=90.0, reason="T"))


class TestBacktestIsolation(unittest.TestCase):
    def test_f11_backtest_refresh_keeps_in_memory_capital(self):
        bt = make_backtest()
        bt.acc_balance_db.insert_balance_with_type("SPOT", balance_usdt=1.0, available_usdt=1.0)
        bt.available_capital = 777.0
        bt._io_refresh_balances()
        self.assertEqual(bt.available_capital, 777.0)

    def test_f12_reset_only_backtest_prefixed_tables(self):
        bt = make_backtest()

        class Repo:
            def __init__(self, prefix):
                self.table_prefix = prefix
                self.table_name = prefix + "t"
                self.cleared = False

            def delete_all_items(self):
                self.cleared = True
                return 0

        bt.grid_db, bt.ohlcv_db, bt.spot_orders_db, bt.futures_db = Repo("backtest_"), Repo("backtest_"), Repo("backtest_"), Repo("backtest_")
        bt.acc_balance_db = Repo("live_")
        with mock.patch.dict(os.environ, {"BACKTEST_RESET": "true"}):
            bt._reset_backtest_tables()
        self.assertTrue(all(r.cleared for r in (bt.grid_db, bt.ohlcv_db, bt.spot_orders_db, bt.futures_db)))
        self.assertFalse(bt.acc_balance_db.cleared)

        bt.grid_db.cleared = False
        with mock.patch.dict(os.environ, {"BACKTEST_RESET": "false"}):
            bt._reset_backtest_tables()
        self.assertFalse(bt.grid_db.cleared)


class TestSmallFixes(unittest.TestCase):
    def test_f13_backtest_sell_record_uses_sell_price_and_bar_time(self):
        bt = make_backtest()
        p = pos(100.0)
        p.opened_at = 1
        data = bt._io_place_spot_sell(timestamp_ms=5_000, position=p, sell_price=105.0)
        self.assertEqual(float(data["price"]), 105.0)
        self.assertEqual(data["binance_time"], 5_000)
        self.assertEqual(data["side"], "SELL")

    def test_f14_live_record_hedge_balance_matches_repo_signature(self):
        from grid_bot.database.account_balance import AccountBalance

        live = make_live()
        # autospec enforces the real AccountBalance method signatures (side is required)
        live.acc_balance_db = mock.create_autospec(AccountBalance, instance=True)
        live.logger = mock.Mock()

        class Ex:
            def fetch_spot_balance(self):
                return {"USDT": {"total": 100, "free": 80}}

            def fetch_futures_balance(self):
                return {"info": {"totalWalletBalance": 50, "availableBalance": 40}}

        live.exchange = Ex()
        live.record_hedge_balance(timestamp_ms=0, current_price=1.0, notes="hedge_open")
        self.assertEqual(live.acc_balance_db.insert_balance_with_type.call_count, 2)
        self.assertEqual(live.acc_balance_db.insert_balance.call_count, 1)
        errors = [c for c in live.logger.log.call_args_list if c.kwargs.get("level") == "ERROR"]
        self.assertEqual(errors, [])

    def test_f16_grid_rows_use_bar_time_utc(self):
        strat = FakeStrategy()
        ts = int(datetime(2025, 3, 4, 5, 6, 7, tzinfo=timezone.utc).timestamp() * 1000)
        strat._init_lower_grid(timestamp_ms=ts, base_price=100.0, atr=1.0)
        row = strat.grid_db.rows[0]
        self.assertEqual((row["date"], row["time"]), ("2025-03-04", "05:06:07"))


if __name__ == "__main__":
    unittest.main()
