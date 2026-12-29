"""Calibration study 3 (manual-aligned): grid, splits, hard gates, flat stand-aside, small end-to-end run with perp data."""
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_pyramid_r08_base_resets import TestRuns  # noqa: E402

from grid_bot.tools import pyramid_report as R  # noqa: E402
from grid_bot.tools import pyramid_study3 as S  # noqa: E402

TS = pd.Timestamp


class TestConfig(unittest.TestCase):
    def test_216_settings_manual_grid(self):
        s = S.settings()
        self.assertEqual(len(s), 216)
        self.assertEqual(len({n for n, _ in s}), 216)
        kws = [kw for _, kw in s]
        self.assertEqual({kw["c_atr"] for kw in kws}, {0.5, 0.65, 0.8})
        self.assertEqual({kw["adx_lock"] for kw in kws}, {22.0, 25.0, 28.0})
        self.assertTrue(all(kw["adx_unlock"] == kw["adx_lock"] - 3 for kw in kws))
        self.assertTrue(all(kw["below_d"] == "hedge" and kw["x"] == 0.5 and kw["margin_reserve"] == 0.15 for kw in kws))
        self.assertTrue(all("trend_exit" not in kw for kw in kws))

    def test_splits_60_20_20_with_embargo(self):
        sp = S.splits(TS("2026-12-22"))
        self.assertEqual(sp["is"], (TS("2021-11-22"), TS("2024-12-09")))
        self.assertEqual(sp["val"][0] - sp["is"][1], pd.Timedelta(days=7))
        self.assertEqual(sp["holdout"][0] - sp["val"][1], pd.Timedelta(days=7))
        self.assertEqual(sp["wf"], (TS("2021-11-22"), sp["val"][1]))
        self.assertEqual(sp["holdout"][1], TS("2026-12-22"))

    def test_shift_w(self):
        kw = S.settings()[0][1]
        self.assertEqual((S.shift_w(kw, "minus")["w"], S.shift_w(kw, "plus")["w"]), (68, 92))


class TestGates(unittest.TestCase):
    def test_wfe(self):
        wfe, is_ann, oos_ann = S.wfe_stitched([0.10, 0.10], [182.5, 182.5], 0.05, 365.0)
        self.assertAlmostEqual(is_ann, 1.1 ** 2 - 1)
        self.assertAlmostEqual(wfe, 0.05 / 0.21 * 100)
        self.assertIsNone(S.wfe_stitched([-0.1], [180.0], 0.2, 120.0)[0])
        self.assertIsNone(S.wfe_stitched([], [], 0.0, 120.0)[0])

    def test_stability(self):
        self.assertTrue(S.stability(1.0, 0.86, 1.15)["passed"])
        self.assertFalse(S.stability(1.0, 0.84, 1.0)["passed"])
        self.assertFalse(S.stability(0.0, 0.0, 0.0)["passed"])

    def test_regime_weeks(self):
        idx = pd.date_range("2024-01-01", periods=24 * 7 * 5, freq="h")
        adx = np.r_[np.full(24 * 7 * 2, 15.0), np.full(24 * 7 * 3, 30.0)]
        pdi = np.r_[np.full(24 * 7 * 3, 30.0), np.full(24 * 7 * 2, 10.0)]
        ind = pd.DataFrame({"adx": adx, "plus_di": pdi, "minus_di": np.full(len(idx), 20.0)}, index=idx)
        r = S.regime_weeks(ind, pd.Series(1.0, index=idx), np.ones(len(idx), bool))
        self.assertEqual(r["weeks"], 5)
        self.assertAlmostEqual(r["sideways"], 0.4)
        self.assertAlmostEqual(r["bull"], 0.2)
        self.assertAlmostEqual(r["bear"], 0.4)
        self.assertTrue(r["passed"])

    def test_coin_gates_all_needed(self):
        ok_m = dict(eq_mdd=0.2, ddr=2.0, profit_factor=2.0, fee_drag=0.1)
        t1 = {"final": "A", "stress_pass": True}
        t2 = {"stitched": ok_m, "wfe": 60.0, "stability": {"passed": True}, "regime": {"passed": True}}
        self.assertTrue(S.coin_gates(t1, t2, "X")["go"])
        for bad in ({**t2, "wfe": 40.0}, {**t2, "wfe": None}, {**t2, "stability": {"passed": False}}, {**t2, "regime": {"passed": False}},
                    {**t2, "stitched": {**ok_m, "ddr": 4.0}}, {**t2, "stitched": {**ok_m, "eq_mdd": 0.31}}):
            self.assertFalse(S.coin_gates(t1, bad, "X")["go"])
        self.assertFalse(S.coin_gates({"final": None, "stress_pass": True}, t2, "X")["go"])
        self.assertFalse(S.coin_gates({**t1, "stress_pass": False}, t2, "X")["go"])

    def test_flat_run(self):
        df = pd.DataFrame({"Time": pd.date_range("2024-01-01", periods=100, freq="h")})
        f = S.flat_run(df, TS("2024-01-02"), TS("2024-01-03"))
        self.assertEqual(len(f["curve"]), 24)
        self.assertTrue((f["curve"] == S.CAPITAL).all())
        self.assertEqual(f["ret"], 0.0)


