"""Regime v3.0 R1: config, hold-out guard, daily indicators, Kaufman ER, MacroRegimeController. Synthetic data only."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.regime_v3 import config as C
from grid_bot.strategy.regime_v3.config import HoldoutRefused, RegimeV3Config, guard_path, load_hourly
from grid_bot.strategy.regime_v3.regime import (ACTIVE, BEAR, CANCEL_BUYS, FREEZE, HARVEST, LIQUIDATE, REARM_BUYS,
                                                START_CYCLE, WAIT, MacroRegimeController, daily_frame, hourly_state,
                                                kaufman_er, run_regime, weekly_bars)

ROOT = Path(__file__).resolve().parents[1]
START = pd.Timestamp("2020-01-06")          # a Monday


def hourly_from_daily(closes, start=START, seed=0, wiggle=0.004):
    """24 hourly bars per day: a path from the previous close to the day's close, random volume and quote volume."""
    rng = np.random.default_rng(seed)
    closes = np.asarray(closes, float)
    prev = np.concatenate([[closes[0]], closes[:-1]])
    path = np.concatenate([np.linspace(p, c, 25)[1:] for p, c in zip(prev, closes)])
    path = path * (1 + rng.normal(0, wiggle / 4, len(path)))
    path[23::24] = closes                                        # 23:00 close equals the daily close
    opn = np.concatenate([[path[0]], path[:-1]])
    hi = np.maximum(opn, path) * (1 + wiggle)
    lo = np.minimum(opn, path) * (1 - wiggle)
    vol = rng.uniform(1, 5, len(path))
    t = pd.date_range(start, periods=len(path), freq="h")
    return pd.DataFrame({"Time": t, "Open": opn, "High": hi, "Low": lo, "Close": path, "Volume": vol,
                         "QuoteVolume": vol * path * rng.uniform(0.98, 1.02, len(path))})


def noise_closes(n, base=100.0, amp=1.0, seed=1):
    rng = np.random.default_rng(seed)
    return base + amp * rng.choice([-1.0, 1.0], n) * rng.uniform(0.5, 1.0, n)


@pytest.fixture(scope="module")
def flat_df():
    return hourly_from_daily(noise_closes(200))


@pytest.fixture(scope="module")
def flat_daily(flat_df):
    return daily_frame(flat_df)


def row(close=100.0, sma=100.0, er=0.2, d1d=-1.0, d1w=0.0, ready=True):
    return {"close": close, "sma_120d": sma, "er_14d": er, "d_atr_1d": d1d, "d_atr_1w": d1w, "ready": ready}


BEAR_ROW = dict(close=90.0, sma=100.0, er=0.40, d1d=-1.0, d1w=-1.5)   # no freeze / unfreeze / entry trigger


def ctl_in(state):
    c = MacroRegimeController()
    c.state = state
    return c


# ---- config ----------------------------------------------------------------------------------------------------
def test_config_defaults_and_hash():
    a, b = RegimeV3Config("BTCUSDT"), RegimeV3Config("BTCUSDT")
    assert a.capital == 10_000.0 and a.r_earn == 0.035 and a.cost_mult == 1.0 and a.alpha_enabled
    assert a.hash() == b.hash() and len(a.hash()) == 64
    assert a.hash() != RegimeV3Config("BTCUSDT", r_earn=0.0).hash()
    assert a.split_healthy == (0.70, 0.15, 0.15) and a.split_recovery == (0.40, 0.60, 0.0)
    assert RegimeV3Config("SOLUSDT", alpha_enabled=False).split_healthy == (0.70, 0.30, 0.0)
    for split in (C.SPLIT_HEALTHY, C.SPLIT_HEALTHY_NO_ALPHA, C.SPLIT_RECOVERY):
        assert sum(split) == pytest.approx(1.0)


@pytest.mark.parametrize("kw", [dict(r_earn=0.05), dict(cost_mult=2.0), dict(capital=0.0), dict(symbol="BTCBUSD")])
def test_config_refuses_values_outside_decisions(kw):
    args = dict(symbol="BTCUSDT") | kw
    with pytest.raises(ValueError):
        RegimeV3Config(**args)


