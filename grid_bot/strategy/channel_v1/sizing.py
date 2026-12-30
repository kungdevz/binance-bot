"""channel_v1 R2 - entry gates and volatility sizing (spec 4.1, decisions D9-D11). Pure functions, no I/O."""
import math
from dataclasses import dataclass
from grid_bot.strategy.trend_v1.sizing import floor_step
from . import config as C


@dataclass(frozen=True)
class SizingResult:
    skipped: bool
    reason: str = ""            # bad_atr, bad_input, rr_below_min, edge_below_min, tp2_below_tp1, below_min_qty, below_min_notional
    q_gross: float = 0.0
    q_net: float = 0.0
    p_entry: float = 0.0
    delta_stop: float = 0.0
    stop_0: float = 0.0
    r_unit: float = 0.0
    tp1: float = 0.0
    tp2: float = 0.0
    atr: float = 0.0


def _pos(x) -> bool:
    return isinstance(x, (int, float)) and math.isfinite(x) and x > 0


def size_entry(e_op: float, c_free: float, open_next: float, sig: dict, cfg: C.ChannelV1Config, flt) -> SizingResult:
    """`sig` carries kc_mid, atr, tp2_d, h20, sweep_low. Never raises on bad data."""
    atr = sig["atr"]
    if not _pos(atr):
        return SizingResult(True, "bad_atr")
    if not (_pos(e_op) and _pos(c_free) and _pos(open_next) and _pos(sig["kc_mid"]) and math.isfinite(sig["sweep_low"])):
        return SizingResult(True, "bad_input")
    s = cfg.slippage
    p_entry = open_next * (1 + s)
    raw_stop = sig["sweep_low"] - C.STOP_BUFFER_ATR * atr
    delta = min(max(p_entry - raw_stop, C.DELTA_MIN_ATR * atr), C.DELTA_MAX_ATR * atr)
    tp1 = sig["kc_mid"]
    tp2 = min(sig["tp2_d"], C.TP2_H20_MULT * sig["h20"])
    blend = 0.5 * tp1 + 0.5 * tp2
    info = dict(p_entry=p_entry, delta_stop=delta, stop_0=p_entry - delta, r_unit=cfg.risk_per_trade * e_op,
                tp1=tp1, tp2=tp2, atr=atr)
    if tp2 <= tp1:
        return SizingResult(True, "tp2_below_tp1", **info)
    if (blend - p_entry) / delta < cfg.min_rr_ratio:
        return SizingResult(True, "rr_below_min", **info)
    if (tp1 - p_entry) / p_entry < cfg.min_mid_return_pct:
        return SizingResult(True, "edge_below_min", **info)
    budget = min(e_op * cfg.w_max, c_free)
    q = floor_step(min(budget / p_entry, info["r_unit"] / delta), flt.step)
    if q <= 0 or q < flt.min_qty:
        return SizingResult(True, "below_min_qty", **info)
    if q * p_entry < flt.min_notional:
        return SizingResult(True, "below_min_notional", **info)
    return SizingResult(False, q_gross=q, q_net=q * (1 - cfg.f_taker), **info)
