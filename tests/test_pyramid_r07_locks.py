"""Pyramid grid R7 – locks: state machine, virtual crossings, skipped queues, bulk fills, counters."""
import sys
import pathlib
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_pyramid_r06_engine import engine, walk  # noqa: E402

from grid_bot.strategy.pyramid.config import PyramidConfig  # noqa: E402
from grid_bot.strategy.pyramid.engine import BacktestPyramidIO  # noqa: E402
from grid_bot.strategy.pyramid.session import run_backtest  # noqa: E402
from grid_bot.strategy.pyramid.fills import slippage  # noqa: E402
from grid_bot.strategy.pyramid.state_machine import S1, S2, S3, lock_signal, next_state, unlock_ok  # noqa: E402

CFG = PyramidConfig()


def ind(**kw):
    base = dict(adx=20.0, adx_prev=20.0, adx_prev2=20.0, plus_di=20.0, minus_di=20.0, d_atr=0.0, atr_4h=1.0, atr_4h_mean50=1.0)
    base.update(kw)
    return base


STRONG_BEAR = dict(adx=30.0, adx_prev=28.0, plus_di=10.0, minus_di=30.0)
STRONG_BULL = dict(adx=30.0, adx_prev=28.0, plus_di=30.0, minus_di=10.0)


class TestStateMachine(unittest.TestCase):
    def test_manual_case1_gives_s2(self):
        row = ind(adx=25.29, adx_prev=24.10, plus_di=15.79, minus_di=37.46, d_atr=-1.15, atr_4h=38.25, atr_4h_mean50=38.0)
        self.assertEqual(next_state(S1, row, CFG), S2)

    def test_lock_conditions(self):
        self.assertEqual(lock_signal(ind(d_atr=-2.6), CFG), "B")
        self.assertEqual(lock_signal(ind(d_atr=2.6), CFG), "S")
        self.assertEqual(lock_signal(ind(**STRONG_BEAR), CFG), "B")
        self.assertEqual(lock_signal(ind(**STRONG_BULL), CFG), "S")
        self.assertIsNone(lock_signal(ind(d_atr=-2.5), CFG))                       # boundary is not a shock
        self.assertIsNone(lock_signal(ind(adx=30.0, adx_prev=30.0, minus_di=30.0), CFG))  # not rising
        self.assertIsNone(lock_signal(ind(adx=24.9, adx_prev=20.0, minus_di=30.0), CFG))  # below 25
        self.assertIsNone(lock_signal(ind(adx=float("nan")), CFG))

    def test_shock_priority(self):
        self.assertEqual(lock_signal(ind(d_atr=2.6, **STRONG_BEAR), CFG), "S")     # shock sell beats ADX buy
        self.assertEqual(lock_signal(ind(d_atr=-2.6, **STRONG_BULL), CFG), "B")
        self.assertEqual(next_state(S1, ind(d_atr=2.6, **STRONG_BEAR), CFG), S3)

    def test_unlock_blocked_by_shock(self):
        self.assertFalse(unlock_ok(ind(d_atr=-2.6), CFG))
        self.assertFalse(unlock_ok(ind(d_atr=2.6), CFG))
        self.assertTrue(unlock_ok(ind(d_atr=2.5), CFG))
        self.assertEqual(next_state(S2, ind(d_atr=-2.6), CFG), S2)

    def test_unlock_needs_calm_atr(self):
        self.assertFalse(unlock_ok(ind(atr_4h=1.2), CFG))
        self.assertTrue(unlock_ok(ind(atr_4h=1.15), CFG))

    def test_unlock_adx_branches_and_hysteresis(self):
        self.assertTrue(unlock_ok(ind(adx=21.9), CFG))
        self.assertFalse(unlock_ok(ind(adx=23.0, adx_prev=23.0, adx_prev2=23.0), CFG))     # 22..25 band: stay
        self.assertTrue(unlock_ok(ind(adx=26.0, adx_prev=28.0, adx_prev2=30.0), CFG))      # falling 2 bars
        self.assertFalse(unlock_ok(ind(adx=26.0, adx_prev=28.0, adx_prev2=27.0), CFG))
        self.assertEqual(next_state(S2, ind(adx=23.0, adx_prev=23.0, adx_prev2=23.0), CFG), S2)
        self.assertEqual(next_state(S3, ind(adx=23.0, adx_prev=23.0, adx_prev2=23.0), CFG), S3)

    def test_every_transition(self):
        calm, bear, bull = ind(), ind(**STRONG_BEAR), ind(**STRONG_BULL)
        table = [(S1, calm, S1), (S1, bear, S2), (S1, bull, S3),
                 (S2, calm, S1), (S2, bear, S2), (S2, bull, S3),
                 (S3, calm, S1), (S3, bear, S2), (S3, bull, S3)]
        for prev, row, want in table:
            self.assertEqual(next_state(prev, row, CFG), want, (prev, want))

    def test_hold_state_with_nan(self):
        nan = ind(adx=float("nan"), d_atr=float("nan"))
        for s in (S1, S2, S3):
            self.assertEqual(next_state(s, nan, CFG), s)


