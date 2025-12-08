# tests/test_exchange_testnet.py
import os
import unittest

from grid_bot.exchange import ExchangeSync


class ExchangeTestnetConnectivityTests(unittest.TestCase):
    """
    Simple integration test that verifies ExchangeSync can
    connect to Binance spot & futures testnet.

    It is skipped automatically if testnet API keys are not set
    in the environment.
    """

    @unittest.skipIf(
        not os.getenv("API_SPOT_KEY_TEST") or not os.getenv("API_SPOT_SECRET_TEST"),
        "Binance spot testnet API keys not configured",
    )
    def test_connect_spot_testnet(self):
        ex = ExchangeSync(
            symbol_spot="BTC/USDT",
            symbol_future="BTCUSDT",
            test_net=True,
        )

        # Try a simple ticker fetch – if it works, connection + credentials are OK
        ticker = ex.spot.fetch_ticker("BTC/USDT")
        self.assertIn("last", ticker)

    @unittest.skipIf(
        not os.getenv("API_TEST_KEY_FUTURE") or not os.getenv("API_TEST_SECRET_FUTURE"),
        "Binance futures testnet API keys not configured",
    )
    def test_connect_futures_testnet(self):
        ex = ExchangeSync(
            symbol_spot="BTC/USDT",
            symbol_future="BTCUSDT",
            test_net=True,
        )

        # Ensure futures markets are loaded and a simple fetch_balance works
        ex.ensure_markets_loaded()
        balance = ex.fetch_futures_balance()
        self.assertIsInstance(balance, dict)