def test_constants_match_manual():
    assert (C.VWAP_7D_HOURS, C.VWAP_28D_HOURS, C.ATR_N, C.SMA_DAYS, C.ER_DAYS, C.DONCHIAN_DAYS) == (168, 672, 14, 120, 14, 20)
    assert (C.BEAR_SMA_RATIO, C.BEAR_D_ATR_1W, C.BEAR_CONFIRM_DAYS) == (0.92, -1.20, 2)
    assert (C.ENTRY_D_ATR_1W, C.ENTRY_ER_MAX, C.ENTRY_D_ATR_1D_MIN, C.ENTRY_D_ATR_1D_MAX) == (-0.80, 0.30, -2.0, 0.0)
    assert (C.FREEZE_ER, C.FREEZE_D_ATR_1D, C.UNFREEZE_ER, C.UNFREEZE_D_ATR_1D) == (0.45, -2.20, 0.35, -1.80)
    assert (C.MAYER_TRIGGER, C.MAYER_MU_HIGH, C.EVAL_HOUR_UTC) == (1.50, 0.50, 23)
    assert C.SAFE_SHARE + C.E_MAX == pytest.approx(1.0)


# ---- hold-out guard --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["BTCUSDT_1h_holdout.csv", "ETHUSDT_1h_pyr_holdout.csv", "SOLUSDT_1h_harv_xs.csv",
                                  "data/BNBUSDT_1H_HOLDOUT.csv"])
def test_guard_refuses_holdout_names_without_opening(name, tmp_path):
    with pytest.raises(HoldoutRefused):
        guard_path(name)                                  # file does not exist: refused by name, never opened
    with pytest.raises(HoldoutRefused):
        load_hourly(str(tmp_path / Path(name).name))
    with pytest.raises(HoldoutRefused):
        guard_path(name, plan_path=str(tmp_path / "missing_PLAN.md"))


def _write_csv(path, start, n):
    df = hourly_from_daily(noise_closes(n), start=start)
    df.to_csv(path, index=False)
    return df


def test_load_cuts_rows_at_or_after_seen_end(tmp_path):
    p = tmp_path / "BTCUSDT_1h_pyr_calib.csv"
    _write_csv(p, pd.Timestamp("2025-12-10"), 10)
    df = load_hourly(str(p))
    assert df["Time"].max() < C.SEEN_END and df["Time"].max() == C.SEEN_END - pd.Timedelta(hours=1)
    assert df["Time"].is_monotonic_increasing


def test_holdout_allowed_only_with_existing_plan(tmp_path):
    plan = tmp_path / "PLAN.md"
    plan.write_text("frozen plan")
    p = tmp_path / "BTCUSDT_1h_holdout.csv"
    full = _write_csv(p, pd.Timestamp("2025-12-20"), 3)
    assert len(load_hourly(str(p), plan_path=str(plan))) == len(full)


def test_load_accepts_tz_aware_time(tmp_path):
    p = tmp_path / "ETHUSDT_1h_pyr_calib.csv"
    df = hourly_from_daily(noise_closes(2), start=pd.Timestamp("2022-01-03"))
    df["Time"] = df["Time"].dt.tz_localize("UTC")
    df.to_csv(p, index=False)
    out = load_hourly(str(p))
    assert out["Time"].dt.tz is None and out["Time"].iloc[0] == pd.Timestamp("2022-01-03")


def test_package_imports_no_current_engine_and_edits_no_shared_module():
    code = ("import sys, grid_bot.strategy.regime_v3.regime, grid_bot.strategy.regime_v3.config;"
            "bad=[m for m in sys.modules if m.startswith(('grid_bot.base_strategy','grid_bot.database','boto3','ccxt'))];"
            "print(bad)")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
    for f in (ROOT / "grid_bot/strategy/regime_v3").glob("*.py"):
        assert "read_csv" not in f.read_text() or f.name == "config.py"     # only the guarded loader reads files


