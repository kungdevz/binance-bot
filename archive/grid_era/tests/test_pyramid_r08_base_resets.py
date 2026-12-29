"""Pyramid grid R8 – S0 base build, S4 resets, sub-grid on the wallet, merge, ledger across resets."""
import ast
import pathlib
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))

from grid_bot.strategy.pyramid.config import PyramidConfig  # noqa: E402
from grid_bot.strategy.pyramid.fills import make_fill  # noqa: E402
from grid_bot.strategy.pyramid.session import FROZEN, GRID, S0, PyramidSession, run_backtest  # noqa: E402
from grid_bot.strategy.pyramid.state_machine import S1, S2, base_ok  # noqa: E402

PKG = pathlib.Path(__file__).resolve().parents[1] / "grid_bot" / "strategy" / "pyramid"


def row(**kw):
    r = dict(adx=15.0, adx_prev=15.0, adx_prev2=15.0, plus_di=15.0, minus_di=15.0, d_atr=-0.5, atr_4h=100 * 0.02 / 0.65,
             atr_4h_mean50=3.0, atr_1h=1.0, natr_w=0.1, volume=5000.0)
    r.update(kw)
    return r


BEAR = dict(adx=30.0, adx_prev=28.0, plus_di=10.0, minus_di=30.0)


def sess(x=0.5, **kw):
    s = PyramidSession(PyramidConfig(x=x, k=1.6, **kw), "ETHUSDT")
    s.main.set_context(1.0, 100.0, 5000.0)
    return s


def grid_sess(**kw):
    """Main grid running at P0 100 with 5 coin (cost 500) and 500 cash. T = 108.70, D = 92, M = 2%."""
    s = sess(**kw)
    m = s.main
    m.cash, m.base_coin, m.base_cost = 500.0, 5.0, 500.0
    m.recenter(100.0, 100.0, 0.1, 100 * 0.02 / 0.65)
    s.phase = GRID
    return s


class TestBaseOk(unittest.TestCase):
    def test_qualifying_bar(self):
        cfg = PyramidConfig()
        self.assertTrue(base_ok(row(), cfg))
        self.assertTrue(base_ok(row(d_atr=0.0), cfg))
        self.assertFalse(base_ok(row(d_atr=0.1), cfg))
        self.assertFalse(base_ok(row(**BEAR), cfg))                       # strong downtrend
        self.assertTrue(base_ok(row(adx=30.0, adx_prev=30.0, minus_di=30.0), cfg))  # ADX not rising
        self.assertFalse(base_ok(row(d_atr=float("nan")), cfg))


class TestS0(unittest.TestCase):
    def test_tranche_only_on_qualifying_bars(self):
        s = sess()
        s.start(0, 100.0, row(d_atr=1.0), 100.0)
        self.assertIsNone(s.pending)
        s.close_bar(1, 100.0, row(**BEAR), 100.0)
        self.assertIsNone(s.pending)
        s.close_bar(2, 100.0, row(), 100.0)
        self.assertEqual(s.pending, (100.0, 0.5))                        # 10% of 0.5 x 1000 = 50 USDT

    def test_tranche_fill_next_bar_with_spread_and_coin_fee(self):
        s = sess()
        s.start(0, 100.0, row(), 100.0)
        self.assertEqual(s.run_bar(100, 101, 99.98, 100), [])            # 99.98 > 100 x (1 - 0.0003): no penetration
        s.close_bar(1, 100.0, row(), 100.0)
        fills = s.run_bar(100, 101, 99.5, 100)
        self.assertEqual(len(fills), 1)
        self.assertAlmostEqual(fills[0].price, 100 * 1.00015)
        m = s.main
        self.assertAlmostEqual(m.base_coin, 0.5 * 0.999)
        self.assertAlmostEqual(m.base_cost, 0.5 * 100 * 1.00015)
        self.assertAlmostEqual(m.cash, 1000 - m.base_cost)
        self.assertIsNone(s.pending)                                      # lives one bar only

    def test_unfilled_tranche_is_cancelled(self):
        s = sess()
        s.start(0, 100.0, row(), 100.0)
        s.run_bar(100, 101, 99.98, 100)
        self.assertIsNone(s.pending)
        self.assertEqual(s.main.base_coin, 0.0)

    def test_target_excludes_wallet(self):
        a, b = sess(), sess()
        b.main.wallet = 5000.0
        a.start(0, 100.0, row(), 100.0)
        b.start(0, 100.0, row(), 100.0)
        self.assertEqual(a.pending, b.pending)

    def test_done_when_target_reached(self):
        s = sess()
        s.start(0, 100.0, row(), 100.0)
        s.main.cash, s.main.base_coin, s.main.base_cost = 500.0, 5.0, 500.0
        s.close_bar(1, 100.0, row(), 100.0)
        self.assertEqual((s.phase, s.s0_done, s.s0_timeouts), (GRID, 1, 0))
        self.assertIsNotNone(s.main.plan)

    def test_timeout_starts_grid_with_held_coin(self):
        s = sess(s0_timeout_bars=3)
        s.start(0, 100.0, row(d_atr=1.0), 100.0)
        for t in range(1, 4):
            s.run_bar(100, 100, 100, 100)
            s.close_bar(t, 100.0, row(d_atr=1.0), 100.0)
        self.assertEqual((s.phase, s.s0_timeouts), (GRID, 1))
        self.assertEqual(s.main.base_coin, 0.0)                           # grid starts with whatever coin is held

    def test_x_zero_skips_s0(self):
        s = sess(x=0.0)
        s.start(0, 100.0, row(d_atr=3.0), 100.0)
        self.assertEqual(s.phase, GRID)
        self.assertIsNone(s.pending)