def bar(e, io, o, h, l, c):
    return io.run_bar(e, o, h, l, c)


class TestVirtualAndBulk(unittest.TestCase):
    def setUp(self):
        self.e = engine(k=0.0)
        self.e.set_context(60.0, 2500.0, 6000.0)
        self.io = BacktestPyramidIO()

    def test_virtual_buys_move_p_not_cash_or_coin(self):
        e = self.e
        e.set_state(S2, 0)
        cash, coin = e.cash, e.coin
        real = bar(e, self.io, 2500, 2500, 2390, 2395)
        self.assertEqual(real, [])
        self.assertEqual((e.cash, e.coin), (cash, coin))
        self.assertEqual(e.p, -2)
        self.assertEqual([q.qty for q in e.queue_buy], e.q_buy[:2])
        self.assertEqual(e.virtual_crossings, 2)
        self.assertAlmostEqual(e.b_level(), 2500 * 0.98 ** 3, 6)

    def test_no_buy_trigger_beyond_unlocked_levels_changes(self):
        e = self.e
        e.set_state(S2, 0)
        bar(e, self.io, 2500, 2500, 2390, 2395)
        self.assertEqual(e.stack, [])

    def test_bulk_buy_after_unlock_pays_taker_and_slippage(self):
        e = self.e
        e.set_state(S2, 0)
        bar(e, self.io, 2500, 2500, 2390, 2395)           # two levels queued, p = -2, B = 2500*0.98^3
        e.set_state(S1, 5)
        trig = float(f"{np.floor(2500 * 0.98 ** 3 * 100) / 100:.2f}")
        fills = bar(e, self.io, 2395, 2395, 2340, 2345)   # reaches the next trigger
        self.assertEqual(fills[0].kind, "bulk")
        total = sum(e.q_buy[:3])
        self.assertAlmostEqual(fills[0].qty, total, 3)
        s = slippage("ETHUSDT", fills[0].qty, 60.0, 2500.0, 6000.0)
        self.assertAlmostEqual(fills[0].price, trig * (1 + s), 6)
        self.assertAlmostEqual(fills[0].fee, fills[0].qty * 0.001)
        self.assertEqual(len(e.stack), 3)                  # one lot per level
        self.assertEqual([l.p for l in e.stack], [-1, -2, -3])
        self.assertEqual(e.queue_buy, [])
        self.assertEqual(e.bulk_orders, 1)
        self.assertGreater(e.bulk_slip_cost, 0)
        self.assertAlmostEqual(e.cashflow_gap(2345.0), 0.0, delta=0.01)

    def test_direct_switch_frees_buy_side(self):
        e = self.e
        e.set_state(S2, 0)
        bar(e, self.io, 2500, 2500, 2390, 2395)
        e.set_state(S3, 3)                                # S2 -> S3: buy side free again, queue waits
        self.assertEqual(len(e.queue_buy), 2)
        fills = bar(e, self.io, 2395, 2395, 2340, 2345)
        self.assertEqual(fills[0].kind, "bulk")
        self.assertEqual(e.queue_buy, [])

    def test_virtual_sells_then_bulk_sell(self):
        e = self.e
        for _ in range(2):                                # two real lots at p = -2
            b = e.buy_intent()
            from grid_bot.strategy.pyramid.fills import make_fill
            e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))
        cash, coin, base = e.cash, e.coin, e.base_coin
        e.set_state(S3, 0)
        real = bar(e, self.io, 2400, 2520, 2400, 2515)    # climbs through two sell levels
        self.assertEqual(real, [])
        self.assertEqual((e.cash, e.coin), (cash, coin))
        self.assertEqual(e.p, 0)
        self.assertEqual(len(e.queue_sell), 2)
        e.set_state(S1, 9)
        fills = bar(e, self.io, 2515, 2570, 2515, 2565)
        self.assertEqual(fills[0].kind, "bulk")
        self.assertEqual(e.stack, [])                      # both lots sold
        self.assertLess(e.base_coin, base)                 # plus layer 1 from base
        self.assertGreater(e.realized, 0)
        self.assertAlmostEqual(e.cashflow_gap(2565.0), 0.0, delta=0.01)

    def test_sell_blocked_below_lot_level(self):
        e = self.e
        from grid_bot.strategy.pyramid.fills import make_fill
        b = e.buy_intent()
        e.apply(make_fill("buy", "maker", b.price, b.qty, key=b.key))   # lot at p = -1
        e.set_state(S2, 0)
        bar(e, self.io, 2450, 2450, 2390, 2395)           # virtual buy: p = -2
        self.assertIsNone(e.sell_intent())                 # no lot sells at a lower level than its own


