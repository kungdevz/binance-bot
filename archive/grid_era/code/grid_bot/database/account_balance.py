import itertools
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional

from boto3.dynamodb.conditions import Attr, Key

from grid_bot.database.base_database import BaseDynamoRepo, clean_item, from_dynamo

BALANCE_COLS = [
    "account_type",
    "symbol",
    "side",
    "record_date",
    "record_time",
    "start_balance_usdt",
    "net_flow_usdt",
    "realized_pnl_usdt",
    "unrealized_pnl_usdt",
    "fees_usdt",
    "end_balance_usdt",
    "notes",
]
DECIMAL_COLS = ["start_balance_usdt", "net_flow_usdt", "realized_pnl_usdt", "unrealized_pnl_usdt", "fees_usdt", "end_balance_usdt"]


class AccountBalance(BaseDynamoRepo):
    """
    Handles persistence of account balance snapshots.

    Table <prefix>account_balance
      PK account_key (S) = "<ACCOUNT_TYPE>#<symbol>"
      SK record_id   (S) = zero-padded time_ns + sequence (monotonic, replaces AUTO_INCREMENT id)
    """

    TABLE_SUFFIX = "account_balance"

    _seq = itertools.count()
    _seq_lock = threading.Lock()

    def table_definition(self) -> Dict[str, Any]:
        return {
            "KeySchema": [
                {"AttributeName": "account_key", "KeyType": "HASH"},
                {"AttributeName": "record_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "account_key", "AttributeType": "S"},
                {"AttributeName": "record_id", "AttributeType": "S"},
            ],
        }

    @staticmethod
    def _account_key(account_type: Optional[str], symbol: Optional[str]) -> str:
        return f"{(account_type or '').upper()}#{symbol or ''}"

    @classmethod
    def _next_record_id(cls) -> str:
        with cls._seq_lock:
            seq = next(cls._seq) % 1_000_000
            return f"{time.time_ns():020d}{seq:06d}"

    @staticmethod
    def _to_row(item: Dict[str, Any]) -> Dict[str, Any]:
        row = from_dynamo(item)
        for c in DECIMAL_COLS:
            if row.get(c) is not None:
                row[c] = float(row[c])
        row["id"] = row.get("record_id")
        return row

    def insert_balance_with_type(self, account_type: str, symbol: str, side: str, balance_usdt: float, available_usdt: float, notes: str = "") -> str:
        """
        Convenience helper to insert a snapshot tagged by account_type (SPOT/FUTURES/COMBINED).
        - start_balance_usdt: total balance
        - end_balance_usdt: available balance
        """
        dt = datetime.now()
        data = {
            "account_type": account_type.upper(),
            "symbol": symbol,
            "side": side.upper(),
            "record_date": dt.strftime("%Y-%m-%d"),
            "record_time": dt.strftime("%H:%M:%S"),
            "start_balance_usdt": balance_usdt,
            "net_flow_usdt": 0.0,
            "realized_pnl_usdt": 0.0,
            "unrealized_pnl_usdt": 0.0,
            "fees_usdt": 0.0,
            "end_balance_usdt": available_usdt,
            "notes": notes,
        }
        return self.insert_balance(data)

    def insert_balance(self, data: Dict[str, Any]) -> str:
        """
        Insert a new account balance snapshot. Returns the record id.
        """
        item: Dict[str, Any] = {c: data.get(c) for c in BALANCE_COLS}
        for c in DECIMAL_COLS:
            v = item.get(c)
            item[c] = float(v) if v is not None else 0.0
        if item.get("account_type"):
            item["account_type"] = str(item["account_type"]).upper()
        item["account_key"] = self._account_key(item.get("account_type"), item.get("symbol"))
        item["record_id"] = self._next_record_id()

        self.table.put_item(Item=clean_item(item))
        return item["record_id"]

    def delete_balance(self, record_id: str) -> None:
        """
        Deletes an account balance record by its id.
        """
        items = self._scan_all(FilterExpression=Attr("record_id").eq(str(record_id)), ProjectionExpression="account_key, record_id")
        self._batch_delete(items)

    def delete_balances_older_than(self, cutoff_date: str) -> None:
        """
        Deletes account balance records older than the specified date.
        :param cutoff_date: Date in 'YYYY-MM-DD' format
        """
        items = self._scan_all(FilterExpression=Attr("record_date").lt(cutoff_date), ProjectionExpression="account_key, record_id")
        self._batch_delete(items)

    def delete_all_balances(self) -> None:
        """
        Deletes all account balance records.
        """
        items = self._scan_all(ProjectionExpression="account_key, record_id")
        self._batch_delete(items)

    def get_latest_balance_by_type(self, account_type: str, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Fetch latest balance row for account_type + symbol.
        """
        resp = self.table.query(
            KeyConditionExpression=Key("account_key").eq(self._account_key(account_type, symbol)),
            ScanIndexForward=False,
            Limit=1,
            ConsistentRead=True,
        )
        items = resp.get("Items", [])
        return self._to_row(items[0]) if items else None
