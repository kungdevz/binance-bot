"""Regression tests for the fixes found by the cash-flow check (design §2.7a: F18, F19, F20)."""
import types
import unittest

from grid_bot.datas.position import Position
from grid_bot.tools.backtest_report import _metrics
from tests.fakes import FakeStrategy

ROW = {"atr_14": 1.0, "ema_14": 80.0, "ema_50": 85.0, "ema_200": 90.0}


def pos(entry, qty=1.0, group="G1"):
    return Position(symbol="X", side="LONG", entry_price=entry, qty=qty, grid_price=entry, target_price=entry + 5, opened_at=0, group_id=group)


def with_hedge(s, price=90.0, qty=1.0):
    s._ensure_hedge_ratio(timestamp_ms=0, target_ratio=1.0, price=price, net_spot_qty=qty, reason="T")
    assert s.hedge_position is not None


class TestF18NakedHedge(unittest.TestCase):
    def test_f18_hedge_without_spot_is_closed(self):
        s = FakeStrategy()
        s.grid_prices, s.grid_filled = [80.0, 85.0, 90.0], {}
        s.positions = [pos(90.0)]
        with_hedge(s)
        s.pending_recenter = {"initiated_at": 0, "reason": "DOWN_TREND"}
        s.positions = []  # grid take-profits sold the last spot
        s._process_hedge(3_600_000, 95.0, ROW)
        self.assertIsNone(s.hedge_position)
        self.assertEqual([r["status"] for r in s.futures_db.rows], ["CLOSED"])
        self.assertAlmostEqual(s.futures_db.rows[0]["realized_pnl"], -5.0)  # short 1 @ 90, closed @ 95
        self.assertIsNone(s.pending_recenter)

    def test_f18_hedge_with_spot_is_kept(self):
        s = FakeStrategy()
        s.grid_prices, s.grid_filled = [80.0, 85.0, 90.0], {}
        s.positions = [pos(90.0)]
        with_hedge(s)
        s._process_hedge(3_600_000, 90.0, ROW)  # flat: no exit rule fires
        self.assertIsNotNone(s.hedge_position)


def downtrend_strategy(margin=10000.0):
    """Filled grid (fill ratio 1.0 → recenter trigger), price below all EMAs → trend 'down'."""
    s = FakeStrategy()
    s.futures_available_margin = margin
    s.grid_prices, s.grid_group_id, s.grid_spacing = [80.0, 85.0, 90.0], "G1", 5.0
    s.grid_filled = {80.0: True, 85.0: True, 90.0: True}
    s.positions = [pos(90.0), pos(85.0)]
    s.ohlcv_db.insert_ohlcv_data(symbol=s.symbol, timestamp=1000, open=79.0, high=79.0, low=79.0, close=79.0, volume=1.0, tr=1.0,
                                 atr_14=1.0, atr_28=1.0, ema_14=80.0, ema_28=80.0, ema_50=85.0, ema_100=88.0, ema_200=90.0)
    return s


class TestF19DowntrendAlwaysRebuilds(unittest.TestCase):
    def test_f19a_no_hedge_rebuilds_grid_and_sells_half_once(self):
        s = downtrend_strategy(margin=0.0)  # hedge cannot open
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertIsNone(s.hedge_position)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 1.0)  # half of 2.0 sold
        self.assertNotEqual(s.grid_group_id, "G1")
        self.assertTrue(all(p < 79.0 for p in s.grid_prices))
        s._maybe_recenter_grid(timestamp_ms=2000, price=78.9, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 1.0)  # no second half-sell

    def test_f19b_hedge_stop_drops_pending_and_rebuilds_grid(self):
        s = downtrend_strategy()
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertIsNotNone(s.pending_recenter)
        self.assertEqual(s.grid_group_id, "G1")  # waits for the hedge
        # next bar the short is stopped out (price up) → pending dropped → grid rebuilt at that price
        spot_unreal = sum((82.0 - p.entry_price) * p.qty for p in s.positions)
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=spot_unreal, ema_fast=80.0, ema_mid=85.0)
        self.assertIsNone(s.hedge_position)
        self.assertIsNone(s.pending_recenter)
        self.assertNotEqual(s.grid_group_id, "G1")
        self.assertTrue(all(p < 82.0 for p in s.grid_prices))
        qty = sum(p.qty for p in s.positions)
        s._maybe_recenter_grid(timestamp_ms=3000, price=81.0, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), qty)  # no repeated half-sell

    def test_f19b_fulfilled_pending_still_runs_full_recenter(self):
        s = downtrend_strategy()
        calls = []
        s._do_full_recenter = lambda **kw: calls.append(kw)
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        s._manage_hedge_exit(timestamp_ms=2000, price=75.0, spot_unrealized=-20.0, ema_fast=80.0, ema_mid=85.0)
        self.assertEqual(len(calls), 1)  # unchanged F3 path


