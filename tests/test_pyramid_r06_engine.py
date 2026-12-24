"""Pyramid grid R6 – engine core and ledger: symmetry example, lots, wallet, caps, ledger gap, determinism, imports."""
import ast
import pathlib
import unittest

import numpy as np
import pandas as pd

from grid_bot.strategy.pyramid.config import PyramidConfig
from grid_bot.strategy.pyramid.engine import BacktestPyramidIO, PyramidGridEngine
from grid_bot.strategy.pyramid.session import run_backtest
from grid_bot.strategy.pyramid.fills import make_fill

PKG = pathlib.Path(__file__).resolve().parents[1] / "grid_bot" / "strategy" / "pyramid"


def engine(cash=1000.0, coin=0.4, cost=1000.0, k=0.0, **kw):
    cfg = PyramidConfig(k_buy=k, k_sell=k, **kw)
    e = PyramidGridEngine(cfg, "ETHUSDT", cash=cash, base_coin=coin, base_cost=cost)
    # M = 0.65 * atr / 2500 = 0.02 -> atr = 2500 * 0.02 / 0.65 ; wide range so many layers
    e.start_grid(2500.0, 2500.0, 0.5, 2500 * 0.02 / 0.65)
    return e


def walk(n=2000, seed=3, start="2024-01-01", vol=0.8):
    rng = np.random.default_rng(seed)
    c = 100 + np.cumsum(rng.normal(0, vol, n))
    c = np.maximum(c, 20)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + rng.uniform(0.05, 0.8, n)
    l = np.minimum(o, c) - rng.uniform(0.05, 0.8, n)
    v = rng.uniform(1, 5, n)
    return pd.DataFrame({"Time": pd.date_range(start, periods=n, freq="h"), "Open": o, "High": h, "Low": l, "Close": c,
                         "Volume": v, "QuoteVolume": v * (h + l + c) / 3})


class TestConfig(unittest.TestCase):
    def test_hash_stable_and_sensitive(self):
        self.assertEqual(PyramidConfig().hash(), PyramidConfig().hash())
        self.assertNotEqual(PyramidConfig().hash(), PyramidConfig(k=2.5).hash())

    def test_frozen_and_matches_fills_constants(self):
        from grid_bot.strategy.pyramid import fills
        c = PyramidConfig()
        self.assertEqual((c.delta, c.maker_fee, c.taker_fee, c.alpha, c.eta), (fills.DELTA, fills.MAKER_FEE, fills.TAKER_FEE, fills.ALPHA, fills.ETA))
        self.assertEqual(c.s_spread, fills.S_SPREAD)
        with self.assertRaises(Exception):
            c.k = 3.0


class TestSymmetry(unittest.TestCase):
    def test_manual_example(self):
        e = engine()
        self.assertAlmostEqual(e.m, 0.02)
        self.assertAlmostEqual(e.s_level(), 2551.0204, 3)
        self.assertAlmostEqual(e.b_level(), 2450.0, 6)
        b = e.buy_intent()
        self.assertEqual(b.price, 2450.0)
        e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        self.assertAlmostEqual(e.b_level(), 2401.0, 6)
        self.assertAlmostEqual(e.s_level(), 2500.0, 6)
        self.assertEqual(e.sell_intent().price, 2500.0)

    def test_lattice_equals_trailing(self):
        e = engine()
        s, b = e.s_level(), e.b_level()
        for _ in range(3):  # three buys, then three sells walk back to the start
            i = e.buy_intent()
            e.apply(make_fill("buy", "maker", i.price, i.qty, key=i.key))
        for _ in range(3):
            i = e.sell_intent()
            e.apply(make_fill("sell", "maker", i.price, i.qty, key=i.key))
        self.assertEqual(e.p, 0)
        self.assertAlmostEqual(e.s_level(), s, 6)
        self.assertAlmostEqual(e.b_level(), b, 6)


