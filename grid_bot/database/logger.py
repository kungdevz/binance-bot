import os
import time
from datetime import datetime
from typing import Any, Dict

from grid_bot.database.base_database import BaseDynamoRepo


class Logger(BaseDynamoRepo):
    """
    Simple logger: prints to console in development, saves to DynamoDB otherwise.

    Table <prefix>logs
      PK log_date (S) = YYYY-MM-DD, SK log_id (S) = zero-padded time_ns
    """

    TABLE_SUFFIX = "logs"

    def __init__(self):
        self.env = os.getenv("ENVIRONMENT", "development")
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
        if self.env == "development":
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
