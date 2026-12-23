"""
Regression tests for Phase 2 (live readiness, design §3, L1–L11, D4, D10, D11).
Fakes only: no exchange, no network, no DB.
"""
import asyncio
import json
import os
import unittest
from unittest import mock

from grid_bot.datas.position import Position
from grid_bot.exchange import ExchangeSync, resolve_binance_env
from grid_bot.live_runner import KlineHandler, backfill, run_live, timeframe_ms
from grid_bot.live_strategy import LiveGridStrategy
from grid_bot.utils.util import Util
from tests.fakes import FakeLogger, FakeStrategy

H = 3600 * 1000


# ----------------------------------------------------------------------
# fakes
# ----------------------------------------------------------------------
def ccxt_order(side, filled, average, symbol="BNB/USDT", fee=None, fills=None, status="closed"):
    info = {
        "symbol": symbol.replace("/", ""),
        "orderId": 123,
        "orderListId": -1,
        "clientOrderId": "x1",
        "transactTime": 1_700_000_000_000,
        "price": "0.00000000",  # MARKET order
        "origQty": f"{filled:.8f}",
        "executedQty": f"{filled:.8f}",
        "cummulativeQuoteQty": f"{filled * average:.8f}",
        "status": "FILLED" if status == "closed" else "NEW",
        "timeInForce": "GTC",
        "type": "MARKET",
        "side": side.upper(),
        "workingTime": 1_700_000_000_000,
        "selfTradePreventionMode": "EXPIRE_MAKER",
        "fills": fills or [],
    }
    return {"info": info, "id": "123", "symbol": symbol, "side": side, "filled": filled, "average": average, "cost": filled * average, "status": status, "fees": [fee] if fee else []}


class FakeExchange:
    binance_env = "testnet"
    symbol_futures = "BNB/USDT:USDT"

    def __init__(self):
        self.calls = []
        self.spot_balance = {"USDT": {"total": 10_000.0, "free": 10_000.0}, "BNB": {"total": 0.0}}
        self.futures_balance = {"info": {"totalWalletBalance": 5_000.0, "availableBalance": 5_000.0}}
        self.short = (0.0, 0.0)
        self.buy_fill = None  # (filled_qty, avg, fee)
        self.sell_fill = None
        self.sell_raises = False
        self.close_ok = True
        self.balance_calls = 0

    def market_buy_cost(self, symbol, cost):
        self.calls.append(("buy", cost))
        if self.buy_fill is None:
            return None
        q, avg, fee = self.buy_fill
        return ccxt_order("buy", q, avg, fee=fee)

    def market_sell(self, symbol, qty):
        self.calls.append(("sell", qty))
        if self.sell_raises:
            raise RuntimeError("exchange down")
        q, avg = self.sell_fill if self.sell_fill else (qty, 100.0)
        return ccxt_order("sell", q, avg)

    def futures_market_short(self, symbol, qty, leverage=2):
        self.calls.append(("short", qty))
        return {"filled": qty * 0.99, "average": 101.0, "info": {}}

    def futures_market_close_short(self, symbol, qty):
        self.calls.append(("close", qty))
        if not self.close_ok:
            raise RuntimeError("reject")
        return {"filled": qty, "average": 95.0, "info": {}}

    def fetch_futures_short(self, symbol=None):
        return self.short

    def fetch_spot_balance(self):
        self.balance_calls += 1
        return self.spot_balance

    def fetch_futures_balance(self):
        return self.futures_balance

    def base_asset(self, symbol=None):
        return "BNB"

    def spot_min_notional(self, symbol=None):
        return 5.0


class FakeStateRepo:
    def __init__(self, state=None):
        self.state = state
        self.saves = 0

    def save(self, symbol, state):
        self.saves += 1
        self.state = json.loads(json.dumps(state))

    def load(self, symbol):
        return self.state


def make_live(exchange=None, state_repo=None) -> LiveGridStrategy:
    live = object.__new__(LiveGridStrategy)
    live.__dict__.update(FakeStrategy(mode="live").__dict__)
    live.symbol = "BNB/USDT"
    live.symbol_future = "BNB/USDT"
    live.order_size_usdt = 0.0
    live._exchange_spot_free = None
    live._exchange_futures_free = None
    live._balances_dirty = True
    live._current_bar_ts = None
    live.exchange = exchange or FakeExchange()
    live.symbol_future_exchange = live.exchange.symbol_futures
    live.state_repo = state_repo or FakeStateRepo()
    return live


