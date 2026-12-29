import os
from typing import Any, Dict, List, Optional, Tuple

import ccxt

BINANCE_ENVS = ("testnet", "mainnet")


def resolve_binance_env(value: Optional[str] = None) -> str:
    """
    BINANCE_ENV=testnet (default) | mainnet. mainnet also needs ALLOW_MAINNET=true (product safety rule).
    `demo` is not supported by the pinned ccxt version (no Binance demo URLs).
    """
    env = (value or os.getenv("BINANCE_ENV") or "testnet").strip().lower()
    if env not in BINANCE_ENVS:
        raise ValueError(f"BINANCE_ENV must be one of {BINANCE_ENVS}, got '{env}'")
    if env == "mainnet" and os.getenv("ALLOW_MAINNET", "false").lower() not in ("1", "true", "yes"):
        raise ValueError("BINANCE_ENV=mainnet requires ALLOW_MAINNET=true (real money)")
    return env


class ExchangeSync:
    """
    ccxt wrapper for Binance spot + USDT-M futures.
    Live orders are MARKET orders (design D10); quantities are rounded to exchange precision and
    checked against the minimum notional before sending.
    """

    def __init__(
        self,
        symbol_spot: str,
        symbol_future: str,
        test_net: Optional[bool] = None,
        load_markets: bool = True,
        spot_client: Any = None,
        futures_client: Any = None,
        binance_env: Optional[str] = None,
        **_: Any,
    ):
        if test_net is not None and binance_env is None:
            binance_env = "testnet" if test_net else "mainnet"
        self.binance_env = resolve_binance_env(binance_env) if (spot_client is None or futures_client is None) else (binance_env or "testnet")
        testnet = self.binance_env == "testnet"

        self.symbol_spot = symbol_spot
        self.spot = spot_client or self.create_spot_exchanges(testnet=testnet)
        self.futures = futures_client or self.create_future_exchanges(testnet=testnet)
        if load_markets:
            self.ensure_markets_loaded()
        self.symbol_futures = self.resolve_futures_symbol(symbol_future)

    # ---------------- clients ----------------
    def ensure_markets_loaded(self):
        if not self.spot.markets:
            self.spot.load_markets()
        if not self.futures.markets:
            self.futures.load_markets()

    def create_spot_exchanges(self, testnet: bool = False):
        api_spot_key = os.getenv("API_SPOT_KEY_TEST" if testnet else "API_SPOT_KEY")
        api_spot_secret = os.getenv("API_SPOT_SECRET_TEST" if testnet else "API_SPOT_SECRET")
        spot = ccxt.binance({"apiKey": api_spot_key, "secret": api_spot_secret, "enableRateLimit": True, "options": {"defaultType": "spot", "adjustForTimeDifference": True}})
        if testnet:
            spot.set_sandbox_mode(True)
        return spot

    def create_future_exchanges(self, testnet: bool = False):
        api_future_key = os.getenv("API_TEST_KEY_FUTURE" if testnet else "API_FUTURE_KEY")
        api_future_secret = os.getenv("API_TEST_SECRET_FUTURE" if testnet else "API_FUTURE_SECRET")
        futures = ccxt.binance({"apiKey": api_future_key, "secret": api_future_secret, "enableRateLimit": True, "options": {"defaultType": "future", "adjustForTimeDifference": True}})
        if testnet:
            futures.set_sandbox_mode(True)
        return futures

    def resolve_futures_symbol(self, symbol: str) -> str:
        """
        `BNB/USDT` → `BNB/USDT:USDT` (ccxt unified USDT-M perpetual). The futures client's markets also
        contain the spot pair `BNB/USDT`, so always prefer the linear perpetual when it exists.
        """
        markets = getattr(self.futures, "markets", None) or {}
        if ":" in symbol or not markets:
            return symbol
        linear = f"{symbol}:USDT"
        return linear if linear in markets else symbol

    # ---------------- market rules ----------------
    @staticmethod
    def _min_cost(client: Any, symbol: str) -> float:
        try:
            limits = client.market(symbol).get("limits") or {}
            return float((limits.get("cost") or {}).get("min") or 0.0)
        except Exception:
            return 0.0

    def spot_min_notional(self, symbol: Optional[str] = None) -> float:
        return self._min_cost(self.spot, symbol or self.symbol_spot)

    def futures_min_notional(self, symbol: Optional[str] = None) -> float:
        return self._min_cost(self.futures, symbol or self.symbol_futures)

    @staticmethod
    def _amount(client: Any, symbol: str, qty: float) -> float:
        """Round down to the exchange step size; 0 when below the minimum amount."""
        try:
            return float(client.amount_to_precision(symbol, qty))
        except Exception:
            return 0.0

    # ---------------- spot ----------------
    def market_buy_cost(self, symbol: str, cost_usdt: float) -> Optional[Dict[str, Any]]:
        """Market BUY spending `cost_usdt` of quote. None when below the minimum notional."""
        if cost_usdt <= 0 or cost_usdt < self.spot_min_notional(symbol):
            return None
        return self.spot.create_market_buy_order_with_cost(symbol, cost_usdt)

    def market_sell(self, symbol: str, qty: float) -> Optional[Dict[str, Any]]:
        """Market SELL of `qty` base (rounded down). None when nothing sellable remains."""
        amount = self._amount(self.spot, symbol, qty)
        if amount <= 0:
            return None
        last = self._last_price(self.spot, symbol)
        if last and amount * last < self.spot_min_notional(symbol):
            return None
        return self.spot.create_order(symbol, "market", "sell", amount)

    # ---------------- futures ----------------
    def futures_market_short(self, symbol: str, qty: float, leverage: int = 2) -> Optional[Dict[str, Any]]:
        amount = self._amount(self.futures, symbol, qty)
        if amount <= 0:
            return None
        last = self._last_price(self.futures, symbol)
        if last and amount * last < self.futures_min_notional(symbol):
            return None
        try:
            self.futures.set_leverage(leverage, symbol)
        except Exception:
            pass
        return self.futures.create_order(symbol, "market", "sell", amount, None, params={"reduceOnly": False})

    def futures_market_close_short(self, symbol: str, qty: float) -> Optional[Dict[str, Any]]:
        amount = self._amount(self.futures, symbol, qty)
        if amount <= 0:
            return None
        return self.futures.create_order(symbol, "market", "buy", amount, None, params={"reduceOnly": True})

    def fetch_futures_short(self, symbol: Optional[str] = None) -> Tuple[float, float]:
        """(short qty, entry price) of the current futures position; (0, 0) when flat."""
        sym = symbol or self.symbol_futures
        for p in self.futures.fetch_positions([sym]) or []:
            if p.get("symbol") != sym:
                continue
            contracts = float(p.get("contracts") or 0.0)
            side = str(p.get("side") or "").lower()
            if contracts > 0 and side == "short":
                return contracts, float(p.get("entryPrice") or 0.0)
        return 0.0, 0.0

    # ---------------- balances / data ----------------
    def fetch_spot_balance(self) -> Dict[str, Any]:
        return self.spot.fetch_balance()

    def fetch_futures_balance(self) -> Dict[str, Any]:
        return self.futures.fetch_balance()

    def fetch_ohlcv(self, symbol: str, timeframe: str, since: Optional[int] = None, limit: int = 500) -> List[List[float]]:
        return self.spot.fetch_ohlcv(symbol, timeframe=timeframe, since=since, limit=limit)

    def base_asset(self, symbol: Optional[str] = None) -> str:
        return (symbol or self.symbol_spot).split("/")[0]

    @staticmethod
    def _last_price(client: Any, symbol: str) -> float:
        try:
            return float(client.fetch_ticker(symbol).get("last") or 0.0)
        except Exception:
            return 0.0

    def get_market_info(self, symbol: str):
        return self.spot.market(symbol)

    def get_market_precision(self, symbol: str, name: str):
        return self.spot.market(symbol)["precision"][name]
