"""channel_v1 R3 - portfolio coordinator: 70% trend_v1 sleeve + 30% channel_v1 sleeve, segregated cash (spec 5, D20-D25).
trend_v1 never reads channel state, so "trend evaluated first" is exactly a standalone trend run on its sleeve capital whose
trade intervals the channel sleeve then respects (mutex) and yields to (preemption handoff). trend_v1 code is only imported.
"""
from dataclasses import dataclass
from typing import Dict, Optional
import pandas as pd
from grid_bot.strategy.trend_v1 import config as TC
from grid_bot.strategy.trend_v1.indicators import daily_table as trend_daily
from grid_bot.strategy.trend_v1.session import TrendV1Session
from . import config as C
from .session import ChannelV1Session, RunResult


@dataclass(frozen=True)
class ScaledTrendConfig(TC.TrendV1Config):
    """TrendV1Config whose capital is scaled (sleeve share). Hash differs from the studied configs on purpose."""
    capital_scale: float = 1.0

    @property
    def capital(self) -> float:
        return TC.CAPITAL_PER_COIN * len(self.symbols) * self.capital_scale


def trend_intervals(trend_res) -> Dict[str, list]:
    """{symbol: [(entry_time, exit_time)]}: closed trades plus positions still open at the end (exit = last bar time)."""
    out: Dict[str, list] = {}
    for s, tr in trend_res.trades:
        out.setdefault(s, []).append((tr.entry_time, tr.exit_time))
    last = trend_res.tel["time"].iloc[-1]
    for s in trend_res.ledger.open_cost:
        entry = [e["time"] for e in trend_res.events if e["symbol"] == s and e["type"] == "entry"][-1]
        out.setdefault(s, []).append((entry, last + pd.Timedelta(hours=1)))
    return out

@dataclass
class Combined:
    trend: object
    channel: RunResult
    tel: pd.DataFrame
    overlap_bars: int
    mutex_blocks: int
    handoffs: int


class _Sum:
    """Duck-typed RunResult of the summed sleeves for trend_v1.metrics.run_metrics."""
    def __init__(self, cfg: C.ChannelV1Config, trend, channel: RunResult, tel: pd.DataFrame):
        self.config_hash = cfg.hash()
        self.symbols, self.cost_mult, self.r_earn = cfg.symbols, cfg.cost_mult, C.R_EARN
        self.capital = trend.capital + channel.capital
        self.tel = tel
        self.trades = list(trend.trades) + list(channel.trades)
        self.errors = list(trend.errors) + list(channel.errors)


def run_combined(cfg: C.ChannelV1Config, frames: Dict[str, pd.DataFrame], trend_daily_tables: Dict[str, pd.DataFrame],
                 daily: Dict[str, pd.DataFrame], signals: Dict[str, pd.DataFrame], trade_from,
                 channel_filters: Optional[dict] = None, trend_filters: Optional[dict] = None):
    """Run trend sleeve (70%) then channel sleeve (30%) with blocks. Returns (Combined, summed result for metrics)."""
    tcfg = ScaledTrendConfig(mode="portfolio", symbols=cfg.symbols, period=cfg.period, cost_mult=cfg.cost_mult,
                             capital_scale=C.TREND_SHARE)
    trend = TrendV1Session(tcfg, trend_filters).run(frames, daily=trend_daily_tables)
    blocks = trend_intervals(trend)
    ch = ChannelV1Session(cfg, channel_filters).run(frames, daily=daily, signals=signals, blocks=blocks, trade_from=trade_from)
    return build_combined(cfg, trend, ch)


def build_combined(cfg, trend, ch):
    tt, ct = trend.tel.reset_index(drop=True), ch.tel.reset_index(drop=True)
    if not tt["time"].equals(ct["time"]):
        raise ValueError("sleeve telemetry times differ")
    tel = pd.DataFrame({"time": tt["time"]})
    for col in ("c_op", "held_value", "w_cf", "pending", "e_op", "e_total", "n_long", "book_gap", "coin_gap",
                "earn_accrued_cum", "earn_swept_cum", "bonus_swept_cum"):
        tel[col] = tt[col] + ct[col] if col not in ("book_gap", "coin_gap") else tt[col].combine(ct[col], max)
    tel["i_op"] = tel["e_op"] / (trend.capital + ch.capital)
    over = sum(int((ct[f"ch_{s}"] & _trend_held(trend, s, tt["time"])).sum()) for s in cfg.symbols)
    skips = ch.skips.get("BLOCKED_BY_TREND_MUTEX", 0)
    hand = sum(1 for _, t in ch.trades if t.exit_reason == "trend_preempt_handoff")
    return Combined(trend, ch, tel, over, skips, hand), _Sum(cfg, trend, ch, tel)


def _trend_held(trend, s, times) -> pd.Series:
    """Trend holds s at the bar close: entry <= t < exit (open positions at the end hold until past the last bar)."""
    t = pd.DatetimeIndex(times)
    held = pd.Series(False, index=range(len(t)))
    for a, b in trend_intervals(trend).get(s, []):
        held |= pd.Series(((t >= a) & (t < b)))
    return held