"""SQLite store for spot trend-following (`trend_v1` / `trend_v2`) on Binance TH. Standard library only.

Tables: vault_snapshots, positions, signal_snapshots, orders_log, klines_1h, paper_state (schema 2). WAL journal, foreign keys on, UTC ISO-8601 timestamps
(`YYYY-MM-DDTHH:MM:SSZ`). Binance TH deducts the 0.10% taker fee from the base coin received on a buy, so a position keeps
`gross_qty_coin` (filled) and `net_qty_coin` (what the wallet really holds); exit orders use `sellable_qty` of the net quantity so
they never fail with "Insufficient Balance". `orders_log.client_order_id` is the primary key, so a retried or replayed order is an
upsert, not a duplicate. `transaction()` groups writes (one paper hour commits or rolls back as a whole). The store holds no
secrets and makes no network call.
"""
from __future__ import annotations

import math
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

SCHEMA_VERSION = 2                          # 2: klines_1h, paper_state, signal channel / ER columns (spec trend-v1-paper R3)
BASE_FEE_RATE = 0.001                       # Binance TH Crypto/USDT: 0.10% (VAT inclusive), taken from the received asset on a buy
MODES = ("PAPER", "LIVE")
STATUS_OPEN, STATUS_CLOSED = "LONG_TREND", "CLOSED"
FINAL_ORDER_STATUS = ("FILLED", "CANCELED", "REJECTED", "EXPIRED")

SCHEMA = """
CREATE TABLE IF NOT EXISTS vault_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    c_op_usdt REAL NOT NULL,
    w_cf_usdt REAL NOT NULL CHECK (w_cf_usdt >= 0),
    e_op_usdt REAL NOT NULL,
    e_total_usdt REAL NOT NULL,
    high_water_mark_usdt REAL NOT NULL CHECK (high_water_mark_usdt >= 0),
    i_op_ratio REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_vault_strategy_ts ON vault_snapshots (strategy_id, ts_utc, id);
CREATE TABLE IF NOT EXISTS positions (
    position_id INTEGER PRIMARY KEY AUTOINCREMENT,
    strategy_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('LONG_TREND', 'CLOSED')),
    entry_ts_utc TEXT NOT NULL,
    entry_price REAL NOT NULL CHECK (entry_price > 0),
    gross_qty_coin REAL NOT NULL CHECK (gross_qty_coin > 0),
    net_qty_coin REAL NOT NULL CHECK (net_qty_coin > 0 AND net_qty_coin <= gross_qty_coin),
    entry_cost_usdt REAL NOT NULL,
    r_unit_usdt REAL NOT NULL,
    atr_entry REAL NOT NULL,
    peak_price REAL NOT NULL,
    stop_price REAL NOT NULL,
    slot_weight REAL NOT NULL,
    exit_ts_utc TEXT,
    exit_price REAL,
    net_proceeds_usdt REAL,
    pi_net_usdt REAL,
    r_multiple REAL,
    swept_w_cf_usdt REAL,
    exit_reason TEXT
);
CREATE INDEX IF NOT EXISTS ix_positions_open ON positions (strategy_id, status, symbol);
CREATE TABLE IF NOT EXISTS signal_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    eval_ts_utc TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    close_price REAL NOT NULL,
    sma_filter REAL,
    momentum_score REAL,
    realized_vol_ann REAL,
    atr_14d REAL,
    rank INTEGER,
    eligible INTEGER NOT NULL CHECK (eligible IN (0, 1)),
    target_weight REAL,
    queued_action TEXT,
    channel_high REAL,
    channel_low REAL,
    efficiency_ratio REAL,
    UNIQUE (strategy_id, symbol, eval_ts_utc)
);
CREATE TABLE IF NOT EXISTS orders_log (
    client_order_id TEXT PRIMARY KEY,
    exchange_order_id TEXT,
    position_id INTEGER REFERENCES positions (position_id),
    ts_utc TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
    order_type TEXT NOT NULL CHECK (order_type IN ('MARKET', 'LIMIT', 'STOP_LOSS_LIMIT')),
    req_qty REAL NOT NULL,
    filled_qty REAL NOT NULL DEFAULT 0,
    avg_price REAL,
    fee_paid REAL NOT NULL DEFAULT 0,
    fee_asset TEXT,
    status TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('PAPER', 'LIVE'))
);
CREATE INDEX IF NOT EXISTS ix_orders_position ON orders_log (position_id);
CREATE TABLE IF NOT EXISTS klines_1h (
    symbol TEXT NOT NULL,
    open_ms INTEGER NOT NULL,
    open_time_utc TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume REAL NOT NULL,
    close_ms INTEGER NOT NULL,
    PRIMARY KEY (symbol, open_ms)
);
CREATE TABLE IF NOT EXISTS paper_state (
    strategy_id TEXT PRIMARY KEY,
    profile TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode = 'PAPER'),
    config_hash TEXT NOT NULL,
    config_json TEXT NOT NULL,
    capital_usdt REAL NOT NULL CHECK (capital_usdt > 0),
    symbols_json TEXT NOT NULL,
    filters_json TEXT NOT NULL,
    warmup_start_utc TEXT NOT NULL,
    start_ts_utc TEXT NOT NULL,
    last_ts_utc TEXT NOT NULL,
    n_bars INTEGER NOT NULL DEFAULT 0,
    state_json TEXT NOT NULL,
    created_utc TEXT NOT NULL,
    updated_utc TEXT NOT NULL
);
"""
SIGNAL_COLUMNS_V2 = ("channel_high", "channel_low", "efficiency_ratio")
PAPER_FIELDS = ("profile", "mode", "config_hash", "config_json", "capital_usdt", "symbols_json", "filters_json", "warmup_start_utc",
                "start_ts_utc", "last_ts_utc", "n_bars", "state_json")


