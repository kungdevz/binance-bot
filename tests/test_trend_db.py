"""SQLite trend store (`grid_bot/db/trend_store.py`): schema, idempotent orders, base-coin fee net quantity, W_cf high-water mark, restart."""
import sqlite3
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from grid_bot.db import TrendStore, net_qty_after_buy, sellable_qty, utc_iso

T0 = datetime(2026, 1, 5, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def db():
    s = TrendStore(":memory:")
    yield s
    s.close()


def open_btc(db, **kw):
    a = dict(strategy_id="trend_v1", symbol="BTCUSDT", entry_ts_utc=T0, entry_price=100_000.0, gross_qty_coin=0.01, entry_cost_usdt=1_000.0,
             r_unit_usdt=10.0, atr_entry=2_000.0, stop_price=94_000.0, slot_weight=0.25)
    a.update(kw)
    return db.open_position(**a)


def order(db, cid="c1", **kw):
    a = dict(client_order_id=cid, ts_utc=T0, symbol="BTCUSDT", side="BUY", order_type="MARKET", req_qty=0.01, status="NEW", mode="PAPER")
    a.update(kw)
    db.upsert_order(**a)


# ---- schema ------------------------------------------------------------------------------------------------------------
def test_schema_has_the_tables_and_columns(db):
    assert db.tables() == ["klines_1h", "orders_log", "paper_state", "positions", "signal_snapshots", "vault_snapshots"]   # schema 2
    cols = lambda t: [r["name"] for r in db.conn.execute(f"PRAGMA table_info({t})")]  # noqa: E731
    assert cols("vault_snapshots") == ["id", "ts_utc", "strategy_id", "c_op_usdt", "w_cf_usdt", "e_op_usdt", "e_total_usdt",
                                       "high_water_mark_usdt", "i_op_ratio"]
    assert cols("positions") == ["position_id", "strategy_id", "symbol", "status", "entry_ts_utc", "entry_price", "gross_qty_coin", "net_qty_coin",
                                 "entry_cost_usdt", "r_unit_usdt", "atr_entry", "peak_price", "stop_price", "slot_weight", "exit_ts_utc", "exit_price",
                                 "net_proceeds_usdt", "pi_net_usdt", "r_multiple", "swept_w_cf_usdt", "exit_reason"]
    assert cols("signal_snapshots") == ["id", "eval_ts_utc", "strategy_id", "symbol", "close_price", "sma_filter", "momentum_score",
                                        "realized_vol_ann", "atr_14d", "rank", "eligible", "target_weight", "queued_action",
                                        "channel_high", "channel_low", "efficiency_ratio"]
    assert cols("orders_log") == ["client_order_id", "exchange_order_id", "position_id", "ts_utc", "symbol", "side", "order_type", "req_qty",
                                  "filled_qty", "avg_price", "fee_paid", "fee_asset", "status", "mode"]


def test_pragmas_wal_foreign_keys_and_idempotent_init(tmp_path):
    p = str(tmp_path / "t.db")
    s = TrendStore(p)
    assert s.conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert s.conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    open_btc(s)
    s.init_schema()
    s.init_schema()
    assert len(s.open_positions("trend_v1")) == 1 and s.conn.execute("PRAGMA user_version").fetchone()[0] == 2
    s.close()


def test_newer_schema_is_refused(tmp_path):
    p = str(tmp_path / "t.db")
    TrendStore(p).close()
    c = sqlite3.connect(p)
    c.execute("PRAGMA user_version = 99")
    c.commit()
    c.close()
    with pytest.raises(RuntimeError, match="newer"):
        TrendStore(p)


def test_utc_iso_normalizes_every_input():
    assert utc_iso(T0) == "2026-01-05T00:00:00Z"
    assert utc_iso(datetime(2026, 1, 5, 7, 0, tzinfo=timezone(timedelta(hours=7)))) == "2026-01-05T00:00:00Z"    # ICT -> UTC
    assert utc_iso(datetime(2026, 1, 5, 0, 0)) == "2026-01-05T00:00:00Z"                                          # naive = UTC
    assert utc_iso(pd.Timestamp("2026-01-05 00:00")) == "2026-01-05T00:00:00Z"
    assert utc_iso("2026-01-05T00:00:00Z") == "2026-01-05T00:00:00Z"
    with pytest.raises(TypeError):
        utc_iso(12345)


# ---- orders: idempotent client_order_id ------------------------------------------------------------------------------------
def test_order_upsert_is_idempotent(db):
    order(db, "A1")
    order(db, "A1")
    order(db, "A1", exchange_order_id="X9", status="PARTIALLY_FILLED", filled_qty=0.004, avg_price=100_010.0, fee_paid=0.000004, fee_asset="BTC")
    n = db.conn.execute("SELECT COUNT(*) FROM orders_log").fetchone()[0]
    o = db.get_order("A1")
    assert n == 1 and o["exchange_order_id"] == "X9" and o["filled_qty"] == 0.004 and o["fee_asset"] == "BTC" and o["status"] == "PARTIALLY_FILLED"


def test_order_replay_keeps_first_write_fields_and_final_status(db):
    order(db, "A1", req_qty=0.01, side="BUY")
    order(db, "A1", exchange_order_id="X1", status="FILLED", filled_qty=0.01, avg_price=100_000.0, fee_paid=0.00001, fee_asset="BTC")
    order(db, "A1", side="SELL", req_qty=5.0, status="NEW", filled_qty=0.0, mode="LIVE", ts_utc=T0 + timedelta(days=1))     # stale replay
    o = db.get_order("A1")
    assert (o["side"], o["req_qty"], o["mode"], o["ts_utc"]) == ("BUY", 0.01, "PAPER", "2026-01-05T00:00:00Z")
    assert o["status"] == "FILLED" and o["filled_qty"] == 0.01 and o["fee_paid"] == 0.00001 and o["exchange_order_id"] == "X1"


def test_pending_orders_and_checks(db):
    order(db, "A1")
    order(db, "A2", status="FILLED", filled_qty=0.01)
    order(db, "A3", status="PARTIALLY_FILLED", mode="LIVE")
    assert [o["client_order_id"] for o in db.pending_orders()] == ["A1", "A3"]
    assert [o["client_order_id"] for o in db.pending_orders("LIVE")] == ["A3"]
    for bad in (dict(mode="TESTNET"), dict(side="HOLD"), dict(order_type="OCO")):
        with pytest.raises(sqlite3.IntegrityError):
            order(db, "B" + str(len(bad)) + list(bad)[0], **bad)


def test_order_with_unknown_position_violates_foreign_key(db):
    with pytest.raises(sqlite3.IntegrityError):
        order(db, "A1", position_id=999)
    pid = open_btc(db)
    order(db, "A1", position_id=pid)
    assert db.get_order("A1")["position_id"] == pid


# ---- positions: base-coin fee, net quantity -------------------------------------------------------------------------------
def test_net_qty_is_gross_less_fee_in_base_coin(db):
    assert net_qty_after_buy(0.01) == pytest.approx(0.00999)
    assert net_qty_after_buy(1.0, 0.0025) == pytest.approx(0.9975)               # /THB pair fee 0.25%
    with pytest.raises(ValueError):
        net_qty_after_buy(0.0)
    pid = open_btc(db)
    p = db.get_position(pid)
    assert p["gross_qty_coin"] == 0.01 and p["net_qty_coin"] == pytest.approx(0.00999) and p["status"] == "LONG_TREND"
    assert p["peak_price"] == 100_000.0 and p["entry_ts_utc"] == "2026-01-05T00:00:00Z"
    exact = open_btc(db, symbol="ETHUSDT", gross_qty_coin=1.0, net_qty_coin=0.9990001)                  # exchange fill wins over the formula
    assert db.get_position(exact)["net_qty_coin"] == 0.9990001


def test_exit_quantity_never_exceeds_the_wallet(db):
    pid = open_btc(db)
    net = db.get_position(pid)["net_qty_coin"]
    q = sellable_qty(net, 0.00001)
    assert q <= net and q == pytest.approx(0.00999) and net - q < 0.00001
    assert sellable_qty(0.099999999999, 0.001) == pytest.approx(0.1) or sellable_qty(0.099999999999, 0.001) <= 0.099999999999
    assert sellable_qty(0.0005, 0.001) == 0.0
    with pytest.raises(ValueError):
        sellable_qty(1.0, 0.0)
    gross_sell = db.get_position(pid)["gross_qty_coin"]
    assert gross_sell > net                                                        # selling the gross qty would be Insufficient Balance


def test_net_qty_cannot_exceed_gross_and_one_open_position_per_symbol(db):
    with pytest.raises(sqlite3.IntegrityError):
        open_btc(db, net_qty_coin=0.02)
    open_btc(db)
    with pytest.raises(ValueError, match="already has an open"):
        open_btc(db)
    open_btc(db, strategy_id="trend_v2")                                           # other strategy is separate


def test_stop_only_ratchets_up_and_close_records_the_exit(db):
    pid = open_btc(db)
    db.update_stop(pid, 96_000.0, 105_000.0)
    db.update_stop(pid, 90_000.0, 101_000.0)                                       # lower values are ignored
    p = db.get_position(pid)
    assert p["stop_price"] == 96_000.0 and p["peak_price"] == 105_000.0
    db.close_position(pid, T0 + timedelta(days=9), 110_000.0, 1_090.0, 90.0, 9.0, 45.0, "CHANDELIER")
    p = db.get_position(pid)
    assert (p["status"], p["exit_price"], p["net_proceeds_usdt"], p["pi_net_usdt"], p["r_multiple"], p["swept_w_cf_usdt"], p["exit_reason"]) == \
        ("CLOSED", 110_000.0, 1_090.0, 90.0, 9.0, 45.0, "CHANDELIER")
    assert p["exit_ts_utc"] == "2026-01-14T00:00:00Z" and db.open_positions("trend_v1") == []
    with pytest.raises(ValueError):
        db.close_position(pid, T0, 1.0, 1.0, 0.0, 0.0, 0.0, "X")
    with pytest.raises(ValueError):
        db.update_stop(pid, 1.0, 1.0)
    open_btc(db)                                                                   # symbol is free again after the close


# ---- vault snapshots: W_cf high-water mark -------------------------------------------------------------------------------
def snap(db, k, w, sid="trend_v1"):
    return db.record_vault_snapshot(T0 + timedelta(days=k), sid, 9_000.0, w, 9_500.0, 9_500.0 + w, 0.95)


def test_high_water_mark_is_monotonic(db):
    marks = [snap(db, 0, 0.0)["high_water_mark_usdt"], snap(db, 1, 100.0)["high_water_mark_usdt"], snap(db, 2, 250.0)["high_water_mark_usdt"],
             snap(db, 3, 120.0)["high_water_mark_usdt"], snap(db, 4, 300.0)["high_water_mark_usdt"]]       # W_cf paid out on day 3
    assert marks == [0.0, 100.0, 250.0, 250.0, 300.0]
    assert db.latest_hwm("trend_v1") == 300.0 and db.latest_vault("trend_v1")["w_cf_usdt"] == 300.0
    assert snap(db, 0, 50.0, "trend_v2")["high_water_mark_usdt"] == 50.0                 # per strategy
    with pytest.raises(sqlite3.IntegrityError):
        snap(db, 5, -1.0)


def test_latest_vault_orders_by_time_then_id(db):
    snap(db, 2, 20.0)
    snap(db, 1, 10.0)
    assert db.latest_vault("trend_v1")["w_cf_usdt"] == 20.0
    assert db.latest_vault("nope") is None and db.latest_hwm("nope") == 0.0


# ---- signals -----------------------------------------------------------------------------------------------------------
def test_signal_snapshot_upserts_per_bar(db):
    db.record_signal(T0, "trend_v1", "BTCUSDT", 100_000.0, True, sma_filter=90_000.0, momentum_score=0.4, atr_14d=2_000.0, rank=1,
                     target_weight=0.25, queued_action="ENTER")
    db.record_signal(T0, "trend_v1", "BTCUSDT", 100_000.0, False, queued_action=None)
    db.record_signal(T0, "trend_v1", "ETHUSDT", 3_000.0, False)
    rows = db.signals("trend_v1")
    assert len(rows) == 2 and db.signals("trend_v1", "BTCUSDT")[0]["eligible"] == 0 and rows[0]["queued_action"] is None


# ---- restart -----------------------------------------------------------------------------------------------------------
def test_state_reloads_after_restart(tmp_path):
    p = str(tmp_path / "bot.db")
    s = TrendStore(p)
    pid = open_btc(s)
    s.update_stop(pid, 97_000.0, 104_000.0)
    order(s, "BUY-1", position_id=pid, status="FILLED", filled_qty=0.01, avg_price=100_000.0, fee_paid=0.00001, fee_asset="BTC")
    order(s, "STOP-1", position_id=pid, side="SELL", order_type="STOP_LOSS_LIMIT", status="NEW", mode="LIVE")
    snap(s, 0, 40.0)
    snap(s, 1, 90.0)
    snap(s, 2, 60.0)
    s.close()
    r = TrendStore(p)                                                              # new process
    st = r.load_state("trend_v1")
    assert [x["position_id"] for x in st["open_positions"]] == [pid]
    pos = st["open_positions"][0]
    assert pos["stop_price"] == 97_000.0 and pos["peak_price"] == 104_000.0 and pos["net_qty_coin"] == pytest.approx(0.00999)
    assert [o["client_order_id"] for o in st["pending_orders"]] == ["STOP-1"]
    assert st["vault"]["w_cf_usdt"] == 60.0 and st["high_water_mark_usdt"] == 90.0
    order(r, "BUY-1", status="NEW")                                                # replay after restart: still one row, still FILLED
    assert r.get_order("BUY-1")["status"] == "FILLED" and r.conn.execute("SELECT COUNT(*) FROM orders_log").fetchone()[0] == 2
    assert snap(r, 3, 70.0)["high_water_mark_usdt"] == 90.0
    r.close()
