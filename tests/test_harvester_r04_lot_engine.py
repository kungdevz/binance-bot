"""Harvester R4 – lot engine: rung state machine, static base lots, no same-bar round trips, 80/20 split, dust, conservation."""
import ast
import pathlib
import unittest

import numpy as np

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester import ladder as L
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.strategy.harvester.engine import ARMED_BUY, HOLDING_BASE, HOLDING_LOT, SOLD, HarvesterEngine
from grid_bot.strategy.pyramid.fills import make_fill

CAP = 10_000.0
P0 = 100.0
EXACT = F.Filters(step=1e-8, min_qty=1e-8, tick=1e-8, min_notional=5.0)
TOL = 1e-9


def start(symbol="ETHUSDT", step=0.04, k=0.0, flt=EXACT, p0=P0, bar=0):
    cfg = HarvesterConfig(symbol, step, k)
    e = HarvesterEngine(cfg, cash=CAP, flt=flt)
    lad = L.build(cfg, p0, flt=flt)
    qty = L.floor_to(lad.x_init_usdt / p0, flt.step)
    base = make_fill("buy", "taker", p0, qty)
    e.open_cycle(lad, base, bar)
    return e, lad


def bar(e, t, o, h, l, c):
    return e.run_bar(t, o, h, l, c)


def conserved(e):
    """cash + reserve + wallet = capital - cost of held coin + sum realized (exact identity)."""
    return abs(e.cash + e.reserve + e.wallet - (CAP - e.cost_held() + e.realized))


class TestOpenCycle(unittest.TestCase):
    def test_base_lots_and_rungs_armed(self):
        e, lad = start()
        self.assertEqual(len(e.base), 5)
        self.assertEqual(len(e.rungs), 12)
        self.assertTrue(all(b.state == HOLDING_BASE for b in e.base))
        self.assertTrue(all(r.state == ARMED_BUY for r in e.rungs))
        self.assertAlmostEqual(sum(b.coin for b in e.base) + e.dust.coin, 10.0 * 0.999, places=9)
        self.assertAlmostEqual(e.cash, CAP - 1000.0, places=9)
        self.assertLess(conserved(e), TOL)

    def test_orders_wait_one_bar(self):
        e, _ = start(bar=0)
        self.assertEqual(bar(e, 0, 100, 200, 10, 100), [])          # same bar as creation: nothing fills


class TestRungs(unittest.TestCase):
    def test_buy_sell_rearm(self):
        e, lad = start()
        r1 = lad.rungs[0]
        f = bar(e, 1, 100, 100, r1.buy_price * 0.999, r1.buy_price * 0.9995)
        self.assertEqual([x.side for x in f], ["buy"])
        self.assertEqual(e.rungs[0].state, HOLDING_LOT)
        self.assertAlmostEqual(f[0].price, r1.buy_price)
        self.assertLessEqual(r1.qty * 0.999 - e.rungs[0].lot_coin, 1e-8 + 1e-15)           # floored to the 1e-8 step
        f = bar(e, 2, r1.buy_price, r1.sell_price * 1.001, r1.buy_price, r1.sell_price)
        self.assertEqual([x.side for x in f], ["sell"])
        self.assertEqual((e.rungs[0].state, e.rungs[0].cycles), (ARMED_BUY, 1))
        self.assertAlmostEqual(f[0].price, r1.sell_price)
        self.assertLess(conserved(e), TOL)

    def test_no_same_bar_round_trip(self):
        e, lad = start()
        r1 = lad.rungs[0]
        f = bar(e, 1, 100, r1.sell_price * 1.01, r1.buy_price * 0.99, r1.sell_price * 1.005)   # down bar? c<o: O-H-L-C
        sides = [x.side for x in f]
        self.assertIn("buy", sides)
        self.assertEqual(e.rungs[0].state, HOLDING_LOT)                  # the paired sell waits for the next bar
        f = bar(e, 2, r1.buy_price, r1.buy_price, r1.buy_price * 0.999, r1.buy_price)
        self.assertNotIn("sell", [x.side for x in f])
        f = bar(e, 3, r1.buy_price, r1.sell_price * 1.01, r1.buy_price * 0.95, r1.sell_price)  # up bar: O-L-H-C
        self.assertEqual([x.side for x in f].count("sell"), 1)           # sells; the re-armed buy waits for bar 4
        self.assertEqual(e.rungs[0].state, ARMED_BUY)
        self.assertEqual(e.rungs[0].since, 3)

    def test_deep_rungs_bounce_while_upper_rungs_underwater(self):
        e, lad = start()
        r = lad.rungs
        low5 = r[4].buy_price * 0.999
        bar(e, 1, 100, 100, low5, low5)                                  # fills rungs 1..5
        self.assertEqual([x.state for x in e.rungs[:6]], [HOLDING_LOT] * 5 + [ARMED_BUY])
        t = 2
        for _ in range(4):                                               # bounce between rung 5 buy and its sell
            bar(e, t, low5, r[4].sell_price * 1.001, low5, r[4].sell_price); t += 1
            bar(e, t, r[4].sell_price, r[4].sell_price, low5, low5); t += 1
        self.assertGreaterEqual(e.rungs[4].cycles, 3)
        self.assertTrue(all(x.state == HOLDING_LOT and x.cycles == 0 for x in e.rungs[:3]))   # upper rungs stay underwater
        self.assertGreater(e.wallet, 0)
        self.assertLess(conserved(e), TOL)
        self.assertAlmostEqual(e.cashflow_gap(CAP, low5), 0.0, delta=1e-9)

    def test_gap_down_fills_at_open_as_taker(self):
        e, lad = start()
        o = lad.rungs[2].buy_price * 0.99                               # below rungs 1..3
        f = bar(e, 1, o, o, o * 0.999, o)
        self.assertEqual([x.kind for x in f[:3]], ["gap"] * 3)
        self.assertTrue(all(abs(x.price - o) < 1e-9 for x in f[:3]))
        self.assertEqual(e.taker_fills, 1 + 3)                           # base + 3 gaps


