"""Pyramid grid R11 – calibration study: grid, run checks, rubric on stitched OOS, pass rule, go / no-go."""
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_pyramid_r06_engine import walk  # noqa: E402

from grid_bot.strategy.pyramid.metrics import hold_curve  # noqa: E402
from grid_bot.tools import pyramid_calibrate as C  # noqa: E402
from grid_bot.tools import pyramid_report as R  # noqa: E402

COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT"]


def met(ret=10.0, mdd=0.2, **kw):
    m = dict(eq_mdd=mdd, ddr=2.0, profit_factor=2.0, fee_drag=0.1, calmar=1.0, weekly_yield=0.001, pct_pos_weeks=0.5,
             sortino=1.0, max_neg_weeks=0, sharpe=1.0, return_pct=ret)
    m.update(kw)
    return m


def study(good_ret=10.0, good_mdd=0.2, reject_all=False):
    bad = met(mdd=0.5)
    main = {"A": {c: (bad if reject_all else met(good_ret, good_mdd)) for c in COINS},
            "B": {c: bad for c in COINS}}
    st = {n: {"main": v, "minus": v, "plus": v} for n, v in main.items()}
    return {"stitched": st, "eval": {}, "crash": {}, "checks": {}, "bench_runs": {c: [] for c in COINS}}


HOLD = {"return_pct": 5.0, "eq_mdd": 0.4}


