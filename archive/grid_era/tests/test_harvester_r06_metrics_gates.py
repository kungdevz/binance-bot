"""Harvester R6 – metrics over the scored range, the 5 gates, GO / CONDITIONAL GO / NO-GO, candidate ranking."""
import math
import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

from grid_bot.strategy.harvester import metrics as M
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.strategy.harvester.session import ACTIVE, WAIT

CAP = 10_000.0
CFG = HarvesterConfig("ETHUSDT", 0.04)


def fake_run(n, start=0, t0="2024-01-01", phase=None, inflow=None, equity=None, closes=None, taker=()):
    times = pd.date_range(t0, periods=n, freq="h").to_numpy()
    phase = np.full(n, ACTIVE, np.int8) if phase is None else np.asarray(phase, np.int8)
    inflow = np.zeros(n) if inflow is None else np.asarray(inflow, float)
    equity = np.full(n, CAP) + np.cumsum(inflow) if equity is None else np.asarray(equity, float)
    tel = SimpleNamespace(combined_equity=equity, phase=phase, inflow=inflow, wallet=np.cumsum(inflow))
    eng = SimpleNamespace(closes=list(taker), lots_held=lambda: 0, coin_held=lambda: 0.0, cost_held=lambda: 0.0)
    ses = SimpleNamespace(hours={"BELOW_FLOOR": 0}, cycles=1, sellouts=0)
    close = np.full(n, 100.0) if closes is None else np.asarray(closes, float)
    return {"start": start, "telemetry": tel, "times": times, "close": close, "engine": eng, "session": ses, "cashflow_gap": 0.0}


def base(**kw):
    d = dict(mdd=0.20, cash_yield=0.10, integrity=1.10, consistency=0.80, active_months=10, stress_yield=0.08, stress_mdd=0.22,
             cash_yield_=0, hold_ceiling_mdd=0.50, mdd_trough_time="2023-06-01", cost_mult=1.0)
    d.update(kw)
    return d


def pair(role="calibration", **kw):
    b = base(**{k: v for k, v in kw.items() if not k.startswith("s_")})
    s = base(cash_yield=kw.get("s_yield", 0.08), mdd=kw.get("s_mdd", 0.22), hold_ceiling_mdd=kw.get("hold_ceiling_mdd", 0.50))
    return M.evaluate(b, s, role)


class TestBasics(unittest.TestCase):
    def test_max_drawdown(self):
        d, j = M.max_drawdown([100, 120, 90, 110, 80, 130])
        self.assertAlmostEqual(d, 40 / 120)
        self.assertEqual(j, 4)
        self.assertEqual(M.max_drawdown([1, 2, 3])[0], 0.0)

    def test_sharpe_sortino_hand(self):
        daily = np.array([100, 101, 99.99, 102, 101.0, 103])
        curve, t = np.repeat(daily, 24), pd.date_range("2024-01-01", periods=144, freq="h")
        r = daily[1:] / daily[:-1] - 1
        sh, so = M.sharpe_sortino(curve, t)
        self.assertAlmostEqual(sh, r.mean() / r.std(ddof=1) * math.sqrt(365))
        self.assertAlmostEqual(so, r.mean() / math.sqrt(np.mean(np.minimum(r, 0) ** 2)) * math.sqrt(365))

    def test_hold_curve(self):
        c = hc = M.hold_curve([100.0, 110.0], 1000.0, 0.6)
        self.assertAlmostEqual(hc[-1], 400 + 600 / 100 * 0.999 * 110)
        self.assertAlmostEqual(M.hold_curve([100.0], 1000.0, 0.6, cost_mult=1.5)[0], 400 + 600 * (1 - 0.0015))