def pos(entry, qty=1.0, grid=None, group="G1"):
    return Position(symbol="BNB/USDT", side="LONG", entry_price=entry, qty=qty, grid_price=grid if grid is not None else entry, target_price=entry + 5, opened_at=0, group_id=group)


# ----------------------------------------------------------------------
class TestOrderParsing(unittest.TestCase):
    def test_l1_binance_market_response_without_optional_keys(self):
        # real create-order FULL response: no stopPrice/icebergQty/time/updateTime, price "0" for MARKET
        resp = ccxt_order("buy", 0.5, 600.0, fills=[{"price": "600", "qty": "0.5", "commission": "0.0005", "commissionAsset": "BNB"}])
        resp["fees"] = []
        data = Util()._build_spot_order_data(resp, "G1")
        self.assertEqual(data["binance_time"], 1_700_000_000_000)
        self.assertAlmostEqual(float(data["price"]), 600.0)  # average from quote / executed
        self.assertAlmostEqual(data["fee_base"], 0.0005)
        self.assertEqual(data["stop_price"], "0.00000000")

    def test_l1_ccxt_unified_only(self):
        data = Util()._build_spot_order_data({"id": "9", "symbol": "BNB/USDT", "side": "sell", "filled": 2.0, "cost": 1200.0, "status": "closed", "timestamp": 5}, "G1")
        self.assertEqual(data["order_id"], "9")
        self.assertEqual(data["status"], "FILLED")
        self.assertAlmostEqual(float(data["price"]), 600.0)
        self.assertEqual(data["binance_time"], 5)


class TestLiveFills(unittest.TestCase):
    def test_d10_buy_position_from_fill_net_of_base_fee(self):
        ex = FakeExchange()
        ex.buy_fill = (0.5, 602.0, {"currency": "BNB", "cost": 0.0005})
        live = make_live(ex)
        live.available_capital = 1000.0
        live.grid_prices, live.grid_filled = [600.0], {600.0: False}
        live._process_buy_grid(timestamp_ms=1, price=599.0)
        self.assertEqual(len(live.positions), 1)
        p = live.positions[0]
        self.assertAlmostEqual(p.entry_price, 602.0)
        self.assertAlmostEqual(p.qty, 0.4995)
        self.assertAlmostEqual(live.available_capital, 1000.0 - 0.5 * 602.0)
        self.assertTrue(live.grid_filled[600.0])

    def test_l2_buy_not_filled_keeps_level_open(self):
        ex = FakeExchange()  # buy_fill None → below min notional / nothing sent
        live = make_live(ex)
        live.available_capital = 1000.0
        live.grid_prices, live.grid_filled = [600.0], {600.0: False}
        live._process_buy_grid(timestamp_ms=1, price=599.0)
        self.assertEqual(live.positions, [])
        self.assertFalse(live.grid_filled[600.0])
        self.assertAlmostEqual(live.available_capital, 1000.0)

    def test_l2_sell_failure_keeps_position(self):
        ex = FakeExchange()
        ex.sell_raises = True
        live = make_live(ex)
        live.positions = [pos(90.0)]
        live._process_sell_grid(timestamp_ms=1, price=100.0)
        self.assertEqual(len(live.positions), 1)

    def test_l2_partial_sell_keeps_remainder(self):
        ex = FakeExchange()
        ex.sell_fill = (0.4, 100.0)
        live = make_live(ex)
        live.available_capital = 0.0
        live.positions = [pos(90.0, qty=1.0)]
        live.grid_filled = {90.0: True}
        live._process_sell_grid(timestamp_ms=1, price=100.0)
        self.assertEqual(len(live.positions), 1)
        self.assertAlmostEqual(live.positions[0].qty, 0.6)
        self.assertTrue(live.grid_filled[90.0])
        self.assertAlmostEqual(live.available_capital, 40.0)
        self.assertAlmostEqual(live.realized_grid_profit, 4.0)

    def test_dust_remainder_dropped(self):
        ex = FakeExchange()
        ex.sell_fill = (0.99, 100.0)  # remainder 0.01 * 100 = 1 USDT < min notional 5
        live = make_live(ex)
        live.positions = [pos(90.0, qty=1.0)]
        live.grid_filled = {90.0: True}
        live._process_sell_grid(timestamp_ms=1, price=100.0)
        self.assertEqual(live.positions, [])
        self.assertFalse(live.grid_filled[90.0])

    def test_l11_emergency_cut_keeps_position_when_sell_fails(self):
        ex = FakeExchange()
        ex.sell_raises = True
        live = make_live(ex)
        live.positions = [pos(100.0, qty=1.0)]
        live._emergency_partial_cut(timestamp_ms=1, price=60.0)
        self.assertAlmostEqual(sum(p.qty for p in live.positions), 1.0)

    def test_l8_hedge_uses_fill_and_close_failure_keeps_hedge(self):
        ex = FakeExchange()
        live = make_live(ex)
        live.positions = [pos(110.0)]
        live._ensure_hedge_ratio(timestamp_ms=1, target_ratio=0.5, price=100.0, net_spot_qty=1.0, reason="T")
        self.assertAlmostEqual(live.hedge_position["qty"], 0.495)
        self.assertAlmostEqual(live.hedge_position["entry"], 101.0)

        ex.close_ok = False
        live._close_hedge(timestamp_ms=2, price=95.0, reason="TP")
        self.assertIsNotNone(live.hedge_position)  # untracked short avoided

        ex.close_ok = True
        margin_before = live.futures_available_margin
        live._close_hedge(timestamp_ms=3, price=94.0, reason="TP")
        self.assertIsNone(live.hedge_position)
        locked = 0.495 * 101.0 / 2
        self.assertAlmostEqual(live.futures_available_margin, margin_before + locked + (101.0 - 95.0) * 0.495)


