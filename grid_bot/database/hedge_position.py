import json
from typing import Any, Dict, List, Optional
from grid_bot.database.base_database import BaseMySQLRepo


class HedgePositionRepo(BaseMySQLRepo):
    def __init__(self) -> None:
        super().__init__()
        conn = self._get_conn()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS hedge_positions (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    env VARCHAR(16) NOT NULL,
                    symbol VARCHAR(32) NOT NULL,
                    side VARCHAR(8) NOT NULL,
                    entry_price DECIMAL(18,8) NOT NULL,
                    qty DECIMAL(18,8) NOT NULL,
                    leverage INT NOT NULL,
                    opened_at BIGINT NOT NULL,
                    closed_at BIGINT NULL,
                    grid_group_id VARCHAR(64) NULL,
                    status VARCHAR(16) NOT NULL,  -- OPEN / CLOSED

                    realized_pnl_usdt DECIMAL(18,8) NOT NULL DEFAULT 0,
                    fee_open_usdt     DECIMAL(18,8) NOT NULL DEFAULT 0,
                    fee_close_usdt    DECIMAL(18,8) NOT NULL DEFAULT 0,

                    open_order_id BIGINT NULL,
                    close_order_id BIGINT NULL,
                    open_order_row_id BIGINT NULL,
                    close_order_row_id BIGINT NULL,

                    meta TEXT NULL,

                    INDEX idx_env_symbol_status (env, symbol, status),
                    INDEX idx_env_symbol_opened (env, symbol, opened_at),
                    INDEX idx_group (env, grid_group_id, symbol, status)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )
            conn.commit()
        finally:
            cursor.close()
            conn.close()

    def create_position(self, data: Dict[str, Any]) -> int:
        conn = self._get_conn()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO hedge_positions (
                    env, symbol, side, entry_price, qty, leverage,
                    opened_at, grid_group_id, status,
                    realized_pnl_usdt, fee_open_usdt, fee_close_usdt,
                    open_order_id, open_order_row_id, meta
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s
                )
                """,
                (
                    data["env"],
                    data["symbol"],
                    data["side"],
                    data["entry_price"],
                    data["qty"],
                    data["leverage"],
                    data["opened_at"],
                    data["grid_group_id"],
                    data["status"],
                    data["realized_pnl_usdt"],
                    data["fee_open_usdt"],
                    data["fee_close_usdt"],
                    data["open_order_id"],
                    data["open_order_row_id"],
                    data.get("meta"),  # already a JSON string now
                ),
            )
            conn.commit()
            return cursor.lastrowid
        finally:
            cursor.close()
            conn.close()

    def close_position(self, position_id: int, data: Dict[str, Any]) -> None:
        """
        expected keys:
        closed_at, status, realized_pnl_usdt, fee_close_usdt,
        close_order_id, close_order_row_id, meta(optional merge)
        """
        conn = self._get_conn()
        cursor = conn.cursor()
        try:
            # ถ้าจะ merge meta เก่า/ใหม่ ให้ดึงก่อนแล้ว json_merge เอง (optional)
            cursor.execute(
                """
                UPDATE hedge_positions
                SET
                    closed_at = %(closed_at)s,
                    status = %(status)s,
                    realized_pnl_usdt = %(realized_pnl_usdt)s,
                    fee_close_usdt = %(fee_close_usdt)s,
                    close_order_id = %(close_order_id)s,
                    close_order_row_id = %(close_order_row_id)s
                WHERE id = %(id)s
                """,
                {
                    "id": position_id,
                    **data,
                },
            )
            conn.commit()
        finally:
            cursor.close()
            conn.close()

    def get_last_open(self, env: str, symbol: str) -> Optional[Dict[str, Any]]:
        conn = self._get_conn()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT *
                FROM hedge_positions
                WHERE env = %s AND symbol = %s AND status = 'OPEN'
                ORDER BY opened_at DESC
                LIMIT 1
                """,
                (env, symbol),
            )
            row = cursor.fetchone()
            return row
        finally:
            cursor.close()
            conn.close()
