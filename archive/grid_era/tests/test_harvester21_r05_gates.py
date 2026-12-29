"""v2.1 R5: gates by version (5% / 4% yield in v2.1, 8% / 6% in v2.0), CONDITIONAL GO at v2.1 thresholds, ranking, recycler metrics."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester import metrics as M
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.strategy.harvester.session import run

EXACT = F.Filters(step=1e-8, min_qty=1e-8, tick=1e-8, min_notional=5.0)


def m(version="2.1", **kw):
    d = dict(mdd=0.20, cash_yield=0.06, integrity=1.05, consistency=0.80, active_months=10, hold_ceiling_mdd=0.50, version=version)
    d.update(kw)
    return d


def ev(role="calibration", version="2.1", s_yield=0.045, s_mdd=0.22, **kw):
    b = m(version, **kw)
    s = m(version, cash_yield=s_yield, mdd=s_mdd, hold_ceiling_mdd=kw.get("hold_ceiling_mdd", 0.50))
    return M.evaluate(b, s, role)


def test_gate_tables():
    assert M.gates_for("2.0") == M.Gates(0.25, 0.08, 1.00, 0.75, 0.06, 0.40)
    assert M.gates_for("2.1") == M.Gates(0.25, 0.05, 1.00, 0.75, 0.04, 0.40)
    assert (M.YIELD_MIN, M.YIELD_STRESS_MIN) == (0.08, 0.06)                 # v2.0 module constants unchanged
    with pytest.raises(ValueError):
        M.gates_for("3.0")


@pytest.mark.parametrize("y,want", [(0.05, True), (0.0499999, False)])
def test_yield_boundary_v21(y, want):
    assert ev(cash_yield=y).gates["g2_yield"] is want


@pytest.mark.parametrize("y,want", [(0.04, True), (0.0399999, False)])
def test_stress_yield_boundary_v21(y, want):
    assert ev(s_yield=y).gates["g5_stress"] is want


@pytest.mark.parametrize("dd,want", [(0.25, True), (0.2500001, False)])
def test_mdd_boundary(dd, want):
    v = ev(mdd=dd)
    assert v.gates["g1_mdd"] is want
    assert ev(s_mdd=dd).gates["g5_stress"] is want


def test_other_gates_unchanged_in_v21():
    assert not ev(integrity=0.9999).gates["g3_integrity"]
    assert not ev(consistency=0.7499).gates["g4_consistency"]
    assert not ev(active_months=0).gates["g4_consistency"]
    assert ev().verdict == "GO"


def test_v20_keeps_8_and_6():
    assert ev(version="2.0", cash_yield=0.06).verdict == "NO-GO"           # 6% passes v2.1, fails v2.0
    assert ev(version="2.0", cash_yield=0.08, s_yield=0.06).verdict == "GO"
    assert not ev(version="2.0", cash_yield=0.08, s_yield=0.059).gates["g5_stress"]
    b = m(cash_yield=0.06)
    del b["version"]                                                        # old metrics dicts (no key) = v2.0
    assert M.evaluate(b, m(cash_yield=0.06)).gates["g2_yield"] is False


def test_explicit_gates_override():
    v = M.evaluate(m(cash_yield=0.06), m(cash_yield=0.045), gates=M.GATES_V20)
    assert v.verdict == "NO-GO" and not v.gates["g2_yield"]


def test_conditional_go_at_v21_thresholds():
    v = ev("temporal", mdd=0.32, s_mdd=0.35, cash_yield=0.055, s_yield=0.042, hold_ceiling_mdd=0.60)
    assert v.verdict == "CONDITIONAL GO"
    assert ev("temporal", mdd=0.32, s_mdd=0.35, cash_yield=0.055, s_yield=0.039, hold_ceiling_mdd=0.60).verdict == "NO-GO"   # stress yield < 4%
    assert ev("temporal", mdd=0.41, s_mdd=0.35, hold_ceiling_mdd=0.60).verdict == "NO-GO"                                  # MDD >= 40%
    assert ev("temporal", mdd=0.32, s_mdd=0.35, hold_ceiling_mdd=0.30).verdict == "NO-GO"                                  # above hold ceiling
    assert ev("calibration", mdd=0.32, s_mdd=0.35, hold_ceiling_mdd=0.60).verdict == "NO-GO"                               # temporal only
    assert ev("temporal", version="2.0", mdd=0.32, s_mdd=0.35, cash_yield=0.055, hold_ceiling_mdd=0.60).verdict == "NO-GO"  # v2.0 needs 8%


def test_ranking_unchanged():
    go = SimpleNamespace(verdict="GO")
    res = {n: {"BTCUSDT": go} for n in ("a", "b", "c")}
    bm = {"a": {"BTCUSDT": {"cash_yield": 0.060, "mdd": 0.20}}, "b": {"BTCUSDT": {"cash_yield": 0.0565, "mdd": 0.15}},
          "c": {"BTCUSDT": {"cash_yield": 0.0549, "mdd": 0.10}}}
    assert M.rank_candidates(res, bm) == ["b", "a", "c"]                    # b within 0.5 pp of a and lower MDD; c outside the band


def test_recycler_and_unlock_metrics_from_a_run():
    pts = [(100, 0), (100, 5), (30, 70), (30, 10), (120, 200)]
    out = [pts[0][0]]
    for p, k in pts[1:]:
        out += list(np.linspace(out[-1], p, k + 1)[1:])
    c = np.asarray(out)
    n = len(c)
    o = np.r_[c[0], c[:-1]]
    v = np.full(n, 1e6)
    df = pd.DataFrame({"Time": pd.date_range("2024-01-01", periods=n, freq="h"), "Open": o, "High": np.maximum(o, c) * 1.002,
                       "Low": np.minimum(o, c) * 0.998, "Close": c, "Volume": v, "QuoteVolume": v * c})
    ind = pd.DataFrame({"d_atr": np.full(n, -1.0), "atr_1h": np.zeros(n), "vwap_168": np.full(n, 1e9)})
    cfg = HarvesterConfig("BTCUSDT", 0.025, version="2.1")
    r = run(df, cfg, ind=ind, flt=EXACT)
    x = M.compute(r, cfg)
    rc = [k for k in r["engine"].closes if k.kind == "rec"]
    assert x["version"] == "2.1" and x["rec_closes"] == len(rc) > 0
    assert x["rec_realized"] == pytest.approx(sum(k.realized for k in rc))
    assert x["rec_inflow_share"] == pytest.approx(sum(k.to_wallet for k in rc) / x["wallet_inflows"])
    assert 0 < x["rec_inflow_share"] < 1
    assert 0 < x["rec_hours"] <= x["hours_below_floor"]
    assert x["sinking_unlocks"] == 0 and x["deficit_paid"] == 0.0
    x0 = M.compute(run(df, HarvesterConfig("BTCUSDT", 0.025), ind=ind, flt=EXACT), HarvesterConfig("BTCUSDT", 0.025))
    assert x0["version"] == "2.0" and x0["rec_closes"] == 0 and x0["rec_hours"] == 0
