from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

from grid_bot.database.base_database import BaseDynamoRepo, clean_item, from_dynamo

FUTURES_COLS = [
    "order_id",
    "client_order_id",
    "symbol",
    "status",
    "type",
    "side",
    "price",
    "avg_price",
    "orig_qty",
    "executed_qty",
    "cum_quote",
    "time_in_force",
    "stop_price",
    "iceberg_qty",
    "time",
    "update_time",
    "is_working",
    "position_side",
    "reduce_only",
    "close_position",
    "working_type",
    "price_protect",
    "orig_type",
    "margin_asset",
    "leverage",
]
DECIMAL_COLS = ["price", "avg_price", "orig_qty", "executed_qty", "cum_quote", "stop_price", "iceberg_qty"]

GSI_SYMBOL = "symbol-time-index"


class FuturesOrders(BaseDynamoRepo):
    """
    CRUD operations for futures (hedge) orders.

    Table <prefix>futures_orders
      PK order_id (N)  -- unique, like the former MySQL UNIQUE constraint
      GSI symbol-time-index (symbol, time)
    """

    TABLE_SUFFIX = "futures_orders"

    def table_definition(self) -> Dict[str, Any]:
        return {
            "KeySchema": [{"AttributeName": "order_id", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "order_id", "AttributeType": "N"},
                {"AttributeName": "symbol", "AttributeType": "S"},
                {"AttributeName": "time", "AttributeType": "N"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": GSI_SYMBOL,
                    "KeySchema": [
                        {"AttributeName": "symbol", "KeyType": "HASH"},
                        {"AttributeName": "time", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        }

    @staticmethod
    def _to_row(item: Dict[str, Any]) -> Dict[str, Any]:
        row = from_dynamo(item)
        for c in DECIMAL_COLS:
            if row.get(c) is not None:
                row[c] = float(row[c])
        row["id"] = row.get("order_id")
        return row

    def create_order(self, data: Dict[str, Any]) -> int:
        """
        Insert a new futures order. Returns the order_id.
        Raises ClientError (ConditionalCheckFailedException) if order_id already exists.
        """
        item: Dict[str, Any] = {c: data.get(c) for c in FUTURES_COLS}
        item["order_id"] = int(item["order_id"])
        for c in DECIMAL_COLS:
            try:
                item[c] = float(item.get(c) or 0)
            except (TypeError, ValueError):
                item[c] = 0.0
        item["time"] = int(item.get("time") or 0)
        item["update_time"] = int(item.get("update_time") or 0)

        self.table.put_item(Item=clean_item(item), ConditionExpression="attribute_not_exists(order_id)")
        return item["order_id"]

    def get_order(self, order_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a single futures order by order_id."""
        resp = self.table.get_item(Key={"order_id": int(order_id)})
        item = resp.get("Item")
        return self._to_row(item) if item else None

    def list_orders(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all futures orders, optionally filtered by symbol, ordered by time."""
        if symbol:
            items = self._query_all(IndexName=GSI_SYMBOL, KeyConditionExpression=Key("symbol").eq(symbol))
        else:
            items = self._scan_all()
        rows = [self._to_row(i) for i in items]
        rows.sort(key=lambda r: r.get("time") or 0)
        return rows

    def update_order(self, order_id: int, updates: Dict[str, Any]) -> None:
        """Update fields of an existing futures order (no-op if it does not exist, like SQL UPDATE)."""
        if not updates:
            return
        try:
            key = {"order_id": int(order_id)}
        except (TypeError, ValueError):
            return
        if not self.table.get_item(Key=key, ProjectionExpression="order_id").get("Item"):
            return
        self._update_fields(key, updates)

    def delete_order(self, order_id: int) -> None:
        """Delete a futures order by order_id."""
        self.table.delete_item(Key={"order_id": int(order_id)})

    def close_open_orders_by_group(self, symbol: str, reason: str = "RECENTER") -> int:
        """
        Logical cancel: mark open futures orders for a symbol as canceled.
        Futures orders have no grid_id; scope by symbol only.
        """
        items = self._query_all(
            IndexName=GSI_SYMBOL,
            KeyConditionExpression=Key("symbol").eq(symbol),
            FilterExpression=Attr("status").is_in(["NEW", "PARTIALLY_FILLED"]),
        )
        now = self._now_ms()
        for it in items:
            self._update_fields({"order_id": int(it["order_id"])}, {"status": "CANCELED", "is_working": 0, "update_time": now})
        return len(items)

    def create_hedge_open(self, symbol: str, qty: float, price: float, leverage: int, side: str = "SELL") -> int:
        """
        Convenience wrapper to record a hedge open.
        """
        now_ms = int(datetime.now().timestamp() * 1000)
        data = {
            "order_id": now_ms,
            "client_order_id": self.util.generate_order_id("HEDGE_OPEN"),
            "symbol": symbol,
            "status": "OPEN",
            "type": "LIMIT",
            "side": side,
            "price": price,
            "avg_price": price,
            "orig_qty": qty,
            "executed_qty": qty,
            "cum_quote": qty * price,
            "time_in_force": "GTC",
            "stop_price": 0,
            "iceberg_qty": 0,
            "time": now_ms,
            "update_time": now_ms,
            "is_working": 1,
            "position_side": "BOTH",
            "reduce_only": 0,
            "close_position": 0,
            "working_type": "CONTRACT_PRICE",
            "price_protect": 0,
            "orig_type": "LIMIT",
            "margin_asset": "USDT",
            "leverage": leverage,
        }
        # order_id is time-based; two legs opened within the same millisecond would collide
        for _ in range(10):
            try:
                return self.create_order(data)
            except ClientError as e:
                if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                    raise
                data["order_id"] += 1
        return self.create_order(data)

    def close_hedge_order(self, order_id: int, close_price: float, realized_pnl: float) -> None:
        """
        Mark a hedge order as closed with realized pnl.
        """
        self.update_order(
            order_id=order_id,
            updates={
                "status": "CLOSED",
                "avg_price": close_price,
                "update_time": int(datetime.now(timezone.utc).timestamp() * 1000),
                "cum_quote": realized_pnl,
                "is_working": 0,
            },
        )
