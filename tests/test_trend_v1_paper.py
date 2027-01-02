"""trend-v1-paper spec (R1-R4): risk fraction with zero hash impact, Binance TH public client, store schema 2, paper runner.

Offline only: every HTTP call goes to a fake session that serves synthetic klines. No CSV is read.
"""
import json
import os
import sqlite3

import pandas as pd
import pytest

from grid_bot.core import binance_th_public as P
from grid_bot.db.trend_store import SCHEMA_VERSION, TrendStore
from grid_bot.strategy.trend_v1 import config as C
from grid_bot.strategy.trend_v1.sizing import size_entry
from grid_bot.tools import trend_v1_paper as TP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = P.HOUR_MS
D = 24 * H
T0 = int(pd.Timestamp("2027-01-01").value // 10**6)
SCALE = {"BTCUSDT": 100.0, "ETHUSDT": 50.0, "BNBUSDT": 20.0, "SOLUSDT": 10.0}
STEP = {"BTCUSDT": "0.000010", "ETHUSDT": "0.00010", "BNBUSDT": "0.001", "SOLUSDT": "0.001"}


# ---- fake Binance TH ---------------------------------------------------------------------------------------------
class Market:
    """Hourly uptrend of +0.2% per hour from T0. From `crash_ms` on: 'gap' opens at 0.7x the last close and stays flat;
    'slide' falls 0.5% per hour without a gap."""

    def __init__(self, crash_ms=None, kind="gap", growth=1.002):
        self.crash_ms, self.kind, self.g = crash_ms, kind, growth

    def bar(self, s, t):
        k = (t - T0) // H
        if self.crash_ms is None or t < self.crash_ms:
            o, c = SCALE[s] * self.g ** k, SCALE[s] * self.g ** (k + 1)
        else:
            base = SCALE[s] * self.g ** ((self.crash_ms - T0) // H)
            j = (t - self.crash_ms) // H
            if self.kind == "gap":
                o = c = base * 0.7
            else:
                o, c = base * 0.995 ** j, base * 0.995 ** (j + 1)
        hi, lo = max(o, c) * 1.0005, min(o, c) * 0.9995
        return [t, f"{o:.8f}", f"{hi:.8f}", f"{lo:.8f}", f"{c:.8f}", "10.0", t + H - 1, "0", 1, "0", "0", "0"]


def exchange_info(status="TRADING"):
    def sym(s):
        return {"symbol": s, "status": status, "baseAsset": s[:-4], "quoteAsset": "USDT", "filters": [
            {"filterType": "PRICE_FILTER", "minPrice": "0.01", "maxPrice": "1000000.0", "tickSize": "0.01"},
            {"filterType": "LOT_SIZE", "minQty": STEP[s], "maxQty": "9000.0", "stepSize": STEP[s]},
            {"filterType": "MIN_NOTIONAL", "avgPriceMins": 5, "minNotional": "5.0", "applyToMarket": True}]}
    return {"timezone": "UTC", "serverTime": 0, "rateLimits": [], "exchangeFilters": [], "symbols": [sym(s) for s in SCALE]}


class Resp:
    def __init__(self, code, payload=None):
        self.status_code, self.payload = code, payload

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, market=None, now_ms=T0, fail=(), honour_end=True, info=None):
        self.market, self.now, self.fail, self.honour_end = market or Market(), now_ms, list(fail), honour_end
        self.info = info or exchange_info()
        self.calls = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append({"url": url, "params": dict(params or {}), "timeout": timeout, "headers": dict(headers or {})})
        if self.fail:
            f = self.fail.pop(0)
            if isinstance(f, Exception):
                raise f
            return Resp(f)
        path = url[len(P.BASE_URL):]
        if path == P.TIME_PATH:
            return Resp(200, {"serverTime": self.now})
        if path == P.EXCHANGE_INFO_PATH:
            return Resp(200, self.info)
        if path == P.KLINES_PATH:
            p = self.calls[-1]["params"]
            if "endTime" in p and p["endTime"] - p["startTime"] > 7 * D:      # live Binance TH rule (checked 2026-12-30)
                return Resp(400, {"code": -4088, "msg": "Maximum time interval is 7 days."})
            t = max(T0, -(-p["startTime"] // H) * H)
            end = p.get("endTime") if self.honour_end else None
            rows = []
            while t <= self.now and (end is None or t <= end) and len(rows) < p.get("limit", 500):
                rows.append(self.market.bar(p["symbol"], t))           # includes the open hour unless endTime cuts it
                t += H
            return Resp(200, rows)
        return Resp(404)


def client(sess):
    return P.PublicClient(session=sess, sleep=lambda s: None)


# ---- R1: risk fraction, zero hash impact -------------------------------------------------------------------------
def test_r01_all_20_study_hashes_unchanged():
    runs = json.load(open(os.path.join(ROOT, "reports", "trend-v1-study", "runs.json")))["runs"]
    assert len(runs) == 20
    for r in runs:
        kw = dict(mode=r["mode"], symbols=tuple(r["symbols"]), period=r["period"], r_earn=r["r_earn"], cost_mult=r["cost_mult"])
        assert C.TrendV1Config(**kw).hash() == r["config_hash"]
        assert C.TrendV1Config(**kw, risk_per_trade=0.01, w_max_override=None).hash() == r["config_hash"]
        assert '"risk_per_trade"' not in C.TrendV1Config(**kw).to_json().split('"locked"')[0]


def test_r01_profiles_r10_matches_study_and_r20_differs():
    r10, r20 = TP.profile_config("r10"), TP.profile_config("r20")
    ref = C.TrendV1Config(mode="portfolio", symbols=C.PORTFOLIO_SYMBOLS)
    assert r10.hash() == ref.hash() and (r10.w_max, r10.risk_per_trade) == (0.25, 0.01)
    assert r20.hash() != ref.hash() and (r20.w_max, r20.risk_per_trade) == (0.35, 0.02)
    assert C.TrendV1Config(mode="portfolio", symbols=C.PORTFOLIO_SYMBOLS, w_max_override=0.25).hash() != ref.hash()
    assert C.LOCKED["risk_per_trade"] == C.RISK_PER_TRADE == 0.01 and C.W_MAX == {"single": 0.95, "portfolio": 0.25}


@pytest.mark.parametrize("kw", [{"risk_per_trade": 0.0}, {"risk_per_trade": -0.01}, {"risk_per_trade": 0.06},
                                {"risk_per_trade": float("nan")}, {"risk_per_trade": True}, {"w_max_override": 0.0},
                                {"w_max_override": 1.5}, {"w_max_override": float("inf")}])
def test_r01_invalid_risk_or_w_max_rejected(kw):
    with pytest.raises(ValueError):
        C.TrendV1Config(**kw)


def test_r01_size_entry_scales_with_risk_fraction():
    flt = C.exchange_filters("BTCUSDT")
    a = size_entry(40_000.0, 40_000.0, 50_000.0, 1_000.0, 0.95, 0.001, 0.0002, flt)
    b = size_entry(40_000.0, 40_000.0, 50_000.0, 1_000.0, 0.95, 0.001, 0.0002, flt, risk_per_trade=0.01)
    c = size_entry(40_000.0, 40_000.0, 50_000.0, 1_000.0, 0.95, 0.001, 0.0002, flt, risk_per_trade=0.02)
    assert a == b and a.r_unit == 400.0 and c.r_unit == 800.0
    assert abs(c.qty - 2 * a.qty) <= flt.step + 1e-12


# ---- R2: public client -------------------------------------------------------------------------------------------
def test_r02_pagination_and_open_hour_exclusion():
    now = T0 + 2500 * H + 30 * 60_000                             # 30 min into hour 2500
    s = FakeSession(now_ms=now)
    ks = client(s).closed_klines("BTCUSDT", T0, now_ms=now)
    assert len(ks) == 2500 and ks[0].open_ms == T0 and ks[-1].open_ms == T0 + 2499 * H
    assert all(b.open_ms - a.open_ms == H for a, b in zip(ks, ks[1:]))
    kl = [c for c in s.calls if c["url"].endswith(P.KLINES_PATH)]
    assert len(kl) == 3 and [c["params"]["startTime"] for c in kl] == [T0, T0 + 1000 * H, T0 + 2000 * H]
    assert all(c["params"]["limit"] == 1000 and "endTime" not in c["params"] for c in kl)   # windows > 7 days: no endTime (-4088)


def test_r02_short_window_sends_end_time_within_7_days():
    now = T0 + 30 * D + 10 * 60_000
    s = FakeSession(now_ms=now)
    ks = client(s).closed_klines("BTCUSDT", T0 + 30 * D - 7 * D, now_ms=now)
    assert len(ks) == 168 and ks[-1].open_ms == T0 + 30 * D - H
    kl = [c["params"] for c in s.calls if c["url"].endswith(P.KLINES_PATH)]
    assert len(kl) == 1 and kl[0]["endTime"] == T0 + 30 * D - 1 and kl[0]["endTime"] - kl[0]["startTime"] <= 7 * D


def test_r02_open_hour_dropped_even_if_server_returns_it():
    now = T0 + 10 * H + 1
    ks = client(FakeSession(now_ms=now, honour_end=False)).closed_klines("ETHUSDT", T0, now_ms=now)
    assert [k.open_ms for k in ks] == [T0 + i * H for i in range(10)]   # hour 10 (open, close_ms >= now) excluded
    assert all(k.close_ms < now for k in ks)
    assert client(FakeSession(now_ms=T0 + 5 * H)).closed_klines("ETHUSDT", T0, now_ms=T0 + 5 * H)[-1].open_ms == T0 + 4 * H


def test_r02_server_time_default_and_read_only_headers():
    s = FakeSession(now_ms=T0 + 3 * H)
    c = client(s)
    assert len(c.closed_klines("BTCUSDT", T0)) == 3
    assert s.calls[0]["url"] == P.BASE_URL + P.TIME_PATH
    for call in s.calls:
        assert call["headers"] == {"Accept": "application/json"} and call["timeout"] == 10.0
        assert "signature" not in call["params"] and not any("key" in k.lower() for k in call["headers"])


def test_r02_retry_then_success_and_4xx_raises():
    s = FakeSession(now_ms=T0, fail=[503, ConnectionError("reset"), 429])
    assert client(s).server_time_ms() == T0 and len(s.calls) == 4
    with pytest.raises(P.PublicApiError, match="HTTP 400"):
        client(FakeSession(fail=[400])).server_time_ms()
    with pytest.raises(P.PublicApiError, match="failed after 4"):
        client(FakeSession(fail=[500] * 4)).server_time_ms()


def test_r02_refuses_unknown_path_and_http():
    with pytest.raises(P.PublicApiError, match="not allowed"):
        client(FakeSession())._get("/api/v1/order", {})
    with pytest.raises(ValueError):
        P.PublicClient(base_url="http://api.binance.th", session=FakeSession())


@pytest.mark.parametrize("row", [
    [T0, "1", "2", "0.5", "1.5", "1", T0 + H - 1, "0", 1, "0", "0"],             # 11 fields
    [T0 + 1, "1", "2", "0.5", "1.5", "1", T0 + H, "0", 1, "0", "0", "0"],        # not on the hour
    [T0, "1", "2", "0.5", "1.5", "1", T0 + 2 * H - 1, "0", 1, "0", "0", "0"],    # not 1h
    [T0, "1", "1.2", "1.1", "1.15", "1", T0 + H - 1, "0", 1, "0", "0", "0"],     # low above open
    [T0, "0", "2", "0", "1.5", "1", T0 + H - 1, "0", 1, "0", "0", "0"],          # zero price
    [T0, "x", "2", "0.5", "1.5", "1", T0 + H - 1, "0", 1, "0", "0", "0"]])
def test_r02_bad_kline_rows_refused(row):
    with pytest.raises(P.PublicApiError):
        P.parse_kline(row)


def test_r02_filters_from_exchange_info():
    f = client(FakeSession()).filters(["BTCUSDT", "SOLUSDT"])
    assert (f["BTCUSDT"].step, f["BTCUSDT"].min_qty, f["BTCUSDT"].min_notional) == (1e-05, 1e-05, 5.0)
    assert f["SOLUSDT"].step == 0.001
    with pytest.raises(P.PublicApiError, match="not TRADING"):
        client(FakeSession(info=exchange_info("BREAK"))).filters(["BTCUSDT"])
    with pytest.raises(P.PublicApiError):
        client(FakeSession()).filters(["XRPUSDT"])


# ---- R3: store schema 2 ------------------------------------------------------------------------------------------
V1_SIGNALS = """CREATE TABLE signal_snapshots (id INTEGER PRIMARY KEY AUTOINCREMENT, eval_ts_utc TEXT NOT NULL, strategy_id TEXT NOT NULL,
 symbol TEXT NOT NULL, close_price REAL NOT NULL, sma_filter REAL, momentum_score REAL, realized_vol_ann REAL, atr_14d REAL, rank INTEGER,
 eligible INTEGER NOT NULL CHECK (eligible IN (0, 1)), target_weight REAL, queued_action TEXT, UNIQUE (strategy_id, symbol, eval_ts_utc));"""


def test_r03_version1_file_upgrades_in_place(tmp_path):
    p = str(tmp_path / "v1.db")
    c = sqlite3.connect(p)
    c.executescript(V1_SIGNALS)
    c.execute("INSERT INTO signal_snapshots (eval_ts_utc, strategy_id, symbol, close_price, eligible) VALUES ('2027-01-01T23:00:00Z', 'x', 'BTCUSDT', 1.0, 1)")
    c.execute("PRAGMA user_version = 1")
    c.commit()
    c.close()
    with TrendStore(p) as s:
        assert s.conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION == 2
        assert "klines_1h" in s.tables() and "paper_state" in s.tables()
        g = s.signals("x")
        assert len(g) == 1 and g[0]["channel_high"] is None
        s.record_signal("2027-01-01T23:00:00Z", "x", "BTCUSDT", 2.0, True, channel_high=1.5, channel_low=0.5, efficiency_ratio=0.4)
        g = s.signals("x")[0]
        assert (g["close_price"], g["channel_high"], g["channel_low"], g["efficiency_ratio"]) == (2.0, 1.5, 0.5, 0.4)


def test_r03_klines_idempotent_and_paper_state_round_trip(tmp_path):
    with TrendStore(str(tmp_path / "k.db")) as s:
        ks = client(FakeSession(now_ms=T0 + 5 * H)).closed_klines("BTCUSDT", T0, now_ms=T0 + 5 * H)
        assert s.upsert_klines("BTCUSDT", ks) == 5 and s.upsert_klines("BTCUSDT", ks) == 0
        assert s.last_kline_ms("BTCUSDT") == T0 + 4 * H and s.last_kline_ms("ETHUSDT") is None
        assert s.klines("BTCUSDT")[0] == (T0, ks[0].open, ks[0].high, ks[0].low, ks[0].close, 10.0)
        assert s.last_close("BTCUSDT", T0 + H) == ks[1].close
        with pytest.raises(ValueError, match="lacks"):
            s.save_paper_state("a", profile="r10")
        f = dict(profile="r10", mode="PAPER", config_hash="h", config_json="{}", capital_usdt=1.0, symbols_json="[]", filters_json="{}",
                 warmup_start_utc=pd.Timestamp("2027-01-01"), start_ts_utc="2027-01-02T00:00:00Z", last_ts_utc="2027-01-01T23:00:00Z",
                 state_json="{}")
        s.save_paper_state("a", **f)
        s.save_paper_state("a", last_ts_utc=pd.Timestamp("2027-01-02 01:00"), n_bars=2)
        st = s.load_paper_state("a")
        assert (st["last_ts_utc"], st["n_bars"], st["warmup_start_utc"], st["mode"]) == ("2027-01-02T01:00:00Z", 2, "2027-01-01T00:00:00Z", "PAPER")
        with pytest.raises(sqlite3.IntegrityError):
            s.save_paper_state("b", **{**f, "mode": "LIVE"})
        assert s.paper_profiles() == ["a"]


def test_r03_transaction_rolls_back_every_write(tmp_path):
    with TrendStore(str(tmp_path / "t.db")) as s:
        with pytest.raises(RuntimeError):
            with s.transaction():
                pid = s.open_position("x", "BTCUSDT", "2027-01-01T00:00:00Z", 100.0, 1.0, 100.0, 1.0, 1.0, 90.0, 0.1)
                s.upsert_order("x-1", "2027-01-01T00:00:00Z", "BTCUSDT", "BUY", "MARKET", 1.0, "FILLED", "PAPER", position_id=pid)
                with s.transaction():                              # nested: joins, does not commit
                    s.record_vault_snapshot("2027-01-01T00:00:00Z", "x", 1.0, 0.0, 1.0, 1.0, 1.0)
                raise RuntimeError("crash")
        assert s.open_positions("x") == [] and s.get_order("x-1") is None and s.latest_vault("x") is None
        with s.transaction():
            s.record_vault_snapshot("2027-01-01T00:00:00Z", "x", 1.0, 0.0, 1.0, 1.0, 1.0)
        assert s.latest_vault("x")["c_op_usdt"] == 1.0


# ---- R4: paper runner --------------------------------------------------------------------------------------------
NOW_INIT = T0 + 131 * D + 5 * H + 30 * 60_000                    # day 131, 05:30 UTC
CRASH = T0 + 150 * D                                              # day 150, 00:00 UTC


def run(path, market, nows, names=("r10", "r20"), init=True, init_names=None):
    with TrendStore(path) as s:
        sess = FakeSession(market, NOW_INIT)
        if init:
            TP.cmd_init(s, client(sess), list(init_names or names), now_ms=NOW_INIT)
        out = []
        for n in nows:
            sess.now = n
            out.append(TP.cmd_step(s, client(sess), list(names), now_ms=n))
        return out


def dump(path, sid=None):
    c = sqlite3.connect(path)
    w = "" if sid is None else f" WHERE strategy_id = '{sid}'"
    res = {}
    for t, cols in (("positions", "*"), ("orders_log", "*"), ("signal_snapshots", "*"), ("vault_snapshots", "*"),
                    ("paper_state", "strategy_id, profile, mode, config_hash, config_json, capital_usdt, symbols_json, filters_json,"
                                    " warmup_start_utc, start_ts_utc, last_ts_utc, n_bars, state_json")):
        ww = w
        if t == "orders_log" and sid:
            ww = f" WHERE client_order_id LIKE '{sid}-%'"
        rows = c.execute(f"SELECT {cols} FROM {t}{ww}").fetchall()
        if sid:                                                   # ids depend on interleaving with the other profile
            rows = [r[1:] if t in ("positions", "signal_snapshots", "vault_snapshots") else r for r in rows]
            if t == "orders_log":
                rows = [r[:2] + r[3:] for r in rows]
        res[t] = sorted(rows, key=repr)
    c.close()
    return res


def test_r04_init_loads_warmup_and_opens_nothing(tmp_path):
    p = str(tmp_path / "p.db")
    with TrendStore(p) as s:
        out = TP.cmd_init(s, client(FakeSession(Market(), NOW_INIT)), ["r10", "r20"], now_ms=NOW_INIT)
        assert out == {"trend_v1_r10": "created", "trend_v1_r20": "created"}
        for sym in SCALE:
            assert s.last_kline_ms(sym) == T0 + 131 * D + 4 * H and s.klines(sym)[0][0] == T0 + D   # open 05:00 hour excluded
        for sid in ("trend_v1_r10", "trend_v1_r20"):
            st = s.load_paper_state(sid)
            assert (st["last_ts_utc"], st["start_ts_utc"], st["n_bars"]) == ("2027-05-12T04:00:00Z", "2027-05-12T05:00:00Z", 0)
            assert st["warmup_start_utc"] == "2027-01-02T00:00:00Z" and st["mode"] == "PAPER" and st["capital_usdt"] == 40_000.0
            assert s.open_positions(sid) == [] and s.signals(sid) == []
            v = s.latest_vault(sid)
            assert (v["c_op_usdt"], v["w_cf_usdt"], v["e_op_usdt"], v["i_op_ratio"]) == (40_000.0, 0.0, 40_000.0, 1.0)
        assert s.conn.execute("SELECT COUNT(*) FROM orders_log").fetchone()[0] == 0
        assert TP.cmd_init(s, client(FakeSession(Market(), NOW_INIT)), ["r10"], now_ms=NOW_INIT) == {"trend_v1_r10": "exists"}
        s.save_paper_state("trend_v1_r20", config_hash="other")
        with pytest.raises(TP.PaperError, match="another config"):
            TP.cmd_init(s, client(FakeSession(Market(), NOW_INIT)), ["r20"], now_ms=NOW_INIT)
    with TrendStore(str(tmp_path / "q.db")) as s:
        with pytest.raises(TP.PaperError, match=">= 130"):
            TP.cmd_init(s, client(FakeSession(Market(), NOW_INIT)), ["r10"], warmup_days=129, now_ms=NOW_INIT)
        with pytest.raises(TP.PaperError, match="complete UTC days"):          # history shorter than the warm-up
            TP.cmd_init(s, client(FakeSession(Market(), T0 + 100 * D)), ["r10"], now_ms=T0 + 100 * D)


def test_r04_step_is_idempotent_and_needs_init(tmp_path):
    p = str(tmp_path / "p.db")
    now = T0 + 133 * D + 2 * H + 60_000
    out = run(p, Market(), [now, now, now + 30 * 60_000])
    assert out[0] == {"trend_v1_r10": 45, "trend_v1_r20": 45} and out[1] == out[2] == {"trend_v1_r10": 0, "trend_v1_r20": 0}
    first = dump(p)
    run(p, Market(), [now], init=False)
    assert dump(p) == first
    with TrendStore(str(tmp_path / "empty.db")) as s, pytest.raises(TP.PaperError, match="not initialized"):
        TP.cmd_step(s, client(FakeSession()), ["r10"], now_ms=now)


def test_r04_entries_gap_exit_sweep_and_base_coin_fee(tmp_path):
    p = str(tmp_path / "p.db")
    run(p, Market(CRASH, "gap"), [T0 + 132 * D + 2 * H, CRASH + 3 * H])
    with TrendStore(p) as s:
        for sid, risk, wmax in (("trend_v1_r10", 0.01, 0.25), ("trend_v1_r20", 0.02, 0.35)):
            pos = [s.get_position(i) for i in range(1, 100) if s.get_position(i) and s.get_position(i)["strategy_id"] == sid]
            assert [x["symbol"] for x in pos] == list(SCALE) and all(x["status"] == "CLOSED" for x in pos)
            assert all(x["entry_ts_utc"] == "2027-05-13T00:00:00Z" for x in pos)            # queued at 23:00, filled at 00:00
            assert all(x["exit_reason"] == "gap_stop" and x["exit_ts_utc"] == "2027-05-31T00:00:00Z" for x in pos)
            btc = pos[0]
            assert btc["r_unit_usdt"] == pytest.approx(risk * 40_000.0)                     # first entry: E_op = C_0
            for x in pos:
                step = float(STEP[x["symbol"]])
                assert x["net_qty_coin"] == pytest.approx(x["gross_qty_coin"] * (1 - 0.0010), rel=1e-15)
                assert x["entry_cost_usdt"] == pytest.approx(x["gross_qty_coin"] * x["entry_price"], rel=1e-15)
                assert x["entry_cost_usdt"] <= wmax * 40_000.0 * (1 + 1e-12)
                assert abs(x["gross_qty_coin"] / step - round(x["gross_qty_coin"] / step)) < 1e-6
                b = s.get_order(f"{sid}-{x['symbol']}-2027051300-B")
                sl = s.get_order(f"{sid}-{x['symbol']}-2027053100-S")
                assert (b["side"], b["status"], b["mode"], b["fee_asset"]) == ("BUY", "FILLED", "PAPER", x["symbol"][:-4])
                assert b["filled_qty"] == x["gross_qty_coin"] and b["fee_paid"] == pytest.approx(x["gross_qty_coin"] * 0.001)
                assert sl["req_qty"] <= x["net_qty_coin"] + 1e-12 and x["net_qty_coin"] - sl["req_qty"] < step    # floored to stepSize
                assert abs(sl["req_qty"] / step - round(sl["req_qty"] / step)) < 1e-6
                assert sl["fee_asset"] == "USDT" and x["net_proceeds_usdt"] == pytest.approx(sl["req_qty"] * x["exit_price"] * 0.999)
                assert x["pi_net_usdt"] == pytest.approx(x["net_proceeds_usdt"] - x["entry_cost_usdt"])
                assert x["r_multiple"] >= 3.0 and x["swept_w_cf_usdt"] == pytest.approx(0.5 * x["pi_net_usdt"])   # +3R sweep
            v = s.latest_vault(sid)
            assert v["w_cf_usdt"] == pytest.approx(sum(x["swept_w_cf_usdt"] for x in pos)) and v["w_cf_usdt"] > 0
            assert v["c_op_usdt"] + v["w_cf_usdt"] == pytest.approx(40_000.0 + sum(x["pi_net_usdt"] for x in pos))
            assert s.latest_hwm(sid) == v["w_cf_usdt"] and v["e_op_usdt"] == v["c_op_usdt"]
            state = json.loads(s.load_paper_state(sid)["state_json"])
            for sym in SCALE:
                assert 0 <= state["positions"][sym]["dust"] < float(STEP[sym])
            sig = s.signals(sid, "BTCUSDT")[0]
            assert sig["eval_ts_utc"] == "2027-05-12T23:00:00Z" and sig["queued_action"] == "BUY_NEXT_00UTC" and sig["eligible"] == 1
            assert sig["close_price"] > sig["channel_high"] and sig["close_price"] > sig["sma_filter"] and sig["efficiency_ratio"] > 0.3
        r10 = s.get_order("trend_v1_r10-BTCUSDT-2027051300-B")["filled_qty"]
        r20 = s.get_order("trend_v1_r20-BTCUSDT-2027051300-B")["filled_qty"]
        assert r20 > r10


def test_r04_intrabar_stop_on_a_slide(tmp_path):
    p = str(tmp_path / "p.db")
    run(p, Market(CRASH, "slide"), [T0 + 132 * D + 2 * H, CRASH + 3 * D], names=("r10",))
    with TrendStore(p) as s:
        pos = [s.get_position(i) for i in range(1, 5)]
        assert all(x["exit_reason"] == "intrabar_stop" for x in pos)
        assert all(x["exit_price"] == pytest.approx(x["stop_price"] * (1 - 0.0002)) for x in pos)
        assert all(x["peak_price"] > x["entry_price"] for x in pos)


def test_r04_crash_and_restarts_match_one_uninterrupted_run(tmp_path, monkeypatch):
    m = Market(CRASH, "gap")
    end = CRASH + 5 * H
    a = str(tmp_path / "a.db")
    run(a, m, [end])
    b = str(tmp_path / "b.db")
    run(b, m, [T0 + 132 * D + 30 * 60_000])
    calls = {"n": 0}
    orig = TP.PaperEngine.process

    def boom(self, t, bars, daily=None):
        calls["n"] += 1
        if calls["n"] == 30:
            orig(self, t, bars, daily)                         # writes happen, then the process dies mid-hour
            raise RuntimeError("power cut")
        return orig(self, t, bars, daily)

    monkeypatch.setattr(TP.PaperEngine, "process", boom)
    with pytest.raises(RuntimeError, match="power cut"):
        run(b, m, [T0 + 140 * D + 7 * H], init=False)
    monkeypatch.setattr(TP.PaperEngine, "process", orig)
    with TrendStore(b) as s:                                  # the crashed hour rolled back as a whole
        st = s.load_paper_state("trend_v1_r10")
        assert st["n_bars"] == 19 + 29 and s.latest_vault("trend_v1_r10")["ts_utc"] == st["last_ts_utc"]
    for n in (T0 + 140 * D + 7 * H, T0 + 140 * D + 7 * H, CRASH - 1, CRASH + 2 * H, end):
        run(b, m, [n], init=False)                            # a fresh process (store reopened) for every step
    for sid in ("trend_v1_r10", "trend_v1_r20"):              # row ids differ only by how the two profiles interleave
        assert dump(a, sid) == dump(b, sid)
        assert dump(a, sid)["positions"] and dump(a, sid)["orders_log"]


def test_r04_profiles_are_isolated(tmp_path):
    m = Market(CRASH, "gap")
    end = CRASH + 2 * H
    both = str(tmp_path / "both.db")
    run(both, m, [T0 + 135 * D], names=("r10",), init_names=("r10", "r20"))
    with TrendStore(both) as s:
        assert s.load_paper_state("trend_v1_r20")["n_bars"] == 0 and s.open_positions("trend_v1_r20") == []
        assert len(s.open_positions("trend_v1_r10")) == 4
    run(both, m, [end], names=("r20",), init=False)
    run(both, m, [end], names=("r10",), init=False)
    only = {}
    for name in ("r10", "r20"):
        only[name] = str(tmp_path / f"{name}.db")
        run(only[name], m, [end], names=(name,))
    for name in ("r10", "r20"):
        sid = TP.PROFILES[name][0]
        assert dump(both, sid) == dump(only[name], sid)
    a, b = dump(both, "trend_v1_r10"), dump(both, "trend_v1_r20")
    assert a["positions"] != b["positions"] and len(a["positions"]) == len(b["positions"]) == 4


def test_r04_status_dashboard(tmp_path):
    p = str(tmp_path / "p.db")
    run(p, Market(), [T0 + 133 * D + 30 * 60_000])
    with TrendStore(p) as s:
        txt = TP.cmd_status(s, ["r10", "r20"])
        for needle in ("trend_v1_r10", "trend_v1_r20", "C_op", "W_cf", "E_op", "E_total", "I_op", "high-water mark", "net_qty_coin",
                       "entry_price", "peak_price", "stop_price", "unreal_R", "BTCUSDT", "H_20d_prev", "SMA_120d", "ER_14d"):
            assert needle in txt, needle
        assert "  none" not in txt and txt.count("BTCUSDT") == 2      # BTC long in both profiles
    with TrendStore(str(tmp_path / "e.db")) as s:
        assert "no paper profile" in TP.cmd_status(s, ["r10"])


def test_r04_conservation_failure_rolls_back_and_stops(tmp_path, monkeypatch):
    p = str(tmp_path / "p.db")
    run(p, Market(), [])
    orig = TP.PaperEngine.check

    def bad(self, t, w):
        self.led.c_op += 1.0                                  # a lost dollar
        orig(self, t, w)

    monkeypatch.setattr(TP.PaperEngine, "check", bad)
    with pytest.raises(TP.PaperError, match="book gap"):
        run(p, Market(), [T0 + 132 * D], init=False)
    with TrendStore(p) as s:
        assert s.load_paper_state("trend_v1_r10")["n_bars"] == 0


def test_r04_cli_status_offline(tmp_path, capsys):
    p = str(tmp_path / "p.db")
    run(p, Market(), [T0 + 132 * D + 2 * H])
    assert TP.main(["status", "--db", p, "--profile", "r20"]) == 0
    out = capsys.readouterr().out
    assert "trend_v1_r20" in out and "trend_v1_r10" not in out
    assert TP.main(["status", "--db", str(tmp_path / "missing.db")]) == 1


# ---- R6: e-mail report -------------------------------------------------------------------------------------------
def test_r06_report_summary_after_trades(tmp_path):
    p = str(tmp_path / "p.db")
    run(p, Market(CRASH, "gap"), [T0 + 132 * D + 2 * H, CRASH + 3 * H])
    with TrendStore(p) as s:
        subject, html_text = TP.cmd_report(s, ["r10", "r20"], run_url="https://example.test/run?a=1&b=<2>")
        sm = TP.profile_summary(s, "trend_v1_r10")
        closed = [x for x in s.positions("trend_v1_r10") if x["status"] == "CLOSED"]
    assert subject.startswith("trend_v1 paper 2027-05-31 | r10 ") and " | r20 " in subject and subject.count("0 open") == 2
    assert f"({sm['pnl_pct'] * 100:+.2f}%)" in subject
    assert sm["n_closed"] == 4 and sm["n_wins"] == 4 and sm["realized"] == pytest.approx(sum(x["pi_net_usdt"] for x in closed))
    assert sm["pnl"] == pytest.approx(sm["realized"]) and 0 < sm["mdd"] < 1 and sm["open"] == []
    assert [a[1] for a in sm["activity"]] == ["SELL"] * 4 and all("gap_stop" in a[3] and "swept to W_cf" in a[3] for a in sm["activity"])
    for needle in ("Summary", "Accounts", "Last 24 hours", "Open positions", "No open positions.", "Entry signals",
                   "Run health and graduation progress", "/ 90", "4 / 8", "Max drawdown", "W_cf", "gap_stop"):
        assert needle in html_text, needle
    assert "&amp;b=&lt;2&gt;" in html_text and "<2>" not in html_text                       # escaped
    assert "<style" not in html_text and "style=" in html_text                               # inline styles only


def test_r06_report_open_positions_and_fresh_profile(tmp_path):
    p = str(tmp_path / "p.db")
    run(p, Market(), [])
    with TrendStore(p) as s:
        subject, html_text = TP.cmd_report(s, ["r10", "r20"])
    assert "No daily evaluation yet" in html_text and "No trades in the last 24 hours." in html_text
    assert "40,000 USDT (+0.00%), 0 open" in subject
    run(p, Market(), [T0 + 132 * D + 2 * H], init=False)                  # entries at day 132 00:00, last bar 01:00
    with TrendStore(p) as s:
        subject, html_text = TP.cmd_report(s, ["r20"])
        sm = TP.profile_summary(s, "trend_v1_r20")
    assert "trend_v1_r10" not in html_text and "4 open" in subject and "r20 (buys at next 00:00 UTC)" in html_text
    assert len(sm["open"]) == 4 and all(o["to_stop"] < 0 and o["unreal_usdt"] is not None for o in sm["open"])
    assert [a[1] for a in sm["activity"]] == ["BUY"] * 4 and "Unrealized R" in html_text
    run(p, Market(), [T0 + 133 * D + 2 * H], init=False)                  # 25 h after the entries: outside the window
    with TrendStore(p) as s:
        html_text = TP.cmd_report(s, ["r20"])[1]
        assert TP.profile_summary(s, "trend_v1_r20")["activity"] == []
    assert "<td style=\"padding:4px 10px;border-bottom:1px solid #e0e0e0;text-align:right;\">r20</td>" in html_text
    assert "No trades in the last 24 hours." in html_text
    with TrendStore(str(tmp_path / "e.db")) as s:
        assert TP.cmd_report(s, ["r10"])[0] == "trend_v1 paper: no profile initialized"


def test_r06_cli_report_writes_files(tmp_path, capsys):
    p = str(tmp_path / "p.db")
    run(p, Market(), [])
    out_html, out_subj = tmp_path / "r.html", tmp_path / "s.txt"
    assert TP.main(["report", "--db", p, "--html", str(out_html), "--subject-file", str(out_subj)]) == 0
    assert out_subj.read_text().startswith("trend_v1 paper ") and out_html.read_text().startswith("<div")
    assert TP.main(["report", "--db", str(tmp_path / "missing.db"), "--html", str(out_html), "--subject-file", str(out_subj)]) == 1


def test_r06_report_window_since_previous_report(tmp_path):
    p = str(tmp_path / "p.db")
    run(p, Market(), [T0 + 131 * D + 22 * H + 60_000])                   # previous report: last bar 21:00, before the entries
    with TrendStore(p) as s:
        last = s.load_paper_state("trend_v1_r10")["last_ts_utc"]
    run(p, Market(), [T0 + 134 * D + 6 * H], init=False)                 # entries at day 132 00:00 are > 24 h before the last bar
    with TrendStore(p) as s:
        assert TP.profile_summary(s, "trend_v1_r10")["activity"] == []
        assert len(TP.profile_summary(s, "trend_v1_r10", since=last)["activity"]) == 4
        subj, h = TP.cmd_report(s, ["r10"], since=last)
        assert "Since the previous report" in h and "No trades since" not in h and "since the previous report" in h
        assert "Last 24 hours" not in h and "Last 24 hours" in TP.cmd_report(s, ["r10"])[1]
    out = tmp_path / "ts.txt"
    assert TP.main(["report", "--db", p, "--html", str(tmp_path / "r.html"), "--subject-file", str(tmp_path / "s.txt"),
                    "--since", last, "--last-ts-file", str(out)]) == 0
    assert out.read_text().strip() == "2027-05-15T05:00:00Z"
