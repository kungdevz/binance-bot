"""Harvester R7 – informational benchmarks, per-coin records, equal-weight portfolio, markdown / JSON, report tool."""
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import numpy as np
import pandas as pd

from grid_bot.strategy.harvester import metrics as M
from grid_bot.strategy.harvester import report as R
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.tools import harvester_report as T

CAP = 10_000.0


def synth(n=24 * 300, seed=4, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.012, n)) * 0.6 + 0.35 * np.sin(np.arange(n) / 90))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"Time": pd.date_range(start, periods=n, freq="h"), "Open": o, "High": np.maximum(o, c) * 1.004,
                         "Low": np.minimum(o, c) * 0.996, "Close": c, "Volume": np.full(n, 1e6), "QuoteVolume": np.full(n, 1e8)})


class TestBenchmarks(unittest.TestCase):
    def test_hand_calculation(self):
        cfgA, cfgB = HarvesterConfig("BTCUSDT", 0.025), HarvesterConfig("ETHUSDT", 0.04)
        for cfg, x, ceil in ((cfgA, 0.15, 0.60), (cfgB, 0.10, 0.40)):
            b = R.bench_curves([100.0, 110.0, 90.0], cfg)
            for key, s in (("hold_x_init", x), ("hold_ceiling", ceil), ("buy_hold", 1.0)):
                self.assertAlmostEqual(b[key][0], (1 - s) * CAP + s * CAP * 0.999, places=6)
                self.assertAlmostEqual(b[key][1], (1 - s) * CAP + s * CAP / 100 * 0.999 * 110, places=6)
            self.assertAlmostEqual(b["buy_hold"][2], CAP / 100 * 0.999 * 90, places=6)

    def test_curve_summary(self):
        c = np.r_[np.linspace(10_000, 12_000, 4380), np.linspace(12_000, 9_000, 4380)]
        s = R.curve_summary(c, pd.date_range("2024-01-01", periods=len(c), freq="h"), CAP)
        self.assertAlmostEqual(s["final"], 9000.0)
        self.assertAlmostEqual(s["return"], -0.10)
        self.assertAlmostEqual(s["mdd"], 0.25)
        self.assertAlmostEqual(s["cagr"], 0.9 - 1, places=6)          # exactly one year


class TestRunCoin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = synth()
        cls.cfg = HarvesterConfig("ETHUSDT", 0.025, 0.5)
        cls.rec = R.run_coin(cls.df, cls.cfg, "calibration", cls.df["Time"][24 * 60])

    def test_record(self):
        r = self.rec
        self.assertEqual((r["symbol"], r["tier"], r["role"]), ("ETHUSDT", "B", "calibration"))
        self.assertIn(r["verdict"], ("GO", "NO-GO"))
        self.assertEqual(r["config_hash"], self.cfg.hash())
        self.assertEqual(set(r["benchmarks"]), set(R.BENCH))
        self.assertTrue(r["checks"]["ok"])
        self.assertLessEqual(r["checks"]["cashflow_gap"], 1e-6)
        c = r["_curves"]
        self.assertEqual(len(c["combined"]), r["base"]["bars"])
        self.assertEqual(len(c["bench"]["buy_hold"]), r["base"]["bars"])
        self.assertEqual(r["scored_from"], str(pd.Timestamp(self.df["Time"][24 * 60])))

    def test_benchmarks_never_change_the_verdict(self):
        r = self.rec
        again = M.evaluate(r["base"], r["stress"], "calibration")
        self.assertEqual((again.verdict, again.gates), (r["verdict"], r["gates"]))

    def test_benchmark_matches_close_series(self):
        r = self.rec
        close = self.df["Close"].to_numpy()[24 * 60:]
        want = M.hold_curve(close, CAP, 1.0)[-1]
        self.assertAlmostEqual(r["benchmarks"]["buy_hold"]["final"], want, places=6)


def fake_record(symbol, t0, n, equity_scale=1.0, inflow=1.0):
    t = pd.date_range(t0, periods=n, freq="h").to_numpy()
    comb = (CAP + np.arange(n) * equity_scale)
    bench = {k: np.full(n, CAP) + (np.arange(n) * 0.5 if k == "buy_hold" else 0.0) for k in R.BENCH}
    return {"symbol": symbol, "verdict": "GO", "_curves": {"times": t, "combined": comb, "inflow": np.full(n, inflow), "close": np.full(n, 100.0),
                                                           "bench": bench, "capital": CAP}}