class TestCounters(unittest.TestCase):
    def test_activations_and_relock(self):
        e = engine()
        e.set_state(S2, 10)
        e.set_state(S3, 11)
        e.set_state(S1, 20)
        e.set_state(S2, 30)        # 10 h after unlock: re-lock
        e.set_state(S1, 40)
        e.set_state(S3, 100)       # 60 h after unlock: not a re-lock
        self.assertEqual((e.lock_buy_activations, e.lock_sell_activations), (2, 2))
        self.assertEqual(e.relocks_24h, 1)


class TestRun(unittest.TestCase):
    def test_locks_on_gap_zero_and_events(self):
        df = walk(seed=1, vol=1.5)
        r = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT")
        e = r["engine"]
        self.assertGreater(len(r["events"]), 0)
        self.assertGreater(e.virtual_crossings, 0)
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=0.01)
        self.assertEqual(sum(r["hours"].values()) - r["hours"]["SUB"], len(df) - r["start"] - 1)
        for seed in (2, 5):
            rr = run_backtest(walk(seed=seed, vol=1.5), PyramidConfig(k=1.6), "ETHUSDT")
            self.assertAlmostEqual(rr["cashflow_gap"], 0.0, delta=0.01, msg=seed)
            self.assertGreaterEqual(rr["engine"].cash, -1e-9)

    def test_locks_off_is_r6(self):
        df = walk(seed=1, vol=1.5)
        r = run_backtest(df, PyramidConfig(k=1.6, locks_enabled=False), "ETHUSDT")
        e = r["engine"]
        self.assertEqual(r["events"], [])
        self.assertEqual((e.hours[S2], e.hours[S3], e.virtual_crossings, e.bulk_orders), (0, 0, 0, 0))

    def test_deterministic_with_locks(self):
        df = walk(seed=1, vol=1.5)
        a, b = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT"), run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT")
        self.assertEqual(a["equity"].tobytes(), b["equity"].tobytes())
        self.assertEqual(a["events"], b["events"])


if __name__ == "__main__":
    unittest.main()
