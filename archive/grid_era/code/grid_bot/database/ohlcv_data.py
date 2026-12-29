from typing import Any, Dict, List

import pandas as pd
from boto3.dynamodb.conditions import Key

from grid_bot.database.base_database import BaseDynamoRepo, clean_item, from_dynamo

OHLCV_COLS = ["symbol", "timestamp", "open", "high", "low", "close", "volume", "tr", "atr_14", "atr_28", "ema_14", "ema_28", "ema_50", "ema_100", "ema_200"]
FLOAT_COLS = [c for c in OHLCV_COLS if c not in ("symbol", "timestamp")]


class OhlcvData(BaseDynamoRepo):
    """
    Table <prefix>ohlcv_data
      PK symbol (S), SK timestamp (N, ms)
    """

    TABLE_SUFFIX = "ohlcv_data"

    def table_definition(self) -> Dict[str, Any]:
        return {
            "KeySchema": [
                {"AttributeName": "symbol", "KeyType": "HASH"},
                {"AttributeName": "timestamp", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "symbol", "AttributeType": "S"},
                {"AttributeName": "timestamp", "AttributeType": "N"},
            ],
        }

    @staticmethod
    def _to_row(item: Dict[str, Any]) -> Dict[str, Any]:
        row = from_dynamo(item)
        out: Dict[str, Any] = {"symbol": row.get("symbol"), "timestamp": int(row.get("timestamp", 0))}
        for c in FLOAT_COLS:
            v = row.get(c)
            out[c] = float(v) if v is not None else None
        return out

    def insert_ohlcv_data(self, *args, **kwargs) -> int:
        """
        Insert or upsert OHLCV row.
        Accepts either positional/keyword args matching columns or a single dict.
        """
        if args and isinstance(args[0], dict):
            data = {k: args[0].get(k) for k in OHLCV_COLS}
        else:
            data = dict(zip(OHLCV_COLS, args))
            data.update(kwargs)

        missing = [c for c in OHLCV_COLS if c not in data]
        if missing:
            raise ValueError(f"Missing ohlcv fields: {missing}")

        item = clean_item({c: data[c] for c in OHLCV_COLS})
        item["timestamp"] = int(data["timestamp"])
        self.table.put_item(Item=item)
        return 1

    def delete_ohlcv_data(self, symbol: str, timestamp: int) -> int:
        resp = self.table.delete_item(Key={"symbol": symbol, "timestamp": int(timestamp)}, ReturnValues="ALL_OLD")
        return 1 if resp.get("Attributes") else 0

    def delete_ohlcv_older_than(self, symbol: str, timestamp: int) -> int:
        items = self._query_all(
            KeyConditionExpression=Key("symbol").eq(symbol) & Key("timestamp").lt(int(timestamp)),
            ProjectionExpression="symbol, #ts",
            ExpressionAttributeNames={"#ts": "timestamp"},
        )
        return self._batch_delete(items)

    def delete_ohlcv_by_symbol(self, symbol: str) -> int:
        items = self._query_all(
            KeyConditionExpression=Key("symbol").eq(symbol),
            ProjectionExpression="symbol, #ts",
            ExpressionAttributeNames={"#ts": "timestamp"},
        )
        return self._batch_delete(items)

    def get_recent_ohlcv_by_timestamp(self, symbol: str, timestamp: int, limit: int = 100) -> List[Dict[str, Any]]:
        """Rows with timestamp <= given timestamp, newest first."""
        items = self._query_limit(
            int(limit),
            KeyConditionExpression=Key("symbol").eq(symbol) & Key("timestamp").lte(int(timestamp)),
            ScanIndexForward=False,
        )
        return [self._to_row(i) for i in items]

    def get_recent_ohlcv(self, symbol: str, limit: int) -> pd.DataFrame:
        """Latest `limit` rows for symbol, newest first (same order as the former MySQL query)."""
        items = self._query_limit(
            int(limit),
            KeyConditionExpression=Key("symbol").eq(symbol),
            ScanIndexForward=False,
        )
        rows = [self._to_row(i) for i in items]
        return pd.DataFrame(rows, columns=OHLCV_COLS)
