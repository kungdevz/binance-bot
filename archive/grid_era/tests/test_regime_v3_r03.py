"""Regime v3.0 R3: four-vault ledger, watermark split, Earn, sinking-fund unlock, D1 exits, session pipeline, gates.

Synthetic data only (no market CSV).
"""
import numpy as np
import pandas as pd
import pytest

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.regime_v3.alpha_pod import PerpFilters
from grid_bot.strategy.regime_v3 import config as C
from grid_bot.strategy.regime_v3.config import RegimeV3Config
from grid_bot.strategy.regime_v3.ledger import Ledger
from grid_bot.strategy.regime_v3.metrics import gates, max_drawdown, monthly, run_metrics
from grid_bot.strategy.regime_v3.regime import BEAR, CANCEL_BUYS, START_CYCLE, WAIT
from grid_bot.strategy.regime_v3.session import RegimeV3Session, hourly_frame
from grid_bot.strategy.regime_v3.sinkfund import l_rem, unlock_fires
from tests.test_regime_v3_r01 import hourly_from_daily, noise_closes

FLT = F.Filters(step=0.001, min_qty=0.001, tick=0.01, min_notional=5.0)
PFLT = PerpFilters(step=0.001, min_qty=0.001, min_notional=5.0)
HOURLY = 0.035 / 8760


def scenario_df():
    """Sideways (warm-up + harvest), a -2.5%/day crash (freeze, bear cash-out), then a low sideways regime."""
    closes = np.concatenate([noise_closes(200, amp=0.6, seed=3), 99.0 * 0.975 ** np.arange(1, 41),
                             36.0 + noise_closes(120, base=0, amp=0.3, seed=5)])
    return hourly_from_daily(closes, seed=4)


def uptrend_df(days=150):
    return hourly_from_daily(100 * 1.005 ** np.arange(days), seed=2, wiggle=0.002)


def run(df, **kw):
    cfg = RegimeV3Config("BTCUSDT", **kw)
    s = RegimeV3Session(cfg, flt=FLT, perp_flt=PFLT)
    return s, s.run(df, perp=df if cfg.alpha_enabled else None)     # synthetic perp = spot path (R4 pod wired, V_alpha < 100)


@pytest.fixture(scope="module")
def base():
    return run(scenario_df())


@pytest.fixture(scope="module")
def no_alpha():
    return run(scenario_df(), alpha_enabled=False)


@pytest.fixture(scope="module")
def stress():
    return run(scenario_df(), cost_mult=1.5)


def ev(s, kind):
    return [e for e in s.events if e.kind == kind]


# ---- ledger: split ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("alpha,i_op,shares", [(True, 1.0, (0.70, 0.15, 0.15)), (True, 1.3, (0.70, 0.15, 0.15)),
                                               (False, 1.0, (0.70, 0.30, 0.0)), (True, 0.999999, (0.40, 0.60, 0.0)),
                                               (False, 0.5, (0.40, 0.60, 0.0))])
def test_split_modes_and_switch_at_one(alpha, i_op, shares):
    lg = Ledger(10_000.0, alpha_enabled=alpha)
    rec = lg.split(100.0, i_op, "close")
    assert (lg.w_cf, lg.r_op, lg.v_alpha) == pytest.approx(tuple(100 * x for x in shares))
    assert lg.w_cf + lg.r_op + lg.v_alpha == 100.0 and rec.recovery == (i_op < 1.0)


def test_split_rejects_non_positive_and_loss_stays_in_c_op():
    lg = Ledger(10_000.0)
    for bad in (0.0, -1.0, float("nan")):
        with pytest.raises(ValueError):
            lg.split(bad, 1.0, "close")
    lg.book_close(-3.0, 1.0)
    assert lg.realized == -3.0 and (lg.w_cf, lg.r_op, lg.v_alpha) == (0.0, 0.0, 0.0) and lg.splits == []
    lg.book_close(10.0, 1.0)
    assert lg.realized == 7.0 and lg.w_cf == pytest.approx(7.0)


