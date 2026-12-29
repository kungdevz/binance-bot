"""Trend v1 T1 – config, daily indicators, CSV guard. Synthetic data only (no real market file is opened)."""
import dataclasses
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.trend_v1 import config as C
from grid_bot.strategy.trend_v1.indicators import daily_table, kaufman_er

START = pd.Timestamp("2024-01-01")


def hourly(open_, high, low, close, start=START):
    """24 bars per day: Open of hour 0 = day open, Close of hour 23 = day close, every bar spans [low, high]."""
    n = len(close)
    t = pd.date_range(start, periods=24 * n, freq="h")
    d = np.repeat(np.arange(n), 24)
    hi, lo = np.asarray(high, float)[d], np.asarray(low, float)[d]
    mid = (hi + lo) / 2
    op, cl = mid.copy(), mid.copy()
    op[::24] = np.asarray(open_, float)
    cl[23::24] = np.asarray(close, float)
    return pd.DataFrame({"Time": t, "Open": op, "High": hi, "Low": lo, "Close": cl, "Volume": 1.0})


def walk(n=200, seed=1):
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(0.3, 2.0, n))
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) + rng.uniform(0.1, 1.5, n)
    low = np.minimum(open_, close) - rng.uniform(0.1, 1.5, n)
    return open_, high, low, close


def trend(n=130):
    close = 100 + 2.0 * np.arange(n)
    return close - 1, close + 0.5, close - 1.5, close


# ---- indicators ----------------------------------------------------------------------------------------------
def test_daily_table_ohlc_and_times():
    o, h, l, c = walk(30)
    t = daily_table(hourly(o, h, l, c))
    assert len(t) == 30
    np.testing.assert_allclose(t[["open", "high", "low", "close"]].to_numpy(), np.c_[o, h, l, c])
    assert (t["eval_time"] == t.index + pd.Timedelta(hours=23)).all()
    assert (t["exec_time"] == t.index + pd.Timedelta(days=1)).all()


def test_er_known_values():
    assert np.isnan(kaufman_er(np.arange(10.0))).all()                   # len <= n
    er = kaufman_er(np.arange(20.0))
    assert np.isnan(er[:14]).all() and np.allclose(er[14:], 1.0)         # straight line
    z = np.tile([0.0, 1.0], 10)                                           # 14 steps of 1, net 0 (even lag)
    assert np.allclose(kaufman_er(z)[14:], 0.0)
    assert np.allclose(kaufman_er(np.full(20, 5.0))[14:], 0.0)           # zero denominator -> 0


def test_er_matches_loop_reference():
    c = walk(80, seed=7)[3]
    ref = np.full(len(c), np.nan)
    for d in range(14, len(c)):
        den = sum(abs(c[d - j] - c[d - j - 1]) for j in range(14))
        ref[d] = abs(c[d] - c[d - 14]) / den
    np.testing.assert_allclose(kaufman_er(c), ref, equal_nan=True)


def test_sma_120d_exact():
    o, h, l, c = walk(150)
    t = daily_table(hourly(o, h, l, c))
    assert t["sma_120d"].iloc[:119].isna().all()
    for d in (119, 130, 149):
        assert t["sma_120d"].iloc[d] == pytest.approx(c[d - 119:d + 1].mean())


def test_atr_14d_constant_range():
    n = 30
    c = np.full(n, 100.0)
    t = daily_table(hourly(c, c + 1, c - 1, c))
    assert t["atr_14d"].iloc[:14].isna().all()                            # first true range needs a previous close
    assert np.allclose(t["atr_14d"].iloc[14:], 2.0)


def test_atr_14d_wilder_recursion():
    o, h, l, c = walk(40, seed=3)
    t = daily_table(hourly(o, h, l, c))
    tr = np.r_[np.nan, np.maximum.reduce([h[1:] - l[1:], abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])])]
    atr = np.nanmean(tr[1:15])
    assert t["atr_14d"].iloc[14] == pytest.approx(atr)
    for i in range(15, 40):
        atr = (atr * 13 + tr[i]) / 14
        assert t["atr_14d"].iloc[i] == pytest.approx(atr)