class TestCapitalAndBalances(unittest.TestCase):
    def test_d4_order_size_cap(self):
        strat = FakeStrategy()
        strat.available_capital = 10_000.0
        strat.order_size_usdt = 0.0
        self.assertAlmostEqual(strat._compute_dynamic_order_size(3), 3000.0)
        strat.order_size_usdt = 50.0
        self.assertAlmostEqual(strat._compute_dynamic_order_size(3), 50.0)

    def test_l6_spendable_clamped_to_exchange_free(self):
        live = make_live()
        live.available_capital = 400.0
        live._exchange_spot_free = 250.0
        self.assertAlmostEqual(live._spendable_spot(), 250.0)
        live._exchange_spot_free = 10_000.0
        self.assertAlmostEqual(live._spendable_spot(), 400.0)  # budget, not the whole wallet

    def test_l7_refresh_once_per_bar_unless_dirty(self):
        ex = FakeExchange()
        live = make_live(ex)
        live._current_bar_ts = 1000
        live._io_refresh_balances()
        live._io_refresh_balances()
        self.assertEqual(ex.balance_calls, 1)
        live._balances_dirty = True
        live._io_refresh_balances()
        self.assertEqual(ex.balance_calls, 2)
        live._current_bar_ts = 2000
        live._io_refresh_balances()
        self.assertEqual(ex.balance_calls, 3)
        self.assertEqual(live._exchange_spot_free, 10_000.0)

    def test_live_requires_initial_capital(self):
        with self.assertRaises(ValueError):
            LiveGridStrategy(symbol_spot="BNB/USDT", symbol_future="BNB/USDT", initial_capital=0, grid_levels=5, atr_multiplier=1.0, order_size_usdt=10, reserve_ratio=0.3, exchange=FakeExchange(), state_repo=FakeStateRepo())


