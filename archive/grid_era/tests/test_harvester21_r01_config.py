"""v2.1 R1: tiers, config versioning, indicators, zone diff."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.harvester.config import HarvesterConfig, candidates
from grid_bot.strategy.harvester.indicators21 import indicators_for, indicators_v21, vwap_typ_quote, zone_diff
from grid_bot.strategy.harvester.tiers import tier_of
from grid_bot.strategy.pyramid.indicators import compute_indicators

PLAN = Path(__file__).resolve().parents[1] / "reports/harvester-calibration/PLAN.md"


def _df(n=600, const=False):
    rng = np.random.default_rng(1)
    c = np.full(n, 100.0) if const else 100 + np.cumsum(rng.normal(0, 0.5, n))
    t = pd.date_range("2020-01-01", periods=n, freq="h")
    return pd.DataFrame({"Time": t, "Open": c, "High": c + 0.5, "Low": c - 0.5, "Close": c,
                         "Volume": rng.uniform(1, 5, n), "QuoteVolume": rng.uniform(100, 500, n)})


@pytest.mark.parametrize("sym,ceil,buf", [("BTCUSDT", 0.45, 0.55), ("ETHUSDT", 0.40, 0.60), ("BNBUSDT", 0.40, 0.60)])
def test_v21_tiers(sym, ceil, buf):
    t = tier_of(sym, "2.1")
    assert t.x_init + t.grid + t.rec == pytest.approx(ceil)
    assert 1 - ceil == pytest.approx(buf)
    assert t.n_rec == 8 and t.rec == 0.10
    assert t.base_lots * 200 == pytest.approx(t.x_init * 10000) or t.x_init * 10000 / t.base_lots == pytest.approx(200 * (t.x_init * 10000 / t.base_lots / 200))


def test_v20_tiers_unchanged():
    t = tier_of("BTCUSDT")
    assert t.rec == 0.0 and t.n_rec == 0 and t.delta_rec == 0.0


def test_v20_hash_matches_plan():
    hashes = set(re.findall(r"`([0-9a-f]{64})`", PLAN.read_text()))
    assert candidates("BTCUSDT")[0].hash() in hashes
    assert all(c.hash() in hashes for c in candidates("BTCUSDT") + candidates("ETHUSDT") + candidates("BNBUSDT"))


def test_version_hash_and_json():
    a, b = candidates("BTCUSDT")[0], candidates("BTCUSDT", version="2.1")[0]
    assert a.hash() != b.hash()
    assert "version" not in json.loads(a.to_json())
    assert json.loads(b.to_json())["version"] == "2.1"


def test_invalid_version():
    with pytest.raises(ValueError):
        HarvesterConfig("BTCUSDT", 0.025, 0.5, version="3.0")


def test_indicators_for_v20_identical():
    df = _df()
    cfg = candidates("BTCUSDT")[0]
    pd.testing.assert_frame_equal(indicators_for(cfg, df), compute_indicators(df))


def test_v21_differs_only_in_vwap_d_atr():
    df = _df()
    a, b = compute_indicators(df), indicators_v21(df)
    same = [c for c in a.columns if c not in ("vwap_168", "d_atr")]
    pd.testing.assert_frame_equal(a[same], b[same])
    assert not np.allclose(a["vwap_168"].dropna(), b["vwap_168"].dropna())


def test_constant_price_equal():
    df = _df(const=True)
    v = vwap_typ_quote(df).dropna()
    assert np.allclose(v, 100.0)


def test_vwap_hand_calc():
    df = _df(10)
    w = 3
    v = vwap_typ_quote(df, w)
    tp = (df.High + df.Low + df.Close) / 3
    exp = (tp[5:8] * df.QuoteVolume[5:8]).sum() / df.QuoteVolume[5:8].sum()
    assert v[7] == pytest.approx(exp) and np.isnan(v[1])


def test_missing_quote_volume():
    with pytest.raises(ValueError):
        vwap_typ_quote(_df().drop(columns="QuoteVolume"))


def test_no_lookahead():
    df = _df()
    full = vwap_typ_quote(df)
    cut = vwap_typ_quote(df.iloc[:400])
    assert np.allclose(full[:400].dropna(), cut.dropna())


def test_zone_diff_hand():
    r = zone_diff([-1, -3, 1, -2], [-1, -2, 1, -2.5])
    assert r["bars"] == 4
    assert r["mean_abs"] == pytest.approx((0 + 1 + 0 + 0.5) / 4)
    assert r["zone_old"] == 0.5 and r["zone_new"] == 0.5
    assert r["zone_changed"] == 0.5 and r["entered"] == 0.25 and r["left"] == 0.25
