"""Pyramid grid R8 amendment – advantageous entry zone (-2.2 <= D_ATR <= 0) and the STATE 4 perpetual short hedge."""
import math
import pathlib
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_pyramid_r06_engine import walk  # noqa: E402
from test_pyramid_r08_base_resets import TestRuns, grid_sess, row  # noqa: E402

from grid_bot.strategy.pyramid.config import PyramidConfig  # noqa: E402
from grid_bot.strategy.pyramid.hedge import FuturesHedge  # noqa: E402
from grid_bot.strategy.pyramid.session import FROZEN, PyramidSession, run_backtest  # noqa: E402
from grid_bot.strategy.pyramid.state_machine import base_ok  # noqa: E402


class TestEntryZone(unittest.TestCase):
    def test_bounds(self):
        cfg = PyramidConfig()
        self.assertTrue(base_ok(row(d_atr=0.0), cfg))
        self.assertTrue(base_ok(row(d_atr=-2.2), cfg))
        self.assertFalse(base_ok(row(d_atr=-2.21), cfg))          # falling knife: no base accumulation
        self.assertFalse(base_ok(row(d_atr=0.01), cfg))
        self.assertFalse(base_ok(row(d_atr=-3.0), cfg))

    def test_s0_posts_no_tranche_below_zone(self):
        s = PyramidSession(PyramidConfig(k=1.6), "ETHUSDT")
        s.main.set_context(1.0, 100.0, 5000.0)
        s.start(0, 100.0, row(d_atr=-2.5), 100.0)
        self.assertIsNone(s.pending)
        s.close_bar(1, 100.0, row(d_atr=-1.0), 100.0)
        self.assertIsNotNone(s.pending)


def hedge(**kw):
    a = dict(reserve=150.0, leverage=2.0, share=0.5, taker_fee=0.0005, maint_margin=0.004, spread=0.0, step=0.001, min_notional=5.0)
    a.update(kw)
    return FuturesHedge(**a)


class TestFuturesHedge(unittest.TestCase):
    def test_open_at_next_open_with_taker_fee_and_margin(self):
        h = hedge()
        h.request_open(1.0, 100.0)                                 # 0.5 coin wanted
        self.assertEqual((h.pending, h.pending_qty), ("open", 0.5))
        self.assertFalse(h.is_open)
        h.on_bar(101.0, 101.0, 100.0)
        self.assertTrue(h.is_open)
        self.assertEqual(h.entry, 101.0)
        self.assertAlmostEqual(h.margin, 0.5 * 101 / 2)
        self.assertAlmostEqual(h.fees, 0.5 * 101 * 0.0005)
        self.assertAlmostEqual(h.unrealized(), 0.5 * 1.0)
        self.assertAlmostEqual(h.ledger_gap(), 0.0)

    def test_size_capped_by_margin_and_leverage(self):
        h = hedge(reserve=20.0)
        h.request_open(10.0, 100.0)                                # 5 coin wanted, 20 x 2 / 100 ~ 0.399 allowed
        self.assertLessEqual(h.pending_qty * 100.0 / 2.0, 20.0)
        self.assertGreater(h.pending_qty, 0.39)

    def test_small_order_skipped(self):
        h = hedge()
        h.request_open(0.05, 100.0)                                # 0.025 coin = 2.5 USDT < 5
        self.assertEqual((h.pending, h.skipped), ("", 1))

    def test_close_pnl_and_funding(self):
        h = hedge()
        h.request_open(1.0, 100.0)
        h.on_bar(100.0, 100.0, 100.0)
        h.on_bar(95.0, 96.0, 94.0, funding_rate=0.0001)            # short receives positive funding
        self.assertAlmostEqual(h.funding, 0.0001 * 0.5 * 95.0)
        h.request_close()
        h.on_bar(90.0, 90.0, 90.0)
        self.assertFalse(h.is_open)
        self.assertAlmostEqual(h.realized, 0.5 * (100 - 90))
        self.assertAlmostEqual(h.ledger_gap(), 0.0)
        self.assertAlmostEqual(h.equity(), 150 + 5.0 + h.funding - h.fees)

    def test_negative_funding_is_paid(self):
        h = hedge()
        h.request_open(1.0, 100.0)
        h.on_bar(100.0, 100.0, 100.0)
        h.on_bar(100.0, 100.0, 100.0, funding_rate=-0.0002)
        self.assertLess(h.funding, 0)

    def test_isolated_liquidation_loses_margin_only(self):
        h = hedge()
        h.request_open(1.0, 100.0)
        h.on_bar(100.0, 100.0, 100.0)
        h.on_bar(100.0, 200.0, 190.0)                              # +100% against a 2x short
        self.assertEqual(h.liquidations, 1)
        self.assertFalse(h.is_open)
        self.assertAlmostEqual(h.wallet, 150.0 - 25.0 - h.fees)
        self.assertAlmostEqual(h.ledger_gap(), 0.0)

    def test_missing_perp_bar_keeps_pending(self):
        h = hedge()
        h.request_open(1.0, 100.0)
        h.on_bar(float("nan"), float("nan"), float("nan"))
        self.assertEqual(h.pending, "open")
        h.on_bar(100.0, 100.0, 100.0)
        self.assertTrue(h.is_open)


