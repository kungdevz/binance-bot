"""Harvester R5 – cycles: warm-up gating, entry at open_{t+1}, sell-out, reserve roll, multi-cycle, floor rule, conservation."""
import math
import unittest

import numpy as np
import pandas as pd

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.strategy.harvester.session import ACTIVE, WAIT, run, taker_slippage

CAP = 10_000.0
EXACT = F.Filters(step=1e-8, min_qty=1e-8, tick=1e-8, min_notional=5.0)


def frame(closes, spread=0.002, start="2024-01-01"):
    c = np.asarray(closes, float)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + spread)
    l = np.minimum(o, c) * (1 - spread)
    v = np.full(len(c), 1e6)
    return pd.DataFrame({"Time": pd.date_range(start, periods=len(c), freq="h"), "Open": o, "High": h, "Low": l, "Close": c,
                         "Volume": v, "QuoteVolume": v * c})


def ind(d_atr, n, atr=0.0):
    d = np.full(n, np.nan) if d_atr is None else np.asarray(d_atr, float)
    return pd.DataFrame({"d_atr": d, "atr_1h": np.full(n, atr)})


def ramp(*pts):
    """Piecewise-linear hourly closes through (price, hours) points."""
    out = [pts[0][0]]
    for (p, n) in pts[1:]:
        out += list(np.linspace(out[-1], p, n + 1)[1:])
    return out


class TestEntry(unittest.TestCase):
    def test_warmup_gating(self):
        cl = [100.0] * 300
        d = np.r_[np.full(150, np.nan), np.full(150, -0.5)]
        r = run(frame(cl), HarvesterConfig("ETHUSDT", 0.04), ind=ind(d, 300), flt=EXACT)
        first = r["session"].events[0][0]
        self.assertEqual(first, 151)                                   # first qualifying close 150 -> open of 151
        self.assertTrue((r["telemetry"].phase[:151] == WAIT).all())

    def test_start_time_gating(self):
        df = frame([100.0] * 300)
        r = run(df, HarvesterConfig("ETHUSDT", 0.04), start_time=df["Time"][200], ind=ind(np.full(300, -0.5), 300), flt=EXACT)
        self.assertEqual(r["session"].events[0][0], 201)

    def test_zone_bounds(self):
        for d, want in ((0.0, True), (-2.2, True), (0.01, False), (-2.21, False)):
            r = run(frame([100.0] * 50), HarvesterConfig("ETHUSDT", 0.04), ind=ind(np.full(50, d), 50), flt=EXACT)
            self.assertEqual(r["session"].cycles > 0, want, d)

    def test_base_bought_at_next_open_with_taker_costs(self):
        cl = [100.0, 100.0, 101.0, 101.0]
        df = frame(cl)
        r = run(df, HarvesterConfig("ETHUSDT", 0.04), ind=ind([-0.5, 1, 1, 1], 4, atr=0.8), flt=EXACT)
        s = r["session"]
        o1 = df["Open"][1]
        slip = taker_slippage("ETHUSDT", 1000.0 / o1, 0.8, df["Close"][0], 1e6)
        self.assertAlmostEqual(s.p0, o1 * (1 + slip))
        self.assertEqual(s.events[0][0], 1)
        e = r["engine"]
        self.assertAlmostEqual(sum(b.coin for b in e.base) + e.dust.coin, 1000.0 / s.p0 * 0.999, delta=1e-7)
        self.assertGreater(s.entry_cost, 1000.0 * 0.001)               # taker fee + spread
        self.assertTrue(all(b.since == 1 for b in e.base))             # base-lot sells fill from bar 2

    def test_slippage_terms(self):
        self.assertAlmostEqual(taker_slippage("BTCUSDT", 1, 0.0, 100, 1e6), 0.00015)
        self.assertAlmostEqual(taker_slippage("SOLUSDT", 1, 0.0, 100, 1e6), 0.0003)
        a = taker_slippage("BTCUSDT", 1, 60.0, 100, 600)
        self.assertAlmostEqual(a, 0.00015 + 0.1 * (60 / math.sqrt(60)) / 100 + 0.2 * (60 / math.sqrt(60)) / 100 * math.sqrt(1 / 10))
        self.assertAlmostEqual(taker_slippage("BTCUSDT", 1, 0.0, 100, 1e6, 1.5), 0.000225)


def cycle_path():
    """Enter at 100, dip through rungs 1-3, rally above all base sells (+20%), wait, re-enter lower, rally again."""
    return ramp((100, 0), (100, 5), (85, 40), (100, 40), (125, 40), (125, 30), (110, 40), (110, 10), (140, 60), (140, 20))


