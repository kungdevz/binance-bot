"""v2.1 R6: version-aware sweep (hashes, guard, gates text, recycler table, frozen v2.1 hashes) and the committed v2.1 PLAN."""
import json
import os
import pathlib
import subprocess
import tempfile
from unittest import mock

import pytest

from grid_bot.strategy.harvester import metrics as M
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.tools import harvester_report as T

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLAN21 = ROOT / "reports" / "harvester-v2-1-calibration" / "PLAN.md"


def git_plan(directory, hashes):
    subprocess.run(["git", "init", "-q", directory], check=True)
    path = os.path.join(directory, "PLAN.md")
    open(path, "w").write("# plan\n" + "\n".join(hashes) + "\n")
    subprocess.run(["git", "-C", directory, "add", "PLAN.md"], check=True)
    subprocess.run(["git", "-C", directory, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p"], check=True)
    return path


def fake_row(symbol, step, k, ok=True, y=0.06, mdd=0.15):
    b = dict(mdd=mdd, cash_yield=y, integrity=1.1, consistency=0.9, active_months=20, positive_active_months=18, pct_wait=0.1,
             hours_below_floor=100, bars=1000, lots_held_end=3, unrealized_end=-5.0, gap_fill_losses=0.0, cycles=3, sellouts=2,
             cashflow_gap=0.0, monthly={}, version="2.1", rec_hours=40, rec_closes=7, rec_realized=12.5, rec_inflow_share=0.1,
             sinking_unlocks=1, deficit_paid=3.0, unamortized_deficit=0.0)
    s = dict(b, cash_yield=y * 0.9)
    gates = {"g1_mdd": ok, "g2_yield": ok, "g3_integrity": True, "g4_consistency": True, "g5_stress": ok}
    bench = {x: {"return": 0.1, "mdd": 0.3} for x in ("hold_x_init", "hold_ceiling", "buy_hold")}
    return symbol, HarvesterConfig(symbol, step, k, version="2.1").hash(), step, k, b, s, M.Verdict("GO" if ok else "NO-GO", gates, {}), bench, True


def run_sweep(symbols, rowfn, hashes):
    old = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        plan = git_plan(os.path.join(tmp, "plan"), hashes)
        os.chdir(tmp)
        try:
            with mock.patch.object(T, "_sweep_job", lambda a: rowfn(a[0], a[2].step_pct, a[2].k, a[2].version)):
                T.main(["sweep", "--symbols", *symbols, "--name", "x", "--plan", plan, "--version", "2.1"])
            return json.load(open(os.path.join(tmp, "reports", "x", "results.json"))), open(os.path.join(tmp, "reports", "x", "results.md")).read()
        finally:
            os.chdir(old)


def test_plan_table_v21():
    rows, old = T.plan_table("2.1"), T.plan_table()
    assert len(rows) == 18 and len({r[4] for r in rows}) == 18
    assert not {r[4] for r in rows} & {r[4] for r in old}                   # v2.1 hashes differ from the R8 ones
    assert [r[:4] for r in rows] == [r[:4] for r in old]                    # same coins, steps and K
    assert rows[0][4] == HarvesterConfig("BTCUSDT", 0.015, 0.0, version="2.1").hash()


def test_v20_plan_refused_for_v21_sweep():
    with tempfile.TemporaryDirectory() as d:
        plan = git_plan(d, [r[4] for r in T.plan_table()])
        with pytest.raises(SystemExit, match="hashes not in the plan"):
            T.main(["sweep", "--symbols", "BTCUSDT", "--name", "x", "--plan", plan, "--version", "2.1"])


def test_sweep_v21_wiring():
    seen = set()

    def rowfn(s, step, k, version):
        seen.add(version)
        good = (step, k) == (0.04, 0.5)
        return fake_row(s, step, k, ok=good, y=0.06 if good else 0.03)
    js, md = run_sweep(["ETHUSDT", "BNBUSDT"], rowfn, [r[4] for r in T.plan_table("2.1")])
    assert seen == {"2.1"} and js["version"] == "2.1"
    assert js["frozen"]["hashes"]["ETHUSDT"] == HarvesterConfig("ETHUSDT", 0.04, 0.5, version="2.1").hash()
    assert "yield ≥ 5%" in md and "yield ≥ 4%" in md and "8%" not in md
    assert "## Recycler and sinking fund" in md and "| B_step0.04_K0.5 | ETHUSDT | 40 | 7 | 12.5 | 10.0% | 1 | 3.0 | 0.0 |" in md
    assert "v2.1" in md.splitlines()[0] and "runs 24" in md


def test_v20_sweep_text_unchanged():
    from tests.test_harvester_r08_calibration import TestSweepWiring
    js, md = TestSweepWiring().run_sweep(["BTCUSDT"], lambda s, step, k: __import__("tests.test_harvester_r08_calibration", fromlist=["x"]).fake_row(s, step, k))
    assert "yield ≥ 8%" in md and "Recycler" not in md and js["version"] == "2.0"


def test_committed_v21_plan():
    text = PLAN21.read_text()
    for r in T.plan_table("2.1"):
        assert r[4] in text
    for phrase in ("5.0%", "4.0%", "biased", "8%", "hold-outs", "No rule, grid or threshold"):
        assert phrase in text
    assert subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(PLAN21)], capture_output=True).returncode == 0
