"""Pyramid grid R8 – session: S0 base build, S4 upper/lower resets, sub-grid on the wallet, merge, and the backtest loop.

Phases of the main grid: S0 (building base coin), GRID (S1/S2/S3 of R7), FROZEN (lower reset: main grid idle,
sub-grid on wallet money trades). The ledger identity covers main + sub-grid together.
"""
from typing import Optional

import numpy as np
import pandas as pd

from .config import PyramidConfig
from .engine import BacktestPyramidIO, PyramidGridEngine
from .fills import Fill, make_fill
from .grid_math import floor_to
from .hedge import FuturesHedge
from .indicators import compute_indicators, vwap
from .state_machine import S1, S2, S3, base_ok, exhaustion_ok, next_state

S0, GRID, FROZEN, EXITED = "S0", "GRID", "FROZEN", "EXITED"
IND_KEYS = ("adx", "adx_prev", "adx_prev2", "plus_di", "minus_di", "d_atr", "atr_4h", "atr_4h_mean50", "atr_1h", "natr_w")


class PyramidSession:
    def __init__(self, cfg: PyramidConfig, symbol: str, io=None):
        self.cfg, self.symbol = cfg, symbol
        self.io = io or BacktestPyramidIO(cfg.adverse_path, cfg.cost_mult, cfg.delta)
        reserve = cfg.capital * cfg.margin_reserve if cfg.below_d == "hedge" else 0.0
        self.main = PyramidGridEngine(cfg, symbol, cash=cfg.capital - reserve)
        self.sub: Optional[PyramidGridEngine] = None
        self.hedge: Optional[FuturesHedge] = None
        if cfg.below_d == "hedge":
            m = self.main
            self.hedge = FuturesHedge(reserve, cfg.hedge_leverage, cfg.hedge_share, cfg.fut_taker_fee, cfg.maint_margin,
                                      cfg.s_spread[symbol], cfg.cost_mult, m.step, m.min_notional)
        elif cfg.below_d != "subgrid":
            raise ValueError(f"unknown below_d {cfg.below_d!r}")
        self.capital = cfg.capital
        self._perp_close = float("nan")
        self.phase = S0
        self.pending: Optional[tuple] = None        # (limit price, qty) posted at the last close
        self.s0_bars = 0
        self.frozen_d = self.frozen_m = 0.0
        self.await_base = False                       # hedge mode: new base found, waiting for -2.2 <= D_ATR <= 0
        self.hedge_new_base = self.hedge_reclaim = self.hedge_skipped_di = 0
        self.hours = {S0: 0, GRID: 0, FROZEN: 0, EXITED: 0, "SUB": 0}
        self.trend_exits = 0
        self.upper_resets = self.lower_resets = self.returns = 0
        self.s0_timeouts = self.s0_done = self.base_fills = 0
        self.sub_created = self.sub_too_small = 0
        self.sub_realized_total = 0.0
        self.phase_events: list = []
        self.t = 0
        self.sales_log: list = []                    # (bar index, realized) of every sale, main and sub
        self._ptr: dict = {}
        self.base_fee_cost = self.base_slip_cost = 0.0
        self._sub_fees_done = self._sub_slip_done = 0.0   # fees and slippage of closed sub-grids
        self.events: list = []                       # lock state changes of the main grid

    # ---- ledger ------------------------------------------------------------------------------------
    def engines(self):
        return [self.main] + ([self.sub] if self.sub else [])

    def equity(self, close: float) -> float:
        return sum(e.equity(close) for e in self.engines()) + (self.hedge.equity() if self.hedge else 0.0)

    def cashflow_gap(self, close: float) -> float:
        es = self.engines()
        coin = sum(e.coin for e in es)
        spot = sum(e.equity(close) for e in es)
        gap = spot - self.main.capital - (sum(e.realized for e in es) + coin * close - sum(e.remaining_cost for e in es))
        return gap + (self.hedge.ledger_gap() if self.hedge else 0.0)

    # ---- inside a bar ------------------------------------------------------------------------------
    def run_bar(self, o: float, h: float, l: float, c: float) -> list:
        fills: list = []
        if self.phase == S0:
            self.hours[S0] += 1
            self.s0_bars += 1
            fills += self._s0_fill(l)
        elif self.phase == GRID:
            self.hours[GRID] += 1
            self.main.hours[self.main.state] += 1
            fills += self.io.run_bar(self.main, o, h, l, c)
        elif self.phase == EXITED:
            self.hours[EXITED] += 1
        else:
            self.hours[FROZEN] += 1
            if self.sub is not None:
                self.hours["SUB"] += 1
                fills += self.io.run_bar(self.sub, o, h, l, c)
        self._collect_sales()
        return fills

    def _collect_sales(self) -> None:
        for e in self.engines():
            i = self._ptr.get(id(e), 0)
            for r in e.sales[i:]:
                self.sales_log.append((self.t, r))
            self._ptr[id(e)] = len(e.sales)
        if self.hedge is not None:
            i = self._ptr.get("hedge", 0)
            for r in self.hedge.trades[i:]:
                self.sales_log.append((self.t, r))
            self._ptr["hedge"] = len(self.hedge.trades)

    def fees_total(self) -> float:
        return self.base_fee_cost + sum(e.fees for e in self.engines()) + self._sub_fees_done

    def slippage_total(self) -> float:
        return self.base_slip_cost + sum(e.bulk_slip_cost for e in self.engines()) + self._sub_slip_done

    def _s0_fill(self, low: float) -> list:
        if self.pending is None:
            return []
        price, qty = self.pending
        self.pending = None
        if low > price * (1 - self.cfg.delta):
            return []
        cm = self.cfg.cost_mult
        fill_price = price * (1 + self.cfg.s_spread[self.symbol] * cm)
        f = make_fill("buy", "maker", fill_price, qty, cm)
        m = self.main
        m.cash += f.cash_delta
        m.base_coin += f.coin_delta
        m.base_cost += -f.cash_delta
        self.base_fills += 1
        self.base_fee_cost += f.fee * f.price
        self.base_slip_cost += (fill_price - price) * qty
        return [Fill("buy", "base", f.price, f.qty, f.coin_delta, f.cash_delta, f.fee)]

    # ---- at a bar close ----------------------------------------------------------------------------
    def close_bar(self, t: int, c: float, row: dict, p_mid: float) -> None:
        for e in self.engines():
            e.set_context(row["atr_1h"], c, row["volume"])
        if self.phase == S0:
            self._s0_close(t, c, row, p_mid)
        elif self.phase == GRID:
            self._grid_close(t, c, row, p_mid)
        elif self.phase == EXITED:
            self._exited_close(t, c, row, p_mid)
        else:
            self._frozen_close(t, c, row, p_mid)

    def _target_gap(self, c: float) -> float:
        m = self.main
        total = m.cash + m.coin * c                   # the wallet is excluded: it is never reinvested
        return self.cfg.x * total - m.coin * c, total

    def _begin_grid(self, t: int, c: float, row: dict, p_mid: float) -> None:
        self.main.recenter(c, p_mid, row["natr_w"], row["atr_4h"])
        self.phase = GRID
        self.phase_events.append((t, "GRID"))

    def start(self, t: int, c: float, row: dict, p_mid: float) -> None:
        """First bar with complete indicators."""
        if self.cfg.x <= 0:
            self._begin_grid(t, c, row, p_mid)
        else:
            self.phase = S0
            self.s0_bars = 0
            self.phase_events.append((t, "S0"))
            self._s0_close(t, c, row, p_mid)

    def _s0_close(self, t: int, c: float, row: dict, p_mid: float) -> None:
        gap, total = self._target_gap(c)
        if gap <= 0:
            self.s0_done += 1
            return self._begin_grid(t, c, row, p_mid)
        if self.s0_bars >= self.cfg.s0_timeout_bars:
            self.s0_timeouts += 1
            return self._begin_grid(t, c, row, p_mid)
        if base_ok(row, self.cfg):
            m = self.main
            value = min(self.cfg.base_tranche * self.cfg.x * total, gap)
            qty = floor_to(min(value / c, m.cash / c), m.step)
            if qty * c >= m.min_notional:
                self.pending = (c, qty)

    def _grid_close(self, t: int, c: float, row: dict, p_mid: float) -> None:
        m, cfg = self.main, self.cfg
        pl = m.plan
        if cfg.resets_enabled:
            if pl.top > m.p0 and c >= pl.top:
                return self._upper_reset(t, c, row, p_mid)
            if c <= pl.bottom:
                return self._lower_reset(t, c, row, p_mid)
        if cfg.locks_enabled:
            self._track_lock(m, t, row, log=True)
            if cfg.trend_exit != "off" and self._exit_signal(row):
                self._trend_exit(t, c)

    def _exit_signal(self, row: dict) -> bool:
        """Trend-exit trigger at a close: the buy lock, a faster ADX condition, or a break below the weekly VWAP."""
        cfg = self.cfg
        if cfg.exit_trigger == "lock":
            return self.main.state == S2
        if cfg.exit_trigger == "adx_fast":
            return bool(row["adx"] >= cfg.adx_fast and row["adx"] > row["adx_prev"] and row["minus_di"] > row["plus_di"])
        if cfg.exit_trigger == "vwap":
            return bool(row["d_atr"] < -cfg.vwap_exit)
        raise ValueError(f"unknown exit_trigger {cfg.exit_trigger!r}")

    def _trend_exit(self, t: int, c: float) -> None:
        """Experiment: at a buy lock sell the grid lots (and the base for scope "all") at the close; stay flat until the lock ends."""
        m = self.main
        m.dropped_queued += len(m.queue_buy) + len(m.queue_sell)
        m.queue_buy.clear()
        m.queue_sell.clear()
        if m.liquidate(c, self.cfg.trend_exit == "all") > 0 or not m.stack:
            self.trend_exits += 1
            self.phase, self.pending = EXITED, None
            self.phase_events.append((t, "EXIT"))
            self._collect_sales()

    def _exited_close(self, t: int, c: float, row: dict, p_mid: float) -> None:
        self._track_lock(self.main, t, row, log=True)
        if self.main.state != S2 and not self._exit_signal(row):   # buy lock and trigger over: re-enter (S0 first if the base is below target)
            self._recenter_main(t, c, row, p_mid, "REENTRY")

    def _track_lock(self, e: PyramidGridEngine, t: int, row: dict, log: bool) -> None:
        new = next_state(e.state, row, self.cfg)
        if new != e.state:
            if log:
                self.events.append((t, e.state, new))
            e.set_state(new, t)

    def _upper_reset(self, t: int, c: float, row: dict, p_mid: float) -> None:
        self.upper_resets += 1
        self._recenter_main(t, c, row, p_mid, "UPPER")

    def _recenter_main(self, t: int, c: float, row: dict, p_mid: float, why: str) -> None:
        m = self.main
        self.phase_events.append((t, why))
        m.recenter(c, p_mid, row["natr_w"], row["atr_4h"])
        gap, _ = self._target_gap(c)
        if self.cfg.x > 0 and gap > 0:
            self.phase, self.s0_bars, self.pending = S0, 0, None
            self.phase_events.append((t, "S0"))
        else:
            self.phase = GRID

    def _lower_reset(self, t: int, c: float, row: dict, p_mid: float) -> None:
        m = self.main
        self.lower_resets += 1
        self.phase = FROZEN
        self.frozen_d, self.frozen_m = m.plan.bottom, m.m
        self.phase_events.append((t, "LOWER"))
        if self.hedge is not None:                     # hedge only: no sub-grid, the wallet stays locked in USDT
            self.await_base = False
            self._maybe_open_hedge(c, row)
            return
        if m.wallet >= m.min_notional:
            sub = PyramidGridEngine(self.cfg, self.symbol, cash=m.wallet)
            sub.set_context(*(m.ctx or (row["atr_1h"], c, row["volume"])))
            sub.start_grid(c, c, row["natr_w"], row["atr_4h"])   # own range centered on the close (the VWAP lies above D)
            if sub.q_buy:
                m.wallet = 0.0
                self.sub = sub
                self.sub_created += 1
                return
        self.sub_too_small += 1

    def _maybe_open_hedge(self, c: float, row: dict) -> None:
        """Open the 50% perp short only while close <= D and -DI_4h > +DI_4h (bearish pressure, not a wick)."""
        h = self.hedge
        if not self.cfg.hedge_enabled:
            return
        if h.is_open or h.pending or self.await_base or c > self.frozen_d:
            return
        if not row["minus_di"] > row["plus_di"]:
            self.hedge_skipped_di += 1
            return
        ref = self._perp_close if self._perp_close == self._perp_close else c
        h.request_open(self.main.coin, ref)

    def _hedge_frozen_close(self, t: int, c: float, row: dict, p_mid: float) -> None:
        """Hedge mode below D. (ii) reclaim: close >= D (1 + M) -> close the short, resume the grid (recenter).
        (i) new base: close <= D (1 - M) and trend exhaustion -> close the short and reset the grid at the new VWAP when
        -2.2 <= D_ATR <= 0, else stay flat (no hedge, no grid) until D_ATR enters [-2.2, 0]."""
        h, d, m = self.hedge, self.frozen_d, self.frozen_m
        if self.cfg.locks_enabled:
            self._track_lock(self.main, t, row, log=False)
        in_zone = self.cfg.entry_zone_min <= row["d_atr"] <= 0
        if c >= d * (1 + m):
            if h.is_open or h.pending:
                self.hedge_reclaim += 1
                h.request_close("reclaim")
            self.await_base = False
            return self._return(t, c, row, p_mid)
        if self.await_base:
            if in_zone:
                self.await_base = False
                self._return(t, c, row, p_mid, why="NEW_BASE")
            return
        if c <= d * (1 - m) and exhaustion_ok(row, self.cfg):
            if h.is_open or h.pending:
                self.hedge_new_base += 1
            h.request_close("new_base")
            if in_zone:
                return self._return(t, c, row, p_mid, why="NEW_BASE")
            self.await_base = True
            return
        self._maybe_open_hedge(c, row)

    def _frozen_close(self, t: int, c: float, row: dict, p_mid: float) -> None:
        if self.hedge is not None:
            return self._hedge_frozen_close(t, c, row, p_mid)
        if self.sub is not None and self.cfg.locks_enabled:
            self._track_lock(self.sub, t, row, log=False)
        if self.cfg.locks_enabled:
            self._track_lock(self.main, t, row, log=False)       # locks stay tracked while frozen
        if c >= self.frozen_d * (1 + self.frozen_m):
            self._return(t, c, row, p_mid)

    def _return(self, t: int, c: float, row: dict, p_mid: float, why: str = "RETURN") -> None:
        m, sub = self.main, self.sub
        self.returns += 1
        if self.hedge is not None:
            self.hedge.request_close()
        if sub is not None:
            m.wallet += sub.cash + sub.wallet
            for lot in sub.stack:                      # merge at cost, no sale
                m.base_coin += lot.coin
                m.base_cost += lot.cost
            m.base_coin += sub.base_coin
            m.base_cost += sub.base_cost
            m.realized += sub.realized
            self.sub_realized_total += sub.realized
            self._sub_fees_done = self._sub_fees_done + sub.fees
            self._sub_slip_done = self._sub_slip_done + sub.bulk_slip_cost
            self.sub = None
        self._recenter_main(t, c, row, p_mid, why)