def test_book_identity_over_ledger_operations():
    lg = Ledger(10_000.0)
    lg.fund_cycle(4_500.0)
    cash, cost = 4_500.0, 0.0
    cash, cost = cash - 900.0, cost + 900.0                    # base buy
    assert lg.book_gap(cash, cost) == 0.0
    cash, cost = cash + 300.0, cost - 300.0                    # lot sells, principal back, profit 6 split
    lg.book_close(6.0, lg.i_op(cash, 0, 0) + cost / lg.c0)
    lg.accrue(5_000.0, 0.035)
    lg.settle_earn(1.0)
    assert abs(lg.book_gap(cash, cost)) < 1e-9
    with pytest.raises(RuntimeError):
        lg.fund_cycle(1e9)


def test_earn_accrual_and_settlement():
    lg = Ledger(10_000.0)
    for _ in range(24):
        lg.accrue(10_000.0, 0.035)
    assert lg.earn_accrued == pytest.approx(24 * 10_000 * HOURLY)
    assert lg.accrue(-5.0, 0.035) == 0.0                       # negative idle never earns
    pi = lg.settle_earn(1.0)
    assert pi == pytest.approx(24 * 10_000 * HOURLY) and lg.earn_accrued == 0.0 and lg.earn_settled == pi
    assert lg.w_cf == pytest.approx(0.7 * pi) and lg.splits[-1].source == "earn"
    lg0 = Ledger(10_000.0)
    lg0.accrue(10_000.0, 0.0)
    assert lg0.settle_earn(1.0) == 0.0 and lg0.splits == []


def test_d1_exit_loss_covered_by_reserve():
    lg = Ledger(10_000.0)
    lg.fund_cycle(4_500.0)                                     # C_op_start = 10,000
    lg.r_op = 300.0
    lg.c_free -= 300.0                                         # R_op came from earlier splits (keep the book)
    cycle_cash = 4_500.0 - 200.0                               # S_exit after a 200 loss
    c_op_t = lg.c_op()
    lg.settle_exit(cycle_cash, 200.0, "unlock", -200.0)
    assert lg.c_op() == pytest.approx(c_op_t + cycle_cash + 300.0)
    assert lg.r_op == 0.0 and lg.deficit_paid == 200.0 and lg.unamortized_deficit == 0.0 and lg.sinking_unlocks == 1
    assert lg.w_cf == 0.0 and lg.v_alpha == 0.0


def test_d1_bear_exit_excess_loss_and_recovery():
    lg = Ledger(10_000.0)
    lg.fund_cycle(4_500.0)
    lg.r_op, lg.c_free = 100.0, lg.c_free - 100.0
    lg.w_cf, lg.v_alpha = 50.0, 20.0
    lg.settle_exit(4_500.0 - 400.0, 400.0, "bear", -400.0)
    assert lg.deficit_paid == 100.0 and lg.unamortized_deficit == 300.0 and lg.bear_cashouts == 1
    assert (lg.w_cf, lg.v_alpha, lg.r_op) == (50.0, 20.0, 0.0)
    i_op = lg.i_op(0.0, 0.0, 0.0)
    assert i_op < 1.0
    rec = lg.split(100.0, i_op, "earn")
    assert rec.recovery and (rec.w_cf, rec.r_op, rec.v_alpha) == pytest.approx((40.0, 60.0, 0.0))
    assert lg.unamortized_deficit == pytest.approx(240.0)
    with pytest.raises(ValueError):
        lg.settle_exit(0.0, 0.0, "other", 0.0)


def test_alpha_hooks_only_touch_v_alpha_and_sweep():
    lg = Ledger(10_000.0)
    lg.book_close(100.0, 1.0)                                  # V_alpha 15
    lg.alpha_pnl(-5.0)
    assert lg.v_alpha == pytest.approx(10.0) and lg.w_cf == pytest.approx(70.0)
    lg.sweep_alpha(4.0)
    assert lg.v_alpha == pytest.approx(6.0) and lg.w_cf == pytest.approx(74.0)
    with pytest.raises(RuntimeError):
        lg.alpha_pnl(-100.0)
    with pytest.raises(ValueError):
        lg.sweep_alpha(50.0)
    assert abs(lg.book_gap(0.0, 0.0)) < 1e-12