class TestSessionHedge(unittest.TestCase):
    def test_lower_reset_requests_hedge_and_no_subgrid(self):
        s = grid_sess(below_d="hedge")
        s.main.wallet = 100.0
        s.close_bar(5, 90.0, row(), 100.0)
        self.assertEqual(s.phase, FROZEN)
        self.assertIsNone(s.sub)
        self.assertEqual(s.main.wallet, 100.0)                     # wallet never touched
        self.assertEqual(s.hedge.pending, "open")
        self.assertAlmostEqual(s.hedge.pending_qty, 2.5, places=3)  # 50% of 5 coin

    def test_capital_split_reserve(self):
        s = PyramidSession(PyramidConfig(below_d="hedge"), "ETHUSDT")
        self.assertAlmostEqual(s.main.cash, 850.0)
        self.assertAlmostEqual(s.hedge.wallet, 150.0)
        self.assertAlmostEqual(s.equity(100.0), 1000.0)

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            PyramidSession(PyramidConfig(below_d="x"), "ETHUSDT")

    def test_run_needs_perp(self):
        with self.assertRaises(ValueError):
            run_backtest(walk(n=3000, seed=1), PyramidConfig(k=1.6, below_d="hedge"), "ETHUSDT")

    def test_run_with_perp_ledger_and_wallet_untouched(self):
        df = TestRuns.swing(seed=5)
        perp = df[["Time", "Open", "High", "Low", "Close", "Volume"]].copy()
        perp[["Open", "High", "Low", "Close"]] *= 1.0005
        fund = pd.DataFrame({"Time": (df["Time"][df["Time"].dt.hour % 8 == 0].astype("datetime64[ms]").astype("int64")).to_numpy(), "Rate": 0.0001})
        r = run_backtest(df, PyramidConfig(k=1.6, below_d="hedge"), "ETHUSDT", perp=perp, funding=fund)
        s = r["session"]
        self.assertGreater(s.lower_resets, 0)
        self.assertGreater(s.hedge.opens, 0)
        self.assertEqual(s.sub_created, 0)
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)
        self.assertAlmostEqual(s.hedge.ledger_gap(), 0.0, delta=1e-9)
        self.assertGreater(s.hedge.funding, 0)
        self.assertTrue(np.isfinite(r["equity"][r["start"]:]).all())

    def test_subgrid_default_unchanged(self):
        self.assertEqual(PyramidConfig().below_d, "subgrid")
        s = PyramidSession(PyramidConfig(), "ETHUSDT")
        self.assertIsNone(s.hedge)
        self.assertEqual(s.main.cash, 1000.0)


if __name__ == "__main__":
    unittest.main()


class TestHedgeTrades(unittest.TestCase):
    def test_trade_result_includes_funding_and_both_fees(self):
        h = hedge()
        h.request_open(1.0, 100.0)
        h.on_bar(100.0, 100.0, 100.0)
        h.on_bar(98.0, 98.0, 98.0, funding_rate=0.001)
        h.request_close()
        h.on_bar(96.0, 96.0, 96.0)
        self.assertEqual(len(h.trades), 1)
        self.assertAlmostEqual(h.trades[0], h.realized + h.funding - h.fees)