class TestF21FailedHedgeClose(unittest.TestCase):
    def test_f21_failed_close_keeps_hedge_pending_and_grid(self):
        s = downtrend_strategy()
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertIsNotNone(s.pending_recenter)
        s._io_close_hedge = lambda **kw: None  # exchange rejects the close (live)
        qty = sum(p.qty for p in s.positions)
        spot_unreal = sum((82.0 - p.entry_price) * p.qty for p in s.positions)
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=spot_unreal, ema_fast=80.0, ema_mid=85.0)
        self.assertIsNotNone(s.hedge_position)  # still open on the exchange
        self.assertIsNotNone(s.pending_recenter)  # still blocks a second downtrend recenter
        self.assertEqual(s.grid_group_id, "G1")
        s._maybe_recenter_grid(timestamp_ms=3000, price=81.0, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), qty)  # no repeated half-sell

    def test_f21_failed_take_profit_close_does_not_rebalance_spot(self):
        s = FakeStrategy()
        s.grid_prices, s.grid_filled = [80.0, 85.0, 90.0], {}
        s.positions = [pos(100.0), pos(95.0)]
        with_hedge(s, price=90.0, qty=2.0)
        s._io_close_hedge = lambda **kw: None
        s._manage_hedge_exit(timestamp_ms=3_600_000, price=70.0, spot_unrealized=-55.0, ema_fast=80.0, ema_mid=85.0)
        self.assertIsNotNone(s.hedge_position)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 2.0)  # no spot sold against an unrealized hedge profit


class TestF20CashflowReport(unittest.TestCase):
    def test_f20_open_hedge_closes_the_cashflow_gap(self):
        # 1000 capital: realized +10 (TP +4, forced +6), buy fees 1, spot unrealized -3, open short -5 → equity 1001
        bt = types.SimpleNamespace(
            curve=[(0, 100.0, 1000.0, False), (3_600_000, 100.0, 1001.0, True)],
            positions=[types.SimpleNamespace(entry_price=103.0, qty=1.0)],
            realized_grid_profit=10.0,
            hedge_position={"qty": 1.0, "entry": 95.0},
            _hedge_unrealized=lambda px: -5.0,
            funding_pnl=0.0,
            naked_hedge_bars=2,
        )
        lg = types.SimpleNamespace(lines=[
            ("INFO", "Grid BUY filled @ 100 qty=1 fee=1.0 x"),
            ("INFO", "[PAPER] Grid SELL: entry=96 sell=100 pnl=4.0 total"),
        ])
        p = {"initial_capital": 1000.0, "reserve_ratio": 0.3}
        r = _metrics("x.csv", p, bt, lg, 0.0)
        self.assertEqual((r["grid_tp_pnl"], r["forced_exit_pnl"], r["hedge_pnl"], r["hedge_open_pnl"]), (4.0, 6.0, 0.0, -5.0))
        self.assertEqual(r["cashflow_gap"], 0.0)
        self.assertEqual(r["hedge_naked_bars"], 2)


# ----------------------------------------------------------------------
# helpers for the exit-path tests (design §2.7b)
# ----------------------------------------------------------------------
def pending_downtrend(margin=10000.0):
    """Downtrend recenter done: half sold, hedge open (qty 1.0 @ 79, opened at ts 1000), pending set, grid group G1."""
    s = downtrend_strategy(margin)
    s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
    assert s.hedge_position is not None and s.pending_recenter is not None and s.grid_group_id == "G1"
    return s


def fail_close(s):
    s._io_close_hedge = lambda **kw: None  # exchange rejects the close (live)