def test_donchian_high_low_exclude_day_d():
    n = 60
    base = np.full(n, 100.0)
    hi, lo = base + 1, base - 1
    hi[40], lo[40] = 500.0, 1.0                                           # spike on day 40
    t = daily_table(hourly(base, hi, lo, base))
    assert t["h_20d_prev"].iloc[40] == 101.0 and t["l_10d_prev"].iloc[40] == 99.0     # day 40 excluded
    assert t["h_20d_prev"].iloc[41] == 500.0 and t["l_10d_prev"].iloc[41] == 1.0      # visible next day
    assert t["h_20d_prev"].iloc[:20].isna().all() and t["l_10d_prev"].iloc[:10].isna().all()
    assert t["h_20d_prev"].iloc[20] == 101.0 and t["l_10d_prev"].iloc[10] == 99.0


def test_donchian_window_lengths():
    n = 60
    base = np.full(n, 100.0)
    hi, lo = base + 1, base - 1
    hi[10], lo[10] = 300.0, 5.0
    t = daily_table(hourly(base, hi, lo, base))
    assert t["h_20d_prev"].iloc[30] == 300.0 and t["h_20d_prev"].iloc[31] == 101.0    # days d-20..d-1
    assert t["l_10d_prev"].iloc[20] == 5.0 and t["l_10d_prev"].iloc[21] == 99.0       # days d-10..d-1


def test_entry_signal_trend_and_flat():
    t = daily_table(hourly(*trend(130)))
    sig = t["entry_signal"]
    assert not sig.iloc[:119].any() and sig.iloc[119:].all()              # SMA120 is the last input to warm up
    assert sig.dtype == bool
    n = 130
    f = np.full(n, 100.0)
    assert not daily_table(hourly(f, f + 1, f - 1, f))["entry_signal"].any()


def test_entry_signal_each_condition_blocks():
    o, h, l, c = trend(130)
    # close not above prior 20d high: day 125 closes at the prior high (strict >)
    c1, h1 = c.copy(), h.copy()
    h1[124] = c1[125] + 1.0
    s = daily_table(hourly(o, np.maximum(h1, c1), l, c1))["entry_signal"]
    assert not s.iloc[125] and s.iloc[126]
    # close below SMA120: a long earlier plateau of higher prices drags SMA above close
    c2 = c.copy()
    c2[:100] = 1000.0
    o2, h2, l2 = c2 - 1, c2 + 0.5, c2 - 1.5
    o2[100:], h2[100:], l2[100:] = o[100:], h[100:], l[100:]
    c2[100:] = c[100:]
    assert not daily_table(hourly(o2, h2, l2, c2))["entry_signal"].iloc[125]
    # ER below 0.30: choppy path with a new high at the end
    c3 = np.r_[100 + 0.05 * np.arange(115), 100 + 0.05 * 115 + np.tile([3.0, -3.0], 8)[:15]]
    c3[-1] = c3[:-1].max() + 1.0
    t3 = daily_table(hourly(c3 - 0.1, c3 + 0.2, c3 - 0.2, c3))
    assert t3["er_14d"].iloc[-1] <= 0.30 and not t3["entry_signal"].iloc[-1]


def test_no_lookahead_truncation():
    o, h, l, c = walk(200, seed=5)
    full_h = hourly(o, h, l, c)
    full = daily_table(full_h)
    for k in (60, 130, 170):
        part = daily_table(full_h.iloc[:24 * (k + 1)])                    # ends at day k 23:00
        assert len(part) == k + 1
        pd.testing.assert_frame_equal(part, full.iloc[:k + 1])
    perturbed = full_h.copy()
    perturbed.loc[perturbed["Time"] >= START + pd.Timedelta(days=150), ["Open", "High", "Low", "Close"]] *= 3
    pd.testing.assert_frame_equal(daily_table(perturbed).iloc[:150], full.iloc[:150])