class TestLotsAndWallet(unittest.TestCase):
    def test_lot_sell_uses_net_coin(self):
        e = engine()
        b = e.buy_intent()
        e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        lot = e.stack[-1]
        self.assertAlmostEqual(lot.coin, b.qty * 0.999)
        s = e.sell_intent()
        self.assertLessEqual(s.qty, lot.coin)
        self.assertGreater(s.qty, lot.coin - 0.0001 - 1e-12)  # floored to step 0.0001 only

    def test_realized_to_wallet_and_cash(self):
        e = engine()
        cash0 = e.cash
        b = e.buy_intent()
        e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        s = e.sell_intent()
        e.apply(make_fill("sell", "maker", s.price, s.qty, key=s.key))
        self.assertGreater(e.realized, 0)
        self.assertAlmostEqual(e.wallet, e.realized)
        self.assertAlmostEqual(e.cash + e.wallet, cash0 - b.qty * b.price + s.qty * s.price * 0.999)

    def test_negative_realized_stays_in_cash(self):
        e = engine()
        b = e.buy_intent()
        e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        s = e.sell_intent()
        e.apply(make_fill("sell", "maker", 2000.0, s.qty, key=s.key))   # sold far below cost
        self.assertLess(e.realized, 0)
        self.assertEqual(e.wallet, 0.0)

    def test_wallet_never_funds_buys(self):
        e = engine(cash=100.0)
        e.wallet = 5000.0
        b = e.buy_intent()
        self.assertTrue(b is None or b.qty * b.price <= 100.0)

    def test_base_sell_cost_basis(self):
        e = engine(cost=800.0)           # base avg cost 2000
        s = e.sell_intent()
        e.apply(make_fill("sell", "maker", s.price, s.qty, key=s.key))
        self.assertAlmostEqual(e.realized, s.qty * s.price * 0.999 - s.qty * 2000.0)
        self.assertAlmostEqual(e.base_cost, 800.0 - s.qty * 2000.0)


class TestCaps(unittest.TestCase):
    def test_buy_capped_by_cash_partial_lot(self):
        e = engine(cash=1000.0)
        e.cash = 20.0
        b = e.buy_intent()
        self.assertLessEqual(b.qty * b.price, 20.0)
        e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        self.assertGreaterEqual(e.cash, 0.0)

    def test_buy_below_min_notional_skipped_and_counted(self):
        e = engine()
        e.cash = 3.0
        self.assertIsNone(e.buy_intent())
        self.assertEqual(e.skipped_orders, 1)
        e.buy_intent()
        self.assertEqual(e.skipped_orders, 1)    # same state is counted once

    def test_sell_capped_by_coin(self):
        e = engine()
        e.base_coin = 0.01
        s = e.sell_intent()
        self.assertTrue(s is None or s.qty <= 0.01)


class TestRun(unittest.TestCase):
    def setUp(self):
        self.df = walk()
        self.cfg = PyramidConfig(k=1.6)

    def test_gap_zero_and_no_overdraw(self):
        r = run_backtest(self.df, self.cfg, "ETHUSDT")
        e = r["engine"]
        self.assertGreater(len(r["fills"]), 5)
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)
        self.assertGreaterEqual(e.cash, -1e-9)
        self.assertGreaterEqual(e.base_coin, -1e-9)
        for l in e.stack:
            self.assertGreater(l.coin, 0)

    def test_gap_zero_other_seeds(self):
        for seed in (1, 2, 5):
            r = run_backtest(walk(seed=seed, vol=1.5), PyramidConfig(k=1.6), "ETHUSDT")
            self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01, msg=seed)

    def test_deterministic(self):
        a, b = run_backtest(self.df, self.cfg, "ETHUSDT"), run_backtest(self.df, self.cfg, "ETHUSDT")
        self.assertEqual(a["equity"].tobytes(), b["equity"].tobytes())
        self.assertEqual(repr(a["fills"]), repr(b["fills"]))
        self.assertEqual(a["config_hash"], self.cfg.hash())

    def test_no_look_ahead(self):
        t = 1200
        alt = self.df.copy()
        alt.loc[t + 1:, ["Open", "High", "Low", "Close"]] *= 1.5
        a, b = run_backtest(self.df, self.cfg, "ETHUSDT"), run_backtest(alt, self.cfg, "ETHUSDT")
        self.assertEqual(a["start"], b["start"])
        np.testing.assert_array_equal(a["equity"][:t + 1], b["equity"][:t + 1])

    def test_adverse_runs(self):
        r = run_backtest(self.df, PyramidConfig(k=1.6, adverse_path=True), "ETHUSDT")
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)

    def test_speed_five_years(self):
        import time
        df = walk(n=43800, seed=7, vol=0.5)
        t0 = time.time()
        r = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT")
        self.assertLess(time.time() - t0, 5.0)
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)


class TestImports(unittest.TestCase):
    def test_import_ban(self):
        for name in ("engine.py", "config.py", "fills.py"):
            tree = ast.parse((PKG / name).read_text())
            mods = []
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    mods += [a.name for a in n.names]
                elif isinstance(n, ast.ImportFrom):
                    mods.append(("." * n.level) + (n.module or ""))
            for m in mods:
                self.assertNotIn("base_strategy", m, name)
                self.assertNotIn("database", m, name)


if __name__ == "__main__":
    unittest.main()