# exit scenarios for _manage_hedge_exit: (reason, ts, price, spot_unrealized, ema_fast, ema_mid)
# hedge: short 1.0 @ 79 → pnl = 79 - price. thresholds: MAX_LOSS ≥ |spot_unreal|, SL 0.3 × |spot_unreal| (with reversal),
# REVERSAL_CUT: reversal + loss + hold ≥ 5 min.
EXITS = [
    ("MAX_LOSS", 2000, 82.0, -3.0, 80.0, 85.0),
    ("SL_REVERSAL", 2000, 82.0, -5.0, 81.0, 80.0),
    ("REVERSAL_CUT", 1000 + 10 * 60 * 1000, 82.0, -50.0, 81.0, 80.0),
]


class TestF25ExitPaths(unittest.TestCase):
    def test_f25_each_stop_exit_rebuilds_grid_and_does_not_repeat_half_sell(self):
        for reason, ts, price, unreal, ef, em in EXITS:
            with self.subTest(reason=reason):
                s = pending_downtrend()
                s._manage_hedge_exit(timestamp_ms=ts, price=price, spot_unrealized=unreal, ema_fast=ef, ema_mid=em)
                self.assertIsNone(s.hedge_position)
                self.assertEqual(s.futures_db.rows[-1]["status"], "CLOSED")
                self.assertIsNone(s.pending_recenter)
                self.assertNotEqual(s.grid_group_id, "G1")
                self.assertTrue(all(p < price for p in s.grid_prices))
                qty = sum(p.qty for p in s.positions)
                s._maybe_recenter_grid(timestamp_ms=ts + 3_600_000, price=price - 1.0, atr_14=1.0, atr_28=1.0)
                self.assertAlmostEqual(sum(p.qty for p in s.positions), qty)

    def test_f25_failed_close_changes_nothing_for_every_exit(self):
        for reason, ts, price, unreal, ef, em in EXITS:
            with self.subTest(reason=reason):
                s = pending_downtrend()
                fail_close(s)
                qty = sum(p.qty for p in s.positions)
                s._manage_hedge_exit(timestamp_ms=ts, price=price, spot_unrealized=unreal, ema_fast=ef, ema_mid=em)
                self.assertIsNotNone(s.hedge_position)
                self.assertIsNotNone(s.pending_recenter)
                self.assertEqual(s.grid_group_id, "G1")
                self.assertFalse(s.recovery_mode)
                self.assertAlmostEqual(sum(p.qty for p in s.positions), qty)

    def test_f25_no_spot_with_pending_rebuilds_and_failed_close_keeps_state(self):
        s = pending_downtrend()
        s.positions = []  # the last spot was sold by grid take-profits
        s._process_hedge(2000, 79.0, ROW)
        self.assertIsNone(s.hedge_position)
        self.assertIsNone(s.pending_recenter)
        self.assertNotEqual(s.grid_group_id, "G1")
        s2 = pending_downtrend()
        s2.positions = []
        fail_close(s2)
        s2._process_hedge(2000, 79.0, ROW)
        self.assertIsNotNone(s2.hedge_position)
        self.assertIsNotNone(s2.pending_recenter)
        self.assertEqual(s2.grid_group_id, "G1")

    def test_f25_take_profit_on_the_opening_bar_drops_pending_and_rebuilds(self):
        # path A only fulfils a pending recenter on a later bar; on the opening bar a profitable hedge goes to TP
        s = pending_downtrend()
        s._manage_hedge_exit(timestamp_ms=1000, price=70.0, spot_unrealized=-8.0, ema_fast=80.0, ema_mid=85.0)
        self.assertIsNone(s.hedge_position)
        self.assertIsNone(s.pending_recenter)
        self.assertNotEqual(s.grid_group_id, "G1")
        qty = sum(p.qty for p in s.positions)
        s._maybe_recenter_grid(timestamp_ms=2000, price=69.0, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), qty)

    def test_f25_take_profit_without_pending_does_not_rebuild(self):
        # with a pending recenter a profitable hedge is consumed by the F3 path first, so TP never drops a pending one
        s = pending_downtrend()
        s.pending_recenter = None
        s._manage_hedge_exit(timestamp_ms=2000, price=70.0, spot_unrealized=-8.0, ema_fast=80.0, ema_mid=85.0)
        self.assertIsNone(s.hedge_position)  # TP closed it
        self.assertEqual(s.grid_group_id, "G1")  # nothing was pending → grid untouched

    def test_f25_carry_all_with_no_hedge_sells_nothing_and_rebuilds_once(self):
        s = downtrend_strategy(margin=0.0)
        s.recenter_mode = "carry_all"
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)
        self.assertAlmostEqual(sum(p.qty for p in s.positions), 2.0)  # carry_all never half-sells
        self.assertNotEqual(s.grid_group_id, "G1")
        group = s.grid_group_id
        s._maybe_recenter_grid(timestamp_ms=2000, price=78.9, atr_14=1.0, atr_28=1.0)
        self.assertEqual(s.grid_group_id, group)

    def test_f25_recovery_mode_blocks_buys_after_rebuild_until_it_exits(self):
        s = pending_downtrend()
        s.initial_capital = 15.0  # make a 3 USDT loss a 20% drawdown: recovery_mode, no emergency cut
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=-3.0, ema_fast=80.0, ema_mid=85.0)
        self.assertTrue(s.recovery_mode)
        self.assertNotEqual(s.grid_group_id, "G1")
        n = len(s.positions)
        s._process_buy_grid(timestamp_ms=3000, price=min(s.grid_prices) - 0.5)
        self.assertEqual(len(s.positions), n)  # no buy while in recovery
        s.positions = [pos(82.0)]  # unrealized ≈ 0 → drawdown back under the exit ratio
        s._maybe_exit_recovery_mode(4000, 82.0)
        self.assertFalse(s.recovery_mode)
        s._process_buy_grid(timestamp_ms=5000, price=min(s.grid_prices) - 0.5)
        self.assertGreater(len(s.positions), 1)

    def test_f25_spot_only_never_reaches_hedge_exits(self):
        s = FakeStrategy()
        s.hedge_enabled = False
        s.positions = []
        s.grid_prices = [80.0, 85.0, 90.0]
        s._process_hedge(1000, 79.0, ROW)
        self.assertIsNone(s.hedge_position)
        self.assertEqual(s.futures_db.rows, [])

    def test_f25_rebuild_with_kept_positions_never_spends_more_than_free_capital(self):
        # D18: grid_filled resets on rebuild, kept positions keep their own targets; buys stay bounded by free cash
        s = pending_downtrend()
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=-3.0, ema_fast=80.0, ema_mid=85.0)
        kept = len(s.positions)
        s.available_capital = 300.0
        s._process_buy_grid(timestamp_ms=3000, price=min(s.grid_prices) - 0.5)
        self.assertGreater(len(s.positions), kept)
        self.assertGreaterEqual(s.available_capital, 0.0)
        spent = sum(p.entry_price * p.qty for p in s.positions[kept:])
        self.assertLessEqual(spent, 300.0)