# ---- sinking fund ----------------------------------------------------------------------------------------------------
def test_unlock_trigger_boundaries():
    loss = 37.0
    ok = C.UNLOCK_MARGIN * loss
    assert unlock_fires(0.1, 3, loss, ok)
    assert unlock_fires(0.1, 1, loss, ok * 2)
    assert not unlock_fires(0.0, 3, loss, ok)                  # D_ATR_1d must be > 0
    assert not unlock_fires(float("nan"), 3, loss, ok)
    assert not unlock_fires(0.1, 0, loss, ok) and not unlock_fires(0.1, 4, loss, ok)
    assert not unlock_fires(0.1, 3, 0.0, ok)                   # L_rem must be > 0
    assert not unlock_fires(0.1, 3, loss, ok * (1 - 1e-12))
    assert l_rem(1_000.0, 10.0, 99.0, 0.001, 0.0005) == pytest.approx(1_000.0 - 990.0 * (1 - 0.0015))
    assert l_rem(1_000.0, 10.0, 120.0, 0.001, 0.0) == 0.0


# ---- session: conservation and invariants -------------------------------------------------------------------------------
@pytest.mark.parametrize("fx", ["base", "no_alpha", "stress"])
def test_conservation_and_one_way_wallet(fx, request):
    s, tel = request.getfixturevalue(fx)
    assert len(tel) == len(scenario_df())
    assert tel["book_gap"].abs().max() < 1e-9 and tel["coin_gap"].abs().max() < 1e-9
    assert (tel["inflow"] >= 0).all() and (tel["v_change"] >= 0).all()          # no pod in R3: V_alpha only grows
    assert (tel["coin"] >= -1e-12).all() and (tel["c_op"] > 0).all()
    eq = tel["c_op"] + tel["r_op"] + tel["w_cf"] + tel["coin"] * tel["close"]
    assert np.allclose(eq, tel["equity_core"])
    assert np.allclose(tel["i_op"], (tel["c_op"] + tel["r_op"] + tel["coin"] * tel["close"]) / 10_000.0)


def test_scenario_has_all_paths(base):
    s, tel = base
    assert len(ev(s, "start")) >= 2 and len(ev(s, "bear")) == 1
    assert ev(s, "unlock") == []        # O1: fresh cycles holding only the 3 upside lots no longer unlock (7 did before O1)
    assert set(tel["state"]) >= {WAIT, BEAR, "SIDEWAYS_HARVEST"} and tel["frozen"].any()
    assert s.ledger.bear_cashouts == 1 and s.ledger.sinking_unlocks == len(ev(s, "unlock"))


def test_b_safe_never_deployed(base):
    s, tel = base
    for e in ev(s, "start"):
        assert e.data["alloc"] == pytest.approx(e.data["mu"] * 0.45 * e.data["c_op_start"])
    max_alloc = max(e.data["alloc"] for e in ev(s, "start"))
    assert tel.loc[tel["active"], "cost_held"].max() <= max_alloc + 1e-9      # coin cost never exceeds C_alloc (B_safe idle)
    floor = 0.55 * min(e.data["c_op_start"] for e in ev(s, "start"))
    assert ((tel["c_op"] - tel["armed"]) >= floor - 1e-6).all()                # free cash >= B_safe share of C_op_start


def test_splits_follow_integrity(base, no_alpha):
    for s, healthy in ((base[0], C.SPLIT_HEALTHY), (no_alpha[0], C.SPLIT_HEALTHY_NO_ALPHA)):
        assert s.ledger.splits
        for r in s.ledger.splits:
            sh = C.SPLIT_RECOVERY if r.i_op < 1.0 else healthy
            assert r.recovery == (r.i_op < 1.0)
            assert (r.w_cf, r.r_op, r.v_alpha) == pytest.approx(tuple(x * r.pi for x in sh))
    assert (no_alpha[1]["v_alpha"] == 0).all()
    assert any(r.recovery for r in base[0].ledger.splits) and any(not r.recovery for r in base[0].ledger.splits)