class TestStatePersistence(unittest.TestCase):
    def test_l4_round_trip_and_grid_filled_from_positions(self):
        repo = FakeStateRepo()
        live = make_live(state_repo=repo)
        live.positions = [pos(95.0, grid=95.0, group="G7")]
        live.hedge_position = {"qty": 0.2, "entry": 99.0, "timestamp": 1, "order_ids": [{"order_id": 5, "qty": 0.2, "entry": 99.0}], "order_id": 5}
        live.available_capital, live.realized_grid_profit, live.grid_group_id = 321.0, 7.5, "G7"
        live._persist_state()

        ex = FakeExchange()
        ex.spot_balance["BNB"]["total"] = 1.0
        ex.short = (0.2, 99.0)
        restored = make_live(ex, repo)
        restored.load_and_reconcile_state()
        self.assertEqual(len(restored.positions), 1)
        self.assertAlmostEqual(restored.available_capital, 321.0)
        self.assertAlmostEqual(restored.realized_grid_profit, 7.5)
        self.assertEqual(restored.hedge_position["order_ids"][0]["order_id"], 5)

        # grid reload marks the held level as filled
        restored.grid_prices = []
        restored.grid_db.save_state({"symbol": "BNB/USDT", "grid_price": 95.0, "use_status": "Y", "group_id": "G7"})
        restored.grid_db.save_state({"symbol": "BNB/USDT", "grid_price": 90.0, "use_status": "Y", "group_id": "G7"})
        rows = restored.grid_db.load_state_with_use_flgs("BNB/USDT", "Y")
        held = {float(p.grid_price) for p in restored.positions if p.group_id == rows[0]["group_id"]}
        self.assertEqual({float(r["grid_price"]): float(r["grid_price"]) in held for r in rows}, {95.0: True, 90.0: False})

    def test_on_bar_persists_state(self):
        repo = FakeStateRepo()
        live = make_live(state_repo=repo)
        live.on_bar(1_700_000_000_000, 100.0, 101.0, 99.0, 100.0, 1.0)
        self.assertGreaterEqual(repo.saves, 1)

    def test_reconcile_scales_positions_to_held_balance(self):
        ex = FakeExchange()
        ex.spot_balance["BNB"]["total"] = 0.5
        live = make_live(ex, FakeStateRepo({"positions": [pos(90.0).__dict__ | {"meta": {}}, pos(95.0).__dict__ | {"meta": {}}]}))
        live.load_and_reconcile_state()
        self.assertAlmostEqual(sum(p.qty for p in live.positions), 0.5)

    def test_reconcile_adopts_and_drops_hedge(self):
        ex = FakeExchange()
        ex.short = (0.3, 98.0)
        live = make_live(ex)
        live._reconcile_with_exchange()
        self.assertAlmostEqual(live.hedge_position["qty"], 0.3)

        ex.short = (0.0, 0.0)
        live.pending_recenter = {"initiated_at": 0}
        live._reconcile_with_exchange()
        self.assertIsNone(live.hedge_position)
        self.assertIsNone(live.pending_recenter)


class TestExchangeRules(unittest.TestCase):
    class Client:
        def __init__(self):
            self.markets = {"BNB/USDT": {}, "BNB/USDT:USDT": {}}
            self.orders = []

        def market(self, symbol):
            return {"limits": {"cost": {"min": 5.0}}}

        def amount_to_precision(self, symbol, qty):
            return f"{int(qty * 1000) / 1000:.3f}"

        def fetch_ticker(self, symbol):
            return {"last": 600.0}

        def create_order(self, *args, **kwargs):
            self.orders.append(args)
            return {"ok": True}

        def create_market_buy_order_with_cost(self, symbol, cost):
            self.orders.append(("cost", symbol, cost))
            return {"ok": True}

    def _ex(self):
        return ExchangeSync("BNB/USDT", "BNB/USDT", spot_client=self.Client(), futures_client=self.Client(), load_markets=False)

    def test_l3_sell_rounds_down_and_respects_min_notional(self):
        ex = self._ex()
        self.assertIsNotNone(ex.market_sell("BNB/USDT", 0.12345))
        self.assertEqual(ex.spot.orders[-1], ("BNB/USDT", "market", "sell", 0.123))
        self.assertIsNone(ex.market_sell("BNB/USDT", 0.005))  # 0.005 * 600 = 3 < 5
        self.assertIsNone(ex.market_buy_cost("BNB/USDT", 4.0))
        self.assertIsNotNone(ex.market_buy_cost("BNB/USDT", 12.0))

    def test_futures_symbol_resolves_to_linear(self):
        client = self.Client()
        client.markets = {"BNB/USDT:USDT": {}}
        ex = ExchangeSync("BNB/USDT", "BNB/USDT", spot_client=self.Client(), futures_client=client, load_markets=False)
        self.assertEqual(ex.symbol_futures, "BNB/USDT:USDT")

    def test_d11_env_guard(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_binance_env(), "testnet")
            with self.assertRaises(ValueError):
                resolve_binance_env("mainnet")
            with self.assertRaises(ValueError):
                resolve_binance_env("demo")
        with mock.patch.dict(os.environ, {"ALLOW_MAINNET": "true"}, clear=True):
            self.assertEqual(resolve_binance_env("mainnet"), "mainnet")