class TestF23RebuildAtrFallbackIsVisible(unittest.TestCase):
    def test_f23_missing_atr_row_is_logged_and_grid_still_rebuilt(self):
        s = pending_downtrend()
        lines = []
        s.logger = types.SimpleNamespace(log=lambda msg, level="INFO", env=None: lines.append((level, msg)))
        s.ohlcv_db.get_recent_ohlcv = lambda symbol, limit: None
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=-3.0, ema_fast=80.0, ema_mid=85.0)
        self.assertNotEqual(s.grid_group_id, "G1")
        warn = [m for lvl, m in lines if lvl == "WARN" and "no ATR row stored" in m]
        self.assertEqual(len(warn), 1)

    def test_f23_atr_read_error_is_logged(self):
        s = pending_downtrend()
        lines = []
        s.logger = types.SimpleNamespace(log=lambda msg, level="INFO", env=None: lines.append((level, msg)))

        def boom(symbol, limit):
            raise RuntimeError("db down")

        s.ohlcv_db.get_recent_ohlcv = boom
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=-3.0, ema_fast=80.0, ema_mid=85.0)
        self.assertTrue(any("ATR read error: db down" in m for lvl, m in lines))


class TestF22LiveNoSpotNeedsExchangeConfirmation(unittest.TestCase):
    def _live_with_hedge(self, base_total):
        from tests.test_phase2_live import FakeExchange, make_live

        ex = FakeExchange()
        ex.spot_balance = {"USDT": {"total": 1000.0}, "BNB": {"total": base_total}}
        live = make_live(exchange=ex)
        live.positions = []  # state lost / not loaded
        live.hedge_position = {"qty": 0.5, "entry": 100.0, "timestamp": 1, "order_ids": [], "order_id": None}
        return live, ex

    def test_f22_exchange_still_holds_spot_keeps_the_hedge(self):
        live, ex = self._live_with_hedge(base_total=2.0)  # 2 BNB ≈ 200 USDT held
        live._process_hedge(1000, 100.0, ROW)
        self.assertIsNotNone(live.hedge_position)
        self.assertNotIn("close", [c[0] for c in ex.calls])

    def test_f22_exchange_confirms_empty_closes_the_hedge(self):
        live, ex = self._live_with_hedge(base_total=0.01)  # 1 USDT dust < min notional 5
        live._process_hedge(1000, 100.0, ROW)
        self.assertIsNone(live.hedge_position)
        self.assertIn("close", [c[0] for c in ex.calls])

    def test_f22_balance_error_keeps_the_hedge(self):
        live, ex = self._live_with_hedge(base_total=0.0)

        def boom():
            raise RuntimeError("api down")

        ex.fetch_spot_balance = boom
        live._process_hedge(1000, 100.0, ROW)
        self.assertIsNotNone(live.hedge_position)
        self.assertNotIn("close", [c[0] for c in ex.calls])


