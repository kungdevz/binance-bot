"""Harvester v2.1 R4 – sinking-fund unlock (pure rules).

At a closed 1h bar of an ACTIVE cycle: D_ATR > 0, 1 <= lots held <= 4, L_rem > 0 and R_op >= 1.10 x L_rem, with
L_rem = max(0, sum cost - Q x Close x (1 - taker_fee - s_slip)). The remaining lots are then sold as one taker order at the next open;
the loss is absorbed by the operating reserve only (the Cash-Flow Wallet is never touched).
"""
MAX_LOTS = 4
MARGIN = 1.10


def l_rem(cost: float, qty: float, close: float, taker_fee: float, s_slip: float) -> float:
    """Estimated loss if all remaining lots were sold now as a taker order (0 when they would sell at a profit)."""
    return max(0.0, cost - qty * close * (1 - taker_fee - s_slip))


def fires(d_atr: float, n_lots: int, loss: float, r_op: float) -> bool:
    return d_atr == d_atr and d_atr > 0 and 1 <= n_lots <= MAX_LOTS and loss > 0 and r_op >= MARGIN * loss