class TestCycles(unittest.TestCase):
    def setUp(self):
        self.cl = cycle_path()
        n = len(self.cl)
        d = np.full(n, 1.0)
        d[2] = -0.5                                                    # first entry
        self.second = 5 + 40 + 40 + 40 + 30 + 40 + 5                    # inside the 110 plateau
        d[self.second] = -0.5
        self.r = run(frame(self.cl), HarvesterConfig("ETHUSDT", 0.04), ind=ind(d, n), flt=EXACT)

    def test_wait_active_wait_active(self):
        ph = self.r["telemetry"].phase
        changes = [int(ph[0])] + [int(ph[i]) for i in range(1, len(ph)) if ph[i] != ph[i - 1]]
        self.assertEqual(changes[:5], [WAIT, ACTIVE, WAIT, ACTIVE, WAIT])
        s = self.r["session"]
        self.assertEqual((s.cycles, s.sellouts), (2, 2))

    def test_reserve_rolls_and_allocations_scale(self):
        s, e = self.r["session"], self.r["engine"]
        enters = [x for x in s.events if x[1] == "ENTER"]
        c1, c2 = enters[0][3], enters[1][3]
        self.assertAlmostEqual(c1, CAP)
        first_closes = [c for c in e.closes if c.bar < enters[1][0]]
        self.assertTrue(all(c.realized > 0 for c in first_closes))
        self.assertAlmostEqual(c2, CAP + 0.2 * sum(c.realized for c in first_closes), places=6)
        self.assertGreater(c2, CAP)
        self.assertEqual(e.reserve, 0.0)                               # rolled at the last sell-out
        self.assertAlmostEqual(e.wallet, 0.8 * sum(c.realized for c in e.closes), places=6)

    def test_telemetry_consistency(self):
        tel, e = self.r["telemetry"], self.r["engine"]
        np.testing.assert_allclose(tel.combined_equity, tel.operating_equity + tel.wallet)
        self.assertAlmostEqual(tel.inflow.sum(), e.wallet, places=9)
        self.assertTrue(np.isnan(tel.p0[tel.phase == WAIT]).all())
        self.assertFalse(np.isnan(tel.p0[tel.phase == ACTIVE]).any())
        self.assertAlmostEqual(self.r["cashflow_gap"], 0.0, delta=1e-9)


class TestFloor(unittest.TestCase):
    def test_never_reanchor_below_floor(self):
        cl = ramp((100, 0), (100, 3), (30, 200), (30, 500))            # -70%, far below the -50% floor, D_ATR in zone throughout
        n = len(cl)
        r = run(frame(cl), HarvesterConfig("ETHUSDT", 0.04), ind=ind(np.full(n, -1.0), n), flt=EXACT)
        s, e = r["session"], r["engine"]
        self.assertEqual(s.cycles, 1)
        self.assertTrue((r["telemetry"].phase[2:] == ACTIVE).all())
        self.assertEqual(len(set(np.round(r["telemetry"].p0[2:], 9))), 1)
        self.assertGreater(s.hours["BELOW_FLOOR"], 400)
        self.assertEqual(sum(x.state == "HOLDING_LOT" for x in e.rungs), 12)
        self.assertGreaterEqual(e.cash, 6000.0 - 0.01)                 # 60% buffer untouched
        dd = 1 - r["telemetry"].combined_equity.min() / CAP
        self.assertLess(dd, 0.40)                                      # loss bounded by the 40% exposure


class TestDustAndConservation(unittest.TestCase):
    def test_dust_carried_across_cycles_btc(self):
        cl = cycle_path()
        cl = [x * 900.0 for x in cl]
        n = len(cl)
        d = np.full(n, 1.0)
        d[2] = -0.5
        d[5 + 40 + 40 + 40 + 30 + 40 + 5] = -0.5
        r = run(frame(cl), HarvesterConfig("BTCUSDT", 0.025), ind=ind(d, n))     # real BTC filters
        s, e = r["session"], r["engine"]
        self.assertGreaterEqual(s.cycles, 2)
        f = F.get("BTCUSDT")
        self.assertLess(e.dust.coin, f.step + 1e-15)
        self.assertLess(e.dust.coin * cl[-1], f.min_notional)
        self.assertAlmostEqual(e.coin_in - e.coin_out, e.coin_held(), delta=1e-12)     # no coin leaks across cycles
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=1e-8)

    def test_random_walk_conservation_and_ceiling(self):
        rng = np.random.default_rng(11)
        n = 20_000
        cl = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
        d = np.clip(rng.normal(0, 1.5, n), -3, 3)
        df = frame(cl, spread=0.004)
        r = run(df, HarvesterConfig("SOLUSDT", 0.025, 0.5), ind=ind(d, n, atr=0.5))
        s, e, tel = r["session"], r["engine"], r["telemetry"]
        self.assertGreater(s.cycles, 3)
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=1e-6)
        self.assertAlmostEqual(tel.inflow.sum(), e.wallet, places=6)
        self.assertTrue((tel.operating_equity > 0).all())
        self.assertAlmostEqual(e.coin_in - e.coin_out, e.coin_held(), delta=1e-9)
        self.assertLessEqual(e.cost_held(), 0.40 * (e.cash + e.reserve + e.cost_held()) + 1.0)   # exposure ceiling at cost
        self.assertGreaterEqual(e.cash, -1e-9)

    def test_no_look_ahead(self):
        rng = np.random.default_rng(5)
        n = 3000
        cl = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
        d = np.clip(rng.normal(0, 1.5, n), -3, 3)
        a = run(frame(cl), HarvesterConfig("ETHUSDT", 0.04), ind=ind(d, n), flt=EXACT)
        cl2, d2 = cl.copy(), d.copy()
        cl2[2001:] *= 1.5
        d2[2001:] = -1.0
        b = run(frame(cl2), HarvesterConfig("ETHUSDT", 0.04), ind=ind(d2, n), flt=EXACT)
        np.testing.assert_array_equal(a["telemetry"].combined_equity[:2001], b["telemetry"].combined_equity[:2001])
        np.testing.assert_array_equal(a["telemetry"].phase[:2001], b["telemetry"].phase[:2001])

    def test_real_indicators_and_speed(self):
        import time
        rng = np.random.default_rng(2)
        n = 43_800
        cl = 100 * np.exp(np.cumsum(rng.normal(0, 0.008, n)))
        df = frame(cl, spread=0.003)
        t0 = time.time()
        r = run(df, HarvesterConfig("ETHUSDT", 0.025), start_time=df["Time"][2400])
        self.assertLess(time.time() - t0, 10.0)
        self.assertTrue((r["telemetry"].phase[:2401] == WAIT).all())
        self.assertAlmostEqual(r["cashflow_gap"], 0.0, delta=1e-6)


if __name__ == "__main__":
    unittest.main()