class TestCompute(unittest.TestCase):
    def test_yield_annualization_and_integrity(self):
        n = 8760                                              # exactly one year
        inflow = np.zeros(n)
        inflow[100] = 800.0
        m = M.compute(fake_run(n, inflow=inflow), CFG)
        self.assertAlmostEqual(m["years"], 1.0)
        self.assertAlmostEqual(m["cash_yield"], 0.08)
        self.assertAlmostEqual(m["integrity"], 10_800 / 10_000)
        self.assertAlmostEqual(m["wallet_inflows"], 800.0)
        two = M.compute(fake_run(2 * n, inflow=np.r_[inflow, np.zeros(n)]), CFG)
        self.assertAlmostEqual(two["cash_yield"], 0.04)       # simple annualization, not compounded

    def test_scored_range_only(self):
        n, st = 1000, 400
        inflow = np.zeros(n)
        inflow[:st] = 50.0                                    # pre-scoring inflow must be ignored
        eq = np.full(n, CAP)
        eq[100:200] = 5000.0                                  # a pre-scoring drawdown must be ignored
        eq[st:] = CAP
        m = M.compute(fake_run(n, start=st, inflow=inflow, equity=eq), CFG)
        self.assertEqual((m["bars"], m["wallet_inflows"], m["mdd"]), (600, 0.0, 0.0))

    def test_mdd_and_stretch_flag(self):
        eq = np.r_[np.full(100, CAP), np.linspace(CAP, 7600, 100), np.full(100, 7600.0)]
        m = M.compute(fake_run(300, equity=eq), CFG)
        self.assertAlmostEqual(m["mdd"], 0.24)
        self.assertFalse(m["mdd_stretch_ok"])
        eq2 = np.r_[np.full(100, CAP), np.linspace(CAP, 8100, 100), np.full(100, 8100.0)]
        self.assertTrue(M.compute(fake_run(300, equity=eq2), CFG)["mdd_stretch_ok"])

    def test_active_month_168h_cutoff(self):
        # January 2024 has 744 bars; give February exactly 168 ACTIVE bars and March 167
        t = pd.date_range("2024-01-01", "2024-03-31 23:00", freq="h")
        n = len(t)
        phase = np.full(n, WAIT, np.int8)
        feb = np.where((t >= "2024-02-01") & (t < "2024-03-01"))[0]
        mar = np.where((t >= "2024-03-01"))[0]
        phase[feb[:168]] = ACTIVE
        phase[mar[:167]] = ACTIVE
        inflow = np.zeros(n)
        inflow[feb[10]] = 5.0
        inflow[mar[10]] = 5.0
        m = M.compute(fake_run(n, phase=phase, inflow=inflow), CFG)
        mo = m["monthly"]
        self.assertTrue(mo["2024-02"][2])
        self.assertFalse(mo["2024-03"][2])
        self.assertEqual((m["active_months"], m["inactive_months"], m["positive_active_months"], m["consistency"]), (1, 2, 1, 1.0))

    def test_zero_active_months(self):
        m = M.compute(fake_run(2000, phase=np.full(2000, WAIT, np.int8)), CFG)
        self.assertEqual((m["active_months"], m["consistency"]), (0, 0.0))
        v = M.evaluate({**base(), **m, "mdd": 0.0, "cash_yield": 0.2, "integrity": 1.2}, base(), "calibration")
        self.assertFalse(v.gates["g4_consistency"])
        self.assertNotEqual(v.verdict, "GO")
        self.assertTrue(any("no active month" in x for x in v.notes))

    def test_reported_metrics(self):
        taker = [SimpleNamespace(bar=50, taker=True, realized=-3.0), SimpleNamespace(bar=60, taker=True, realized=2.0),
                 SimpleNamespace(bar=5, taker=True, realized=-9.0), SimpleNamespace(bar=70, taker=False, realized=-1.0)]
        r = fake_run(200, start=20, taker=taker)
        m = M.compute(r, CFG)
        self.assertEqual((m["gap_fill_closes"], m["gap_fill_losses"]), (2, -3.0))           # scored range, taker only
        self.assertEqual(m["pct_wait"], 0.0)
        self.assertEqual(m["hold_ceiling_mdd"], 0.0)
        self.assertEqual(M.compute(fake_run(200, closes=np.linspace(100, 40, 200)), CFG)["hold_ceiling_mdd"] > 0.2, True)