class TestF24ReportLogContract(unittest.TestCase):
    def test_f24_report_regexes_match_what_the_engine_logs(self):
        # real engine paths with a recording logger; a log-format change that breaks a regex fails here
        from grid_bot.tools.backtest_report import _RecLogger

        s = downtrend_strategy()
        lg = _RecLogger()
        s.logger = lg
        s._maybe_recenter_grid(timestamp_ms=1000, price=79.0, atr_14=1.0, atr_28=1.0)  # half-sell + hedge + pending
        s._manage_hedge_exit(timestamp_ms=2000, price=82.0, spot_unrealized=-3.0, ema_fast=80.0, ema_mid=85.0)  # MAX_LOSS + rebuild
        kept = len(s.positions)
        s._process_buy_grid(timestamp_ms=3000, price=min(s.grid_prices) - 0.5)
        bought = len(s.positions) - kept
        s._process_sell_grid(timestamp_ms=4000, price=200.0)
        bt = types.SimpleNamespace(
            curve=[(0, 82.0, 10000.0, False), (1, 82.0, 10000.0, True)],
            positions=s.positions,
            realized_grid_profit=s.realized_grid_profit,
            hedge_position=s.hedge_position,
            _hedge_unrealized=s._hedge_unrealized,
            funding_pnl=0.0,
            naked_hedge_bars=0,
        )
        r = _metrics("x.csv", {"initial_capital": 10000.0, "reserve_ratio": 0.0}, bt, lg, 0.0)
        self.assertGreater(bought, 0)
        self.assertEqual(r["grid_buys"], bought)
        self.assertGreater(r["buy_fees"], 0.0)
        self.assertGreater(r["grid_tp_sells"], 0)
        self.assertGreater(r["grid_tp_pnl"], 0.0)
        self.assertLess(r["forced_exit_pnl"], 0.0)  # the half-sell at 79 of positions bought at 85 / 90
        self.assertAlmostEqual(r["grid_tp_pnl"] + r["forced_exit_pnl"], round(s.realized_grid_profit, 2), places=2)
        self.assertAlmostEqual(r["hedge_pnl"], round(sum(row["realized_pnl"] for row in s.futures_db.rows), 2), places=2)
        self.assertEqual(r["down_recenter_events"], 1)
        self.assertGreaterEqual(r["down_recenter_calls"], 1)
        self.assertGreaterEqual(r["down_partial_sells"], 1)
        self.assertEqual(r["grid_rebuilds"], 1)
        self.assertEqual(r["down_rebuilds_after_hedge"], 1)

if __name__ == "__main__":
    unittest.main()
