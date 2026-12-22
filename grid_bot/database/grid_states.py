from datetime import datetime
from typing import Any, Dict, List

from boto3.dynamodb.conditions import Attr, Key

from grid_bot.database.base_database import BaseDynamoRepo, clean_item, from_dynamo


class GridState(BaseDynamoRepo):
    """
    Handles persistence of grid state, with statuses and timestamps.

    Table <prefix>grid_state
      PK symbol (S), SK grid_key (S) = "<group_id>#<grid_price>"
      One item per (symbol, group_id, grid_price) -> save_state is a real upsert.
    """

    TABLE_SUFFIX = "grid_state"

    def table_definition(self) -> Dict[str, Any]:
        return {
            "KeySchema": [
                {"AttributeName": "symbol", "KeyType": "HASH"},
                {"AttributeName": "grid_key", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "symbol", "AttributeType": "S"},
                {"AttributeName": "grid_key", "AttributeType": "S"},
            ],
        }

    @staticmethod
    def _grid_key(group_id: str, grid_price: Any) -> str:
        return f"{group_id}#{float(grid_price):.8f}"

    @staticmethod
    def _now_str() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _to_row(item: Dict[str, Any]) -> Dict[str, Any]:
        row = from_dynamo(item)
        for c in ("grid_price", "base_price", "spacing"):
            if row.get(c) is not None:
                row[c] = float(row[c])
        row["id"] = row.get("grid_key")
        return row

    def load_state_with_use_flgs(self, symbol, use_flgs: str = "Y") -> List[Dict[str, Any]]:
        items = self._query_all(
            KeyConditionExpression=Key("symbol").eq(symbol),
            FilterExpression=Attr("use_status").eq(use_flgs),
        )
        rows = [self._to_row(i) for i in items]
        rows.sort(key=lambda r: r["grid_price"])
        return rows

    def save_state(self, entry: dict) -> int:
        """
        Upsert a grid level keyed by (symbol, group_id, grid_price).
        """
        now = self._now_str()
        item = {
            "symbol": entry["symbol"],
            "grid_key": self._grid_key(entry["group_id"], entry["grid_price"]),
            "grid_price": float(entry["grid_price"]),
            "use_status": entry.get("use_status", "N"),
            "group_id": entry["group_id"],
            "base_price": float(entry.get("base_price", 0.0) or 0.0),
            "spacing": float(entry.get("spacing", 0.0) or 0.0),
            "date": entry.get("date") or datetime.now().strftime("%Y-%m-%d"),
            "time": entry.get("time"),
            "create_date": entry.get("create_date") or now,
            "update_date": now,
        }
        self.table.put_item(Item=clean_item(item))
        return 1

    def _touch_items(self, items: List[Dict[str, Any]]) -> int:
        now = self._now_str()
        for it in items:
            self._update_fields({"symbol": it["symbol"], "grid_key": it["grid_key"]}, {"update_date": now})
        return len(items)

    def mark_filled(self, price: float) -> int:
        items = self._scan_all(FilterExpression=Attr("grid_price").eq(clean_item({"p": float(price)})["p"]))
        return self._touch_items(items)

    def mark_open(self, price: float) -> int:
        items = self._scan_all(FilterExpression=Attr("grid_price").eq(clean_item({"p": float(price)})["p"]))
        return self._touch_items(items)

    def cancel_all_open(self) -> int:
        items = self._scan_all(ProjectionExpression="symbol, grid_key")
        return self._touch_items(items)

    def delete_all_states(self) -> int:
        items = self._scan_all(ProjectionExpression="symbol, grid_key")
        return self._batch_delete(items)

    def deactivate_group(self, symbol: str, group_id: str, reason: str = "RECENTER") -> int:
        """
        Mark all rows of a grid group as inactive (use_status='N').
        `reason` is informational only.
        """
        items = self._query_all(
            KeyConditionExpression=Key("symbol").eq(symbol) & Key("grid_key").begins_with(f"{group_id}#"),
            ProjectionExpression="symbol, grid_key",
        )
        now = self._now_str()
        for it in items:
            self._update_fields({"symbol": it["symbol"], "grid_key": it["grid_key"]}, {"use_status": "N", "update_date": now})
        return len(items)