class TestEndToEnd(unittest.TestCase):
    def test_small_study(self):
        old_dir, old_cwd = R.DATA_DIR, os.getcwd()
        few = [s for s in S.settings() if s[1]["w"] == 168 and s[1]["k"] == 1.6 and s[1]["k_buy"] == 0.2 and s[1]["adx_lock"] == 25.0]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(S, "settings", lambda: few), mock.patch.object(S, "W_GRID", (168,)):
            os.makedirs(os.path.join(tmp, "data"))
            df = TestRuns.swing(n=9000, seed=5)
            df["Time"] = pd.date_range("2021-08-14", periods=len(df), freq="h")
            df.to_csv(os.path.join(tmp, "data", "ETHUSDT_1h_pyr_calib.csv"), index=False)
            df[["Time", "Open", "High", "Low", "Close", "Volume"]].to_csv(os.path.join(tmp, "data", "ETHUSDT_PERP_1h_1857d.csv"), index=False)
            ft = df["Time"][df["Time"].dt.hour % 8 == 0].astype("datetime64[ms]").astype("int64")
            pd.DataFrame({"Time": ft.to_numpy(), "Rate": 0.0001, "Estimated": False}).to_csv(os.path.join(tmp, "data", "ETHUSDT_FUNDING_1857d.csv"), index=False)
            os.chdir(tmp)
            try:
                R.DATA_DIR = "data"
                R._DF.clear()
                S._P.clear()
                with mock.patch.object(S, "make_windows", lambda a, b: __import__("grid_bot.strategy.pyramid.validation", fromlist=["x"]).make_windows(a, b, 2, 1, 1, 3)):
                    st = S.run_study(["ETHUSDT"], workers=1)
                chk = st["checks"]
                self.assertEqual(chk["errors"], [])
                self.assertEqual(chk["runs"], chk["expected_runs"])
                self.assertLessEqual(chk["max_abs_gap"], 0.01)
                self.assertEqual(chk["bad_first_scored"], 0)
                t2 = st["tier2"]["ETHUSDT"]
                self.assertEqual(len(t2["picks"]), st["windows"])
                self.assertIn("go", st["gates"]["ETHUSDT"])
                md = S.report("t3", st, ["ETHUSDT"])
                self.assertIn("Decision per coin", md)
                self.assertIn("Selection set", md)
            finally:
                os.chdir(old_cwd)
                R.DATA_DIR = old_dir
                R._DF.clear()
                S._P.clear()


if __name__ == "__main__":
    unittest.main()


class TestDiagHelpers(unittest.TestCase):
    def test_gates_failed_and_pf(self):
        from grid_bot.tools import pyramid_study3_diag as G
        m = dict(eq_mdd=0.35, ddr=None, profit_factor=1.2, fee_drag=0.1)
        self.assertEqual(G.gates_failed(m), ["eq_mdd", "pf"])
        self.assertEqual(G.gates_failed({**m, "eq_mdd": 0.2, "ddr": 4.0, "profit_factor": 2.0, "fee_drag": 0.31}), ["ddr", "fee_drag"])
        self.assertAlmostEqual(G.pf([3.0, -1.0, -2.0]), 1.0)
        self.assertEqual(G.pf([1.0]), 99.0)

    def test_hedge_close_reasons(self):
        from grid_bot.strategy.pyramid.hedge import FuturesHedge
        h = FuturesHedge(150.0, step=0.001)
        h.request_open(1.0, 100.0)
        h.on_bar(100.0, 100.0, 100.0)
        h.request_close("reclaim")
        h.request_close()                                   # a second call keeps the first reason
        h.on_bar(101.0, 101.0, 101.0)
        self.assertEqual(h.trade_reasons, ["reclaim"])