def test_d1_settlement_on_every_exit(base):
    s, tel = base
    for e in ev(s, "unlock") + ev(s, "bear"):
        d = e.data
        assert d["c_op_after"] == pytest.approx(d["c_op_before"] + d["s_exit"] + d["r_op_before"], abs=1e-9)
        assert d["r_op_after"] == 0.0 and d["w_after"] == d["w_before"] and d["v_after"] == d["v_before"]
        assert d["loss"] == pytest.approx(d["cost"] - d["s_exit"])
        assert tel["coin"].iloc[e.i - s.i0] < FLT.step and not tel["active"].iloc[e.i - s.i0]


def test_bear_cash_out_parks_cash_and_recovery_follows(base):
    s, tel = base
    e = ev(s, "bear")[0]
    j = e.i - s.i0
    assert tel["state"].iloc[j] == BEAR and tel["time"].iloc[j].hour == 0
    d = e.data
    assert s.ledger.deficit_paid >= min(d["loss"], d["r_op_before"])
    after = tel.iloc[j:]
    assert (after.loc[after["state"] == BEAR, "idle"] == after.loc[after["state"] == BEAR, "c_op"]).all()   # 100% earns
    assert tel["i_op"].iloc[j] < 1.0
    rec = [r for r in s.ledger.splits if r.recovery]
    assert rec and all(r.v_alpha == 0.0 and r.w_cf == pytest.approx(0.4 * r.pi) for r in rec)


def test_unlock_queued_at_close_executes_next_open(base):
    s, tel = base
    q, u = ev(s, "unlock_queued"), ev(s, "unlock")
    for x in u:
        prev = [y for y in q if y.i == x.i - 1]
        assert prev, "every unlock was queued at the previous close"
        p = prev[0]
        assert 1 <= p.data["n_downside"] <= 3 and p.data["l_rem"] > 0 and p.data["r_op"] >= 1.10 * p.data["l_rem"]
        assert s.dah[p.i] > 0
        assert tel["state"].iloc[x.i - s.i0] == WAIT


def test_regime_actions_execute_at_next_midnight(base):
    s, tel = base
    starts = {e.i for e in ev(s, "start")}
    for e in ev(s, "decision"):
        assert e.time.hour == 23
        if START_CYCLE in e.data["actions"]:
            assert e.i + 1 in starts and s.time[e.i + 1].hour == 0
        if CANCEL_BUYS in e.data["actions"] and tel["active"].iloc[e.i + 1 - s.i0]:
            assert not tel["frozen"].iloc[e.i - s.i0] and tel["frozen"].iloc[e.i + 1 - s.i0]
            assert tel["armed"].iloc[e.i + 1 - s.i0] == 0.0
    assert all(s.time[i].hour == 0 for i in starts)


def test_earn_on_idle_excludes_armed_buys(base):
    s, tel = base
    fr = tel[tel["frozen"]]
    assert len(fr) and np.allclose(fr["idle"], fr["c_op"])
    act = tel[tel["active"] & ~tel["frozen"]]
    assert (act["idle"] < act["c_op"] - 1.0).all()


def test_no_look_ahead_truncation(base):
    s, tel = base
    df = scenario_df()
    cut = df["Time"].iloc[5_200]
    s2, tel2 = run(df[df["Time"] <= cut])
    k = len(tel2) - 1                                          # the last row settles the run-end Earn
    cols = ["state", "c_op", "r_op", "w_cf", "v_alpha", "coin", "cost_held", "earn_accrued", "i_op"]
    pd.testing.assert_frame_equal(tel2[cols].iloc[:k].reset_index(drop=True), tel[cols].iloc[:k].reset_index(drop=True))