# ---- Kaufman ER ------------------------------------------------------------------------------------------------
def test_er_known_values():
    assert kaufman_er([1, 3, 2], n=2)[2] == pytest.approx(1 / 3)
    assert np.isnan(kaufman_er([1, 3, 2], n=2)[:2]).all()
    ramp = kaufman_er(np.arange(30.0))
    assert np.isnan(ramp[:14]).all() and np.allclose(ramp[14:], 1.0)
    zig = kaufman_er(np.tile([100.0, 101.0], 15))
    assert np.allclose(zig[14:], 0.0)                              # even n: back to the start, two-way noise
    assert np.allclose(kaufman_er(np.full(20, 5.0))[14:], 0.0)     # zero denominator -> 0
    c = np.array([10, 11, 10.5, 12, 11, 13, 12.5, 14, 13, 15, 14, 16, 15, 17, 16.0])
    expect = abs(c[14] - c[0]) / np.abs(np.diff(c)).sum()
    assert kaufman_er(c)[14] == pytest.approx(expect)


def test_er_bounded_on_random_walk():
    rng = np.random.default_rng(7)
    er = kaufman_er(100 + np.cumsum(rng.normal(0, 1, 500)))
    v = er[~np.isnan(er)]
    assert len(v) == 486 and (v >= 0).all() and (v <= 1).all()


# ---- daily frame -----------------------------------------------------------------------------------------------
def test_daily_rows_and_times(flat_df, flat_daily):
    d = flat_daily
    assert len(d) == 200 and d.index[0] == START
    assert (d["eval_time"] == d.index + pd.Timedelta(hours=23)).all()
    assert (d["exec_time"] == d.index + pd.Timedelta(days=1)).all()
    h = flat_df.set_index("Time")
    assert np.allclose(d["close"], h.loc[d["eval_time"], "Close"].to_numpy())


def test_vwap_is_v21_typical_price_quote_weighted(flat_df, flat_daily):
    h = flat_df.reset_index(drop=True)
    tp = (h["High"] + h["Low"] + h["Close"]) / 3
    for col, w in (("vwap_7d", 168), ("vwap_28d", 672)):
        day = flat_daily.index[40]
        end = int(h.index[h["Time"] == day + pd.Timedelta(hours=23)][0])
        sl = slice(end - w + 1, end + 1)
        expect = (tp[sl] * h["QuoteVolume"][sl]).sum() / h["QuoteVolume"][sl].sum()
        assert flat_daily.loc[day, col] == pytest.approx(expect, rel=1e-12)
    assert flat_daily["vwap_7d"].iloc[:6].isna().all() and flat_daily["vwap_7d"].iloc[6:].notna().all()
    assert flat_daily["vwap_28d"].iloc[:27].isna().all() and flat_daily["vwap_28d"].iloc[27:].notna().all()


def test_atr_1d_wilder_recursion(flat_daily):
    d = flat_daily
    tr = np.maximum.reduce([d["high"] - d["low"], (d["high"] - d["close"].shift()).abs(), (d["low"] - d["close"].shift()).abs()])
    a = d["atr_1d"].to_numpy()
    assert np.isnan(a[:14]).all() and a[14] == pytest.approx(tr[1:15].mean())
    for i in range(15, len(d)):
        assert a[i] == pytest.approx((13 * a[i - 1] + tr[i]) / 14)


def test_atr_1w_on_completed_monday_weeks(flat_daily):
    d = flat_daily
    wk = weekly_bars(d.rename(columns=str.capitalize)[["Open", "High", "Low", "Close"]])
    assert (wk.index.day_of_week == 0).all() and len(wk) == 200 // 7
    tr = np.maximum.reduce([wk["High"] - wk["Low"], (wk["High"] - wk["Close"].shift()).abs(), (wk["Low"] - wk["Close"].shift()).abs()])
    seed = tr[1:15].mean()
    sunday = wk.index[14] + pd.Timedelta(days=6)
    assert d.loc[sunday, "atr_1w"] == pytest.approx(seed)
    assert np.isnan(d.loc[sunday - pd.Timedelta(days=1), "atr_1w"])             # not visible before the week closes
    nxt = wk.index[15] + pd.Timedelta(days=6)
    assert d.loc[nxt - pd.Timedelta(days=1), "atr_1w"] == pytest.approx(seed)   # held constant within the week
    assert d.loc[nxt, "atr_1w"] == pytest.approx((13 * seed + tr[15]) / 14)


