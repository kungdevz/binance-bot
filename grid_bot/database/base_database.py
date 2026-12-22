# grid_bot/database/base_database.py
"""
DynamoDB base repository.

Configuration (env / .env):
    AWS_REGION / AWS_DEFAULT_REGION  region for DynamoDB (default: ap-southeast-1)
    DYNAMODB_ENDPOINT_URL            custom endpoint, e.g. http://localhost:8000 for DynamoDB Local
    DYNAMODB_TABLE_PREFIX            prefix for every table name (default: "gridbot_"),
                                     use different prefixes to isolate backtest / live runs
    DYNAMODB_AUTO_CREATE             "true" (default) creates missing tables on start-up,
                                     set "false" when tables are managed by IaC
"""
import math
import os
import threading
import time
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from dotenv import load_dotenv

import grid_bot.utils.util as util

load_dotenv()  # reads .env file from current or parent dir


def to_dynamo(value: Any) -> Any:
    """Convert python values into DynamoDB-compatible values (float -> Decimal, NaN/inf -> None)."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return Decimal(str(value))
    if isinstance(value, int):
        return value
    if isinstance(value, Decimal):
        return value
    if isinstance(value, dict):
        return {k: to_dynamo(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_dynamo(v) for v in value]
    # numpy scalars and other number-likes
    if hasattr(value, "item") and callable(value.item):
        try:
            return to_dynamo(value.item())
        except Exception:
            pass
    return value


def from_dynamo(value: Any) -> Any:
    """
    Convert DynamoDB values back to python (Decimal -> int when integral, else float).
    DynamoDB normalizes numbers (100.0 is returned as 100), so repos cast known float
    columns explicitly where the type matters.
    """
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [from_dynamo(v) for v in value]
    return value


def clean_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """Convert to DynamoDB types and drop None values (DynamoDB does not store nulls in key/index attributes)."""
    out = {}
    for k, v in item.items():
        dv = to_dynamo(v)
        if dv is None:
            continue
        out[k] = dv
    return out


class BaseDynamoRepo:
    """
    Base class providing a shared boto3 DynamoDB resource and table helpers.
    Subclasses define TABLE_SUFFIX and table_definition().
    """

    TABLE_SUFFIX: str = ""

    _resource = None
    _resource_lock = threading.Lock()
    _ensured_tables: set = set()

    def __init__(self, **db_kwargs):
        self.region = db_kwargs.get("region") or os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "ap-southeast-1"
        self.endpoint_url = db_kwargs.get("endpoint_url", os.getenv("DYNAMODB_ENDPOINT_URL") or None)
        self.table_prefix = db_kwargs.get("table_prefix", os.getenv("DYNAMODB_TABLE_PREFIX", "gridbot_"))
        self.auto_create = str(db_kwargs.get("auto_create", os.getenv("DYNAMODB_AUTO_CREATE", "true"))).lower() in ("1", "true", "yes")
        self.util = util.Util()

        with BaseDynamoRepo._resource_lock:
            if BaseDynamoRepo._resource is None:
                kwargs = {"region_name": self.region}
                if self.endpoint_url:
                    kwargs["endpoint_url"] = self.endpoint_url
                BaseDynamoRepo._resource = boto3.resource("dynamodb", **kwargs)

        self.dynamodb = BaseDynamoRepo._resource
        self.table_name = f"{self.table_prefix}{self.TABLE_SUFFIX}"
        self.table = self.dynamodb.Table(self.table_name)

        if self.TABLE_SUFFIX and self.auto_create:
            self._ensure_table()

    # ------------------------------------------------------------------
    # table management
    # ------------------------------------------------------------------
    def table_definition(self) -> Dict[str, Any]:
        """Return CreateTable kwargs (without TableName / BillingMode)."""
        raise NotImplementedError

    def _ensure_table(self) -> None:
        if self.table_name in BaseDynamoRepo._ensured_tables:
            return
        client = self.dynamodb.meta.client
        try:
            client.describe_table(TableName=self.table_name)
        except ClientError as e:
            if e.response["Error"]["Code"] != "ResourceNotFoundException":
                raise
            definition = self.table_definition()
            try:
                client.create_table(TableName=self.table_name, BillingMode="PAY_PER_REQUEST", **definition)
            except ClientError as ce:
                if ce.response["Error"]["Code"] != "ResourceInUseException":
                    raise
            client.get_waiter("table_exists").wait(TableName=self.table_name)
        BaseDynamoRepo._ensured_tables.add(self.table_name)

    def drop_table(self) -> None:
        """Delete the table. Use with caution."""
        try:
            self.table.delete()
            self.dynamodb.meta.client.get_waiter("table_not_exists").wait(TableName=self.table_name)
        except ClientError as e:
            if e.response["Error"]["Code"] != "ResourceNotFoundException":
                raise
        BaseDynamoRepo._ensured_tables.discard(self.table_name)

    # ------------------------------------------------------------------
    # query helpers
    # ------------------------------------------------------------------
    def _query_all(self, **kwargs) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        while True:
            resp = self.table.query(**kwargs)
            items.extend(resp.get("Items", []))
            lek = resp.get("LastEvaluatedKey")
            if not lek:
                return items
            kwargs["ExclusiveStartKey"] = lek

    def _query_limit(self, limit: int, **kwargs) -> List[Dict[str, Any]]:
        """Query until `limit` items are collected (works with FilterExpression)."""
        items: List[Dict[str, Any]] = []
        if limit <= 0:
            return items
        while len(items) < limit:
            resp = self.table.query(Limit=limit, **kwargs)
            items.extend(resp.get("Items", []))
            lek = resp.get("LastEvaluatedKey")
            if not lek:
                break
            kwargs["ExclusiveStartKey"] = lek
        return items[:limit]

    def _scan_all(self, **kwargs) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        while True:
            resp = self.table.scan(**kwargs)
            items.extend(resp.get("Items", []))
            lek = resp.get("LastEvaluatedKey")
            if not lek:
                return items
            kwargs["ExclusiveStartKey"] = lek

    def delete_all_items(self) -> int:
        """Delete every item in the table (keeps the table). Use with caution."""
        keys = self._key_names()
        names = {f"#k{i}": k for i, k in enumerate(keys)}
        items = self._scan_all(ProjectionExpression=", ".join(names.keys()), ExpressionAttributeNames=names)
        return self._batch_delete(items)

    def _key_names(self) -> List[str]:
        return [k["AttributeName"] for k in self.table_definition()["KeySchema"]]

    def _batch_delete(self, items: Iterable[Dict[str, Any]]) -> int:
        keys = self._key_names()
        count = 0
        with self.table.batch_writer() as batch:
            for it in items:
                batch.delete_item(Key={k: it[k] for k in keys})
                count += 1
        return count

    def _update_fields(self, key: Dict[str, Any], updates: Dict[str, Any]) -> None:
        if not updates:
            return
        sets, removes = [], []
        names: Dict[str, str] = {}
        values: Dict[str, Any] = {}
        for i, (k, v) in enumerate(updates.items()):
            names[f"#f{i}"] = k
            dv = to_dynamo(v)
            if dv is None:
                removes.append(f"#f{i}")
            else:
                values[f":v{i}"] = dv
                sets.append(f"#f{i} = :v{i}")
        expr = []
        if sets:
            expr.append("SET " + ", ".join(sets))
        if removes:
            expr.append("REMOVE " + ", ".join(removes))
        kwargs: Dict[str, Any] = {"Key": key, "UpdateExpression": " ".join(expr), "ExpressionAttributeNames": names}
        if values:
            kwargs["ExpressionAttributeValues"] = values
        self.table.update_item(**kwargs)

    @staticmethod
    def _now_ms() -> int:
        return int(time.time() * 1000)


__all__ = ["BaseDynamoRepo", "Key", "to_dynamo", "from_dynamo", "clean_item"]