# ---- session: pure WAIT (uptrend, ER = 1) ---------------------------------------------------------------------------------
def test_wait_only_earn_month_end_settlement():
    s, tel = run(uptrend_df())
    assert (tel["state"] == WAIT).all() and not tel["active"].any() and ev(s, "start") == []
    assert tel["earn_accrued"].iloc[0] == pytest.approx(10_000 * HOURLY)
    month_end = (tel["time"] + pd.Timedelta(hours=1)).dt.month != tel["time"].dt.month
    month_end.iloc[-1] = True
    assert (tel.loc[~month_end, "inflow"] == 0).all() and (tel.loc[month_end, "inflow"] > 0).all()
    jan = tel[tel["time"].dt.month == tel["time"].iloc[0].month]
    assert jan["inflow"].sum() == pytest.approx(0.70 * 10_000 * HOURLY * len(jan))
    assert (tel.loc[month_end, "earn_accrued"] == 0).all()
    m = run_metrics(tel, 10_000.0)
    assert m["positive_share"] == 1.0 and m["wallet_yield"] == pytest.approx(0.70 * 0.035, rel=1e-6)


def test_wait_only_zero_earn_diagnostic():
    s, tel = run(uptrend_df(), r_earn=0.0)
    assert (tel["w_cf"] == 0).all() and s.ledger.splits == []
    assert run_metrics(tel, 10_000.0)["positive_share"] == 0.0


def test_hourly_frame_visibility():
    df = uptrend_df(40)
    from grid_bot.strategy.regime_v3.regime import daily_frame
    d = daily_frame(df)
    hf = hourly_frame(df.reset_index(drop=True), d)
    day = d.index[20]
    assert hf.loc[day + pd.Timedelta(hours=23), "atr_1d"] == d.loc[day, "atr_1d"]
    assert hf.loc[day + pd.Timedelta(hours=22), "atr_1d"] == d.loc[day - pd.Timedelta(days=1), "atr_1d"]


def test_hooks_order_and_alpha_bookkeeping():
    calls = []

    class Hook:
        def on_open(self, sess, i):
            calls.append(("open", i))

        def on_close(self, sess, i):
            calls.append(("close", i))
            if sess.ledger.v_alpha >= 2.0:
                sess.ledger.alpha_pnl(1.0)
                sess.ledger.sweep_alpha(0.5)

    df = scenario_df().iloc[: 24 * 160]
    s = RegimeV3Session(RegimeV3Config("BTCUSDT"), flt=FLT, hooks=[Hook()], perp_flt=PFLT)
    tel = s.run(df, perp=df)
    assert calls[:4] == [("open", 0), ("close", 0), ("open", 1), ("close", 1)] and len(calls) == 2 * len(df)
    assert s.ledger.alpha_swept > 0 and s.ledger.alpha_pnl_total > 0
    assert tel["book_gap"].abs().max() < 1e-9 and (tel["inflow"] >= 0).all()


def test_score_from_skips_bars():
    df = uptrend_df(60)
    start = df["Time"].iloc[24 * 40]
    s = RegimeV3Session(RegimeV3Config("BTCUSDT", alpha_enabled=False), flt=FLT)
    tel = s.run(df, score_from=start)
    assert tel["time"].iloc[0] == start and len(tel) == len(df) - 24 * 40


def test_config_period_selects_filters():
    s = RegimeV3Session(RegimeV3Config("BNBUSDT", period="temporal"))
    assert s.flt.tick == 0.0001
    with pytest.raises(ValueError):
        RegimeV3Config("BNBUSDT", period="2018")


# ---- metrics and gates ---------------------------------------------------------------------------------------------
def tel_frame(start="2021-01-01", months=10, inflow_pos=None, equity=None, i_op=None, w_end=None):
    t = pd.date_range(start, pd.Timestamp(start) + pd.DateOffset(months=months), freq="h", inclusive="left")
    n = len(t)
    tel = pd.DataFrame({"time": t, "inflow": 0.0, "active": False, "equity_core": 10_000.0, "i_op": 1.0, "w_cf": 0.0,
                        "book_gap": 0.0, "coin_gap": 0.0})
    per = pd.DatetimeIndex(t).to_period("M")
    for k, m in enumerate(per.unique()):
        if inflow_pos is None or inflow_pos[k]:
            tel.loc[np.flatnonzero(per == m)[-1], "inflow"] = 1.0
    if equity is not None:
        tel.loc[: len(equity) - 1, "equity_core"] = equity
    if i_op is not None:
        tel.loc[: len(i_op) - 1, "i_op"] = i_op
    tel["w_cf"] = tel["inflow"].cumsum()
    if w_end is not None:
        tel.loc[n - 1, "w_cf"] = w_end
    return tel


