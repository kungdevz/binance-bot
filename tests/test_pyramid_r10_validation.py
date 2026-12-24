"""Pyramid grid R10 – walk-forward windows, WFE, stitching, adaptive variant, stress configs, hold-out guard."""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_pyramid_r06_engine import walk  # noqa: E402

from grid_bot.strategy.pyramid import validation as V  # noqa: E402
from grid_bot.strategy.pyramid.config import PyramidConfig  # noqa: E402
from grid_bot.strategy.pyramid.session import run_backtest  # noqa: E402
from grid_bot.tools import pyramid_guard as G  # noqa: E402
from grid_bot.tools import pyramid_report as R  # noqa: E402

TS = pd.Timestamp


class TestWindows(unittest.TestCase):
    def setUp(self):
        self.w = V.make_windows(TS("2021-11-22"), TS("2026-12-22"))

    def test_calendar_month_rule(self):
        w0, w1 = self.w[0], self.w[1]
        self.assertEqual((w0["train_start"], w0["train_end"]), (TS("2021-11-22"), TS("2022-05-22")))
        self.assertEqual((w0["oos_start"], w0["oos_end"]), (TS("2022-05-29"), TS("2022-07-22")))
        self.assertEqual(w1["train_start"], TS("2022-01-22"))            # step = 2 months
        self.assertEqual(len(self.w), 27)
        self.assertLessEqual(self.w[-1]["oos_end"], TS("2026-12-22"))

    def test_month_end_clips(self):
        w = V.make_windows(TS("2021-12-31"), TS("2023-06-30"))
        self.assertEqual(w[1]["train_start"], TS("2022-02-28"))

    def test_oos_do_not_overlap_but_train_does(self):
        for a, b in zip(self.w, self.w[1:]):
            self.assertLessEqual(a["oos_end"], b["oos_start"])
            self.assertLess(b["train_start"], a["train_end"])

    def test_embargo_and_order(self):
        for w in self.w:
            self.assertEqual(w["oos_start"] - w["train_end"], pd.Timedelta(days=7))
            self.assertGreater(w["oos_end"], w["oos_start"])

    def test_table(self):
        self.assertIn("| 0 | 2021-11-22 | 2022-05-22 | 2022-05-29 | 2022-07-22 | 54 |", V.windows_table(self.w))


class TestRunWindow(unittest.TestCase):
    def setUp(self):
        self.df = walk(n=7000, seed=3, start="2021-08-14", vol=0.6)
        self.cfg = PyramidConfig(k=1.6)
        self.start, self.end = TS("2021-12-20"), TS("2022-02-10")

    def test_warmup_never_scored(self):
        r = V.run_window(self.df, "ETHUSDT", self.cfg, self.start, self.end)
        self.assertGreaterEqual(r["first_scored"], self.start)
        self.assertLess(r["first_scored"], self.start + pd.Timedelta(days=1))
        self.assertTrue((pd.DatetimeIndex(r["times"]) >= self.start).all())
        self.assertLess(pd.DatetimeIndex(r["times"])[-1], self.end)
        sl = self.df[(self.df["Time"] >= self.start - pd.Timedelta(days=100)) & (self.df["Time"] < self.end)].reset_index(drop=True)
        full = run_backtest(sl, self.cfg, "ETHUSDT", start_time=self.start)
        self.assertTrue(all(t >= full["start"] for t, _ in full["session"].sales_log))
        self.assertTrue(np.isnan(full["equity"][:full["start"]]).all())

    def test_fresh_capital_and_gap(self):
        r = V.run_window(self.df, "ETHUSDT", self.cfg, self.start, self.end)
        self.assertAlmostEqual(r["curve"][0], self.cfg.capital, delta=1.0)
        self.assertAlmostEqual(r["metrics"]["cashflow_gap"], 0.0, delta=0.01)

    def test_no_leakage_from_after_end_or_before_warmup(self):
        a = V.run_window(self.df, "ETHUSDT", self.cfg, self.start, self.end)
        alt = self.df.copy()
        late = alt["Time"] >= self.end
        early = alt["Time"] < self.start - pd.Timedelta(days=100)
        alt.loc[late | early, ["Open", "High", "Low", "Close"]] *= 1.7
        b = V.run_window(alt, "ETHUSDT", self.cfg, self.start, self.end)
        np.testing.assert_array_equal(a["curve"], b["curve"])