class TestGates(unittest.TestCase):
    def test_all_pass_is_go(self):
        v = pair()
        self.assertEqual(v.verdict, "GO")
        self.assertTrue(all(v.gates.values()))

    def test_gate1_boundary(self):
        self.assertTrue(pair(mdd=0.25).gates["g1_mdd"])
        self.assertFalse(pair(mdd=0.2501).gates["g1_mdd"])

    def test_gate2_boundary(self):
        self.assertTrue(pair(cash_yield=0.08).gates["g2_yield"])
        self.assertFalse(pair(cash_yield=0.0799).gates["g2_yield"])

    def test_gate3_boundary(self):
        self.assertTrue(pair(integrity=1.00).gates["g3_integrity"])
        self.assertFalse(pair(integrity=0.9999).gates["g3_integrity"])

    def test_gate4_boundary(self):
        self.assertTrue(pair(consistency=0.75).gates["g4_consistency"])
        self.assertFalse(pair(consistency=0.7499).gates["g4_consistency"])
        self.assertFalse(pair(active_months=0, consistency=1.0).gates["g4_consistency"])        # never vacuous

    def test_gate5_boundaries(self):
        self.assertTrue(pair(s_yield=0.06, s_mdd=0.25).gates["g5_stress"])
        self.assertFalse(pair(s_yield=0.0599).gates["g5_stress"])
        self.assertFalse(pair(s_mdd=0.2501).gates["g5_stress"])
        self.assertEqual(pair(s_yield=0.0599).verdict, "NO-GO")

    def test_unknown_role(self):
        with self.assertRaises(ValueError):
            pair("live")


class TestConditionalGo(unittest.TestCase):
    CG = dict(mdd=0.30, s_mdd=0.33, hold_ceiling_mdd=0.45, mdd_trough_time="2018-12-15")

    def test_temporal_conditional(self):
        v = pair("temporal", **self.CG)
        self.assertEqual(v.verdict, "CONDITIONAL GO")
        self.assertFalse(v.gates["g1_mdd"])
        self.assertTrue(any("extreme-crash regime bounded" in x for x in v.notes))

    def test_only_temporal(self):
        self.assertEqual(pair("calibration", **self.CG).verdict, "NO-GO")
        self.assertEqual(pair("cross_sectional", **self.CG).verdict, "NO-GO")

    def test_go_stays_go_on_temporal(self):
        self.assertEqual(pair("temporal").verdict, "GO")

    def test_bounds(self):
        self.assertEqual(pair("temporal", **{**self.CG, "mdd": 0.40}).verdict, "NO-GO")               # strictly below 40%
        self.assertEqual(pair("temporal", **{**self.CG, "mdd": 0.3999}).verdict, "CONDITIONAL GO")
        self.assertEqual(pair("temporal", **{**self.CG, "s_mdd": 0.41}).verdict, "NO-GO")             # stress run bounded too
        self.assertEqual(pair("temporal", **{**self.CG, "hold_ceiling_mdd": 0.30}).verdict, "NO-GO")  # must be below hold ceiling
        self.assertEqual(pair("temporal", **{**self.CG, "hold_ceiling_mdd": 0.3301}).verdict, "CONDITIONAL GO")
        self.assertEqual(pair("temporal", **{**self.CG, "hold_ceiling_mdd": 0.33}).verdict, "NO-GO")         # stress MDD 0.33 is not below 0.33
        self.assertTrue(any("not bounded" in x for x in pair("temporal", **{**self.CG, "mdd": 0.40}).notes))

    def test_other_gate_failures_block(self):
        for bad in (dict(cash_yield=0.0799), dict(integrity=0.99), dict(consistency=0.5), dict(s_yield=0.0599), dict(active_months=0)):
            self.assertEqual(pair("temporal", **{**self.CG, **bad}).verdict, "NO-GO", bad)

    def test_no_calendar_year_condition(self):
        for trough in ("2018-12-15", "2019-03-01", "2020-03-13", "2021-05-19"):
            self.assertEqual(pair("temporal", **{**self.CG, "mdd_trough_time": trough}).verdict, "CONDITIONAL GO", trough)

    def test_stress_only_mdd_breach(self):
        v = pair("temporal", mdd=0.20, s_mdd=0.31, hold_ceiling_mdd=0.45, mdd_trough_time="2018-06-01")
        self.assertEqual(v.verdict, "CONDITIONAL GO")             # base passes, only the stress MDD breaches