def test_d_atr_sma_mayer_donchian(flat_daily):
    d = flat_daily
    i = 150
    r = d.iloc[i]
    assert r["d_atr_1d"] == pytest.approx((r["close"] - r["vwap_7d"]) / r["atr_1d"])
    assert r["d_atr_1w"] == pytest.approx((r["close"] - r["vwap_28d"]) / r["atr_1w"])
    assert r["sma_120d"] == pytest.approx(d["close"].iloc[i - 119:i + 1].mean())
    assert d["sma_120d"].iloc[:119].isna().all() and d["sma_120d"].iloc[119:].notna().all()
    assert r["donchian_h20"] == pytest.approx(d["high"].iloc[i - 20:i].max())
    assert r["donchian_l20"] == pytest.approx(d["low"].iloc[i - 20:i].min())
    assert (d["mayer_mu"].iloc[119:] == 1.0).all()


def test_mayer_mu_strictly_above_one_and_a_half_sma():
    closes = np.concatenate([np.full(130, 100.0), [150.0], np.full(5, 100.0), [200.0]])
    d = daily_frame(hourly_from_daily(closes, wiggle=0.0))
    r150, r200 = d.iloc[130], d.iloc[-1]
    assert r150["close"] < 1.5 * r150["sma_120d"] < r150["close"] * 1.01 and r150["mayer_mu"] == 1.0   # just below 1.5x
    assert r200["close"] > 1.5 * r200["sma_120d"] and r200["mayer_mu"] == 0.5
    assert d["mayer_mu"].iloc[-2] == 1.0
    assert np.isnan(d["mayer_mu"].iloc[0])


def test_ready_only_after_120_complete_days(flat_daily):
    ready = flat_daily["ready"].to_numpy()
    assert not ready[:119].any() and ready[119:].all()


def test_gap_day_is_dropped_and_windows_skip_it(flat_df):
    gap_day = START + pd.Timedelta(days=50)
    df = flat_df[flat_df["Time"] != gap_day + pd.Timedelta(hours=5)]
    d = daily_frame(df)
    assert gap_day not in d.index and len(d) == 199
    assert gap_day - pd.Timedelta(days=1) in d.index and gap_day + pd.Timedelta(days=1) in d.index
    i = d.index.get_loc(gap_day + pd.Timedelta(days=130))
    assert d["sma_120d"].iloc[i] == pytest.approx(d["close"].iloc[i - 119:i + 1].mean())    # 120 complete days


def test_no_look_ahead_truncate_and_perturb(flat_df, flat_daily):
    cut = START + pd.Timedelta(days=160, hours=23)
    part = daily_frame(flat_df[flat_df["Time"] <= cut])
    pd.testing.assert_frame_equal(part, flat_daily.loc[part.index])
    noisy = flat_df.copy()
    late = noisy["Time"] > cut
    noisy.loc[late, ["Open", "High", "Low", "Close"]] *= 3.0
    noisy.loc[late, "QuoteVolume"] *= 10.0
    pd.testing.assert_frame_equal(daily_frame(noisy).loc[part.index], part)


def test_daily_frame_requires_quote_volume(flat_df):
    with pytest.raises(ValueError):
        daily_frame(flat_df.drop(columns=["QuoteVolume"]))


# ---- controller: transitions -----------------------------------------------------------------------------------
@pytest.mark.parametrize("kw,enters", [
    (dict(), True), (dict(er=0.30), True), (dict(er=0.3001), False),
    (dict(d1d=0.0), True), (dict(d1d=-2.0), True), (dict(d1d=0.01), False), (dict(d1d=-2.01), False),
    (dict(close=95.0, d1w=-0.80), True), (dict(close=95.0, d1w=-0.81), False), (dict(close=100.0, d1w=-1.0), True),
])
def test_wait_entry_rule(kw, enters):
    c = MacroRegimeController()
    d = c.step(row(**kw))
    assert (d.state, d.actions) == ((HARVEST, (START_CYCLE,)) if enters else (WAIT, ()))


@pytest.mark.parametrize("er", [0.31, 0.40, 0.45])
def test_neutral_band_holds_wait_and_harvest(er):
    w = MacroRegimeController()
    assert w.step(row(er=er)).state == WAIT
    h = ctl_in(HARVEST)
    d = h.step(row(er=er))
    assert d.state == HARVEST and d.actions == ()