def test_max_drawdown():
    assert max_drawdown([100, 110, 82.5, 120]) == pytest.approx(0.25)
    assert max_drawdown([1, 2, 3]) == 0.0


def test_months_full_boundary_and_d7_denominator():
    tel = tel_frame(months=3)                                  # Jan 744 h, Feb 672 h (boundary, counted), Mar 744 h
    tel = pd.concat([tel, tel_frame(start="2021-04-01", months=1).iloc[:671]], ignore_index=True)   # 671 h: not full
    mo = monthly(tel)
    assert mo["hours"].tolist() == [744, 672, 744, 671] and mo["full"].tolist() == [True, True, True, False]
    m = run_metrics(tel, 10_000.0)
    assert m["months_full"] == 3 and m["positive_share"] == 1.0 and np.isnan(m["active_positive_share"])


def _metrics(**kw):
    base = dict(mdd=0.25, i_op_min=0.80, i_op_end=1.00, wallet_yield=0.065, positive_share=0.90)
    base.update(kw)
    return base


def test_gate_boundaries_inclusive():
    st = dict(wallet_yield=0.05, mdd=0.25)
    g = gates(_metrics(), st)
    assert g["all_hard"] and not g["info_mdd"] and not g["info_yield"]
    for k, v, gate in [("mdd", 0.2500001, "G1_mdd"), ("i_op_min", 0.7999999, "G2_integrity"), ("i_op_end", 0.9999999, "G2_integrity"),
                       ("wallet_yield", 0.0649999, "G3_yield"), ("positive_share", 0.8999999, "G4_positive_months"),
                       ("positive_share", float("nan"), "G4_positive_months")]:
        g = gates(_metrics(**{k: v}), st)
        assert not g[gate] and not g["all_hard"]
    assert not gates(_metrics(), dict(wallet_yield=0.0499999, mdd=0.2))["G5_stress"]
    assert not gates(_metrics(), dict(wallet_yield=0.06, mdd=0.2500001))["G5_stress"]
    g = gates(_metrics(mdd=0.20, wallet_yield=0.08), st)
    assert g["info_mdd"] and g["info_yield"]


def test_run_metrics_on_synthetic_telemetry():
    tel = tel_frame(months=10, inflow_pos=[True] * 9 + [False])
    m = run_metrics(tel, 10_000.0)
    assert m["months_full"] == 10 and m["positive_share"] == pytest.approx(0.9)
    assert gates(_metrics(positive_share=m["positive_share"]), dict(wallet_yield=0.05, mdd=0.25))["G4_positive_months"]
    tel8 = tel_frame(months=10, inflow_pos=[True] * 8 + [False] * 2)
    assert run_metrics(tel8, 10_000.0)["positive_share"] == pytest.approx(0.8)
    year = tel_frame(start="2021-01-01", months=12, w_end=650.0)
    assert len(year) == 8760 and run_metrics(year, 10_000.0)["wallet_yield"] == 0.065
    y = tel_frame(months=12, equity=[10_000, 11_000, 8_250], i_op=[1.0, 0.8, 1.2])
    m = run_metrics(y, 10_000.0)
    assert m["mdd"] == pytest.approx(0.25) and m["i_op_min"] == 0.8 and m["i_op_end"] == 1.0


def test_session_metrics_end_to_end(base, stress):
    mb, ms = run_metrics(base[1], 10_000.0), run_metrics(stress[1], 10_000.0)
    assert mb["wallet_one_way"] and mb["max_book_gap"] < 1e-9 and mb["max_coin_gap"] < 1e-9
    assert mb["months_full"] >= 10 and mb["positive_share"] == 1.0
    g = gates(mb, ms)
    assert set(g) == {"G1_mdd", "G2_integrity", "G3_yield", "G4_positive_months", "G5_stress", "all_hard", "info_mdd", "info_yield"}
    assert ms["wallet_end"] <= mb["wallet_end"] + 1e-9