def test_incomplete_days_skipped_cleanly():
    o, h, l, c = walk(40, seed=2)
    hh = hourly(o, h, l, c)
    cut = hh.drop(index=hh.index[24 * 20 + 7])                            # one hour missing on day 20
    t = daily_table(cut)
    assert len(t) == 39 and (START + pd.Timedelta(days=20)) not in t.index
    part = daily_table(hh.iloc[:24 * 39 + 5])                             # last day only 5 bars
    assert len(part) == 39
    assert daily_table(hh.iloc[:10]).empty                                # no complete day at all
    assert not daily_table(hh.iloc[:10])["entry_signal"].any()


def test_missing_columns():
    with pytest.raises(ValueError, match="missing columns"):
        daily_table(hourly(*walk(3)).drop(columns=["Volume"]))


# ---- config --------------------------------------------------------------------------------------------------
def test_config_modes_and_derived_values():
    s = C.TrendV1Config()
    assert (s.mode, s.symbols, s.capital, s.w_max) == ("single", ("BTCUSDT",), 10_000.0, 0.95)
    assert s.f_taker == pytest.approx(0.001) and s.slippage == pytest.approx(0.0002)
    assert s.r_earn == 0.0 and C.R_EARN == 0.0 and C.R_EARN_ALT == 0.035      # Binance TH: no Earn by default
    p = C.TrendV1Config(mode="portfolio", symbols=list(C.PORTFOLIO_SYMBOLS), cost_mult=1.5, r_earn=0.0)
    assert (p.capital, p.w_max, p.symbols) == (40_000.0, 0.25, C.PORTFOLIO_SYMBOLS)
    assert p.f_taker == pytest.approx(0.0015) and p.slippage == pytest.approx(0.0003)
    assert dataclasses.is_dataclass(s)
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.cost_mult = 2.0


@pytest.mark.parametrize("kw", [
    {"mode": "x"}, {"symbols": ("BTCUSD",)}, {"symbols": ("BTCUSDT", "ETHUSDT")},
    {"mode": "portfolio", "symbols": ("BTCUSDT",)}, {"mode": "portfolio", "symbols": ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT")},
    {"period": "current"}, {"r_earn": 0.05}, {"cost_mult": 2.0}])
def test_config_rejects_invalid(kw):
    with pytest.raises(ValueError):
        C.TrendV1Config(**kw)


def test_config_hash_deterministic_and_sensitive(monkeypatch):
    a, b = C.TrendV1Config(), C.TrendV1Config()
    h0 = a.hash()
    assert a.hash() == b.hash() and len(a.hash()) == 64
    assert a.hash() == C.TrendV1Config(symbols=["BTCUSDT"]).hash()        # list -> tuple normalised
    hashes = {a.hash(), C.TrendV1Config(cost_mult=1.5).hash(), C.TrendV1Config(r_earn=0.035).hash(),
              C.TrendV1Config(symbols=("ETHUSDT",)).hash(), C.TrendV1Config(period="temporal").hash(),
              C.TrendV1Config(mode="portfolio", symbols=C.PORTFOLIO_SYMBOLS).hash()}
    assert len(hashes) == 6
    monkeypatch.setitem(C.LOCKED, "er_min", 0.31)                         # a locked constant change changes the hash
    assert C.TrendV1Config().hash() != h0


def test_locked_constants_match_spec():
    assert (C.DONCHIAN_ENTRY_DAYS, C.DONCHIAN_EXIT_DAYS, C.SMA_DAYS, C.ER_DAYS, C.ATR_DAYS) == (20, 10, 120, 14, 14)
    assert (C.ER_MIN, C.ATR_STOP_MULT, C.RISK_PER_TRADE, C.EVAL_HOUR_UTC) == (0.30, 3.0, 0.01, 23)
    assert (C.SWEEP_R, C.SWEEP_SHARE, C.SPLIT_EARN_HEALTHY) == (3.0, 0.50, (0.70, 0.30))
    assert (C.GATE_MDD, C.GATE_MDD_STRESS, C.GATE_IOP_MIN, C.GATE_IOP_END) == (0.20, 0.22, 0.85, 1.00)
    assert (C.GATE_CAGR, C.GATE_CALMAR, C.GATE_PF, C.GATE_PF_STRESS, C.GATE_CONSERVATION) == (0.15, 1.00, 1.60, 1.40, 1e-9)


def test_exchange_filters():
    for sym in C.PORTFOLIO_SYMBOLS:
        f = C.exchange_filters(sym)
        assert f.step > 0 and f.min_qty > 0 and f.tick > 0 and f.min_notional > 0
    assert C.exchange_filters("BNBUSDT", "temporal").tick == 0.0001
    assert C.exchange_filters("BNBUSDT", "standard").tick > 0.0001
    assert C.exchange_filters("BTCUSDT", "temporal") == C.exchange_filters("BTCUSDT", "standard")
    with pytest.raises(ValueError):
        C.exchange_filters("BTCUSDT", "current")


# ---- CSV guard -----------------------------------------------------------------------------------------------
def _git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, check=True,
                   capture_output=True)


