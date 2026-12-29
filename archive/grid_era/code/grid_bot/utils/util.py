import threading
from decimal import Decimal, ROUND_DOWN
from datetime import datetime, timezone
from typing import Literal


class Util:

    def __init__(self):
        self.sequence = 0
        self.sequence_lock = threading.Lock()

    def to_exchange_amount(self, amount_dec: Decimal, precision: int) -> float:
        step = Decimal("1").scaleb(-precision)  # 10^-precision
        return float(amount_dec.quantize(step, rounding=ROUND_DOWN))

    def to_exchange_price(self, price_dec: Decimal, precision: int) -> float:
        step = Decimal("1").scaleb(-precision)
        return float(price_dec.quantize(step, rounding=ROUND_DOWN))

    def timemstamp_ms_to_date(self, timestamp_ms: int) -> str:
        return datetime.fromtimestamp(timestamp_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    def generate_order_id(self, action: str) -> str:
        """
        Generate a unique order ID composed of:
        - UTC timestamp in YYYYMMDDHHMMSSffffff format (timezone-aware)
        - action: one of 'BUY', 'SELL', 'HEDGE_OPEN', 'HEDGE_CLOSE', 'INIT'
        - sequence number to avoid duplicates within the same microsecond

        Example:
            20250625123456789012_BUY_1
        """
        # Validate action
        allowed = {"BUY", "SELL", "HEDGE_OPEN", "HEDGE_CLOSE", "INIT"}
        if action not in allowed:
            raise ValueError(f"Invalid action '{action}'. Must be one of {allowed}.")

        # Increment sequence in a thread-safe manner using the instance lock
        with self.sequence_lock:
            self.sequence += 1
            seq = self.sequence

        # UTC timestamp with microsecond precision (timezone-aware)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")

        return f"{timestamp}_{action}_{seq}"

    def _mock_spot_order(self, symbol: str, side: str, price: float, qty: float, timestamp_ms: int = None, grid_id: int = 0):

        now_ms = int(datetime.now().timestamp() * 1000)
        order_id = now_ms
        client_order_id = f"mock-spot-{order_id}"

        now_ms = int(timestamp_ms or int(datetime.now().timestamp() * 1000))
        order_id = self.generate_order_id(action=side.upper())
        client_order_id = f"bt-{order_id}"
        notional = price * qty

        return {
            "info": {
                "grid_id": grid_id,
                "symbol": symbol,
                "orderId": order_id,
                "orderListId": "-1",
                "clientOrderId": client_order_id,
                "price": f"{price:.8f}",
                "origQty": f"{qty:.8f}",
                "executedQty": f"{qty:.8f}",
                "cummulativeQuoteQty": f"{notional:.8f}",
                "status": "FILLED",
                "timeInForce": "GTC",
                "type": "LIMIT",
                "side": side.upper(),
                "stopPrice": "0.00000000",
                "icebergQty": "0.00000000",
                "time": now_ms,
                "updateTime": now_ms,
                "workingTime": now_ms,
                "isWorking": 1,
                "origQuoteOrderQty": f"{notional:.8f}",
                "selfTradePreventionMode": "EXPIRE_MAKER",
            }
        }

    def _mock_order(self, symbol: str, side: str, price: float, qty: float):
        now_ms = int(datetime.now().timestamp() * 1000)
        order_id = now_ms
        client_order_id = f"mock-{order_id}"

        return {
            "info": {
                "symbol": symbol.replace("/", ""),  # BTCUSDT
                "orderId": order_id,
                "orderListId": "-1",
                "clientOrderId": client_order_id,
                "price": f"{price:.8f}",
                "origQty": f"{qty:.8f}",
                "executedQty": "0.00000000",
                "cummulativeQuoteQty": "0.00000000",
                "status": "NEW",
                "timeInForce": "GTC",
                "type": "LIMIT",
                "side": side.upper(),
                "stopPrice": "0.00000000",
                "icebergQty": "0.00000000",
                "time": now_ms,
                "updateTime": now_ms,
                "isWorking": True,
                "workingTime": now_ms,
                "origQuoteOrderQty": "0.00000000",
                "selfTradePreventionMode": "EXPIRE_MAKER",
            },
            # normalized fields (minimal subset)
            "id": str(order_id),
            "clientOrderId": client_order_id,
            "symbol": symbol,  # BTC/USDT
            "type": "limit",
            "timeInForce": "GTC",
            "side": side.lower(),
            "price": float(price),
            "amount": float(qty),
            "cost": 0.0,
            "average": None,
            "filled": 0.0,
            "remaining": float(qty),
            "status": "open",
            "timestamp": now_ms,
            "datetime": datetime.fromtimestamp(now_ms / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z"),
            "lastTradeTimestamp": None,
            "lastUpdateTimestamp": now_ms,
            "postOnly": False,
            "reduceOnly": None,
            "stopPrice": None,
            "takeProfitPrice": None,
            "stopLossPrice": None,
            "trades": [],
            "fees": [],
            "fee": None,
        }

    def _mock_futures_order(self, symbol: str, side: str, price: float, qty: float, leverage: int):
        now_ms = int(datetime.now().timestamp() * 1000)
        order_id = now_ms
        client_order_id = f"mock-fut-{order_id}"
        return {
            "info": {
                "symbol": symbol.replace("/", ""),
                "orderId": order_id,
                "clientOrderId": client_order_id,
                "price": f"{price:.8f}",
                "origQty": f"{qty:.8f}",
                "executedQty": f"{qty:.8f}",
                "cumQuote": f"{qty * price:.8f}",
                "status": "FILLED",
                "type": "LIMIT",
                "side": side.upper(),
                "time": now_ms,
                "updateTime": now_ms,
                "reduceOnly": side.lower() == "buy",
                "positionSide": "BOTH",
                "leverage": leverage,
            }
        }

    @staticmethod
    def _num(value, default: float = 0.0) -> float:
        try:
            if value is None or value == "":
                return default
            return float(value)
        except (TypeError, ValueError):
            return default

    _CCXT_STATUS = {"open": "NEW", "closed": "FILLED", "canceled": "CANCELED", "expired": "EXPIRED", "rejected": "REJECTED"}

    def _build_spot_order_data(self, resp, grid_id):
        """
        Map a Binance order response (raw `info` from ccxt, or a mock) to the spot_orders schema.
        Never raises on missing keys: a Binance create-order response has no stopPrice/icebergQty/
        time/updateTime, and MARKET orders return price "0". Falls back to ccxt unified fields.

        Extra keys (not stored in DB) for fill handling:
          fee_quote: fee paid in the quote asset (e.g. USDT)
          fee_base:  fee paid in the base asset (reduces the bought quantity)
        """
        resp = resp or {}
        i = resp.get("info") or {}
        if not isinstance(i, dict):
            i = {}

        unified_symbol = resp.get("symbol") or ""
        symbol = i.get("symbol") or unified_symbol.replace("/", "")
        executed = self._num(i.get("executedQty"), self._num(resp.get("filled")))
        quote = self._num(i.get("cummulativeQuoteQty"), self._num(resp.get("cost")))
        price = self._num(i.get("price"), self._num(resp.get("price")))
        if price <= 0 and executed > 0 and quote > 0:
            price = quote / executed  # MARKET order: use the average fill price
        ts = i.get("transactTime") or i.get("time") or resp.get("timestamp") or int(datetime.now().timestamp() * 1000)
        status = i.get("status") or self._CCXT_STATUS.get(str(resp.get("status") or "").lower(), "NEW")

        # fees: ccxt unified `fees`/`fee` first, else Binance `fills`
        base_asset, quote_asset = (unified_symbol.split("/") + [""])[:2] if "/" in unified_symbol else ("", "")
        quote_asset = quote_asset.split(":")[0]
        fee_quote, fee_base = 0.0, 0.0
        fees = resp.get("fees") or ([resp["fee"]] if resp.get("fee") else [])
        if fees:
            for f in fees:
                cur, cost = (f or {}).get("currency"), self._num((f or {}).get("cost"))
                if cur and cur == base_asset:
                    fee_base += cost
                elif cur and cur == quote_asset:
                    fee_quote += cost
        else:
            for f in i.get("fills") or []:
                cur, cost = f.get("commissionAsset"), self._num(f.get("commission"))
                if base_asset and cur == base_asset:
                    fee_base += cost
                elif quote_asset and cur == quote_asset:
                    fee_quote += cost

        return {
            "grid_id": grid_id,
            "symbol": symbol,
            "order_id": i.get("orderId") or resp.get("id"),
            "order_list_id": i.get("orderListId", "-1"),
            "client_order_id": i.get("clientOrderId") or resp.get("clientOrderId") or "",
            "price": f"{price:.8f}",
            "orig_qty": i.get("origQty") or f"{self._num(resp.get('amount')):.8f}",
            "executed_qty": f"{executed:.8f}",
            "cummulative_quote_qty": f"{quote:.8f}",
            "status": status,
            "time_in_force": i.get("timeInForce") or resp.get("timeInForce") or "GTC",
            "type": i.get("type") or str(resp.get("type") or "").upper() or "MARKET",
            "side": i.get("side") or str(resp.get("side") or "").upper(),
            "stop_price": i.get("stopPrice", "0.00000000"),
            "iceberg_qty": i.get("icebergQty", "0.00000000"),
            "binance_time": ts,
            "binance_update_time": i.get("updateTime") or ts,
            "working_time": i.get("workingTime"),
            "is_working": int(bool(i.get("isWorking", True))),
            "orig_quote_order_qty": i.get("origQuoteOrderQty", "0.00000000"),
            "self_trade_prevention_mode": i.get("selfTradePreventionMode"),
            "fee_quote": fee_quote,
            "fee_base": fee_base,
        }

    def _build_futures_order_data(self, resp):
        i = resp.get("info", resp)
        return {
            "order_id": i.get("orderId"),
            "client_order_id": i.get("clientOrderId"),
            "symbol": i.get("symbol"),
            "status": i.get("status", "NEW"),
            "type": i.get("type", "LIMIT"),
            "side": i.get("side"),
            "price": i.get("price"),
            "avg_price": i.get("avgPrice", i.get("price")),
            "orig_qty": i.get("origQty", i.get("orig_qty", 0)),
            "executed_qty": i.get("executedQty", 0),
            "cum_quote": i.get("cumQuote", i.get("cummulativeQuoteQty", 0)),
            "time_in_force": i.get("timeInForce", "GTC"),
            "stop_price": i.get("stopPrice", 0),
            "iceberg_qty": i.get("icebergQty", 0),
            "time": i.get("time"),
            "update_time": i.get("updateTime"),
            "is_working": int(i.get("isWorking", True)) if i.get("isWorking") is not None else 1,
            "position_side": i.get("positionSide", "BOTH"),
            "reduce_only": int(i.get("reduceOnly", False)),
            "close_position": int(i.get("closePosition", False)),
            "working_type": i.get("workingType", "CONTRACT_PRICE"),
            "price_protect": int(i.get("priceProtect", False)),
            "orig_type": i.get("origType", i.get("type", "LIMIT")),
            "margin_asset": i.get("marginAsset", "USDT"),
            "leverage": i.get("leverage"),
        }