class TestRunner(unittest.TestCase):
    class Strat:
        def __init__(self):
            self.warm, self.bars, self.saved = [], [], 0
            self.logger = FakeLogger()

        def warmup_bar(self, ts, *ohlcv):
            self.warm.append(ts)

        def on_bar(self, ts, *ohlcv, **kw):
            self.bars.append(ts)

        def _persist_state(self):
            self.saved += 1

    @staticmethod
    def kline(t, closed=True):
        return json.dumps({"k": {"t": t, "x": closed, "o": "1", "h": "2", "l": "0.5", "c": "1.5", "v": "10"}})

    def test_l5_handler_open_dup_gap(self):
        s = self.Strat()
        gaps = []
        h = KlineHandler(s, "1h", gap_fill=lambda a, b: gaps.append((a, b)), last_ts=10 * H)
        self.assertFalse(h.handle(self.kline(11 * H, closed=False)))
        self.assertTrue(h.handle(self.kline(11 * H)))
        self.assertFalse(h.handle(self.kline(11 * H)))  # duplicate
        self.assertTrue(h.handle(self.kline(14 * H)))  # 12h, 13h missing
        self.assertEqual(gaps, [(12 * H, 14 * H)])
        self.assertEqual(s.bars, [11 * H, 14 * H])

    def test_l5_backfill_skips_open_candle_and_bounds(self):
        s = self.Strat()

        class Ex:
            def fetch_ohlcv(self, symbol, timeframe, since=None, limit=1000):
                return [[t * H, 1, 2, 0.5, 1.5, 10] for t in range(since // H, 20) if t * H >= since]

        last = backfill(s, Ex(), "BNB/USDT", "1h", since_ms=12 * H, until_ms=15 * H, now_ms=20 * H)
        self.assertEqual(s.warm, [12 * H, 13 * H, 14 * H])
        self.assertEqual(last, 14 * H)

        s2 = self.Strat()
        backfill(s2, Ex(), "BNB/USDT", "1h", since_ms=17 * H, now_ms=int(19.5 * H))
        self.assertEqual(s2.warm, [17 * H, 18 * H])  # 19h still open at 19.5h

    def test_l5_run_live_processes_and_saves_on_stop(self):
        s = self.Strat()
        msgs = [self.kline(30 * H), self.kline(31 * H)]

        class WS:
            def __init__(self, stop):
                self.stop = stop

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def recv(self):
                if msgs:
                    return msgs.pop(0)
                self.stop.set()
                await asyncio.sleep(3600)

        class Ex:
            def fetch_ohlcv(self, *a, **k):
                return []

        async def main():
            stop = asyncio.Event()
            await asyncio.wait_for(run_live(s, Ex(), "BNB/USDT", "1h", "wss://x", stop=stop, connect=lambda url, **kw: WS(stop)), timeout=5)

        asyncio.run(main())
        self.assertEqual(s.bars, [30 * H, 31 * H])
        self.assertEqual(s.saved, 1)

    def test_timeframe_ms(self):
        self.assertEqual(timeframe_ms("1h"), H)


class TestLoggerSink(unittest.TestCase):
    def test_l10_stdout_sink_creates_no_table(self):
        from grid_bot.database import base_database
        from grid_bot.database.logger import Logger

        with mock.patch.dict(os.environ, {"LOG_SINK": "stdout", "ENVIRONMENT": "production"}), \
                mock.patch.object(base_database.BaseDynamoRepo, "_resource", None), \
                mock.patch.object(base_database.boto3, "resource") as resource, \
                mock.patch.object(base_database.BaseDynamoRepo, "_ensure_table") as ensure:
            lg = Logger()
        self.assertEqual(lg.sink, "stdout")
        ensure.assert_not_called()
        resource.assert_called_once()  # shared resource only; no table call


if __name__ == "__main__":
    unittest.main()
