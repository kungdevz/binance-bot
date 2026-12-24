"""Pyramid grid R9 – metrics, screening, benchmarks, rubric with auto-rejects, report tool."""
import math
import os
import pathlib
import sys
import tempfile
import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_pyramid_r06_engine import walk  # noqa: E402

from grid_bot.strategy.pyramid import metrics as M  # noqa: E402
from grid_bot.strategy.pyramid.config import PyramidConfig  # noqa: E402
from grid_bot.strategy.pyramid.session import run_backtest  # noqa: E402
from grid_bot.tools import pyramid_report as R  # noqa: E402


def hours(start="2024-01-01", n=24 * 7 * 4):
    return pd.date_range(start, periods=n, freq="h")


def fake_result(equity, sales, fees=0.0, slip=0.0, start=0, adx=None):
    """Minimal stand-in for session.run_backtest output."""
    n = len(equity)
    main = SimpleNamespace(lock_buy_activations=2, lock_sell_activations=1, hours={"S1": n // 2, "S2": 0, "S3": 0})
    s = SimpleNamespace(sales_log=sales, fees_total=lambda: fees, slippage_total=lambda: slip, main=main,
                        upper_resets=1, lower_resets=1, returns=1, s0_timeouts=0, trend_exits=0, hedge=None, hours={"FROZEN": n // 4, "EXITED": 0})
    return {"session": s, "start": start, "equity": np.asarray(equity, float), "times": hours(n=n).to_numpy(),
            "adx": np.full(n, 20.0) if adx is None else adx, "config_hash": "h", "cashflow_gap": 0.0}


class TestCurve(unittest.TestCase):
    def test_max_drawdown(self):
        self.assertAlmostEqual(M.max_drawdown([100, 120, 90, 110]), 0.25)
        self.assertEqual(M.max_drawdown([100, 101, 102]), 0.0)

    def test_underwater_days(self):
        self.assertAlmostEqual(M.longest_underwater_days([1, 2, 1.5, 1.5, 2, 3]), 2 / 24)

    def test_cagr_doubling_in_a_year(self):
        c = np.linspace(100, 200, 365 * 24 + 1)
        self.assertAlmostEqual(M.cagr(c), 1.0, places=6)

    def test_sharpe_sortino_known_daily_returns(self):
        daily = np.array([100, 101, 99.99, 102, 101.0, 103])
        curve = np.repeat(daily, 24)
        t = hours(n=len(curve))
        r = daily[1:] / daily[:-1] - 1
        want_sh = r.mean() / r.std(ddof=1) * math.sqrt(365)
        want_so = r.mean() / math.sqrt(np.mean(np.minimum(r, 0) ** 2)) * math.sqrt(365)
        sh, so = M.sharpe_sortino(curve, t)
        self.assertAlmostEqual(sh, want_sh)
        self.assertAlmostEqual(so, want_so)

    def test_calmar(self):
        c = np.r_[np.linspace(100, 120, 24 * 100), np.linspace(120, 90, 24 * 100), np.linspace(90, 130, 24 * 165)]
        m = M.curve_metrics(c, hours(n=len(c)), 100.0)
        self.assertAlmostEqual(m["eq_mdd"], 0.25, places=3)
        self.assertAlmostEqual(m["calmar"], m["cagr"] / m["eq_mdd"])


class TestWeekly(unittest.TestCase):
    def test_week_start_is_monday(self):
        self.assertEqual(M.week_start("2024-01-07 23:00"), pd.Timestamp("2024-01-01"))   # Sunday -> Monday before
        self.assertEqual(M.week_start("2024-01-08 00:00"), pd.Timestamp("2024-01-08"))

    def test_weekly_net_includes_losses_and_empty_weeks(self):
        t = hours()                                    # starts Monday 2024-01-01, 4 weeks
        sales = [(5, 10.0), (30, -4.0), (24 * 8, -7.0), (24 * 22, 2.0)]
        net = M.weekly_net(sales, t, 0)
        self.assertEqual(list(net.round(6)), [6.0, -7.0, 0.0, 2.0])
        self.assertEqual(M.longest_negative_run(pd.Series([1, -1, -1, 0, -1])), 2)

    def test_regime_mix(self):
        t = hours(n=24 * 21)
        adx = np.r_[np.full(24 * 7, 15.0), np.linspace(26, 35, 24 * 7), np.linspace(35, 26, 24 * 7)]
        mix = M.regime_mix(adx, t, 0)
        self.assertAlmostEqual(mix["low"], 1 / 3)
        self.assertAlmostEqual(mix["rising"], 1 / 3)
        self.assertAlmostEqual(mix["falling"], 1 / 3)


class TestComputeMetrics(unittest.TestCase):
    def test_profit_factor_fee_drag_and_weekly(self):
        eq = np.full(24 * 7 * 4, 1000.0)
        sales = [(10, 10.0), (20, 20.0), (24 * 8, -5.0)]
        m = M.compute_metrics(fake_result(eq, sales, fees=3.0, slip=0.0), 1000.0)
        self.assertAlmostEqual(m["profit_factor"], 6.0)
        self.assertAlmostEqual(m["fee_drag"], 3.0 / 30.0)
        self.assertAlmostEqual(m["weekly_yield"], (30 - 5) / 4 / 1000)
        self.assertAlmostEqual(m["pct_pos_weeks"], 0.25)
        self.assertEqual(m["max_neg_weeks"], 1)
        self.assertAlmostEqual(m["cycles_per_week"], 0.75)
        self.assertEqual(m["lock_activations"], 3)

    def test_no_loss_profit_factor_capped(self):
        m = M.compute_metrics(fake_result(np.full(24 * 14, 1000.0), [(5, 10.0)]), 1000.0)
        self.assertEqual(m["profit_factor"], 99.0)

    def test_ddr_na_when_balance_mdd_below_one_percent(self):
        eq = np.r_[np.full(300, 1000.0), np.linspace(1000, 800, 100), np.full(300, 800.0)]
        m = M.compute_metrics(fake_result(eq, [(10, 5.0), (20, 5.0)]), 1000.0)
        self.assertIsNone(m["ddr"])
        self.assertIn("n/a", m["ddr_text"])
        self.assertAlmostEqual(m["eq_mdd"], 0.2, places=3)

    def test_ddr_defined_with_realized_loss(self):
        eq = np.r_[np.full(300, 1000.0), np.linspace(1000, 800, 100), np.full(300, 800.0)]
        m = M.compute_metrics(fake_result(eq, [(10, 20.0), (350, -60.0)]), 1000.0)
        self.assertAlmostEqual(m["bal_mdd"], 60 / 1020)
        self.assertAlmostEqual(m["ddr"], m["eq_mdd"] / m["bal_mdd"])

    def test_real_run_has_all_fields(self):
        df = walk(seed=1, vol=1.5)
        r = run_backtest(df, PyramidConfig(k=1.6), "ETHUSDT")
        m = M.compute_metrics(r, 1000.0)
        self.assertGreater(m["sells"], 0)
        self.assertGreater(m["fees"], 0)
        self.assertAlmostEqual(sum(m["regime_mix"].values()), 1.0)
        self.assertAlmostEqual(m["cashflow_gap"], 0.0, delta=0.01)
        s = r["session"]
        self.assertAlmostEqual(sum(x for _, x in s.sales_log), sum(e.realized for e in s.engines()), delta=0.01)


class TestScreeningAndBenchmarks(unittest.TestCase):
    def test_screening(self):
        df = walk(n=24 * 60, seed=2, start="2021-12-01")
        a = M.screening(df, "ETHUSDT")
        self.assertTrue(a["age_ok"])
        self.assertAlmostEqual(a["listing_age_years"], (pd.Timestamp("2021-12-01") - pd.Timestamp("2017-08-17")).days / 365.25)
        self.assertGreater(a["mean_24h_quote_volume"], 0)
        daily = df.set_index("Time")["Close"].resample("1D").last()
        self.assertAlmostEqual(a["annual_vol"], float(np.log(daily).diff().dropna().std(ddof=1) * math.sqrt(365)))
        b = M.screening(walk(n=24 * 60, seed=2, start="2020-01-01"), "BNBUSDT")
        self.assertFalse(b["age_ok"])                                  # BNB listed 2017-11: 2.2 years in 2020-01

    def test_hold_x_hand_calculation(self):
        c = np.array([100.0, 110.0])
        self.assertAlmostEqual(M.hold_curve(c, 1000.0, 0.5)[-1], 500 + 500 / 100 * 0.999 * 110)
        self.assertAlmostEqual(M.hold_curve(c, 1000.0, 1.0)[-1], 1000 / 100 * 0.999 * 110)
        self.assertAlmostEqual(M.hold_curve(c, 1000.0, 0.0)[-1], 1000.0)
        self.assertAlmostEqual(M.hold_curve(c, 1000.0, 0.5, cost_mult=1.5)[0], 500 + 500 * (1 - 0.0015))

    def test_current_engine_runner_and_error(self):
        ok = M.current_engine_benchmark("x.csv", ("a", "b"), runner=lambda p, v: {"return_pct": 1.5, "max_drawdown_pct": -10.0, "final_equity": 1015.0, "period": ["a", "b"], "junk": 1})
        self.assertEqual(ok["a"]["return_pct"], 1.5)
        self.assertNotIn("junk", ok["a"])

        def boom(p, v):
            raise FileNotFoundError("no perp data")
        bad = M.current_engine_benchmark("x.csv", ("a",), runner=boom)
        self.assertIn("no perp data", bad["error"])


def mm(eq_mdd=0.2, ddr=2.0, pf=2.0, fee=0.1, calmar=1.0, yld=0.001, pos=0.5, sortino=1.0, neg=0):
    return dict(eq_mdd=eq_mdd, ddr=ddr, profit_factor=pf, fee_drag=fee, calmar=calmar, weekly_yield=yld, pct_pos_weeks=pos,
                sortino=sortino, max_neg_weeks=neg, sharpe=1.0)


def setting(**kw):
    return {c: mm(**kw) for c in ("BTCUSDT", "ETHUSDT", "BNBUSDT")}


class TestRubric(unittest.TestCase):
    def test_each_auto_reject(self):
        self.assertTrue(any("equity MDD" in r for r in M.reject_reasons({"X": mm(eq_mdd=0.31)})))
        self.assertTrue(any("DDR" in r for r in M.reject_reasons({"X": mm(ddr=3.6)})))
        self.assertEqual(M.reject_reasons({"X": mm(ddr=None)}), [])               # DDR n/a: no DDR reject
        self.assertTrue(any("profit factor" in r for r in M.reject_reasons({"X": mm(pf=1.49)})))
        self.assertTrue(any("fee drag" in r for r in M.reject_reasons({"X": mm(fee=0.31)})))
        self.assertEqual(M.reject_reasons({"X": mm(eq_mdd=0.30, ddr=3.5, pf=1.5, fee=0.30)}), [])   # boundaries pass

    def test_one_coin_rejects_the_setting(self):
        s = setting()
        s["ETHUSDT"] = mm(pf=1.0)
        r = M.score_settings({"A": s, "B": setting()})
        self.assertIn("A", r["rejected"])
        self.assertEqual(r["winner"], "B")

    def test_all_rejected_has_no_winner(self):
        r = M.score_settings({"A": setting(eq_mdd=0.5), "B": setting(pf=1.0)})
        self.assertIsNone(r["winner"])
        self.assertEqual(set(r["rejected"]), {"A", "B"})
        self.assertEqual(r["scores"], {})

    def test_single_setting_scores_one_everywhere(self):
        r = M.score_settings({"A": setting()})
        sc = r["scores"]["A"]
        self.assertAlmostEqual(sc["safety"], 35)
        self.assertAlmostEqual(sc["cashflow"], 30)
        self.assertAlmostEqual(sc["efficiency"], 20)
        self.assertAlmostEqual(sc["total"], 85)
        self.assertEqual(r["max_points"], 85)
        r2 = M.score_settings({"A": setting()}, {"A": 0.5})
        self.assertAlmostEqual(r2["scores"]["A"]["total"], 85 + 7.5)
        self.assertEqual(r2["max_points"], 100)

    def test_min_max_across_settings_and_coin_average(self):
        good, bad = setting(calmar=2.0, ddr=1.0, yld=0.002, pos=0.6, sortino=2.0, pf=3.0), setting()
        r = M.score_settings({"good": good, "bad": bad})
        self.assertAlmostEqual(r["scores"]["good"]["total"], 85)
        self.assertAlmostEqual(r["scores"]["bad"]["total"], 0)
        mid = {c: mm(calmar=c_) for c, c_ in zip(("BTCUSDT", "ETHUSDT", "BNBUSDT"), (1.0, 2.0, 3.0))}   # mean 2.0
        r2 = M.score_settings({"lo": setting(calmar=1.0), "hi": setting(calmar=3.0), "mid": mid})
        self.assertAlmostEqual(r2["scores"]["mid"]["safety"], 35 * 0.5 * 0.5 + 35 * 0.5 * 1.0, places=6)  # ddr equal: 1.0 half

    def test_ddr_na_scores_one(self):
        r = M.score_settings({"na": setting(ddr=None), "d1": setting(ddr=1.0), "d3": setting(ddr=3.0)})
        sc = {k: v["safety"] for k, v in r["scores"].items()}
        self.assertAlmostEqual(sc["na"], sc["d1"])                      # n/a scores like the best DDR
        self.assertAlmostEqual(sc["d1"] - sc["d3"], 17.5)               # the DDR half is 35 / 2

    def test_long_negative_run_zeroes_cash_flow_for_that_coin(self):
        a = setting(yld=0.002, pos=0.6)
        b = setting(yld=0.002, pos=0.6)
        b["ETHUSDT"] = mm(yld=0.002, pos=0.6, neg=4)
        r = M.score_settings({"a": a, "b": b})
        self.assertGreater(r["scores"]["a"]["cashflow"], r["scores"]["b"]["cashflow"])
        self.assertAlmostEqual(r["scores"]["a"]["cashflow"], 30)

    def test_stability_score(self):
        self.assertAlmostEqual(M.stability_score(1.0, 0.9, 1.2), 0.85)
        self.assertAlmostEqual(M.stability_score(1.0, -2.0, 1.0), 0.5)          # a side clips at 0
        self.assertEqual(M.stability_score(0.0, 1.0, 1.0), 0.0)


class TestReport(unittest.TestCase):
    def test_scoring_start(self):
        df = pd.DataFrame({"Time": pd.date_range("2021-08-14", periods=5, freq="h")})
        self.assertEqual(R.scoring_start(df, "data/ETHUSDT_1h_pyr_calib.csv"), pd.Timestamp("2021-11-22"))
        self.assertEqual(R.scoring_start(df, "data/ETHUSDT_1h_pyr_holdout.csv"), pd.Timestamp("2021-08-14") + pd.Timedelta(days=100))

    def test_sweep_and_report_folder(self):
        old_dir, old_cwd = R.DATA_DIR, os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "data"))
            for sym, seed in (("ETHUSDT", 1), ("BTCUSDT", 2)):
                walk(n=7000, seed=seed, start="2021-08-14", vol=0.6).to_csv(os.path.join(tmp, "data", f"{sym}_1h_pyr_calib.csv"), index=False)
            os.chdir(tmp)
            try:
                R.DATA_DIR = "data"
                sw = R.sweep(["ETHUSDT", "BTCUSDT"], [168], [1.6, 2.0], [0.2], workers=1, stability=True)
                self.assertEqual(set(sw["results"]), {"W168_k1.6_K0.2", "W168_k2.0_K0.2"})
                m = sw["results"]["W168_k1.6_K0.2"]["ETHUSDT"]
                self.assertEqual(m["config_hash"], PyramidConfig(w=168, k=1.6, k_buy=0.2, k_sell=0.2).hash())
                self.assertEqual(m["start_time"], "2021-11-22 00:00:00")
                self.assertAlmostEqual(m["cashflow_gap"], 0.0, delta=0.01)
                self.assertEqual(set(sw["stability"]), set(sw["results"]))
                extra = R.bench_and_screen(["ETHUSDT", "BTCUSDT"], "calib", 0.5)
                md = R.write_report("t", sw, extra)
                for f in ("results.json", "results.md", "summary.md"):
                    self.assertTrue(os.path.exists(os.path.join(tmp, "reports", "t", f)))
                self.assertIn("Pyramid grid summary", md)
                self.assertIn("hold X return", md)
            finally:
                os.chdir(old_cwd)
                R.DATA_DIR = old_dir


if __name__ == "__main__":
    unittest.main()