def run_backtest(df: pd.DataFrame, cfg: PyramidConfig, symbol: str, io=None, start_time=None, record: bool = False,
                 perp: Optional[pd.DataFrame] = None, funding: Optional[pd.DataFrame] = None) -> dict:
    """In-memory run from the first bar with complete indicators (and Time >= start_time, the scoring start: earlier bars only warm up
    the indicators). Decisions at a close apply from the next bar."""
    df = df.sort_values("Time").reset_index(drop=True)
    ind = compute_indicators(df)
    pm = vwap(df.set_index("Time"), cfg.w).to_numpy()
    cols = {k: ind[k].to_numpy(float) for k in IND_KEYS}
    cols["volume"] = df["Volume"].to_numpy(float)
    o, h, l, c = (df[x].to_numpy(float) for x in ("Open", "High", "Low", "Close"))
    ok = ~(np.isnan(pm) | np.isnan(cols["natr_w"]) | np.isnan(cols["atr_4h"]))
    if start_time is not None:
        ok &= (df["Time"] >= pd.Timestamp(start_time)).to_numpy()
    if not ok.any():
        raise ValueError("no bar with complete indicators")
    i0 = int(np.argmax(ok))
    s = PyramidSession(cfg, symbol, io)
    po = ph = pc = fr = None
    if s.hedge is not None:
        if perp is None:
            raise ValueError("below_d='hedge' needs perp klines (data/<SYM>_PERP_1h_*.csv)")
        p = perp.set_index("Time").reindex(df["Time"])
        po, ph, pc = (p[x].to_numpy(float) for x in ("Open", "High", "Close"))
        fr = np.zeros(len(df))
        if funding is not None and len(funding):
            ft = pd.to_datetime(funding["Time"], unit="ms").dt.floor("h")
            fs = pd.Series(funding["Rate"].to_numpy(float), index=ft).groupby(level=0).sum()
            fr = fs.reindex(df["Time"]).fillna(0.0).to_numpy(float)
        s._perp_close = float(pc[i0])
        s.hedge.last_px = float(pc[i0]) if pc[i0] == pc[i0] else float("nan")
    row = lambda t: {k: float(v[t]) for k, v in cols.items()}
    equity = np.full(len(df), np.nan)
    wallet = np.full(len(df), np.nan)
    fills: list = []
    s.main.set_context(cols["atr_1h"][i0], c[i0], cols["volume"][i0])
    s.start(i0, float(c[i0]), row(i0), float(pm[i0]))
    equity[i0] = s.equity(c[i0])
    wallet[i0] = sum(e.wallet for e in s.engines())
    rec = {"coin_base": np.zeros(len(df)), "coin_grid": np.zeros(len(df)), "state": np.zeros(len(df), dtype=np.int8)} if record else None

    def snap(t):
        if rec is not None:
            rec["coin_base"][t] = sum(e.base_coin for e in s.engines())
            rec["coin_grid"][t] = sum(sum(l.coin for l in e.stack) for e in s.engines())
            rec["state"][t] = {S1: 1, S2: 2, S3: 3}.get(s.main.state, 0) * (s.phase == GRID) + 4 * (s.phase == EXITED) + 5 * (s.phase == FROZEN) + 6 * (s.phase == S0)

    snap(i0)
    for t in range(i0 + 1, len(df)):
        s.t = t
        fills.extend(s.run_bar(float(o[t]), float(h[t]), float(l[t]), float(c[t])))
        if s.hedge is not None:
            s.hedge.on_bar(float(po[t]), float(ph[t]), float(pc[t]), float(fr[t]))
            if s.hedge.is_open:
                s.hours["HEDGED"] = s.hours.get("HEDGED", 0) + 1
            if pc[t] == pc[t]:
                s._perp_close = float(pc[t])
            s._collect_sales()
        equity[t] = s.equity(c[t])
        wallet[t] = sum(e.wallet for e in s.engines())
        s.close_bar(t, float(c[t]), row(t), float(pm[t]))
        snap(t)
    return {"session": s, "engine": s.main, "fills": fills, "equity": equity, "wallet": wallet, "start": i0, "events": s.events,
            "phase_events": s.phase_events, "adx": cols["adx"], "times": df["Time"].to_numpy(), "hours": s.hours, "config_hash": cfg.hash(),
            "cashflow_gap": s.cashflow_gap(float(c[-1])), "rec": rec}