def test_guard_refuses_csv_without_plan(tmp_path):
    csv = tmp_path / "BTCUSDT_1h.csv"                                     # never created: refusal must come before open
    with pytest.raises(C.CsvRefused):
        C.guard_path(str(csv))
    with pytest.raises(C.CsvRefused):
        C.load_hourly(str(csv), str(tmp_path / "missing" / "PLAN.md"))
    C.guard_path(str(tmp_path / "filters.json"))                          # non-CSV passes


def test_guard_requires_tracked_clean_plan_at_fixed_path(tmp_path):
    _git(tmp_path, "init", "-q")
    plan_dir = tmp_path / "reports" / "trend-v1-study"
    plan_dir.mkdir(parents=True)
    plan = plan_dir / "PLAN.md"
    plan.write_text("v1\n")
    csv = tmp_path / "x.csv"
    hourly(*walk(2)).to_csv(csv, index=False)
    assert not C.plan_is_approved(str(plan))                              # untracked
    with pytest.raises(C.CsvRefused):
        C.load_hourly(str(csv), str(plan))
    _git(tmp_path, "add", "reports/trend-v1-study/PLAN.md")
    assert not C.plan_is_approved(str(plan))                              # staged, not committed
    _git(tmp_path, "commit", "-q", "-m", "plan")
    assert C.plan_is_approved(str(plan))
    df = C.load_hourly(str(csv), str(plan))
    assert len(df) == 48 and df["Time"].dt.tz is None
    plan.write_text("v2\n")
    assert not C.plan_is_approved(str(plan))                              # dirty
    with pytest.raises(C.CsvRefused):
        C.load_hourly(str(csv), str(plan))
    plan.write_text("v1\n")
    assert C.plan_is_approved(str(plan))
    other = tmp_path / "PLAN.md"                                          # wrong location, even if tracked and clean
    other.write_text("x\n")
    _git(tmp_path, "add", "PLAN.md")
    _git(tmp_path, "commit", "-q", "-m", "other")
    assert not C.plan_is_approved(str(other))
    assert not C.plan_is_approved(None)


def test_import_isolation():
    code = ("import sys; import grid_bot.strategy.trend_v1.indicators, grid_bot.strategy.trend_v1.config; "
            "bad=[m for m in sys.modules if m.startswith(('grid_bot.base_strategy','grid_bot.live_strategy',"
            "'grid_bot.backtest_strategy','grid_bot.database','grid_bot.strategy.regime_v3','grid_bot.strategy.harvester',"
            "'grid_bot.strategy.pyramid','archive'))]; "
            "print(bad); sys.exit(1 if bad else 0)")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                       cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    assert r.returncode == 0, r.stdout + r.stderr