class TestUpperReset(unittest.TestCase):
    def test_no_sale_and_recenter(self):
        s = grid_sess()
        m = s.main
        cash, coin, cost = m.cash, m.coin, m.base_cost
        s.close_bar(5, 110.0, row(), 105.0)
        self.assertEqual((s.upper_resets, s.phase), (1, GRID))            # coin value 550 >= 0.5 x 1050
        self.assertEqual((m.cash, m.coin, m.base_cost), (cash, coin, cost))
        self.assertEqual(m.p0, 110.0)
        self.assertEqual(m.p, 0)

    def test_goes_to_s0_when_coin_value_below_target(self):
        s = grid_sess(x=0.9)
        s.close_bar(5, 110.0, row(), 105.0)
        self.assertEqual(s.phase, S0)

    def test_no_repeat_when_range_stays_below_price(self):
        s = grid_sess()
        s.close_bar(5, 120.0, row(natr_w=0.02), 100.0)                    # new T = 100/(1-0.016) < P0 = 120
        self.assertEqual(s.upper_resets, 1)
        s.close_bar(6, 121.0, row(natr_w=0.02), 100.0)
        self.assertEqual(s.upper_resets, 1)

    def test_lots_merge_at_cost(self):
        s = grid_sess()
        m = s.main
        b = m.buy_intent()
        m.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        coin, cost = m.coin, m.remaining_cost
        s.close_bar(5, 110.0, row(), 105.0)
        self.assertEqual(m.stack, [])
        self.assertAlmostEqual(m.coin, coin)
        self.assertAlmostEqual(m.remaining_cost, cost)


class TestLowerResetAndSub(unittest.TestCase):
    def test_empty_wallet_freezes_without_sub(self):
        s = grid_sess()
        s.close_bar(5, 90.0, row(), 100.0)
        self.assertEqual((s.phase, s.lower_resets, s.sub_too_small), (FROZEN, 1, 1))
        self.assertIsNone(s.sub)

    def test_wallet_below_one_order_makes_no_sub(self):
        s = grid_sess()
        s.main.wallet = 4.0
        s.close_bar(5, 90.0, row(), 100.0)
        self.assertIsNone(s.sub)
        self.assertEqual(s.main.wallet, 4.0)

    def test_main_never_sells_while_frozen(self):
        s = grid_sess()
        m = s.main
        s.close_bar(5, 90.0, row(), 100.0)
        before = (m.cash, m.coin, m.base_cost, m.p)
        self.assertEqual(s.run_bar(90, 140, 80, 120), [])
        self.assertEqual((m.cash, m.coin, m.base_cost, m.p), before)

    def test_sub_spends_wallet_only(self):
        s = grid_sess()
        m = s.main
        m.wallet = 100.0
        s.close_bar(5, 90.0, row(), 100.0)
        sub = s.sub
        self.assertIsNotNone(sub)
        self.assertEqual((sub.cash, m.wallet, sub.p0), (100.0, 0.0, 90.0))
        cash, coin = m.cash, m.coin
        fills = s.run_bar(90, 90, 80, 82)
        self.assertGreater(len(fills), 0)
        self.assertLess(sub.cash, 100.0)
        self.assertGreater(sub.coin, 0)
        self.assertEqual((m.cash, m.coin), (cash, coin))
        self.assertEqual(sub.base_coin, 0.0)                              # X = 0: nothing to sell above P0

    def test_sub_follows_own_lock_state(self):
        s = grid_sess()
        s.main.wallet = 100.0
        s.close_bar(5, 90.0, row(), 100.0)
        s.close_bar(6, 89.0, row(**BEAR), 100.0)
        self.assertEqual(s.sub.state, S2)
        self.assertEqual(s.events, [])                                    # sub transitions are not main events

    def test_no_flapping_at_d(self):
        s = grid_sess(x=0.3)
        s.close_bar(5, 90.0, row(), 100.0)
        self.assertAlmostEqual(s.frozen_d, 92.0)
        s.close_bar(6, 93.8, row(), 100.0)                                # D x 1.02 = 93.84
        self.assertEqual((s.phase, s.returns), (FROZEN, 0))
        s.close_bar(7, 93.85, row(), 100.0)
        self.assertEqual((s.phase, s.returns), (GRID, 1))
        self.assertEqual(s.main.p0, 93.85)

    def test_return_merges_sub_lots_at_cost(self):
        s = grid_sess()
        m = s.main
        m.wallet = 100.0
        s.close_bar(5, 90.0, row(), 100.0)
        s.run_bar(90, 90, 80, 82)
        sub = s.sub
        lots_coin, lots_cost = sum(l.coin for l in sub.stack), sum(l.cost for l in sub.stack)
        sub_cash = sub.cash
        eq_before = s.equity(95.0)
        base_coin, base_cost = m.base_coin, m.base_cost
        s.close_bar(7, 95.0, row(), 100.0)
        self.assertIsNone(s.sub)
        self.assertAlmostEqual(m.coin, base_coin + lots_coin)
        self.assertAlmostEqual(m.base_cost, base_cost + lots_cost)
        self.assertAlmostEqual(m.wallet, sub_cash)
        self.assertAlmostEqual(s.equity(95.0), eq_before)                 # a merge moves cost and coin, not equity


