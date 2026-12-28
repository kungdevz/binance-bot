"""Barbell B2: Pyramid profit_to_wallet (80/20 split, conservation, hash), synchronized aggregator, earn overlay, unified gates, data discipline."""
import json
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
from grid_bot.tools import barbell_report as B  # noqa: E402


def one_sale(**kw):
    e = engine(**kw)
    cash0 = e.cash
    b = e.buy_intent()
    e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
    s = e.sell_intent()
    e.apply(make_fill("sell", "maker", s.price, s.qty, key=s.key))
    return e, cash0


class TestProfitToWallet(unittest.TestCase):
    def test_hash_omitted_at_default(self):
        self.assertNotIn("profit_to_wallet", json.loads(PyramidConfig().to_json()))
        self.assertIn("profit_to_wallet", json.loads(PyramidConfig(profit_to_wallet=0.8).to_json()))
        self.assertNotEqual(PyramidConfig().hash(), PyramidConfig(profit_to_wallet=0.8).hash())

    def test_exact_80_20_split_and_conservation(self):
        e1, c1 = one_sale()
        e8, c8 = one_sale(profit_to_wallet=0.8)
        self.assertGreater(e8.realized, 0)
        self.assertAlmostEqual(e8.realized, e1.realized)
        self.assertAlmostEqual(e8.wallet, 0.8 * e8.realized)
        self.assertAlmostEqual(e8.cash - e1.cash, 0.2 * e8.realized, places=6)      # the retained 20% stays in operating cash
        self.assertAlmostEqual(e8.cash + e8.wallet, e1.cash + e1.wallet)       # nothing created or lost
        self.assertAlmostEqual(e8.coin, e1.coin)
        self.assertAlmostEqual(e8.cashflow_gap(2500.0), 0.0, places=6)

    def test_loss_never_moves_wallet(self):
        e = engine(profit_to_wallet=0.8)
        b = e.buy_intent()
        e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        s = e.sell_intent()
        e.apply(make_fill("sell", "maker", 2000.0, s.qty, key=s.key))
        self.assertEqual(e.wallet, 0.0)

    def test_backtest_exposes_wallet_and_reconciles(self):
        df = walk(1500)
        r1 = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT")
        r8 = run_backtest(df, PyramidConfig(k=1.6, profit_to_wallet=0.8), "ETHUSDT")
        self.assertEqual(len(r8["wallet"]), len(df))
        self.assertAlmostEqual(r8["cashflow_gap"], 0.0, places=4)
        w1, w8 = r1["wallet"][-1], r8["wallet"][-1]
        self.assertLessEqual(w8, w1 + 1e-9)
        self.assertTrue(np.all(np.diff(r8["wallet"][~np.isnan(r8["wallet"])]) >= -1e-9))


def sleeve(name, n, cap, wallet_step=0.0, op=None, buffer=0.0, start="2024-01-01", active=True, extra=None):
    t = pd.date_range(start, periods=n, freq="h")
    return {"name": name, "times": t.to_numpy(), "op": np.full(n, cap if op is None else op, float), "wallet": np.arange(n) * wallet_step,
            "active": np.full(n, active), "buffer": np.full(n, buffer, float), "capital": cap, "cashflow_gap": 0.0, "extra": extra or {}}