def utc_iso(ts: Any) -> str:
    """UTC ISO-8601 with a `Z` suffix. Accepts datetime, pandas Timestamp or an ISO string; naive values are taken as UTC."""
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    elif hasattr(ts, "to_pydatetime"):
        ts = ts.to_pydatetime()
    if not isinstance(ts, datetime):
        raise TypeError(f"not a timestamp: {ts!r}")
    ts = ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def net_qty_after_buy(gross_qty: float, fee_rate: float = BASE_FEE_RATE) -> float:
    """Coin really received after the fee is taken from the base asset."""
    if gross_qty <= 0 or not 0 <= fee_rate < 1:
        raise ValueError("gross_qty must be > 0 and 0 <= fee_rate < 1")
    return gross_qty * (1.0 - fee_rate)


def sellable_qty(net_qty: float, step: float) -> float:
    """Largest multiple of the lot step not above the net quantity (tiny epsilon guards float noise like 0.0999999)."""
    if step <= 0:
        raise ValueError("step must be > 0")
    return math.floor(net_qty / step + 1e-9) * step


class TrendStore:
    def __init__(self, path: str = ":memory:"):
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self._tx_depth = 0
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")                 # stays 'memory' for :memory:
        self.conn.execute("PRAGMA busy_timeout = 5000")
        self.init_schema()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "TrendStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def init_schema(self) -> None:
        """Idempotent. Refuses a database written by a newer schema."""
        have = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if have > SCHEMA_VERSION:
            raise RuntimeError(f"database schema {have} is newer than this code ({SCHEMA_VERSION})")
        with self.conn:
            self.conn.executescript(SCHEMA)
            have_cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(signal_snapshots)").fetchall()}
            for col in SIGNAL_COLUMNS_V2:                               # in-place upgrade of a schema-1 file
                if col not in have_cols:
                    self.conn.execute(f"ALTER TABLE signal_snapshots ADD COLUMN {col} REAL")
            self.conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @contextmanager
    def transaction(self):
        """All writes inside commit together, or roll back together on an exception. Nested use joins the outer transaction."""
        if self._tx_depth:
            self._tx_depth += 1
            try:
                yield self.conn
            finally:
                self._tx_depth -= 1
            return
        self._tx_depth = 1
        try:
            if not self.conn.in_transaction:
                self.conn.execute("BEGIN")
            yield self.conn
            self.conn.commit()
        except BaseException:
            self.conn.rollback()
            raise
        finally:
            self._tx_depth = 0

    def tables(self) -> List[str]:
        rows = self.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall()
        return sorted(r["name"] for r in rows)

    # ---- vault snapshots --------------------------------------------------------------------------------------------
    def latest_hwm(self, strategy_id: str) -> float:
        r = self.conn.execute("SELECT MAX(high_water_mark_usdt) m FROM vault_snapshots WHERE strategy_id = ?", (strategy_id,)).fetchone()
        return float(r["m"]) if r["m"] is not None else 0.0

    def record_vault_snapshot(self, ts_utc: Any, strategy_id: str, c_op: float, w_cf: float, e_op: float, e_total: float,
                              i_op: float) -> Dict[str, Any]:
        """Append a snapshot. The high-water mark is max(previous mark, W_cf): it never falls, even if W_cf is later paid out."""
        hwm = max(self.latest_hwm(strategy_id), float(w_cf))
        with self.transaction():
            cur = self.conn.execute(
                "INSERT INTO vault_snapshots (ts_utc, strategy_id, c_op_usdt, w_cf_usdt, e_op_usdt, e_total_usdt, high_water_mark_usdt, i_op_ratio)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (utc_iso(ts_utc), strategy_id, c_op, w_cf, e_op, e_total, hwm, i_op))
        return {"id": cur.lastrowid, "high_water_mark_usdt": hwm}

    def latest_vault(self, strategy_id: str) -> Optional[Dict[str, Any]]:
        r = self.conn.execute("SELECT * FROM vault_snapshots WHERE strategy_id = ? ORDER BY ts_utc DESC, id DESC LIMIT 1", (strategy_id,)).fetchone()
        return dict(r) if r else None

    # ---- positions ---------------------------------------------------------------------------------------------------
    def open_position(self, strategy_id: str, symbol: str, entry_ts_utc: Any, entry_price: float, gross_qty_coin: float,
                      entry_cost_usdt: float, r_unit_usdt: float, atr_entry: float, stop_price: float, slot_weight: float,
                      net_qty_coin: Optional[float] = None, fee_rate: float = BASE_FEE_RATE, peak_price: Optional[float] = None) -> int:
        """`net_qty_coin` from the exchange fill if known, else gross x (1 - fee_rate). One open position per symbol and strategy."""
        net = net_qty_after_buy(gross_qty_coin, fee_rate) if net_qty_coin is None else float(net_qty_coin)
        dup = self.conn.execute("SELECT 1 FROM positions WHERE strategy_id = ? AND symbol = ? AND status = ?", (strategy_id, symbol, STATUS_OPEN)).fetchone()
        if dup:
            raise ValueError(f"{strategy_id} already has an open {symbol} position")
        with self.transaction():
            cur = self.conn.execute(
                "INSERT INTO positions (strategy_id, symbol, status, entry_ts_utc, entry_price, gross_qty_coin, net_qty_coin, entry_cost_usdt,"
                " r_unit_usdt, atr_entry, peak_price, stop_price, slot_weight) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (strategy_id, symbol, STATUS_OPEN, utc_iso(entry_ts_utc), entry_price, gross_qty_coin, net, entry_cost_usdt, r_unit_usdt,
                 atr_entry, entry_price if peak_price is None else peak_price, stop_price, slot_weight))
        return int(cur.lastrowid)

    def update_stop(self, position_id: int, stop_price: float, peak_price: float) -> None:
        """Chandelier ratchet: the stop and the peak only move up while the position is open."""
        r = self.conn.execute("SELECT stop_price, peak_price, status FROM positions WHERE position_id = ?", (position_id,)).fetchone()
        if r is None or r["status"] != STATUS_OPEN:
            raise ValueError(f"position {position_id} is not open")
        with self.transaction():
            self.conn.execute("UPDATE positions SET stop_price = ?, peak_price = ? WHERE position_id = ?",
                              (max(r["stop_price"], stop_price), max(r["peak_price"], peak_price), position_id))

    def close_position(self, position_id: int, exit_ts_utc: Any, exit_price: float, net_proceeds_usdt: float, pi_net_usdt: float,
                       r_multiple: float, swept_w_cf_usdt: float, exit_reason: str) -> None:
        r = self.conn.execute("SELECT status FROM positions WHERE position_id = ?", (position_id,)).fetchone()
        if r is None or r["status"] != STATUS_OPEN:
            raise ValueError(f"position {position_id} is not open")
        with self.transaction():
            self.conn.execute(
                "UPDATE positions SET status = ?, exit_ts_utc = ?, exit_price = ?, net_proceeds_usdt = ?, pi_net_usdt = ?, r_multiple = ?,"
                " swept_w_cf_usdt = ?, exit_reason = ? WHERE position_id = ?",
                (STATUS_CLOSED, utc_iso(exit_ts_utc), exit_price, net_proceeds_usdt, pi_net_usdt, r_multiple, swept_w_cf_usdt, exit_reason, position_id))

    def open_positions(self, strategy_id: str) -> List[Dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM positions WHERE strategy_id = ? AND status = ? ORDER BY position_id", (strategy_id, STATUS_OPEN)).fetchall()
        return [dict(r) for r in rows]

    def positions(self, strategy_id: str) -> List[Dict[str, Any]]:
        """All positions of a strategy, open and closed, in entry order."""
        rows = self.conn.execute("SELECT * FROM positions WHERE strategy_id = ? ORDER BY entry_ts_utc, position_id", (strategy_id,)).fetchall()
        return [dict(r) for r in rows]

    def vault_history(self, strategy_id: str) -> List[Dict[str, Any]]:
        """Every vault snapshot of a strategy in time order."""
        rows = self.conn.execute("SELECT * FROM vault_snapshots WHERE strategy_id = ? ORDER BY ts_utc, id", (strategy_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_position(self, position_id: int) -> Optional[Dict[str, Any]]:
        r = self.conn.execute("SELECT * FROM positions WHERE position_id = ?", (position_id,)).fetchone()
        return dict(r) if r else None

    # ---- signal snapshots --------------------------------------------------------------------------------------------
    def record_signal(self, eval_ts_utc: Any, strategy_id: str, symbol: str, close_price: float, eligible: bool, sma_filter: Optional[float] = None,
                      momentum_score: Optional[float] = None, realized_vol_ann: Optional[float] = None, atr_14d: Optional[float] = None,
                      rank: Optional[int] = None, target_weight: Optional[float] = None, queued_action: Optional[str] = None,
                      channel_high: Optional[float] = None, channel_low: Optional[float] = None, efficiency_ratio: Optional[float] = None) -> None:
        """One row per (strategy, symbol, evaluation time); a re-evaluation of the same bar replaces the row."""
        with self.transaction():
            self.conn.execute(
                "INSERT INTO signal_snapshots (eval_ts_utc, strategy_id, symbol, close_price, sma_filter, momentum_score, realized_vol_ann, atr_14d,"
                " rank, eligible, target_weight, queued_action, channel_high, channel_low, efficiency_ratio) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT (strategy_id, symbol, eval_ts_utc) DO UPDATE SET close_price = excluded.close_price, sma_filter = excluded.sma_filter,"
                " momentum_score = excluded.momentum_score, realized_vol_ann = excluded.realized_vol_ann, atr_14d = excluded.atr_14d,"
                " rank = excluded.rank, eligible = excluded.eligible, target_weight = excluded.target_weight, queued_action = excluded.queued_action,"
                " channel_high = excluded.channel_high, channel_low = excluded.channel_low, efficiency_ratio = excluded.efficiency_ratio",
                (utc_iso(eval_ts_utc), strategy_id, symbol, close_price, sma_filter, momentum_score, realized_vol_ann, atr_14d, rank,
                 1 if eligible else 0, target_weight, queued_action, channel_high, channel_low, efficiency_ratio))

    def signals(self, strategy_id: str, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        q, a = "SELECT * FROM signal_snapshots WHERE strategy_id = ?", [strategy_id]
        if symbol:
            q, a = q + " AND symbol = ?", a + [symbol]
        return [dict(r) for r in self.conn.execute(q + " ORDER BY eval_ts_utc, id", a).fetchall()]

    # ---- orders ------------------------------------------------------------------------------------------------------
    def upsert_order(self, client_order_id: str, ts_utc: Any, symbol: str, side: str, order_type: str, req_qty: float, status: str, mode: str,
                     exchange_order_id: Optional[str] = None, position_id: Optional[int] = None, filled_qty: float = 0.0,
                     avg_price: Optional[float] = None, fee_paid: float = 0.0, fee_asset: Optional[str] = None) -> None:
        """Idempotent by `client_order_id`. A repeat updates exchange id, fills, fee and status only; side, type, qty, symbol, time and mode
        of the first write stay. A final status (FILLED, CANCELED, REJECTED, EXPIRED) is never overwritten by a later non-final one."""
        with self.transaction():
            self.conn.execute(
                "INSERT INTO orders_log (client_order_id, exchange_order_id, position_id, ts_utc, symbol, side, order_type, req_qty, filled_qty, avg_price,"
                " fee_paid, fee_asset, status, mode) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT (client_order_id) DO UPDATE SET"
                " exchange_order_id = COALESCE(excluded.exchange_order_id, orders_log.exchange_order_id),"
                " position_id = COALESCE(excluded.position_id, orders_log.position_id),"
                " filled_qty = MAX(excluded.filled_qty, orders_log.filled_qty), avg_price = COALESCE(excluded.avg_price, orders_log.avg_price),"
                " fee_paid = MAX(excluded.fee_paid, orders_log.fee_paid), fee_asset = COALESCE(excluded.fee_asset, orders_log.fee_asset),"
                " status = CASE WHEN orders_log.status IN ('FILLED', 'CANCELED', 'REJECTED', 'EXPIRED') THEN orders_log.status ELSE excluded.status END",
                (client_order_id, exchange_order_id, position_id, utc_iso(ts_utc), symbol, side, order_type, req_qty, filled_qty, avg_price, fee_paid,
                 fee_asset, status, mode))

    def get_order(self, client_order_id: str) -> Optional[Dict[str, Any]]:
        r = self.conn.execute("SELECT * FROM orders_log WHERE client_order_id = ?", (client_order_id,)).fetchone()
        return dict(r) if r else None

    def pending_orders(self, mode: Optional[str] = None) -> List[Dict[str, Any]]:
        q = "SELECT * FROM orders_log WHERE status NOT IN ('FILLED', 'CANCELED', 'REJECTED', 'EXPIRED')"
        a: List[Any] = []
        if mode:
            q, a = q + " AND mode = ?", [mode]
        return [dict(r) for r in self.conn.execute(q + " ORDER BY ts_utc, client_order_id", a).fetchall()]

    # ---- public klines (paper mode) ----------------------------------------------------------------------------------
    def upsert_klines(self, symbol: str, rows) -> int:
        """Store closed 1h bars (objects with open_ms, open, high, low, close, volume, close_ms). A known bar is left as is
        (Binance does not revise a closed bar). Returns the number of new rows."""
        n = 0
        with self.transaction():
            for k in rows:
                cur = self.conn.execute(
                    "INSERT OR IGNORE INTO klines_1h (symbol, open_ms, open_time_utc, open, high, low, close, volume, close_ms)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (symbol, int(k.open_ms), utc_iso(datetime.fromtimestamp(k.open_ms / 1000, tz=timezone.utc)), k.open, k.high, k.low,
                     k.close, k.volume, int(k.close_ms)))
                n += cur.rowcount
        return n

    def klines(self, symbol: str) -> List[tuple]:
        """(open_ms, open, high, low, close, volume) sorted by open_ms."""
        rows = self.conn.execute("SELECT open_ms, open, high, low, close, volume FROM klines_1h WHERE symbol = ? ORDER BY open_ms",
                                 (symbol,)).fetchall()
        return [tuple(r) for r in rows]

    def last_kline_ms(self, symbol: str) -> Optional[int]:
        r = self.conn.execute("SELECT MAX(open_ms) m FROM klines_1h WHERE symbol = ?", (symbol,)).fetchone()
        return None if r["m"] is None else int(r["m"])

    def last_close(self, symbol: str, at_ms: Optional[int] = None) -> Optional[float]:
        """Close of the latest stored bar (with open_ms <= at_ms if given)."""
        q, a = "SELECT close FROM klines_1h WHERE symbol = ?", [symbol]
        if at_ms is not None:
            q, a = q + " AND open_ms <= ?", a + [int(at_ms)]
        r = self.conn.execute(q + " ORDER BY open_ms DESC LIMIT 1", a).fetchone()
        return None if r is None else float(r["close"])

    # ---- paper profile state -----------------------------------------------------------------------------------------
    def save_paper_state(self, strategy_id: str, **fields) -> None:
        """Insert or update the paper profile row. A new row needs every PAPER_FIELDS value; an update may pass a subset."""
        bad = set(fields) - set(PAPER_FIELDS)
        if bad:
            raise ValueError(f"unknown paper_state fields: {sorted(bad)}")
        for k in ("warmup_start_utc", "start_ts_utc", "last_ts_utc"):
            if k in fields:
                fields[k] = utc_iso(fields[k])
        now = utc_iso(datetime.now(timezone.utc))
        with self.transaction():
            if self.load_paper_state(strategy_id) is None:
                miss = [k for k in PAPER_FIELDS if k not in fields and k != "n_bars"]
                if miss:
                    raise ValueError(f"new paper_state row lacks {miss}")
                cols = ["strategy_id", *fields, "created_utc", "updated_utc"]
                self.conn.execute(f"INSERT INTO paper_state ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                                  (strategy_id, *fields.values(), now, now))
            else:
                sets = ", ".join(f"{k} = ?" for k in fields)
                self.conn.execute(f"UPDATE paper_state SET {sets}, updated_utc = ? WHERE strategy_id = ?", (*fields.values(), now, strategy_id))

    def load_paper_state(self, strategy_id: str) -> Optional[Dict[str, Any]]:
        r = self.conn.execute("SELECT * FROM paper_state WHERE strategy_id = ?", (strategy_id,)).fetchone()
        return dict(r) if r else None

    def paper_profiles(self) -> List[str]:
        return [r["strategy_id"] for r in self.conn.execute("SELECT strategy_id FROM paper_state ORDER BY strategy_id").fetchall()]

    # ---- restart -----------------------------------------------------------------------------------------------------
    def load_state(self, strategy_id: str) -> Dict[str, Any]:
        """Everything a restarted process needs: last vault snapshot, high-water mark, open positions, unfinished orders."""
        return {"vault": self.latest_vault(strategy_id), "high_water_mark_usdt": self.latest_hwm(strategy_id),
                "open_positions": self.open_positions(strategy_id), "pending_orders": self.pending_orders()}