class TestGridAndGoNoGo(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(C, "stitched_benchmark", lambda runs, cap, x, fee=0.001: dict(HOLD))
        p.start()
        self.addCleanup(p.stop)

    def test_grid_is_24_distinct_settings(self):
        g = C.setting_grid()
        self.assertEqual(len(g), 24)
        self.assertEqual(len({n for n, *_ in g}), 24)
        self.assertEqual({w for _, w, _, _ in g}, {80, 168, 336, 720})
        self.assertEqual({k for _, _, k, _ in g}, {1.6, 2.0, 2.5})
        self.assertEqual({kk for _, _, _, kk in g}, {0.0, 0.2})

    def test_variant_kw_rounds_to_whole_hours(self):
        self.assertEqual((C.variant_kw(168, 2.0, 0.2, "minus")["w"], C.variant_kw(168, 2.0, 0.2, "plus")["w"]), (143, 193))
        self.assertEqual((C.variant_kw(80, 2.0, 0.2, "minus")["w"], C.variant_kw(80, 2.0, 0.2, "plus")["w"]), (68, 92))
        self.assertEqual((C.variant_kw(336, 2.0, 0.2, "minus")["w"], C.variant_kw(336, 2.0, 0.2, "plus")["w"]), (286, 386))
        kw = C.variant_kw(720, 2.5, 0.0, "main")
        self.assertEqual((kw["w"], kw["k"], kw["k_buy"], kw["k_sell"], kw["x"]), (720, 2.5, 0.0, 0.0, 0.5))

    def test_all_rejected_is_no_go(self):
        d = C.decide(study(reject_all=True), COINS)
        self.assertIsNone(d["winner"])
        self.assertFalse(d["go"])
        self.assertIn("every setting was auto-rejected", d["reasons"][0])

    def test_winner_beating_hold_on_two_coins_passes_rule(self):
        d = C.decide(study(good_ret=10.0, good_mdd=0.2), COINS)
        self.assertEqual(d["winner"], "A")
        self.assertTrue(d["pass_rule"]["passed"])
        self.assertFalse(d["go"])                                     # cost stress not supplied yet

    def test_winner_failing_pass_rule_is_no_go(self):
        d = C.decide(study(good_ret=1.0, good_mdd=0.2), COINS)         # return below hold X on all coins
        self.assertFalse(d["pass_rule"]["passed"])
        self.assertFalse(d["go"])
        self.assertTrue(any("beats hold X" in r for r in d["reasons"]))
        with mock.patch.object(C, "stitched_benchmark", lambda runs, cap, x, fee=0.001: {"return_pct": 5.0, "eq_mdd": 0.2}):
            d2 = C.decide(study(good_ret=10.0, good_mdd=0.25), COINS)   # drawdown above hold X on all coins
        self.assertFalse(d2["pass_rule"]["passed"])

    def test_pass_rule_needs_two_of_three(self):
        s = study()
        s["stitched"]["A"]["main"]["BNBUSDT"] = met(1.0, 0.2)
        self.assertTrue(C.decide(s, COINS)["pass_rule"]["passed"])     # 2 of 3
        s["stitched"]["A"]["main"]["ETHUSDT"] = met(1.0, 0.2)
        self.assertFalse(C.decide(s, COINS)["pass_rule"]["passed"])    # 1 of 3

    def test_cost_stress_gate(self):
        ok = {"cost_1.5x": {"BTCUSDT": met(pf=2.0), "ETHUSDT": dict(met(), profit_factor=2.0), "BNBUSDT": dict(met(), profit_factor=1.0)}}
        d = C.decide(study(), COINS, ok)
        self.assertTrue(d["cost_stress"]["passed"])                    # 2 of 3
        self.assertTrue(d["go"])
        bad = {"cost_1.5x": {c: dict(met(), profit_factor=1.0) for c in COINS}}
        d2 = C.decide(study(), COINS, bad)
        self.assertFalse(d2["go"])
        self.assertTrue(any("1.5x cost test" in r for r in d2["reasons"]))

    def test_run_checks(self):
        base = {"errors": [], "max_abs_gap": 0.005, "bad_first_scored": 0, "runs": 10, "expected_runs": 10}
        self.assertTrue(C.checks_ok(base))
        self.assertFalse(C.checks_ok({**base, "errors": ["x"]}))
        self.assertFalse(C.checks_ok({**base, "max_abs_gap": 0.02}))
        self.assertFalse(C.checks_ok({**base, "bad_first_scored": 1}))
        self.assertFalse(C.checks_ok({**base, "runs": 9}))


class TestStudyRun(unittest.TestCase):
    def test_small_study_end_to_end(self):
        old_dir, old_cwd = R.DATA_DIR, os.getcwd()
        two = [("W168_k1.6_K0.2", 168, 1.6, 0.2), ("W168_k2.0_K0.0", 168, 2.0, 0.0)]
        crash = (__import__("pandas").Timestamp("2022-02-01"), __import__("pandas").Timestamp("2022-03-20"))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(C, "setting_grid", lambda: two), mock.patch.object(C, "CRASH", crash):
            os.makedirs(os.path.join(tmp, "data"))
            walk(n=5800, seed=2, start="2021-08-14", vol=0.6).to_csv(os.path.join(tmp, "data", "ETHUSDT_1h_pyr_calib.csv"), index=False)
            os.chdir(tmp)
            try:
                R.DATA_DIR = "data"
                R._DF.clear()
                wins = R.data_windows(["ETHUSDT"], train_months=2, oos_months=1, step_months=1, embargo_days=3)
                st = C.run_study(["ETHUSDT"], wins, workers=1)
                chk = st["checks"]
                self.assertEqual(chk["errors"], [])
                self.assertEqual(chk["runs"], len(two) * 3 * len(wins) * 2 + len(two))      # configs x windows x 2 + crash runs
                self.assertEqual(chk["runs"], chk["expected_runs"])
                self.assertTrue(C.checks_ok(chk))
                self.assertEqual(set(st["stitched"]), {n for n, *_ in two})
                self.assertEqual(set(st["stitched"]["W168_k1.6_K0.2"]), {"main", "minus", "plus"})
                m = st["stitched"]["W168_k1.6_K0.2"]["main"]["ETHUSDT"]
                for key in ("profit_factor", "fee_drag", "weekly_yield", "pct_pos_weeks", "max_neg_weeks", "calmar", "sortino", "sharpe", "eq_mdd"):
                    self.assertIn(key, m)
                d = C.decide(st, ["ETHUSDT"])
                md = C.report("t", st, d, wins, ["ETHUSDT"], None, {"ETHUSDT": {"annual_vol": 0.5, "vol_ok": True, "listing_age_years": 4.0, "age_ok": True, "mean_24h_quote_volume": 1e9}})
                self.assertIn("selection set", md)
                self.assertIn("NO-GO" if not d["go"] else "GO", md)
                self.assertIn("Crash set", md)
            finally:
                os.chdir(old_cwd)
                R.DATA_DIR = old_dir
                R._DF.clear()

    def test_refuses_without_plan(self):
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                with mock.patch.object(sys, "argv", ["x", "--name", "nope"]), self.assertRaises(SystemExit) as cm:
                    C.main()
                self.assertIn("PLAN.md", str(cm.exception))
            finally:
                os.chdir(old)


class TestStitchedMetrics(unittest.TestCase):
    def test_stitched_equals_window_when_one_window(self):
        from grid_bot.strategy.pyramid.config import PyramidConfig
        from grid_bot.strategy.pyramid.validation import run_window, stitched_metrics, stitched_benchmark
        import pandas as pd
        df = walk(n=7000, seed=3, start="2021-08-14", vol=0.6)
        r = run_window(df, "ETHUSDT", PyramidConfig(k=1.6), pd.Timestamp("2021-12-20"), pd.Timestamp("2022-02-10"))
        s = stitched_metrics([r], 1000.0)
        for k in ("final_equity", "eq_mdd", "profit_factor", "sells", "fees", "weekly_yield", "pct_pos_weeks"):
            self.assertAlmostEqual(s[k], r["metrics"][k], places=6, msg=k)
        b = stitched_benchmark([r], 1000.0, 0.5)
        self.assertAlmostEqual(b["final_equity"], float(hold_curve(r["close"], 1000.0, 0.5)[-1]))

    def test_two_windows_scale_sales_and_chain(self):
        from grid_bot.strategy.pyramid.config import PyramidConfig
        from grid_bot.strategy.pyramid.validation import run_window, stitched_metrics
        import pandas as pd
        df = walk(n=7000, seed=3, start="2021-08-14", vol=0.6)
        cfg = PyramidConfig(k=1.6)
        a = run_window(df, "ETHUSDT", cfg, pd.Timestamp("2021-12-01"), pd.Timestamp("2021-12-25"))
        b = run_window(df, "ETHUSDT", cfg, pd.Timestamp("2022-01-05"), pd.Timestamp("2022-02-05"))
        s = stitched_metrics([a, b], 1000.0)
        self.assertAlmostEqual(s["final_equity"], 1000.0 * (1 + a["ret"]) * (1 + b["ret"]), places=4)
        self.assertEqual(s["sells"], a["metrics"]["sells"] + b["metrics"]["sells"])
        self.assertLessEqual(s["cashflow_gap"], 0.01)


if __name__ == "__main__":
    unittest.main()


class TestStudy2(unittest.TestCase):
    def test_build_settings(self):
        base, ex = C.build_settings("base"), C.build_settings("exit")
        self.assertEqual((len(base), len(ex)), (24, 48))
        self.assertEqual(len({n for n, _ in ex}), 48)
        for n, kw in ex:
            self.assertEqual((kw["x"], kw["exit_trigger"]), (0.3, "vwap"))
            self.assertIn(kw["trend_exit"], ("grid", "all"))
            self.assertTrue(n.endswith("exit-" + kw["trend_exit"]))
        self.assertEqual({kw["trend_exit"] for _, kw in ex}, {"grid", "all"})
        self.assertTrue(all(kw["x"] == 0.5 and "trend_exit" not in kw for _, kw in base))

    def test_variant_of_keeps_exit_settings(self):
        _, kw = C.build_settings("exit")[0]
        v = C.variant_of(kw, "minus")
        self.assertEqual((v["w"], v["trend_exit"], v["x"]), (round(kw["w"] * 0.85), kw["trend_exit"], 0.3))

    def test_ddr_not_an_auto_reject_in_study_2(self):
        from grid_bot.strategy.pyramid import metrics as M
        s = {"A": {c: met(ddr=10.0) for c in COINS}}
        self.assertIn("A", M.score_settings(s)["rejected"])
        r = M.score_settings(s, use_ddr=False)
        self.assertEqual(r["rejected"], {})
        self.assertEqual(r["winner"], "A")

    def test_safety_half_uses_equity_mdd_without_ddr(self):
        from grid_bot.strategy.pyramid import metrics as M
        r = M.score_settings({"low": {c: met(mdd=0.15) for c in COINS}, "high": {c: met(mdd=0.25) for c in COINS}}, use_ddr=False)
        self.assertAlmostEqual(r["scores"]["low"]["safety"] - r["scores"]["high"]["safety"], 17.5)

    def test_chain_without_best(self):
        self.assertAlmostEqual(C.chain_without_best([0.5, -0.1, 0.02]), 0.9 * 1.02 - 1)
        self.assertEqual(C.chain_without_best([0.5]), 0.0)

    def test_exit_mode_decide_rules_and_guard(self):
        def st(ret, mdd, wins):
            s = study(good_ret=ret, good_mdd=mdd)
            s["eval"] = {"A": {c: {"windows": [{"oos_ret": r} for r in wins]} for c in COINS}}
            return s
        with mock.patch.object(C, "stitched_benchmark", lambda runs, cap, x, fee=0.001: {"return_pct": 5.0, "eq_mdd": 0.25}):
            ok = C.decide(st(10.0, 0.2, [0.05, 0.04, 0.03]), COINS, mode="exit", x=0.3)
            self.assertTrue(ok["pass_rule"]["passed"])
            self.assertTrue(all(ok["pass_rule"]["guard_positive_without_best_window"].values()))
            lucky = C.decide(st(10.0, 0.2, [0.5, -0.03, -0.03]), COINS, mode="exit", x=0.3)     # one window carries the result
            self.assertFalse(lucky["pass_rule"]["passed"])
            self.assertTrue(any("without its best window" in r for r in lucky["reasons"]))
            ret_low = C.decide(st(2.0, 0.2, [0.05, 0.04, 0.03]), COINS, mode="exit", x=0.3)
            self.assertFalse(ret_low["pass_rule"]["passed"])
            self.assertTrue(any("stitched OOS return" in r for r in ret_low["reasons"]))
            mdd_hi = C.decide(st(10.0, 0.27, [0.05, 0.04, 0.03]), COINS, mode="exit", x=0.3)   # kept (< 30%) but above hold X
            self.assertFalse(mdd_hi["pass_rule"]["passed"])
            self.assertTrue(any("equity MDD" in r for r in mdd_hi["reasons"]))

    def test_checks_need_every_setting_to_exit(self):
        base = {"errors": [], "max_abs_gap": 0.0, "bad_first_scored": 0, "runs": 5, "expected_runs": 5}
        self.assertTrue(C.checks_ok({**base, "settings_without_exit": []}))
        self.assertFalse(C.checks_ok({**base, "settings_without_exit": ["A"]}))

    def test_small_exit_study_end_to_end(self):
        old_dir, old_cwd = R.DATA_DIR, os.getcwd()
        two = [("W168_k1.6_K0.2", 168, 1.6, 0.2), ("W168_k2.0_K0.0", 168, 2.0, 0.0)]
        pd_ = __import__("pandas")
        crash = (pd_.Timestamp("2022-02-01"), pd_.Timestamp("2022-03-20"))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(C, "setting_grid", lambda: two), mock.patch.object(C, "CRASH", crash):
            os.makedirs(os.path.join(tmp, "data"))
            walk(n=5800, seed=2, start="2021-08-14", vol=1.2).to_csv(os.path.join(tmp, "data", "ETHUSDT_1h_pyr_calib.csv"), index=False)
            os.chdir(tmp)
            try:
                R.DATA_DIR = "data"
                R._DF.clear()
                wins = R.data_windows(["ETHUSDT"], train_months=2, oos_months=1, step_months=1, embargo_days=3)
                st = C.run_study(["ETHUSDT"], wins, workers=1, mode="exit")
                chk = st["checks"]
                self.assertEqual(chk["errors"], [])
                self.assertEqual(chk["runs"], chk["expected_runs"])
                self.assertEqual(chk["expected_runs"], 4 * 3 * len(wins) * 2 + 4)
                self.assertIn("settings_without_exit", chk)
                self.assertLessEqual(chk["max_abs_gap"], 0.01)
                self.assertEqual(len(st["stitched"]), 4)
                d = C.decide(st, ["ETHUSDT"], mode="exit", x=0.3)
                md = C.report("t2", st, d, wins, ["ETHUSDT"], None, {"ETHUSDT": {"annual_vol": 0.5, "vol_ok": True, "listing_age_years": 4.0, "age_ok": True, "mean_24h_quote_volume": 1e9}}, "exit", 0.3)
                self.assertIn("VWAP-break", md)
                self.assertIn("% time all USDT", md)
            finally:
                os.chdir(old_cwd)
                R.DATA_DIR = old_dir
                R._DF.clear()
