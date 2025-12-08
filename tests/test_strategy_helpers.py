# tests/test_base_strategy_helpers.py
import os
import unittest
from datetime import datetime, timezone

import pandas as pd

from grid_bot.database.logger import LoggerRepo as Logger
from grid_bot.database.ohlcv_data import OhlcvDataRepo
from grid_bot.database.grid_states import GridStateRepo
from grid_bot.database.account_balance import AccountBalanceRepo
from grid_bot.backtest_strategy import BacktestGridStrategy
from grid_bot.dataclass.position import Position
from grid_bot.dataclass.hedge_position import HedgePosition


class BaseDBTestCase(unittest.TestCase):
    """
    Base test case that ensures DB is reachable and
    provides cleanup helpers.

    NOTE: This assumes your .env points to a TEST database.
    """

    SYMBOL = "BTCUSDT"

    @classmethod
    def setUpClass(cls):
        # Simple "ping" – will raise if DB not reachable
        cls.ohlcv_repo = OhlcvDataRepo()
        cls.grid_repo = GridStateRepo()
        cls.acc_repo = AccountBalanceRepo()

        # Hard cleanup for this symbol before tests
        cls.ohlcv_repo.delete_ohlcv_by_symbol(cls.SYMBOL)
        cls.grid_repo.delete_all_states()
        cls.acc_repo.delete_all_balances()

    @classmethod
    def tearDownClass(cls):
        # Clean any data created during tests
        cls.ohlcv_repo.delete_ohlcv_by_symbol(cls.SYMBOL)
        cls.grid_repo.delete_all_states()
        cls.acc_repo.delete_all_balances()


class BaseStrategyHelperTests(BaseDBTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.logger = Logger()
        cls.strategy = BacktestGridStrategy(
            symbol=cls.SYMBOL,
            symbol_future=cls.SYMBOL,
            initial_capital=10_000.0,
            grid_levels=5,
            atr_multiplier=1.0,
            reserve_ratio=0.3,
            logger=cls.logger,
        )

    # ---------- _calc_atr_ema_from_df ----------

    def test_calc_atr_ema_from_df_with_data(self):
        df = pd.DataFrame(
            [
                {"high": 110, "low": 100, "close": 105},
                {"high": 120, "low": 90, "close": 100},
                {"high": 115, "low": 95, "close": 110},
            ]
        )
        vals = self.strategy._calc_atr_ema_from_df(df)
        # Assert keys and types
        for key in ("tr", "atr_14", "atr_28", "ema_14", "ema_28", "ema_50", "ema_100", "ema_200"):
            self.assertIn(key, vals)
            self.assertIsInstance(vals[key], float)

    def test_calc_atr_ema_from_df_empty(self):
        df = pd.DataFrame(columns=["high", "low", "close"])
        vals = self.strategy._calc_atr_ema_from_df(df)
        self.assertEqual(vals["tr"], 0.0)
        self.assertEqual(vals["atr_14"], 0.0)
        self.assertEqual(vals["ema_14"], 0.0)

    # ---------- _compute_recenter_spacing ----------

    def test_compute_recenter_spacing_volatile_up(self):
        spacing = self.strategy._compute_recenter_spacing(
            price=100.0,
            atr_14=5.0,
            atr_28=2.0,  # 14 > 28 * vol_up_ratio
            prior_spacing=0.0,
        )
        self.assertGreater(spacing, 0.0)

    def test_compute_recenter_spacing_fallback(self):
        spacing = self.strategy._compute_recenter_spacing(
            price=100.0,
            atr_14=0.0,
            atr_28=0.0,
            prior_spacing=0.0,
        )
        # fallback 3% of price
        self.assertAlmostEqual(spacing, 3.0, places=6)

    # ---------- _recalc_spacing_if_needed ----------

    def test_recalc_spacing_if_needed_no_grid(self):
        s = self.strategy._recalc_spacing_if_needed(atr_14=5.0, atr_28=3.0, curr_spacing=10.0)
        # no grid_prices yet → no change
        self.assertEqual(s, 10.0)

    def test_recalc_spacing_if_needed_with_grid(self):
        # simulate grid
        self.strategy.grid_prices = [90.0, 80.0]
        s = self.strategy._recalc_spacing_if_needed(atr_14=5.0, atr_28=3.0, curr_spacing=0.0)
        self.assertGreater(s, 0.0)

    # ---------- _compute_dynamic_order_size ----------

    def test_compute_dynamic_order_size_with_capital(self):
        self.strategy.available_capital = 1000.0
        size = self.strategy._compute_dynamic_order_size(remaining_slots=4)
        self.assertGreater(size, 0.0)
        self.assertGreaterEqual(size, 5.0)  # min_order_usdt
        self.assertLessEqual(size * 4, self.strategy.available_capital)

    def test_compute_dynamic_order_size_zero_slots(self):
        self.strategy.available_capital = 1000.0
        size = self.strategy._compute_dynamic_order_size(remaining_slots=0)
        self.assertEqual(size, 0.0)

    # ---------- _get_trend_direction ----------

    def test_get_trend_direction_downtrend(self):
        row = {
            "ema_50": 90.0,
            "ema_100": 95.0,
            "ema_200": 100.0,
        }
        price = 80.0
        direction = self.strategy._get_trend_direction(row, price)
        self.assertEqual(direction, "down")

    def test_get_trend_direction_uptrend(self):
        row = {
            "ema_50": 130.0,
            "ema_100": 110.0,
            "ema_200": 0.0,
        }
        price = 300.0
        direction = self.strategy._get_trend_direction(row, price)
        self.assertEqual(direction, "up")

    def test_get_trend_direction_sideways(self):
        row = {
            "ema_50": 100.0,
            "ema_100": 100.0,
            "ema_200": 100.0,
        }
        price = 100.0
        direction = self.strategy._get_trend_direction(row, price)
        self.assertEqual(direction, "sideways")

    # ---------- PnL / Equity ----------

    def test_calc_unrealized_pnl(self):
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        self.strategy.positions = [
            Position(
                symbol=self.SYMBOL,
                side="LONG",
                entry_price=100.0,
                qty=1.0,
                grid_price=90.0,
                target_price=110.0,
                opened_at=now_ms,
                group_id="test",
            )
        ]
        pnl = self.strategy._calc_unrealized_pnl(current_price=105.0)
        self.assertAlmostEqual(pnl, 5.0, places=6)

    def test_calc_equity_includes_cash_and_positions(self):
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        self.strategy.available_capital = 900.0
        self.strategy.reserve_capital = 100.0
        self.strategy.positions = [
            Position(
                symbol=self.SYMBOL,
                side="LONG",
                entry_price=100.0,
                qty=1.0,
                grid_price=90.0,
                target_price=110.0,
                opened_at=now_ms,
                group_id="test",
            )
        ]
        eq = self.strategy._calc_equity(current_price=110.0)
        # 1000 cash + 110 position value
        self.assertAlmostEqual(eq, 1110.0, places=6)
