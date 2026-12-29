"""Regime v3.0 R3 – sinking-fund unlock trigger (manual §4.1, requirement 6b). Pure rule; L_rem from `harvester.sinkfund`.

At an hourly close of an ACTIVE cycle: D_ATR_1d > 0 (never on NaN), 1 <= N_downside_held <= 3 (O1, user 2026-12-28: only held
downside rungs count; the 3 D2 upside lots and dust do not, so a cycle with no downside lot never unlocks),
L_rem = max(0, Cost_all_lots - Q_all_lots x Close x (1 - f_taker - s)) > 0 over ALL held lots (downside + upside, dust excluded)
and R_op >= 1.10 x L_rem. Execution: D1 taker exit of all held lots at the next open.
"""
from grid_bot.strategy.harvester.sinkfund import l_rem

from . import config as C

__all__ = ["l_rem", "unlock_fires"]


def unlock_fires(d_atr_1d: float, n_downside: int, loss: float, r_op: float) -> bool:
    """n_downside: held downside rungs only (O1). loss: L_rem over all held lots."""
    return (d_atr_1d == d_atr_1d and d_atr_1d > 0 and 1 <= n_downside <= C.UNLOCK_MAX_LOTS and loss > 0
            and r_op >= C.UNLOCK_MARGIN * loss)
