"""Trend v2 M1 – weekly dual-momentum allocator (spec section 3). Pure functions, no I/O, no state.
Evaluated at the close of a complete UTC Sunday (23:00 UTC bar); orders execute at the Monday 00:00 UTC open. The reference price for
quantities is the Sunday close; M2 re-sizes at the real fill. Gate: warm_ready and m_score > 0 and close > sma_100d. Rank by m_score
descending (tie: order of `symbols`), keep K_MAX = 2, weight = min(W_SLOT_MAX, VOL_BUDGET_PER_SLOT / sigma_ann). A held coin that stays
selected resizes only when |w_target - w_current| > REBAL_BAND.
"""
import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping, Optional, Sequence, Tuple
import pandas as pd
from . import config as C
ENTER, HOLD, TOP_UP, TRIM, FULL_EXIT = "ENTER", "HOLD", "TOP_UP", "TRIM", "FULL_EXIT"
_SELL_FIRST = {FULL_EXIT: 0, TRIM: 1, ENTER: 2, TOP_UP: 3, HOLD: 4}
def floor_step(qty: float, step: float) -> float:
    """Round qty down to a multiple of step, exactly on the decimal form of the inputs."""
    if not (math.isfinite(qty) and math.isfinite(step)) or step <= 0 or qty <= 0:
        return 0.0
    s = Decimal(str(step))
    return float((Decimal(str(round(qty, 12))) // s) * s)   # round(12) absorbs float noise such as 29.999999999999996
@dataclass(frozen=True)
class SymbolAction:
    symbol: str
    kind: str                       # ENTER, HOLD, TOP_UP, TRIM, FULL_EXIT
    side: str                       # "BUY", "SELL" or "" (HOLD)
    w_current: float
    w_target: float
    qty: float                      # base-coin quantity to trade (0 for HOLD), a multiple of stepSize
    ref_price: float
    executable: bool                # False when the spot filters refuse the order (reason says which)
    reason: str = ""                # "", below_min_qty, below_min_notional
@dataclass(frozen=True)
class RebalanceResult:
    is_rebalance_day: bool
    eligible: Tuple[str, ...]       # passed the absolute gate, ranked
    selected: Tuple[str, ...]       # top K_MAX of eligible
    w_target: Mapping[str, float]   # every symbol of `symbols`, 0.0 when not selected
    actions: Tuple[SymbolAction, ...]   # sells first, then buys; ordered by symbol order within a kind
    total_weight: float
def is_rebalance_time(eval_time: pd.Timestamp) -> bool:
    t = pd.Timestamp(eval_time)
    return t.weekday() == C.REBALANCE_WEEKDAY and t.hour == C.EVAL_HOUR_UTC
def target_weight(sigma_ann: float) -> float:
    """min(W_SLOT_MAX, VOL_BUDGET_PER_SLOT / sigma_ann). 0.0 if sigma_ann is not a positive finite number."""
    if not (isinstance(sigma_ann, (int, float)) and math.isfinite(sigma_ann) and sigma_ann > 0):
        return 0.0
    return min(C.W_SLOT_MAX, C.VOL_BUDGET_PER_SLOT / sigma_ann)
def _num(x) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return float("nan")
    return v
def _eligible(sig: Mapping) -> bool:
    m, close, sma = _num(sig.get("m_score")), _num(sig.get("close")), _num(sig.get("sma_100d"))
    return (bool(sig.get("warm_ready", False)) and math.isfinite(m) and math.isfinite(close) and math.isfinite(sma)
            and m > 0 and close > sma)
def _check_filters(qty: float, price: float, flt) -> Tuple[bool, str]:
    if qty <= 0 or qty < flt.min_qty:
        return False, "below_min_qty"
    if qty * price < flt.min_notional:
        return False, "below_min_notional"
    return True, ""
def compute_rebalance_targets(eval_time: pd.Timestamp, signals: Mapping[str, Mapping], holdings: Mapping[str, float], equity: float,
                              filters: Mapping[str, object], symbols: Optional[Sequence[str]] = None) -> RebalanceResult:
    """Weekly decision from the Sunday daily rows.
    signals: symbol -> row of `daily_momentum_table` for the evaluated day (close, m_score, sma_100d, sigma_ann, warm_ready). A coin that
    is not listed yet is simply absent. holdings: symbol -> base quantity held (> 0). equity: total equity E marked at the Sunday close.
    filters: symbol -> object with step, min_qty, min_notional. On a day that is not Sunday 23:00 UTC the result has no actions.
    """
    symbols = tuple(symbols if symbols is not None else C.UNIVERSE)
    if not (math.isfinite(equity) and equity > 0):
        raise ValueError(f"equity must be positive and finite, got {equity}")
    held = {s: float(q) for s, q in holdings.items() if float(q) > 0}
    unknown = [s for s in list(held) + list(signals) if s not in symbols]
    if unknown:
        raise ValueError(f"symbols not in the configured universe: {sorted(set(unknown))}")
    w_zero = {s: 0.0 for s in symbols}
    if not is_rebalance_time(eval_time):
        return RebalanceResult(False, (), (), w_zero, (), 0.0)
    missing = [s for s in held if s not in signals or not math.isfinite(_num(signals[s].get("close")))]
    if missing:
        raise ValueError(f"held symbols without a close price: {missing}")
    rank = {s: i for i, s in enumerate(symbols)}
    elig = [s for s in symbols if s in signals and _eligible(signals[s])]
    elig.sort(key=lambda s: (-float(signals[s]["m_score"]), rank[s]))
    selected = tuple(elig[:C.K_MAX])
    w_target = dict(w_zero)
    for s in selected:
        w_target[s] = target_weight(_num(signals[s].get("sigma_ann")))
    # a selected coin with an unusable sigma_ann gets weight 0 and is treated as not selected
    selected = tuple(s for s in selected if w_target[s] > 0)
    actions = []
    for s in symbols:
        if s not in held and s not in selected:
            continue
        price = _num(signals[s]["close"])
        qty_held = held.get(s, 0.0)
        w_cur = qty_held * price / equity
        flt = filters[s]
        if s in held and s not in selected:
            ok, why = _check_filters(floor_step(qty_held, flt.step), price, flt)
            actions.append(SymbolAction(s, FULL_EXIT, "SELL", w_cur, 0.0, qty_held, price, ok, why))
            continue
        wt = w_target[s]
        if s not in held:
            qty = floor_step(wt * equity / price, flt.step)
            ok, why = _check_filters(qty, price, flt)
            actions.append(SymbolAction(s, ENTER, "BUY", 0.0, wt, qty, price, ok, why))
            continue
        if round(abs(wt - w_cur), 12) <= C.REBAL_BAND:   # round(12): exactly at the band is HOLD
            actions.append(SymbolAction(s, HOLD, "", w_cur, wt, 0.0, price, True))
            continue
        qty = floor_step(abs(wt - w_cur) * equity / price, flt.step)
        ok, why = _check_filters(qty, price, flt)
        actions.append(SymbolAction(s, TOP_UP if wt > w_cur else TRIM, "BUY" if wt > w_cur else "SELL", w_cur, wt, qty, price, ok, why))
    actions.sort(key=lambda a: (_SELL_FIRST[a.kind], rank[a.symbol]))
    return RebalanceResult(True, tuple(elig), selected, w_target, tuple(actions), sum(w_target.values()))