class TestPortfolio(unittest.TestCase):
    def test_identical_coins_equal_single(self):
        a, b = fake_record("A", "2024-01-01", 8760), fake_record("B", "2024-01-01", 8760)
        p = R.portfolio([a, b])
        s = R.curve_summary(a["_curves"]["combined"], a["_curves"]["times"], CAP)
        self.assertAlmostEqual(p["return"], s["return"], places=9)
        self.assertAlmostEqual(p["mdd"], s["mdd"], places=9)
        self.assertAlmostEqual(p["cash_yield"], 8760.0 / CAP / 1.0, places=9)           # inflow 1/bar, one year, per coin capital
        self.assertAlmostEqual(p["benchmarks"]["buy_hold"]["return"], 8759 * 0.5 / CAP, places=9)

    def test_common_window_and_rebasing(self):
        a = fake_record("A", "2024-01-01", 2000)
        b = fake_record("B", "2024-02-01", 2000)                       # starts 744 h later
        p = R.portfolio([a, b])
        self.assertEqual(p["from"], str(pd.Timestamp("2024-02-01")))
        self.assertEqual(p["bars"], 2000 - 744)
        self.assertEqual(p["coins"], ["A", "B"])
        self.assertAlmostEqual(p["wallet_inflows"], 2 * (2000 - 744) * 1.0)
        # coin A rebased to 10,000 at the window start: its growth since then is relative
        ea = a["_curves"]["combined"][744:]
        eb = b["_curves"]["combined"][:2000 - 744]
        want = np.mean([ea / ea[0] * CAP, eb / eb[0] * CAP], axis=0)[-1] / CAP - 1
        self.assertAlmostEqual(p["return"], want, places=9)

    def test_none_cases(self):
        self.assertIsNone(R.portfolio([fake_record("A", "2024-01-01", 100)]))
        self.assertIsNone(R.portfolio([fake_record("A", "2024-01-01", 100), fake_record("B", "2025-01-01", 100)]))


class TestOutput(unittest.TestCase):
    def test_markdown_and_json(self):
        df = synth()
        recs = [R.run_coin(df, HarvesterConfig("ETHUSDT", 0.025), "calibration", df["Time"][24 * 60]),
                R.run_coin(synth(seed=9), HarvesterConfig("ETHUSDT", 0.025), "calibration", df["Time"][24 * 60])]
        recs[1]["symbol"] = "BNBUSDT"
        port = R.portfolio(recs)
        md = R.to_markdown("t", recs, port)
        for s in ("Survivorship bias", "informational", "hold ceiling", "buy&hold", "Equal-weight portfolio", "Monthly wallet inflow",
                  "ETHUSDT", "BNBUSDT", recs[0]["config_hash"][:12], "run checks"):
            self.assertIn(s, md, s)
        self.assertIn(f"**{recs[0]['verdict']}**", md)
        js = R.to_json(recs, port)
        self.assertNotIn("_curves", json.dumps(js, default=float))
        self.assertEqual(len(js["coins"]), 2)
        self.assertIn("Survivorship", js["disclosure"])
        self.assertIn(R.summary_line(recs).split(" ")[0], ("GO", "NO-GO", "CONDITIONAL"))


def git_plan(directory, hashes=None, commit=True):
    """A temp git repo with a committed PLAN.md that lists the given (default: all R8) config hashes."""
    subprocess.run(["git", "init", "-q", directory], check=True)
    hashes = hashes if hashes is not None else [h[4] for h in T.plan_table()]
    path = os.path.join(directory, "PLAN.md")
    open(path, "w").write("# plan\n" + "\n".join(hashes) + "\n")
    if commit:
        subprocess.run(["git", "-C", directory, "add", "PLAN.md"], check=True)
        subprocess.run(["git", "-C", directory, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "plan"], check=True)
    return path


class TestTool(unittest.TestCase):
    def test_run_and_sweep_write_files(self):
        df = synth(24 * 220)
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(T, "load", lambda s, r: (df, df["Time"][24 * 60])):
            os.chdir(tmp)
            try:
                T.main(["run", "--symbols", "ETHUSDT", "BNBUSDT", "--step", "0.025", "--k", "0.5", "--name", "demo"])
                for f in ("results.json", "results.md", "summary.md"):
                    self.assertTrue(os.path.exists(os.path.join(tmp, "reports", "demo", f)), f)
                js = json.load(open(os.path.join(tmp, "reports", "demo", "results.json")))
                self.assertEqual({c["symbol"] for c in js["coins"]}, {"ETHUSDT", "BNBUSDT"})
                self.assertIsNotNone(js["portfolio"])
                plan = git_plan(os.path.join(tmp, "plan"))
                T.main(["sweep", "--symbols", "ETHUSDT", "--name", "swp", "--plan", plan])
                sw = json.load(open(os.path.join(tmp, "reports", "swp", "results.json")))
                self.assertEqual(len(sw["rows"]), 6)
                self.assertEqual(len({r["candidate"] for r in sw["rows"]}), 6)
                self.assertIn("ranking", sw)
                self.assertEqual(sw["tier"], "B")
                md = open(os.path.join(tmp, "reports", "swp", "results.md")).read()
                self.assertIn("candidate sweep", md)
                self.assertIn("below floor", md)
                self.assertIn("Benchmarks (informational", md)
            finally:
                os.chdir(old)

    def test_dataset_lookup(self):
        self.assertTrue(T.dataset("SUIUSDT", "cross_sectional")["path"].endswith("SUIUSDT_1h_harv_xs.csv"))
        with self.assertRaises(SystemExit):
            T.dataset("SUIUSDT", "temporal")


if __name__ == "__main__":
    unittest.main()
