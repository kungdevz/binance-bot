"""channel_v1 R2 - sleeve ledger: C_op, W_cf, profit sweep, cash and coin conservation (spec 5.1, D18-D19). Pure bookkeeping."""
from typing import Dict
from . import config as C


class SleeveLedger:
    def __init__(self, c0: float):
        self.c0 = float(c0)
        self.c_op, self.w_cf = float(c0), 0.0
        self.cum_entry_cost = 0.0
        self.cum_net_proceeds = 0.0
        self.realized = 0.0
        self.bonus_swept = 0.0
        self.bought_gross: Dict[str, float] = {}
        self.fee_coin: Dict[str, float] = {}
        self.sold: Dict[str, float] = {}

    def e_op(self, held_value: float) -> float:
        return self.c_op + held_value

    def open_trade(self, sym: str, q_gross: float, q_net: float, cost: float) -> None:
        self.c_op -= cost
        self.cum_entry_cost += cost
        self.bought_gross[sym] = self.bought_gross.get(sym, 0.0) + q_gross
        self.fee_coin[sym] = self.fee_coin.get(sym, 0.0) + (q_gross - q_net)

    def credit_leg(self, sym: str, leg) -> None:
        self.c_op += leg.net
        self.cum_net_proceeds += leg.net
        self.sold[sym] = self.sold.get(sym, 0.0) + leg.qty

    def close_trade(self, trade, held_value: float) -> float:
        """After all legs were credited: realized PnL and the 2.5R sweep. Returns the sweep."""
        self.realized += trade.pi_net
        e_op = self.e_op(held_value)
        sweep = 0.0
        if trade.pi_net >= C.SWEEP_R * trade.r_unit and e_op > self.c0:
            sweep = max(0.0, min(C.SWEEP_SHARE * trade.pi_net, e_op - self.c0))
            self.c_op -= sweep
            self.w_cf += sweep
            self.bonus_swept += sweep
        return sweep

    def book_gap(self) -> float:
        return abs((self.c_op + self.w_cf) - (self.c0 + self.cum_net_proceeds - self.cum_entry_cost))

    def coin_gap(self, held: Dict[str, float], dust: Dict[str, float]) -> float:
        syms = set(self.bought_gross) | set(held) | set(dust)
        return max((abs(self.bought_gross.get(s, 0.0) - self.fee_coin.get(s, 0.0) - self.sold.get(s, 0.0)
                        - held.get(s, 0.0) - dust.get(s, 0.0)) for s in syms), default=0.0)
