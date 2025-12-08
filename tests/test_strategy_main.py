# tests/test_base_strategy_main.py
import unittest
from datetime import datetime, timezone

import pandas as pd

from grid_bot.database.logger import LoggerRepo as Logger
from grid_bot.database.ohlcv_data import OhlcvDataRepo
from grid_bot.database.grid_states import GridStateRepo
from grid_bot.backtest_strategy import BacktestGridStrategy


class BaseStrategyMainTests(unittest.TestCase):
    SYMBOL = "BTCUSDT"

    @classmethod
    def setUpClass(cls):
        cls.logger = Logger()
        cls.ohlcv_repo = OhlcvDataRepo()
        cls.grid_repo = GridStateRepo()

        # Clean test data for this symbol
        cls.ohlcv_repo.delete_ohlcv_by_symbol(cls.SYMBOL)
        cls.grid_repo.delete_all_states()

        cls.strategy = BacktestGridStrategy(
            symbol=cls.SYMBOL,
            symbol_future=cls.SYMBOL,
            initial_capital=10_000.0,
            grid_levels=5,
            atr_multiplier=1.0,
            reserve_ratio=0.3,
            logger=cls.logger,
        )

    @classmethod
    def tearDownClass(cls):
        cls.ohlcv_repo.delete_ohlcv_by_symbol(cls.SYMBOL)
        cls.grid_repo.delete_all_states()

    def test_on_candle_inserts_ohlcv_and_returns_row(self):
        ts = int(datetime.now(timezone.utc).timestamp() * 1000)
        hist_df = pd.DataFrame(
            [
                {"time": ts - 2_000, "open": 100, "high": 110, "low": 95, "close": 100, "volume": 10},
                {"time": ts - 1_000, "open": 100, "high": 112, "low": 92, "close": 102, "volume": 12},
            ]
        ).set_index("time")

        row = self.strategy.on_candle(
            timestamp_ms=ts,
            open_price=100.0,
            high=110.0,
            low=95.0,
            close=101.0,
            volume=11.0,
            hist_df=hist_df,
        )

        self.assertIsNotNone(row)
        self.assertIn("atr_14", row)
        self.assertIn("ema_50", row)

    def test_on_bar_initializes_grid_and_places_buy(self):
        ts = int(datetime.now(timezone.utc).timestamp() * 1000)

        # First call: init grid
        self.strategy.on_bar(
            timestamp_ms=ts,
            open_price=100.0,
            high=110.0,
            low=95.0,
            close=100.0,
            volume=10.0,
            hist_df=None,
        )

        self.assertTrue(self.strategy.grid_prices)
        self.assertIsNotNone(self.strategy.grid_group_id)

        # Second bar – push price down to trigger BUY on lowest grid
        low_level = min(self.strategy.grid_prices)
        ts2 = ts + 60_000

        self.strategy.on_bar(
            timestamp_ms=ts2,
            open_price=low_level,
            high=low_level + 1,
            low=low_level - 1,
            close=low_level,
            volume=5.0,
            hist_df=None,
        )

        # After processing, there should be at least one open position
        self.assertGreaterEqual(len(self.strategy.positions), 1)