class TestAggregator(unittest.TestCase):
    END = pd.Timestamp("2024-03-01")

    def test_sync_start_is_latest_first_bar(self):
        a, b = sleeve("A:x", 2000, 100.0), sleeve("B:y", 1900, 100.0, start="2024-01-02")
        self.assertEqual(B.synchronize([a, b], self.END)[0], pd.Timestamp("2024-01-02"))

    def test_no_earn_totals(self):
        n = 24 * 59
        s = [sleeve("A:x", n, 40.0, 0.01), sleeve("B:y", n, 60.0, 0.02, buffer=30.0)]
        m = B.aggregate(s, 0.0, end=self.END)
        self.assertAlmostEqual(m["wallet_total"], (n - 1) * 0.03)
        self.assertAlmostEqual(m["integrity"], (100 + (n - 1) * 0.03) / 100)
        self.assertAlmostEqual(m["min_op_ratio"], 1.0)
        self.assertEqual(m["earn_interest"], 0.0)

    def test_earn_on_b_buffer_only_swept_monthly(self):
        n = 24 * 60
        s = [sleeve("A:x", n, 40.0, buffer=99.0, extra={"idle_reserve": 6.0}), sleeve("B:y", n, 60.0, buffer=30.0)]
        end = pd.Timestamp("2024-03-01")
        m = B.aggregate(s, 0.12, end=end)
        hours = len(B.synchronize(s, end))
        self.assertAlmostEqual(m["earn_interest"] + m["earn_accrued_unswept"], 30.0 * 0.12 * hours / (24 * 365))
        self.assertEqual(m["earn_accrued_unswept"], 0.0)                      # last bar is a month end
        info = B.aggregate(s, 0.12, "B_buffer+A_reserve", end=end)
        self.assertAlmostEqual(info["earn_interest"], 36.0 * 0.12 * hours / (24 * 365))

    def test_consistency_counts_active_months(self):
        n = 24 * 59
        w = np.zeros(n)
        w[24 * 40:] = 5.0                                                    # inflow only in February
        a = sleeve("A:x", n, 100.0)
        a["wallet"] = w
        m = B.aggregate([a], 0.0, end=self.END)
        self.assertEqual((m["active_months"], m["positive_active_months"]), (2, 1))
        self.assertAlmostEqual(m["consistency"], 0.5)

    def test_gates(self):
        n = 24 * 59
        good = {a: B.aggregate([sleeve("A:x", n, 100.0, 0.01)], a, end=self.END) for a in (0.0, 0.035)}
        for m in good.values():
            m["yield"], m["consistency"] = 0.07, 0.9
        stress = {a: dict(m) for a, m in good.items()}
        for m in stress.values():
            m["yield"] = 0.05
        self.assertEqual(B.evaluate(good, stress)["verdict"], "GO")
        weak = {a: {**m, "mdd": 0.3} for a, m in good.items()}
        v = B.evaluate(weak, stress)
        self.assertEqual((v["verdict"], v["gates"]["g1_mdd"]), ("NO-GO", False))
        low = {a: {**m, "min_op_ratio": 0.7} for a, m in good.items()}
        self.assertFalse(B.evaluate(low, stress)["gates"]["g2_operating"])
        st2 = {a: {**m, "yield": 0.04} for a, m in stress.items()}
        self.assertFalse(B.evaluate(good, st2)["gates"]["g5_stress"])


class TestSetup(unittest.TestCase):
    def test_configs_frozen_as_decided(self):
        a = B.config_a()
        self.assertEqual((a.capital, a.x, a.margin_reserve, a.below_d, a.hedge_enabled, a.profit_to_wallet), (40000.0, 0.30, 0.15, "hedge", False, 0.80))
        self.assertEqual((a.w, a.k, a.k_buy, a.k_sell, a.c_atr, a.adx_lock, a.adx_unlock), (168, 2.0, 0.2, 0.2, 0.65, 25.0, 22.0))
        got = {s: B.config_b(s) for s, _ in B.B_COINS}
        self.assertEqual([(c.version, c.step_pct, c.k, c.capital, c.tier.name) for c in got.values()],
                         [("2.1", 0.025, 0.5, 20000.0, "A"), ("2.1", 0.040, 0.5, 20000.0, "B"), ("2.1", 0.040, 0.5, 20000.0, "B")])
        self.assertEqual(len(set(B.all_hashes().values())), 8)
        self.assertEqual(B.config_a(1.5).cost_mult, 1.5)

    def test_holdout_files_refused(self):
        for f in ("data/BTCUSDT_1h_pyr_holdout.csv", "data/SOLUSDT_1h_harv_xs.csv"):
            with self.assertRaises(ValueError):
                B._read(f)


if __name__ == "__main__":
    unittest.main()
