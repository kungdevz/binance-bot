"""Pyramid grid R11 follow-up – drawdown attribution helpers and the trend-exit experiment."""
import pathlib
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_pyramid_r06_engine import engine, walk  # noqa: E402

from grid_bot.strategy.pyramid.config import PyramidConfig  # noqa: E402
from grid_bot.strategy.pyramid.fills import make_fill  # noqa: E402
from grid_bot.strategy.pyramid.session import run_backtest  # noqa: E402
from grid_bot.strategy.pyramid.validation import run_window  # noqa: E402
from grid_bot.tools import pyramid_diagnose as D  # noqa: E402


def arrays(price, base, grid, equity, join=None, scale=None, wid=None):
    n = len(price)
    return {"equity": np.asarray(equity, float), "times": pd.date_range("2024-01-01", periods=n, freq="h"),
            "price": np.asarray(price, float), "scale": np.ones(n) if scale is None else np.asarray(scale, float),
            "wid": np.zeros(n, int) if wid is None else np.asarray(wid), "coin_base": np.asarray(base, float),
            "coin_grid": np.asarray(grid, float), "join": np.zeros(n, bool) if join is None else np.asarray(join, bool)}


class TestHelpers(unittest.TestCase):
    def test_max_dd_interval(self):
        i, j, d = D.max_dd_interval([100, 120, 90, 110, 80, 130])
        self.assertEqual((i, j), (1, 4))
        self.assertAlmostEqual(d, 40 / 120)
        self.assertEqual(D.max_dd_interval([1, 2, 3])[2], 0.0)

    def test_attribution_hand_calculation(self):
        a = arrays([100, 90, 80], [1, 1, 1], [0.5, 0.5, 0.5], [1000, 985, 970])
        at = D.attribution(a, 0, 2)
        self.assertAlmostEqual(at["base_price"], -20.0)
        self.assertAlmostEqual(at["grid_price"], -10.0)
        self.assertAlmostEqual(at["equity_change"], -30.0)
        self.assertAlmostEqual(at["trading"], 0.0)

    def test_attribution_trading_residual_and_scale(self):
        a = arrays([100, 90], [1, 1], [0, 0], [1000, 1005], scale=[2, 2])
        at = D.attribution(a, 0, 1)
        self.assertAlmostEqual(at["base_price"], -20.0)             # 1 coin x -10 x scale 2
        self.assertAlmostEqual(at["trading"], 25.0)

    def test_join_bars_carry_no_price_move(self):
        a = arrays([100, 50, 50], [1, 1, 1], [0, 0, 0], [1000, 1000, 1000], join=[True, True, False])
        self.assertAlmostEqual(D.attribution(a, 0, 2)["base_price"], 0.0)

    def test_excess_parts_sum(self):
        df = walk(n=7000, seed=3, start="2021-08-14", vol=0.6)
        cfg = PyramidConfig(k=1.6)
        runs = [run_window(df, "ETHUSDT", cfg, pd.Timestamp(s), pd.Timestamp(e), record=True)
                for s, e in (("2021-12-01", "2021-12-25"), ("2022-01-05", "2022-02-05"))]
        a = D.stitch_arrays(runs)
        self.assertEqual(len(a["equity"]), sum(len(r["curve"]) for r in runs))
        self.assertEqual(int(a["join"].sum()), 2)
        e = D.excess_decomposition(a, 0.5)
        self.assertAlmostEqual(e["exposure_down"] + e["exposure_up"] + e["other"], e["excess"], places=6)
        q = D.q1_row(a)
        self.assertAlmostEqual(q["base_price"] + q["grid_price"] + q["trading"], q["equity_change"], places=6)
        self.assertTrue(all(0 <= r["rec"]["coin_grid"].min() for r in runs))


class TestTrendExit(unittest.TestCase):
    def test_liquidate_grid_scope_keeps_base(self):
        e = engine()
        e.set_context(60.0, 2500.0, 6000.0)
        b = e.buy_intent()
        e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        base = e.base_coin
        cash0 = e.cash
        sold = e.liquidate(2400.0, include_base=False)
        self.assertGreater(sold, 0)
        self.assertEqual(e.stack, [])
        self.assertGreaterEqual(e.base_coin, base)
        self.assertLess(e.realized, 0)                              # sold below the lot's cost
        self.assertEqual(e.wallet, 0.0)                             # a loss never touches the wallet
        self.assertGreater(e.cash, cash0)
        self.assertAlmostEqual(e.cashflow_gap(2400.0), 0.0, delta=0.01)

    def test_liquidate_all_sells_base_and_small_order_is_skipped(self):
        e = engine()
        e.set_context(60.0, 2500.0, 6000.0)
        sold = e.liquidate(2500.0, include_base=True)
        self.assertGreater(sold, 0)
        self.assertLess(e.base_coin, 0.001)
        self.assertAlmostEqual(e.cashflow_gap(2500.0), 0.0, delta=0.01)
        e2 = engine(coin=0.0001, cost=0.25)
        self.assertEqual(e2.liquidate(2500.0, include_base=True), 0.0)    # 0.25 USDT < minNotional

    def test_run_with_exit_flat_while_exited_and_ledger_ok(self):
        df = walk(n=6000, seed=1, vol=1.5)
        for scope in ("grid", "all"):
            r = run_backtest(df, PyramidConfig(k=1.6, trend_exit=scope), "ETHUSDT", record=True)
            s = r["session"]
            self.assertGreater(s.trend_exits, 0, scope)
            self.assertGreater(s.hours["EXITED"], 0)
            self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)
            ex = r["rec"]["state"] == 4
            self.assertTrue(ex.any())
            self.assertTrue((r["rec"]["coin_grid"][ex] < 1e-12).all())            # no grid lots while exited
            if scope == "all":
                self.assertTrue((r["rec"]["coin_base"][ex] < 1e-3).all())

    def test_default_is_off(self):
        self.assertEqual(PyramidConfig().trend_exit, "off")
        df = walk(n=4000, seed=2, vol=1.0)
        a = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT")
        b = run_backtest(df, PyramidConfig(k=1.6, trend_exit="off"), "ETHUSDT")
        self.assertEqual(a["equity"].tobytes(), b["equity"].tobytes())
        self.assertEqual(a["session"].trend_exits, 0)


if __name__ == "__main__":
    unittest.main()