# ---- O1 (user 2026-12-28): only downside rungs gate the unlock; L_rem and the exit cover all held lots ------------------
def _fresh_cycle(r_op=2_000.0):
    """Session stepped to the bar after the first START, R_op set to r_op from C_op (book kept), alpha off."""
    s = RegimeV3Session(RegimeV3Config("BTCUSDT", alpha_enabled=False), flt=FLT)
    rng = iter(s.prepare(scenario_df()))
    for i in rng:
        s.step(i)
        if s.cycle.active:
            break
    s.ledger.c_free -= r_op - s.ledger.r_op                    # set R_op to r_op, moving the difference from C_op
    s.ledger.r_op = r_op
    return s, next(rng)


def _bar(s, i, low, close):
    p0 = s.cycle.p0
    s.o[i], s.h[i], s.l[i], s.c[i] = p0 * 0.995, p0 * 0.995, low, close
    s.dah[i] = 0.5                                             # D_ATR_1d > 0 at this close


def test_o1_no_downside_lot_never_unlocks():
    s, i = _fresh_cycle()
    assert s.time[i].hour != 23 and len(s.cycle.held_rungs()) == 0 and len(s.cycle.held_upside()) == 3
    _bar(s, i, s.cycle.p0 * 0.99, s.cycle.p0 * 0.99)           # all 3 upside lots under water, L_rem > 0
    s.step(i)
    assert not s.pending_unlock and ev(s, "unlock_queued") == []


@pytest.mark.parametrize("n_down", [1, 2, 3])
def test_o1_one_to_three_downside_lots_with_upside_lots_unlock(n_down):
    s, i = _fresh_cycle()
    cy = s.cycle
    deepest = cy.rungs[n_down - 1].price
    nxt = cy.rungs[n_down].price
    _bar(s, i, (deepest + nxt) / 2, deepest * 1.001)           # fills rungs 1..n_down only
    s.step(i)
    assert len(cy.held_rungs()) == n_down and len(cy.held_upside()) == 3
    q = ev(s, "unlock_queued")
    assert q and q[-1].data["n_downside"] == n_down and q[-1].data["n_lots"] == n_down + 3
    q_all = sum(r.lot_coin for r in cy.held_rungs()) + sum(u.coin for u in cy.held_upside())
    assert q[-1].data["q_lots"] == pytest.approx(q_all) and s.ledger.r_op >= 1.10 * q[-1].data["l_rem"]
    r_before, w_before = s.ledger.r_op, s.ledger.w_cf
    s.step(i + 1)                                              # executes at the next open
    e = ev(s, "unlock")[-1]
    assert e.i == i + 1 and s.ledger.sinking_unlocks == 1 and not cy.active
    assert e.data["r_op_before"] == r_before and e.data["c_op_after"] == pytest.approx(e.data["c_op_before"] + e.data["s_exit"] + r_before)
    assert s.ledger.r_op == 0.0 and s.ledger.w_cf == w_before and s.ctl.state == WAIT
    assert all(u.state == "SOLD" for u in cy.upside)           # the upside lots are sold with the downside lots
    assert max(abs(r["book_gap"]) for r in s.rows) < 1e-9 and max(abs(r["coin_gap"]) for r in s.rows) < 1e-9


def test_o1_four_downside_lots_do_not_unlock():
    s, i = _fresh_cycle()
    cy = s.cycle
    _bar(s, i, (cy.rungs[3].price + cy.rungs[4].price) / 2, cy.rungs[3].price * 1.001)
    s.step(i)
    assert len(cy.held_rungs()) == 4 and not s.pending_unlock


def test_o1_reserve_must_cover_all_lots():
    s, i = _fresh_cycle(r_op=1.0)                              # too small for 110% of the combined L_rem
    cy = s.cycle
    _bar(s, i, (cy.rungs[0].price + cy.rungs[1].price) / 2, cy.rungs[0].price * 1.001)
    s.step(i)
    assert len(cy.held_rungs()) == 1 and not s.pending_unlock
