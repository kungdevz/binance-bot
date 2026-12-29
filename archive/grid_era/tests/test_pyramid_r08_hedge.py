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


BEAR_DI = dict(plus_di=10.0, minus_di=25.0)
CALM = dict(adx=15.0, adx_prev=16.0, adx_prev2=17.0, atr_4h=1.0, atr_4h_mean50=1.0)


def frozen_hedged(**kw):
    """Hedge-mode session frozen at a lower reset (D = 92, M = 2%) with the short open."""
    s = grid_sess(below_d="hedge", **kw)
    s.close_bar(5, 90.0, row(**BEAR_DI), 100.0)
    s.hedge.on_bar(90.0, 90.0, 90.0)
    assert s.hedge.is_open
    return s


class TestHedgeRules(unittest.TestCase):
    def test_no_open_without_bearish_di(self):
        s = grid_sess(below_d="hedge")
        s.close_bar(5, 90.0, row(plus_di=25.0, minus_di=10.0), 100.0)
        self.assertEqual((s.phase, s.hedge.pending, s.hedge_skipped_di), (FROZEN, "", 1))
        s.close_bar(6, 90.5, row(**BEAR_DI), 100.0)                # opens later while still below D (above D (1 - M))
        self.assertEqual(s.hedge.pending, "open")

    def test_no_open_above_d_while_frozen(self):
        s = grid_sess(below_d="hedge")
        s.close_bar(5, 90.0, row(plus_di=25.0, minus_di=10.0), 100.0)
        s.close_bar(6, 92.5, row(**BEAR_DI), 100.0)                # back above D, below D (1 + M)
        self.assertEqual(s.hedge.pending, "")
        self.assertEqual(s.phase, FROZEN)

    def test_reclaim_stop_closes_and_resumes_grid(self):
        s = frozen_hedged()
        s.close_bar(7, 93.9, row(**BEAR_DI), 100.0)                # >= 92 x 1.02 = 93.84
        self.assertEqual(s.hedge.pending, "close")
        self.assertEqual(s.hedge_reclaim, 1)
        self.assertIn(s.phase, ("GRID", "S0"))
        self.assertIn("RETURN", [e[1] for e in s.phase_events])

    def test_new_base_take_profit_and_reset_in_zone(self):
        s = frozen_hedged()
        s.close_bar(7, 90.0, row(d_atr=-1.0, **CALM), 100.0)       # 90 <= 92 x 0.98 = 90.16
        self.assertEqual(s.hedge.pending, "close")
        self.assertEqual(s.hedge_new_base, 1)
        self.assertIn(s.phase, ("GRID", "S0"))
        self.assertIn("NEW_BASE", [e[1] for e in s.phase_events])
        self.assertEqual(s.main.p0, 90.0)

    def test_new_base_waits_flat_outside_zone(self):
        s = frozen_hedged()
        s.close_bar(7, 88.0, row(d_atr=-2.6, **CALM), 100.0)
        self.assertEqual((s.hedge.pending, s.await_base, s.phase), ("close", True, FROZEN))
        s.hedge.on_bar(88.0, 88.0, 88.0)
        s.close_bar(8, 87.0, row(d_atr=-2.4, **{**CALM, **BEAR_DI}), 100.0)
        self.assertFalse(s.hedge.is_open or s.hedge.pending)       # flat: no new short while waiting
        s.close_bar(9, 87.5, row(d_atr=-2.0, **CALM), 100.0)
        self.assertFalse(s.await_base)
        self.assertIn(s.phase, ("GRID", "S0"))

    def test_no_new_base_without_exhaustion_or_depth(self):
        s = frozen_hedged()
        s.close_bar(7, 91.0, row(d_atr=-1.0, **CALM), 100.0)       # above D (1 - M) = 90.16
        self.assertTrue(s.hedge.is_open and not s.hedge.pending)
        s.close_bar(8, 89.0, row(d_atr=-1.0, adx=30.0, adx_prev=28.0, adx_prev2=26.0), 100.0)   # ADX still rising
        self.assertTrue(s.hedge.is_open and not s.hedge.pending)
        self.assertEqual(s.phase, FROZEN)

    def test_exhaustion_rule(self):
        from grid_bot.strategy.pyramid.state_machine import exhaustion_ok
        cfg = PyramidConfig()
        self.assertTrue(exhaustion_ok(row(**CALM), cfg))
        self.assertFalse(exhaustion_ok(row(**{**CALM, "atr_4h": 1.2}), cfg))
        self.assertTrue(exhaustion_ok(row(adx=30.0, adx_prev=31.0, adx_prev2=32.0, atr_4h=1.0, atr_4h_mean50=1.0), cfg))
        self.assertTrue(exhaustion_ok(row(d_atr=-3.0, **CALM), cfg))          # no D_ATR condition here


class TestSessionHedge(unittest.TestCase):
    def test_lower_reset_requests_hedge_and_no_subgrid(self):
        s = grid_sess(below_d="hedge")
        s.main.wallet = 100.0
        s.close_bar(5, 90.0, row(**BEAR_DI), 100.0)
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