@pytest.mark.parametrize("kw,freezes", [(dict(er=0.4501), True), (dict(d1d=-2.21), True), (dict(d1d=-2.20), False),
                                        (dict(er=0.45, d1d=-2.0), False)])
def test_harvest_to_freeze(kw, freezes):
    d = ctl_in(HARVEST).step(row(**kw))
    assert (d.state, d.actions) == ((FREEZE, (CANCEL_BUYS,)) if freezes else (HARVEST, ()))


@pytest.mark.parametrize("kw,unfreezes", [(dict(er=0.35, d1d=-1.80), True), (dict(er=0.36, d1d=-1.0), False),
                                          (dict(er=0.2, d1d=-1.81), False), (dict(er=0.40, d1d=0.5), False)])
def test_freeze_exit(kw, unfreezes):
    d = ctl_in(FREEZE).step(row(**kw))
    assert (d.state, d.actions) == ((HARVEST, (REARM_BUYS,)) if unfreezes else (FREEZE, ()))


def test_freeze_does_not_enter_from_wait():
    d = MacroRegimeController().step(row(er=0.5, d1d=-3.0))
    assert d.state == WAIT and d.actions == ()


@pytest.mark.parametrize("start,actions", [(HARVEST, (LIQUIDATE,)), (FREEZE, (LIQUIDATE,)), (WAIT, ())])
def test_bear_needs_two_consecutive_closes(start, actions):
    c = ctl_in(start)
    d1 = c.step(row(**BEAR_ROW))
    assert d1.state == start and d1.bear_count == 1 and LIQUIDATE not in d1.actions
    d2 = c.step(row(**BEAR_ROW))
    assert d2.state == BEAR and d2.actions == actions and d2.bear_count == 2


def test_bear_counter_resets_on_non_bear_close():
    c = ctl_in(HARVEST)
    c.step(row(**BEAR_ROW))
    c.step(row())
    d = c.step(row(**BEAR_ROW))
    assert c.bear_count == 1 and d.state == HARVEST


@pytest.mark.parametrize("kw", [dict(close=92.0), dict(d1w=-1.20)])
def test_bear_rule_is_strict(kw):
    c = ctl_in(HARVEST)
    for _ in range(3):
        d = c.step(row(**(BEAR_ROW | kw)))
    assert d.state == HARVEST and c.bear_count == 0


def test_priority_bear_over_freeze():
    c = ctl_in(HARVEST)
    d1 = c.step(row(**(BEAR_ROW | dict(er=0.6))))          # bear not confirmed yet: freeze applies
    assert d1.state == FREEZE and d1.actions == (CANCEL_BUYS,)
    c2 = ctl_in(HARVEST)
    c2.bear_count = 1
    d2 = c2.step(row(**(BEAR_ROW | dict(er=0.6))))         # confirmed bear and freeze trigger: bear wins
    assert d2.state == BEAR and d2.actions == (LIQUIDATE,)
    c3 = ctl_in(FREEZE)
    c3.bear_count = 1
    d3 = c3.step(row(**(BEAR_ROW | dict(er=0.2, d1d=-1.0))))   # confirmed bear and unfreeze trigger: bear wins
    assert d3.state == BEAR and d3.actions == (LIQUIDATE,)


def test_bear_holds_then_behaves_as_wait():
    c = ctl_in(BEAR)
    c.bear_count = 2
    d = c.step(row(**BEAR_ROW))
    assert d.state == BEAR and d.actions == () and d.bear_count == 3
    d = c.step(row(close=96.0, er=0.40))                   # bear false, no entry -> WAIT
    assert d.state == WAIT and d.actions == () and d.reason == "bear ended"
    c = ctl_in(BEAR)
    d = c.step(row())                                       # bear false and entry true -> straight to HARVEST
    assert d.state == HARVEST and d.actions == (START_CYCLE,)


def test_warmup_row_changes_nothing():
    c = ctl_in(HARVEST)
    c.bear_count = 1
    d = c.step(row(**(BEAR_ROW | dict(ready=False))))
    assert d.state == HARVEST and d.actions == () and c.bear_count == 1 and d.reason == "warmup"


