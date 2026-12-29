"""Trend v1 T3 – two-vault ledger: C_op (operating cash) and W_cf (cash-flow wallet, never decreases). Spec section 5.

Pure bookkeeping, no I/O. Earn interest accrues into `pending` (outside E_op) and is settled at month end.
"""
from typing import Dict

from . import config as C


class Ledger:
    def __init__(self, c0: float, r_earn: float):
        self.c0, self.r_earn = float(c0), float(r_earn)
        self.c_op = float(c0)
        self.w_cf = 0.0
        self.pending = 0.0                       # accrued, unsettled Earn interest
        self.open_cost: Dict[str, float] = {}    # symbol -> total_entry_cost of the open position
        self.coins_bought: Dict[str, float] = {}
        self.coins_sold: Dict[str, float] = {}
        self.realized = 0.0                      # sum of pi_net of closed trades
        self.earn_accrued = 0.0                  # all interest ever accrued
        self.earn_swept = 0.0                    # month-end share moved to W_cf
        self.bonus_swept = 0.0                   # +3R sweeps moved to W_cf

    # ---- equity ------------------------------------------------------------------------------------------------
    def e_op(self, held_value: float) -> float:
        return self.c_op + held_value

    def i_op(self, held_value: float) -> float:
        return self.e_op(held_value) / self.c0

    # ---- Earn --------------------------------------------------------------------------------------------------
    def accrue_hour(self) -> float:
        x = self.c_op * self.r_earn / C.HOURS_PER_YEAR
        self.pending += x
        self.earn_accrued += x
        return x

    def settle_month(self, held_value: float) -> float:
        """Settle `pending`. Returns the amount moved to W_cf."""
        e_pre = self.e_op(held_value) + self.pending
        sweep = max(0.0, min(C.SPLIT_EARN_HEALTHY[0] * self.pending, e_pre - self.c0)) if e_pre > self.c0 else 0.0
        self.w_cf += sweep
        self.c_op += self.pending - sweep
        self.earn_swept += sweep
        self.pending = 0.0
        return sweep

    # ---- trades ------------------------------------------------------------------------------------------------
    def open_trade(self, symbol: str, qty: float, total_entry_cost: float) -> None:
        self.c_op -= total_entry_cost
        self.open_cost[symbol] = total_entry_cost
        self.coins_bought[symbol] = self.coins_bought.get(symbol, 0.0) + qty

    def close_trade(self, symbol: str, trade, held_value: float) -> float:
        """Credit net proceeds, then the +3R sweep. `held_value` = value of the other open positions. Returns the sweep."""
        self.c_op += trade.net_proceeds
        self.open_cost.pop(symbol, None)
        self.coins_sold[symbol] = self.coins_sold.get(symbol, 0.0) + trade.qty
        self.realized += trade.pi_net
        e_op = self.e_op(held_value)
        sweep = 0.0
        if trade.pi_net >= C.SWEEP_R * trade.r_unit and e_op > self.c0:
            sweep = max(0.0, min(C.SWEEP_SHARE * trade.pi_net, e_op - self.c0))
            self.c_op -= sweep
            self.w_cf += sweep
            self.bonus_swept += sweep
        return sweep

    # ---- conservation ------------------------------------------------------------------------------------------
    def book_gap(self) -> float:
        lhs = self.c_op + self.w_cf + self.pending + sum(self.open_cost.values())
        rhs = self.c0 + self.realized + self.earn_accrued
        return abs(lhs - rhs)

    def coin_gap(self, held_qty: Dict[str, float]) -> float:
        syms = set(self.coins_bought) | set(self.coins_sold) | set(held_qty)
        return max((abs(self.coins_bought.get(s, 0.0) - self.coins_sold.get(s, 0.0) - held_qty.get(s, 0.0))
                    for s in syms), default=0.0)