class TestWfeAndStitch(unittest.TestCase):
    def test_wfe_known_pair(self):
        self.assertAlmostEqual(V.wfe(0.2, 0.4), 50.0)
        self.assertAlmostEqual(V.wfe(0.6, 0.4), 150.0)
        self.assertIsNone(V.wfe(0.2, 0.0))
        self.assertIsNone(V.wfe(0.2, -0.1))

    def test_annualize(self):
        self.assertAlmostEqual(V.annualize(1.0, 365), 1.0)
        self.assertAlmostEqual(V.annualize(0.1, 73), 1.1 ** 5 - 1)
        self.assertEqual(V.annualize(-1.0, 100), -1.0)

    def test_stitch_chains_returns(self):
        c, t = V.stitch([np.array([100.0, 110.0]), np.array([100.0, 90.0])], [np.array(["2024-01-01", "2024-01-02"], dtype="datetime64[ns]"),
                                                                           np.array(["2024-03-01", "2024-03-02"], dtype="datetime64[ns]")], 100.0)
        np.testing.assert_allclose(c, [100, 110, 110, 99])
        self.assertEqual(len(t), 4)

    def test_evaluate_setting(self):
        def win(train, oos):
            n = 24 * 30
            return {"train": {"ret": train, "days": 180.0},
                    "oos": {"ret": oos, "days": n / 24.0, "curve": np.linspace(1000, 1000 * (1 + oos), n),
                            "times": pd.date_range("2024-01-01", periods=n, freq="h").to_numpy()}}
        e = V.evaluate_setting([win(0.2, 0.1), win(0.2, -0.05)], 1000.0)
        self.assertEqual(e["oos_stats"]["n"], 2)
        self.assertAlmostEqual(e["oos_stats"]["mean"], 0.025)
        self.assertAlmostEqual(e["oos_stats"]["worst"], -0.05)
        self.assertAlmostEqual(e["oos_stats"]["share_positive"], 0.5)
        self.assertAlmostEqual(e["stitched"]["return_pct"], (1.1 * 0.95 - 1) * 100, places=3)
        self.assertAlmostEqual(e["train_ann"], V.annualize(0.2, 180.0))
        self.assertGreater(e["wfe"], 0)
        neg = V.evaluate_setting([win(-0.2, 0.1)], 1000.0)
        self.assertIsNone(neg["wfe"])


def good(**kw):
    m = dict(eq_mdd=0.2, ddr=2.0, profit_factor=2.0, fee_drag=0.1, calmar=1.0, weekly_yield=0.001, pct_pos_weeks=0.5,
             sortino=1.0, max_neg_weeks=0, sharpe=1.0)
    m.update(kw)
    return m


class TestAdaptiveAndStress(unittest.TestCase):
    def test_adaptive_picks_and_cash(self):
        train = {0: {"A": {"X": good(calmar=2.0), "Y": good(calmar=2.0)}, "B": {"X": good(), "Y": good()}},
                 1: {"A": {"X": good(profit_factor=1.0), "Y": good()}, "B": {"X": good(eq_mdd=0.5), "Y": good()}}}
        oos = {"A": {"X": [0.10, 0.20], "Y": [0.0, 0.0]}, "B": {"X": [-0.05, 0.3], "Y": [0.0, 0.0]}}
        r = V.adaptive(train, oos, [54, 54])
        self.assertEqual(r["picks"], ["A", None])
        self.assertEqual(r["cash_windows"], 1)
        self.assertEqual(r["coins"]["X"]["window_returns"], [0.10, 0.0])
        self.assertAlmostEqual(r["coins"]["X"]["total_return"], 0.10)

    def test_stress_configs(self):
        s = V.stress_configs({"w": 168, "k": 2.0}, 168)
        self.assertEqual((s["w_minus"]["w"], s["w_plus"]["w"]), (143, 193))
        self.assertEqual(s["cost_1.5x"]["cost_mult"], 1.5)
        self.assertTrue(s["adverse"]["adverse_path"])
        self.assertEqual(s["base"]["w"], 168)

    def test_cost_pass(self):
        self.assertTrue(V.cost_pass(good(profit_factor=1.51, weekly_yield=0.0001)))
        self.assertFalse(V.cost_pass(good(profit_factor=1.5)))
        self.assertFalse(V.cost_pass(good(weekly_yield=0.0)))

    def test_adverse_not_better_than_default_on_synthetic(self):
        df = walk(n=5000, seed=3, start="2021-08-14", vol=0.6)
        a = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT", start_time="2021-12-01")
        b = run_backtest(df, PyramidConfig(k=1.6, adverse_path=True), "ETHUSDT", start_time="2021-12-01")
        self.assertAlmostEqual(a["cashflow_gap"], 0.0, delta=0.01)
        self.assertAlmostEqual(b["cashflow_gap"], 0.0, delta=0.01)
        c = run_backtest(df, PyramidConfig(k=1.6, cost_mult=1.5), "ETHUSDT", start_time="2021-12-01")
        self.assertLessEqual(c["equity"][-1], a["equity"][-1] + 1e-6)     # higher costs never help