class TestRuns(unittest.TestCase):
    @staticmethod
    def swing(n=6000, seed=4):
        rng = np.random.default_rng(seed)
        base = 100 * np.exp(np.r_[np.linspace(0, -0.5, n // 3), np.linspace(-0.5, 0.15, n // 3), np.linspace(0.15, -0.3, n - 2 * (n // 3))])
        c = base * np.exp(rng.normal(0, 0.01, n).cumsum() * 0.3)
        o = np.r_[c[0], c[:-1]]
        h = np.maximum(o, c) * (1 + rng.uniform(0.001, 0.006, n))
        l = np.minimum(o, c) * (1 - rng.uniform(0.001, 0.006, n))
        v = rng.uniform(100, 500, n)
        return pd.DataFrame({"Time": pd.date_range("2024-01-01", periods=n, freq="h"), "Open": o, "High": h, "Low": l,
                             "Close": c, "Volume": v, "QuoteVolume": v * (h + l + c) / 3})

    def test_gap_zero_across_resets(self):
        seen = [0, 0, 0, 0]
        for seed in (4, 5, 6):
            r = run_backtest(self.swing(seed=seed), PyramidConfig(k=1.6), "ETHUSDT")
            s = r["session"]
            self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01, msg=seed)
            seen = [seen[0] + s.upper_resets, seen[1] + s.lower_resets, seen[2] + s.returns, seen[3] + s.sub_created]
            for e in s.engines():
                self.assertGreaterEqual(e.cash, -1e-9)
                self.assertGreaterEqual(e.base_coin, -1e-9)
        self.assertGreater(seen[0], 0)
        self.assertGreater(seen[1], 0)
        self.assertGreater(seen[2], 0)

    def test_hours_add_up(self):
        df = self.swing()
        r = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT")
        h = r["hours"]
        self.assertEqual(h["S0"] + h["GRID"] + h["FROZEN"], len(df) - r["start"] - 1)

    def test_x_zero_run_has_no_base_fills(self):
        r = run_backtest(self.swing(), PyramidConfig(k=1.6, x=0.0), "ETHUSDT")
        self.assertEqual(r["session"].base_fills, 0)
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)

    def test_deterministic_and_no_look_ahead(self):
        df = self.swing()
        cfg = PyramidConfig(k=1.6)
        a, b = run_backtest(df, cfg, "ETHUSDT"), run_backtest(df, cfg, "ETHUSDT")
        self.assertEqual(a["equity"].tobytes(), b["equity"].tobytes())
        t = 3000
        alt = df.copy()
        alt.loc[t + 1:, ["Open", "High", "Low", "Close"]] *= 1.4
        c = run_backtest(alt, cfg, "ETHUSDT")
        np.testing.assert_array_equal(a["equity"][:t + 1], c["equity"][:t + 1])

    def test_resets_off_never_resets(self):
        r = run_backtest(self.swing(), PyramidConfig(k=1.6, resets_enabled=False), "ETHUSDT")
        s = r["session"]
        self.assertEqual((s.upper_resets, s.lower_resets), (0, 0))
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)

    def test_speed(self):
        import time
        df = self.swing(n=43800)
        t0 = time.time()
        r = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT")
        self.assertLess(time.time() - t0, 5.0)
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)


class TestImports(unittest.TestCase):
    def test_import_ban(self):
        tree = ast.parse((PKG / "session.py").read_text())
        for n in ast.walk(tree):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []
            for m in names:
                self.assertNotIn("base_strategy", m)
                self.assertNotIn("database", m)


if __name__ == "__main__":
    unittest.main()
