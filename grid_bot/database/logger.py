import os
import time
from datetime import datetime
from typing import Any, Dict

from grid_bot.database.base_database import BaseDynamoRepo


class Logger(BaseDynamoRepo):
    """
    Simple logger.
      LOG_SINK=stdout   → print (CloudWatch picks up stdout on ECS); no logs table is created
      LOG_SINK=dynamodb → write to the DynamoDB logs table
      unset             → stdout when ENVIRONMENT=development (default), else dynamodb (previous behavior)

    Table <prefix>logs
      PK log_date (S) = YYYY-MM-DD, SK log_id (S) = zero-padded time_ns
    """

    TABLE_SUFFIX = "logs"

    def __init__(self):
        self.env = os.getenv("ENVIRONMENT", "development")
        sink = (os.getenv("LOG_SINK") or "").strip().lower()
        if sink not in ("stdout", "dynamodb"):
            sink = "stdout" if self.env == "development" else "dynamodb"
        self.sink = sink
        if self.sink == "stdout":
            # no table needed; keep a TABLE_SUFFIX-less init so auto-create is skipped
            self.TABLE_SUFFIX = ""
        super().__init__()

    def table_definition(self) -> Dict[str, Any]:
        return {
            "KeySchema": [
                {"AttributeName": "log_date", "KeyType": "HASH"},
                {"AttributeName": "log_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "log_date", "AttributeType": "S"},
                {"AttributeName": "log_id", "AttributeType": "S"},
            ],
        }

    def log(self, message: str, level: str = "INFO", env: str = None):
        now = datetime.now()
        ts = now.strftime("%Y-%m-%d %H:%M:%S")
        if self.sink == "stdout":
            print(f"[{ts}] [{level}] {message}", flush=True)
        else:
            self.table.put_item(
                Item={
                    "log_date": now.strftime("%Y-%m-%d"),
                    "log_id": f"{time.time_ns():020d}",
                    "timestamp": ts,
                    "level": level,
                    "message": message,
                }
            )
