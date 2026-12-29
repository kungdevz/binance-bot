from datetime import datetime
from typing import Any, Dict, List, Optional

from boto3.dynamodb.conditions import Attr, Key

from grid_bot.database.base_database import BaseDynamoRepo, clean_item, from_dynamo

SPOT_COLS = [
    "grid_id",
    "symbol",
    "order_id",
    "order_list_id",
    "client_order_id",
    "price",
    "orig_qty",
    "executed_qty",
    "cummulative_quote_qty",
    "status",
    "time_in_force",
    "type",
    "side",
    "stop_price",
    "iceberg_qty",
    "binance_time",
    "binance_update_time",
    "working_time",
    "is_working",
    "orig_quote_order_qty",
    "self_trade_prevention_mode",
]
DECIMAL_COLS = ["price", "orig_qty", "executed_qty", "cummulative_quote_qty", "stop_price", "iceberg_qty", "orig_quote_order_qty"]
INT_COLS = ["order_list_id", "binance_time", "binance_update_time", "working_time", "is_working"]

GSI_GRID = "grid_id-binance_time-index"
GSI_SYMBOL = "symbol-binance_time-index"


class SpotOrders(BaseDynamoRepo):
    """
    CRUD operations for spot orders.

    Table <prefix>spot_orders
      PK order_id (S)
      GSI grid_id-binance_time-index (grid_id, binance_time)
      GSI symbol-binance_time-index  (symbol,  binance_time)
    """

    TABLE_SUFFIX = "spot_orders"

    def table_definition(self) -> Dict[str, Any]:
        return {
            "KeySchema": [{"AttributeName": "order_id", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "order_id", "AttributeType": "S"},
                {"AttributeName": "grid_id", "AttributeType": "S"},
                {"AttributeName": "symbol", "AttributeType": "S"},
                {"AttributeName": "binance_time", "AttributeType": "N"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": GSI_GRID,
                    "KeySchema": [
                        {"AttributeName": "grid_id", "KeyType": "HASH"},
                        {"AttributeName": "binance_time", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": GSI_SYMBOL,
                    "KeySchema": [
                        {"AttributeName": "symbol", "KeyType": "HASH"},
                        {"AttributeName": "binance_time", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        }

    @staticmethod
    def _now_str() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _to_row(item: Dict[str, Any]) -> Dict[str, Any]:
        row = from_dynamo(item)
        for c in DECIMAL_COLS:
            if row.get(c) is not None:
                row[c] = float(row[c])
        row["id"] = row.get("order_id")
        return row

    @staticmethod
    def _num(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _int(value: Any, default: Optional[int] = None) -> Optional[int]:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def create_order(self, data: Dict[str, Any]) -> str:
        """
        Insert a new spot order (RAW Binance fields only). Returns the order_id.
        """
        if data.get("order_id") in (None, ""):
            raise ValueError("order_id is required")

        item: Dict[str, Any] = {c: data.get(c) for c in SPOT_COLS}
        item["order_id"] = str(item["order_id"])
        item["grid_id"] = str(item["grid_id"]) if item.get("grid_id") not in (None, "") else "NONE"
        for c in DECIMAL_COLS:
            item[c] = self._num(item.get(c))
        for c in INT_COLS:
            item[c] = self._int(item.get(c), default=None if c == "working_time" else 0)
        if item.get("order_list_id") is None:
            item["order_list_id"] = -1
        now = self._now_str()
        item["created_at"] = now
        item["updated_at"] = now

        self.table.put_item(Item=clean_item(item))
        return item["order_id"]

    def get_order(self, order_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a single spot order by Binance order_id."""
        resp = self.table.get_item(Key={"order_id": str(order_id)})
        item = resp.get("Item")
        return self._to_row(item) if item else None

    def get_order_by_grid_id_and_price(self, grid_id: str, price: Any) -> Optional[Dict[str, Any]]:
        """Fetch a single spot order by grid_id and price."""
        items = self._query_all(
            IndexName=GSI_GRID,
            KeyConditionExpression=Key("grid_id").eq(str(grid_id)),
        )
        target = float(price)
        for it in items:
            row = self._to_row(it)
            if row.get("price") is not None and abs(float(row["price"]) - target) < 1e-8:
                return row
        return None

    def list_orders(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all spot orders, optionally filtered by symbol, ordered by binance_time."""
        if symbol:
            items = self._query_all(IndexName=GSI_SYMBOL, KeyConditionExpression=Key("symbol").eq(symbol))
        else:
            items = self._scan_all()
        rows = [self._to_row(i) for i in items]
        rows.sort(key=lambda r: r.get("binance_time") or 0)
        return rows

    def update_order(self, order_id: str, updates: Dict[str, Any]) -> None:
        """Update fields of a spot order by Binance order_id."""
        if not updates:
            return
        upd = dict(updates)
        upd["updated_at"] = self._now_str()
        self._update_fields({"order_id": str(order_id)}, upd)

    def close_open_orders_by_group(self, symbol: str, grid_id: str, reason: str = "RECENTER") -> int:
        """
        Logical cancel: mark open orders in a grid group as CANCELED and not working.
        `reason` is informational only.
        """
        items = self._query_all(
            IndexName=GSI_GRID,
            KeyConditionExpression=Key("grid_id").eq(str(grid_id)),
            FilterExpression=Attr("symbol").eq(symbol) & Attr("status").is_in(["NEW", "PARTIALLY_FILLED"]),
        )
        now = self._now_str()
        for it in items:
            self._update_fields({"order_id": it["order_id"]}, {"status": "CANCELED", "is_working": 0, "updated_at": now})
        return len(items)

    def delete_order(self, order_id: str) -> None:
        """Delete a spot order by Binance order_id."""
        self.table.delete_item(Key={"order_id": str(order_id)})