def V(verdict="GO"):
    return M.Verdict(verdict, {}, {})


class TestRanking(unittest.TestCase):
    def test_requires_go_on_every_coin(self):
        res = {"a": {"ETH": V(), "BNB": V("NO-GO")}, "b": {"ETH": V(), "BNB": V()}, "c": {"ETH": V("CONDITIONAL GO"), "BNB": V()}}
        bm = {n: {c: {"cash_yield": 0.1, "mdd": 0.2} for c in res[n]} for n in res}
        self.assertEqual(M.rank_candidates(res, bm), ["b"])

    def test_none_eligible(self):
        self.assertEqual(M.rank_candidates({"a": {"ETH": V("NO-GO")}}, {"a": {"ETH": {"cash_yield": 0.1, "mdd": 0.1}}}), [])
        self.assertEqual(M.rank_candidates({}, {}), [])

    def test_yield_then_tie_break_by_mdd(self):
        res = {n: {"ETH": V(), "BNB": V()} for n in "abcd"}
        mk = lambda y, d: {"ETH": {"cash_yield": y, "mdd": d}, "BNB": {"cash_yield": y, "mdd": d}}  # noqa: E731
        bm = {"a": mk(0.100, 0.20), "b": mk(0.097, 0.12), "c": mk(0.090, 0.05), "d": mk(0.0951, 0.10)}
        self.assertEqual(M.rank_candidates(res, bm), ["d", "b", "a", "c"])      # a, b, d are within 0.5 pp of the best yield: lowest MDD first; c after
        self.assertEqual(M.rank_candidates(res, bm, tie_pp=0.0), ["a", "b", "d", "c"])           # pure yield order without a tie band

    def test_mean_over_coins_and_determinism(self):
        res = {"x": {"ETH": V(), "BNB": V()}, "y": {"ETH": V(), "BNB": V()}}
        bm = {"x": {"ETH": {"cash_yield": 0.12, "mdd": 0.2}, "BNB": {"cash_yield": 0.08, "mdd": 0.2}},
              "y": {"ETH": {"cash_yield": 0.10, "mdd": 0.2}, "BNB": {"cash_yield": 0.10, "mdd": 0.2}}}
        self.assertEqual(M.rank_candidates(res, bm), ["x", "y"])               # equal mean yield and MDD: by name
        self.assertEqual(M.rank_candidates(dict(reversed(list(res.items()))), bm), ["x", "y"])


class TestEndToEnd(unittest.TestCase):
    def test_assess_on_oscillating_series(self):
        rng = np.random.default_rng(4)
        n = 24 * 400
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.012, n)) * 0.6 + 0.35 * np.sin(np.arange(n) / 90))
        o = np.r_[c[0], c[:-1]]
        df = pd.DataFrame({"Time": pd.date_range("2024-01-01", periods=n, freq="h"), "Open": o, "High": np.maximum(o, c) * 1.004,
                           "Low": np.minimum(o, c) * 0.996, "Close": c, "Volume": np.full(n, 1e6), "QuoteVolume": np.full(n, 1e8)})
        out = M.assess(df, HarvesterConfig("ETHUSDT", 0.025), "calibration", start_time=df["Time"][24 * 120])
        b, s = out["base"], out["stress"]
        self.assertGreater(b["cycles"], 0)
        self.assertAlmostEqual(b["cashflow_gap"], 0.0, delta=1e-6)
        self.assertAlmostEqual(s["cashflow_gap"], 0.0, delta=1e-6)
        self.assertEqual((b["cost_mult"], s["cost_mult"]), (1.0, 1.5))
        self.assertLessEqual(s["cash_yield"], b["cash_yield"] + 1e-9)          # higher costs never raise the yield
        self.assertEqual(b["bars"], n - 24 * 120)
        self.assertIn(out["verdict"].verdict, ("GO", "NO-GO"))
        self.assertAlmostEqual(b["years"], b["bars"] / 8760)


if __name__ == "__main__":
    unittest.main()
