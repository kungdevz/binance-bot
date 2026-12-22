import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from grid_bot.database.base_database import BaseDynamoRepo


class StrategyState(BaseDynamoRepo):
    """
    Live strategy state (positions, hedge, pending recenter, budgets) so a restart does not lose them.

    Table <prefix>strategy_state
      PK symbol (S); attribute `state` holds the JSON snapshot from BaseGridStrategy._state_snapshot().
    """

    TABLE_SUFFIX = "strategy_state"

    def table_definition(self) -> Dict[str, Any]:
        return {
            "KeySchema": [{"AttributeName": "symbol", "KeyType": "HASH"}],
            "AttributeDefinitions": [{"AttributeName": "symbol", "AttributeType": "S"}],
        }

    def save(self, symbol: str, state: Dict[str, Any]) -> None:
        self.table.put_item(
            Item={
                "symbol": symbol,
                "state": json.dumps(state, separators=(",", ":"), default=str),
                "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )

    def load(self, symbol: str) -> Optional[Dict[str, Any]]:
        item = self.table.get_item(Key={"symbol": symbol}, ConsistentRead=True).get("Item")
        if not item or not item.get("state"):
            return None
        return json.loads(item["state"])

    def delete(self, symbol: str) -> None:
        self.table.delete_item(Key={"symbol": symbol})