class TestWalkforwardRun(unittest.TestCase):
    def test_small_end_to_end(self):
        old_dir, old_cwd = R.DATA_DIR, os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "data"))
            walk(n=5800, seed=2, start="2021-08-14", vol=0.6).to_csv(os.path.join(tmp, "data", "ETHUSDT_1h_pyr_calib.csv"), index=False)
            os.chdir(tmp)
            try:
                R.DATA_DIR = "data"
                R._DF.clear()
                wins = R.data_windows(["ETHUSDT"], train_months=2, oos_months=1, step_months=1, embargo_days=3)
                self.assertGreaterEqual(len(wins), 2)
                settings = [("A", {"k": 1.6, "k_buy": 0.2, "k_sell": 0.2}), ("B", {"k": 2.0, "k_buy": 0.0, "k_sell": 0.0})]
                wf = R.walkforward(["ETHUSDT"], settings, wins, workers=1)
                self.assertEqual(set(wf["settings"]), {"A", "B"})
                e = wf["settings"]["A"]["ETHUSDT"]
                self.assertEqual(len(e["windows"]), len(wins))
                self.assertEqual(len(wf["adaptive"]["picks"]), len(wins))
                md = R.write_walkforward("wf", wf)
                self.assertIn("selection set", md)
                self.assertTrue(os.path.exists(os.path.join(tmp, "reports", "wf", "walkforward.json")))
                self.assertIn("| 0 |", open(os.path.join(tmp, "reports", "wf", "walkforward.md")).read())
            finally:
                os.chdir(old_cwd)
                R.DATA_DIR = old_dir
                R._DF.clear()


def git(cwd, *a):
    subprocess.run(["git", "-C", cwd, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)


class TestHoldoutGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        subprocess.run(["git", "init", "-q", self.d], check=True)
        self.cfg = PyramidConfig(k=2.0)
        self.h = self.cfg.hash()
        self.plan = os.path.join(self.d, "PLAN.md")
        open(self.plan, "w").write(f"# plan\n\nConfig hash: {self.h}\n")

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self):
        git(self.d, "add", "PLAN.md")
        git(self.d, "commit", "-q", "-m", "plan")

    def test_untracked_plan_refused(self):
        with self.assertRaisesRegex(G.HoldoutRefused, "not tracked"):
            G.guard(self.plan, self.h)

    def test_modified_plan_refused(self):
        self.commit()
        open(self.plan, "a").write("edit\n")
        with self.assertRaisesRegex(G.HoldoutRefused, "uncommitted"):
            G.guard(self.plan, self.h)

    def test_hash_mismatch_refused(self):
        self.commit()
        with self.assertRaisesRegex(G.HoldoutRefused, "hash mismatch"):
            G.guard(self.plan, PyramidConfig(k=2.5).hash())

    def test_plan_without_hash_refused(self):
        open(self.plan, "w").write("# plan\n")
        self.commit()
        with self.assertRaisesRegex(G.HoldoutRefused, "no 'Config hash"):
            G.guard(self.plan, self.h)

    def test_missing_plan_refused(self):
        with self.assertRaisesRegex(G.HoldoutRefused, "not found"):
            G.guard(os.path.join(self.d, "nope.md"), self.h)

    def test_first_run_ok_second_refused_force_needs_reason(self):
        self.commit()
        info = G.guard(self.plan, self.h)
        self.assertFalse(info["forced"])
        self.assertTrue(os.path.exists(G.marker_path(self.plan)))
        self.assertIn(self.h, open(G.marker_path(self.plan)).read())
        with self.assertRaisesRegex(G.HoldoutRefused, "second run"):
            G.guard(self.plan, self.h)
        with self.assertRaisesRegex(G.HoldoutRefused, "second run"):
            G.guard(self.plan, self.h, force=True, reason="  ")
        info2 = G.guard(self.plan, self.h, force=True, reason="data fix")
        self.assertTrue(info2["forced"])
        self.assertIn("reason=data fix", open(G.marker_path(self.plan)).read())

    def test_run_holdout_end_to_end_with_stub_runner(self):
        self.commit()
        old = os.getcwd()
        os.chdir(self.d)
        try:
            stub = lambda s: dict(final_equity=1000.0, cagr=0.0, eq_mdd=0.1, profit_factor=2.0, fee_drag=0.1, weekly_yield=0.0,  # noqa: E731
                                  sharpe=0.0, cashflow_gap=0.0)
            md = R.run_holdout(self.plan, {"k": 2.0}, ["ETHUSDT"], "ho", runner=stub)
            self.assertIn(self.h, md)
            self.assertTrue(os.path.exists(os.path.join(self.d, "reports", "ho", "holdout.json")))
            with self.assertRaises(G.HoldoutRefused):
                R.run_holdout(self.plan, {"k": 2.0}, ["ETHUSDT"], "ho", runner=stub)
            md2 = R.run_holdout(self.plan, {"k": 2.0}, ["ETHUSDT"], "ho", force=True, reason="rerun after typo", runner=stub)
            self.assertIn("FORCED RERUN. Reason: rerun after typo", md2)
            with self.assertRaises(G.HoldoutRefused):
                R.run_holdout(self.plan, {"k": 3.0}, ["ETHUSDT"], "ho2", runner=stub)         # different config
        finally:
            os.chdir(old)


if __name__ == "__main__":
    unittest.main()