class TestBaseLots(unittest.TestCase):
    def test_one_shot_sales_never_rebought(self):
        e, lad = start()
        top = lad.base_lots[-1].sell_price
        f = bar(e, 1, 100, top * 1.001, 100, top)
        self.assertEqual([x.side for x in f], ["sell"] * 5)
        self.assertTrue(all(b.state == SOLD for b in e.base))
        f = bar(e, 2, top, top, 95, 95)
        self.assertTrue(all(x.side == "buy" for x in f) or f == [])
        self.assertTrue(all(b.state == SOLD for b in e.base))            # no base re-buy
        self.assertEqual(sum(c.kind == "base" for c in e.closes), 5)

    def test_sells_never_cancelled_in_rally(self):
        e, lad = start()
        prices = [lot.sell_price for lot in lad.base_lots]
        t, p = 1, 100.0
        for target in prices:
            bar(e, t, p, target * 1.001, p, target)
            t, p = t + 1, target
        self.assertEqual(sum(b.state == SOLD for b in e.base), 5)


class TestSplit(unittest.TestCase):
    def test_80_20_and_principal(self):
        e, lad = start()
        r1 = lad.rungs[0]
        bar(e, 1, 100, 100, r1.buy_price * 0.999, r1.buy_price)
        cash_after_buy = e.cash
        cost = e.rungs[0].lot_cost
        bar(e, 2, r1.buy_price, r1.sell_price * 1.001, r1.buy_price, r1.sell_price)
        c = e.closes[-1]
        self.assertAlmostEqual(c.realized, c.proceeds - cost, places=9)
        self.assertGreater(c.realized, 0)
        self.assertAlmostEqual(c.to_wallet, 0.8 * c.realized, places=12)
        self.assertAlmostEqual(c.to_reserve, 0.2 * c.realized, places=12)
        self.assertAlmostEqual(e.cash - cash_after_buy, cost, places=9)  # exact principal back
        self.assertAlmostEqual(e.wallet, c.to_wallet, places=12)
        self.assertAlmostEqual(e.reserve, c.to_reserve, places=12)
        # the re-armed rung keeps its full planned notional
        self.assertAlmostEqual(e.rungs[0].qty * e.rungs[0].buy_price, r1.notional, places=9)

    def test_wallet_never_funds_orders(self):
        e, lad = start()
        e.wallet = 1e9
        e.cash = 10.0                                                    # less than any rung
        self.assertIsNone(e.best_buy())

    def test_cash_never_below_buffer(self):
        e, lad = start()
        rng = np.random.default_rng(1)
        p, t = 100.0, 1
        for _ in range(3000):
            c = max(p * np.exp(rng.normal(0, 0.03)), 20.0)
            h, l = max(p, c) * (1 + rng.uniform(0, 0.01)), min(p, c) * (1 - rng.uniform(0, 0.01))
            bar(e, t, p, h, l, c)
            self.assertGreaterEqual(e.cash, lad.buffer_usdt - 0.01)
            self.assertLessEqual(e.cost_held(), CAP * 0.40 + 0.01)       # exposure ceiling at cost
            self.assertGreaterEqual(e.cash, -TOL)
            p, t = c, t + 1
        self.assertLess(conserved(e), 1e-6)
        self.assertAlmostEqual(e.cashflow_gap(CAP, p), 0.0, delta=1e-6)
        self.assertGreater(len(e.closes), 50)
        self.assertTrue(all(c.realized > 0 for c in e.closes if not c.taker))  # every maker close is profitable


