"""Harvester R8 – calibration: the PLAN lists every candidate hash and gates the sweep; selection wiring, freezing, run checks."""
import json
import os
import pathlib
import re
import subprocess
import tempfile
import unittest
from unittest import mock

import pandas as pd

from grid_bot.strategy.harvester import metrics as M
from grid_bot.strategy.harvester.config import HarvesterConfig, candidates
from grid_bot.tools import harvester_report as T

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLAN = ROOT / "reports" / "harvester-calibration" / "PLAN.md"


def git_plan(directory, hashes, commit=True, extra=""):
    subprocess.run(["git", "init", "-q", directory], check=True)
    path = os.path.join(directory, "PLAN.md")
    open(path, "w").write("# plan\n" + "\n".join(hashes) + "\n" + extra)
    if commit:
        subprocess.run(["git", "-C", directory, "add", "PLAN.md"], check=True)
        subprocess.run(["git", "-C", directory, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p"], check=True)
    return path


class TestPlanTable(unittest.TestCase):
    def test_18_hashes(self):
        rows = T.plan_table()
        self.assertEqual(len(rows), 18)
        self.assertEqual(sum(r[0] == "A" for r in rows), 6)
        self.assertEqual({r[1] for r in rows if r[0] == "A"}, {"BTCUSDT"})
        self.assertEqual({r[1] for r in rows if r[0] == "B"}, {"ETHUSDT", "BNBUSDT"})
        self.assertEqual(len({r[4] for r in rows}), 18)
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}", r[4]) for r in rows))
        a = sorted({(r[2], r[3]) for r in rows if r[0] == "A"})
        b = sorted({(r[2], r[3]) for r in rows if r[0] == "B"})
        self.assertEqual(a, [(s, k) for s in (0.015, 0.025, 0.035) for k in (0.0, 0.5)])
        self.assertEqual(b, [(s, k) for s in (0.025, 0.04, 0.055) for k in (0.0, 0.5)])
        self.assertEqual(rows[0][4], candidates("BTCUSDT")[0].hash())

    def test_real_plan_matches_code(self):
        if not PLAN.exists():
            self.skipTest("PLAN.md not written yet")
        text = PLAN.read_text()
        for r in T.plan_table():
            self.assertIn(r[4], text, r)
        for s in ("smoke run", "BTCUSDT", "step_pct 0.025", "K 0.5", "5.75%", "Selection rule", "0.5 pp", "NO-GO"):
            self.assertIn(s, text, s)


class TestRequirePlan(unittest.TestCase):
    def test_guard(self):
        hs = [r[4] for r in T.plan_table()]
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(SystemExit, "not found"):
                T.require_plan(os.path.join(d, "PLAN.md"), hs)
            p = git_plan(os.path.join(d, "u"), hs, commit=False)
            with self.assertRaisesRegex(SystemExit, "not tracked"):
                T.require_plan(p, hs)
        with tempfile.TemporaryDirectory() as d:
            p = git_plan(d, hs)
            self.assertEqual(len(T.require_plan(p, hs)), 40)
            open(p, "a").write("edit\n")
            with self.assertRaisesRegex(SystemExit, "uncommitted"):
                T.require_plan(p, hs)
        with tempfile.TemporaryDirectory() as d:
            p = git_plan(d, hs[:-1])
            with self.assertRaisesRegex(SystemExit, "hashes not in the plan"):
                T.require_plan(p, hs)


def fake_row(symbol, step, k, ok=True, y=0.10, mdd=0.15):
    b = dict(mdd=mdd, cash_yield=y, integrity=1.2, consistency=0.9, active_months=20, positive_active_months=18, pct_wait=0.1,
             hours_below_floor=100, bars=1000, lots_held_end=3, unrealized_end=-5.0, gap_fill_losses=0.0, cycles=3, sellouts=2,
             cashflow_gap=0.0, monthly={})
    s = dict(b, cash_yield=y * 0.9)
    gates = {"g1_mdd": ok, "g2_yield": ok, "g3_integrity": True, "g4_consistency": True, "g5_stress": ok}
    v = M.Verdict("GO" if ok else "NO-GO", gates, {})
    bench = {k_: {"return": 0.1, "mdd": 0.3} for k_ in ("hold_x_init", "hold_ceiling", "buy_hold")}
    return symbol, HarvesterConfig(symbol, step, k).hash(), step, k, b, s, v, bench, True


class TestSweepWiring(unittest.TestCase):
    def run_sweep(self, symbols, rowfn):
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            plan = git_plan(os.path.join(tmp, "plan"), [r[4] for r in T.plan_table()])
            os.chdir(tmp)
            try:
                with mock.patch.object(T, "_sweep_job", lambda a: rowfn(a[0], a[2].step_pct, a[2].k)):
                    T.main(["sweep", "--symbols", *symbols, "--name", "x", "--plan", plan])
                return json.load(open(os.path.join(tmp, "reports", "x", "results.json"))), open(os.path.join(tmp, "reports", "x", "results.md")).read()
            finally:
                os.chdir(old)

    def test_selection_and_freeze(self):
        # only (0.04, 0.5) is GO on both Tier B coins; (0.055, 0.0) is GO on ETH only
        def rowfn(s, step, k):
            good = (step, k) == (0.04, 0.5) or ((step, k) == (0.055, 0.0) and s == "ETHUSDT")
            return fake_row(s, step, k, ok=good, y=0.12 if good else 0.02)
        js, md = self.run_sweep(["ETHUSDT", "BNBUSDT"], rowfn)
        self.assertEqual(js["ranking"], ["B_step0.04_K0.5"])
        fr = js["frozen"]
        self.assertEqual((fr["step_pct"], fr["k"], fr["tier"]), (0.04, 0.5, "B"))
        self.assertEqual(fr["hashes"]["ETHUSDT"], HarvesterConfig("ETHUSDT", 0.04, 0.5).hash())
        self.assertEqual(set(fr["hashes"]), {"ETHUSDT", "BNBUSDT"})
        self.assertIn("**B_step0.04_K0.5**", md)
        self.assertIn("runs 24", md)                                     # 6 candidates x 2 coins x 2 costs
        self.assertIn("PASS", md)
        self.assertEqual(len(js["rows"]), 12)

    def test_no_eligible_tier_is_no_go(self):
        js, md = self.run_sweep(["BTCUSDT"], lambda s, step, k: fake_row(s, step, k, ok=False))
        self.assertEqual((js["ranking"], js["frozen"]), ([], None))
        self.assertIn("this tier is NO-GO", md)
        self.assertIn("hold-outs are not run", md)

    def test_tie_band_uses_lower_mdd(self):
        def rowfn(s, step, k):
            y, d = {(0.015, 0.0): (0.100, 0.20), (0.025, 0.5): (0.097, 0.12)}.get((step, k), (0.05, 0.1))
            return fake_row(s, step, k, ok=(step, k) in ((0.015, 0.0), (0.025, 0.5)), y=y, mdd=d)
        js, _ = self.run_sweep(["BTCUSDT"], rowfn)
        self.assertEqual(js["ranking"][0], "A_step0.025_K0.5")
        self.assertEqual(js["frozen"]["candidate"], "A_step0.025_K0.5")

    def test_one_tier_per_sweep_and_plan_required(self):
        with self.assertRaises(SystemExit):
            T.main(["sweep", "--symbols", "BTCUSDT", "ETHUSDT", "--name", "x", "--plan", "nope.md"])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(SystemExit, "not found"):
                T.main(["sweep", "--symbols", "BTCUSDT", "--name", "x", "--plan", os.path.join(tmp, "PLAN.md")])


class TestGuardAgainstHoldouts(unittest.TestCase):
    def test_sweep_reads_only_calibration_files(self):
        seen = []

        def fake_load(symbol, role):
            seen.append((symbol, role))
            raise RuntimeError("stop")
        with mock.patch.object(T, "load", fake_load), tempfile.TemporaryDirectory() as d:
            plan = git_plan(d, [r[4] for r in T.plan_table()])
            with self.assertRaises(RuntimeError):
                T.main(["sweep", "--symbols", "ETHUSDT", "--name", "x", "--plan", plan])
        self.assertTrue(seen and all(r == "calibration" for _, r in seen))
        self.assertEqual(T.dataset("BTCUSDT", "calibration")["path"], "data/BTCUSDT_1h_pyr_calib.csv")


if __name__ == "__main__":
    unittest.main()