@pytest.mark.parametrize("start,end", [(HARVEST, WAIT), (FREEZE, WAIT), (WAIT, WAIT), (BEAR, BEAR)])
def test_cycle_closed_sell_out(start, end):
    c = ctl_in(start)
    c.cycle_closed()
    assert c.state == end


def test_states_and_active_set():
    assert set(ACTIVE) == {HARVEST, FREEZE}


# ---- controller: timing ----------------------------------------------------------------------------------------
def test_only_23_utc_close_evaluates_and_queue_runs_at_next_open():
    c = MacroRegimeController()
    day = pd.Timestamp("2021-03-10")
    for hour in range(23):
        assert c.on_bar_close(day + pd.Timedelta(hours=hour), row()) is None
    assert c.state == WAIT and c.pending == []
    d = c.on_bar_close(day + pd.Timedelta(hours=23), row())
    assert d.state == HARVEST and d.exec_time == day + pd.Timedelta(days=1) and len(c.pending) == 1
    assert c.due(day + pd.Timedelta(hours=23)) == []
    got = c.due(day + pd.Timedelta(days=1))
    assert [g.actions for g in got] == [(START_CYCLE,)] and c.pending == []
    assert c.due(day + pd.Timedelta(days=1)) == []


def test_missing_midnight_bar_executes_at_first_later_open():
    c = MacroRegimeController()
    day = pd.Timestamp("2021-03-10")
    c.on_bar_close(day + pd.Timedelta(hours=23), row())
    assert len(c.due(day + pd.Timedelta(days=1, hours=2))) == 1


def test_incomplete_day_23h_bar_without_row_is_ignored():
    c = ctl_in(HARVEST)
    c.bear_count = 1
    assert c.on_bar_close(pd.Timestamp("2021-03-10 23:00"), None) is None
    assert c.state == HARVEST and c.bear_count == 1


def test_no_action_decision_is_not_queued():
    c = MacroRegimeController()
    d = c.on_bar_close(pd.Timestamp("2021-03-10 23:00"), row(er=0.4))
    assert d.state == WAIT and c.pending == []


# ---- end-to-end synthetic scenario ------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def scenario():
    closes = np.concatenate([noise_closes(170, amp=0.6, seed=3), 99.0 * 0.975 ** np.arange(1, 41)])
    df = hourly_from_daily(closes, seed=4)
    daily = daily_frame(df)
    return df, daily, run_regime(daily)


def test_scenario_sideways_then_crash(scenario):
    _, daily, dec = scenario
    assert (dec["state"].iloc[:119] == WAIT).all() and (dec["reason"].iloc[:119] == "warmup").all()
    entry = dec.index[dec["actions"].apply(lambda a: START_CYCLE in a)]
    assert len(entry) >= 1 and entry[0] >= daily.index[119]
    liq = dec.index[dec["actions"].apply(lambda a: LIQUIDATE in a)]
    assert len(liq) == 1 and liq[0] > daily.index[170]
    i = dec.index.get_loc(liq[0])
    assert dec["bear_count"].iloc[i] == 2 and dec["state"].iloc[i] == BEAR
    for j in (i - 1, i):                                   # the 2 confirming closes satisfy the bear rule
        r = daily.iloc[j]
        assert r["close"] < 0.92 * r["sma_120d"] and r["d_atr_1w"] < -1.20
    assert dec["state"].iloc[i - 1] in ACTIVE
    assert (dec["state"].iloc[i:] == BEAR).all()


def test_scenario_hourly_state_switches_at_midnight(scenario):
    df, _, dec = scenario
    hs = hourly_state(df["Time"], dec)
    liq = dec.index[dec["actions"].apply(lambda a: LIQUIDATE in a)][0]
    assert hs.loc[liq + pd.Timedelta(hours=23)] != BEAR
    assert hs.loc[liq + pd.Timedelta(days=1)] == BEAR
    assert hs.iloc[0] == WAIT


def test_scenario_decisions_causal(scenario):
    df, daily, dec = scenario
    cut = daily.index[180] + pd.Timedelta(hours=23)
    dec2 = run_regime(daily_frame(df[df["Time"] <= cut]))
    pd.testing.assert_frame_equal(dec2, dec.loc[dec2.index])