class TestDustAndRounding(unittest.TestCase):
    def test_dust_pooled_and_attached_btc(self):
        e, lad = start("BTCUSDT", 0.025, flt=F.get("BTCUSDT"), p0=87_654.32)
        f = F.get("BTCUSDT")
        for b in e.base:
            self.assertAlmostEqual(b.coin / f.step, round(b.coin / f.step), places=6)
        r = lad.rungs
        t = 1
        p = 87_654.32
        for i in range(6):                                               # several buys create dust
            low = r[i].buy_price * 0.999
            bar(e, t, p, p, low, low); t += 1; p = low
        for x in e.rungs[:6]:
            self.assertAlmostEqual(x.lot_coin / f.step, round(x.lot_coin / f.step), places=6)   # sells are whole steps
        self.assertLess(e.dust.coin, f.step + 1e-15)
        self.assertLess(conserved(e), TOL)
        self.assertAlmostEqual(e.coin_held(), sum(x.lot_coin for x in e.rungs) + sum(b.coin for b in e.base) + e.dust.coin)

    def test_coin_conservation(self):
        e, lad = start("BTCUSDT", 0.015, flt=F.get("BTCUSDT"), p0=50_000.0)
        bought = sum(b.coin for b in e.base) + e.dust.coin
        rng = np.random.default_rng(3)
        p, t, sold = 50_000.0, 1, 0.0
        for _ in range(2000):
            c = p * np.exp(rng.normal(0, 0.02))
            fl = bar(e, t, p, max(p, c) * 1.003, min(p, c) * 0.997, c)
            bought += sum(x.coin_delta for x in fl if x.side == "buy")
            sold += sum(x.qty for x in fl if x.side == "sell")
            p, t = c, t + 1
        self.assertAlmostEqual(bought - sold, e.coin_held(), delta=1e-9)
        self.assertLess(conserved(e), 1e-6)


class TestLifecycleAndImports(unittest.TestCase):
    def test_cancel_only_when_flat(self):
        e, lad = start()
        with self.assertRaises(RuntimeError):
            e.cancel_buys()
        top = lad.base_lots[-1].sell_price
        bar(e, 1, 100, top * 1.001, 100, top)
        e.cancel_buys()
        self.assertFalse(e.active)
        self.assertEqual(bar(e, 2, 90, 90, 1, 1), [])

    def test_engine_imports(self):
        src = (pathlib.Path(__file__).resolve().parents[1] / "grid_bot/strategy/harvester/engine.py").read_text()
        mods = [n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom) and n.module]
        self.assertTrue(all("base_strategy" not in m and "database" not in m for m in mods))

    def test_deterministic(self):
        def run():
            e, _ = start()
            rng = np.random.default_rng(7)
            p, out = 100.0, []
            for t in range(1, 800):
                c = p * np.exp(rng.normal(0, 0.03))
                out += [(x.side, round(x.price, 10)) for x in bar(e, t, p, max(p, c) * 1.01, min(p, c) * 0.99, c)]
                p = c
            return out, e.wallet
        self.assertEqual(run(), run())


if __name__ == "__main__":
    unittest.main()
