"""Harvester v2.1 R3 – sub-floor elastic recycler (pure rules + slot state).

Slot j (1..N_rec): IDLE -> ARMED_BUY -> HOLDING_LOT -> IDLE. Active only inside a cycle, at a close with Close < P_floor and
entry_min <= D_ATR <= entry_max. P_ref = min(P_floor, VWAP_7d); slot j targets P_ref x (1 - j x delta_rec). An armed buy is re-quoted
when |P_target - P_armed| / P_armed >= delta_rec (unsigned); a target within 0.5 x delta_rec x P_target of a held recycler lot's buy
price is not placed (anti-stacking). A filled slot posts one maker sell at ceil(P_buy x (1 + step_pct)); it is never cancelled.
Unfilled buys return to IDLE when the activation condition fails (D_ATR outside the zone or Close >= P_floor).
"""
from dataclasses import dataclass
from typing import List, Optional

IDLE, ARMED_BUY, HOLDING_LOT = "IDLE", "ARMED_BUY", "HOLDING_LOT"
ANTI_STACK = 0.5      # share of delta_rec


@dataclass
class RecSlot:
    j: int
    state: str = IDLE
    buy_price: float = 0.0      # armed buy price, or the price the held lot was bought at
    sell_price: float = 0.0
    qty: float = 0.0            # armed buy quantity
    since: int = -1             # bar in which the current order was created (fills from since + 1)
    lot_coin: float = 0.0
    lot_cost: float = 0.0
    cycles: int = 0
    requotes: int = 0


def qualifies(close: float, d_atr: float, p_floor: float, entry_min: float, entry_max: float) -> bool:
    return close < p_floor and d_atr == d_atr and entry_min <= d_atr <= entry_max


def p_ref(p_floor: float, vwap: float) -> float:
    """Reference price: min(P_floor, VWAP_7d); P_floor alone while the VWAP is not available."""
    return p_floor if not vwap == vwap else min(p_floor, vwap)


def target(ref: float, j: int, delta_rec: float) -> float:
    return ref * (1 - j * delta_rec)


def drifted(p_target: float, p_armed: float, delta_rec: float) -> bool:
    """Unsigned drift of the target from the armed price."""
    return abs(p_target - p_armed) / p_armed >= delta_rec


def stacked(p_target: float, held_buys: List[float], delta_rec: float) -> bool:
    """True when the target lies within 0.5 x delta_rec x P_target of a held recycler lot's buy price."""
    return any(abs(p_target - b) <= ANTI_STACK * delta_rec * p_target for b in held_buys)
