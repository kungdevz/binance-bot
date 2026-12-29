"""Trend v2 M2 - two-vault ledger (spec section 5). C_op operating cash, W_cf cash-flow wallet (never decreases, r_earn = 0)."""
class Ledger:
    def __init__(self, c0: float, sweep_share: float):
        if not c0 > 0:
            raise ValueError("c0 must be positive")
        self.c0, self.share = float(c0), sweep_share
        self.c_op, self.w_cf = float(c0), 0.0
        self.cum_buy, self.cum_sell = 0.0, 0.0
    def buy(self, cost: float) -> None:
        if cost < 0 or cost > self.c_op + 1e-9:
            raise ValueError(f"buy cost {cost} exceeds C_op {self.c_op}")
        self.c_op -= cost
        self.cum_buy += cost
    def sell(self, net: float) -> None:
        if net < 0:
            raise ValueError("net proceeds must be >= 0")
        self.c_op += net
        self.cum_sell += net
    def sweep(self, pi_cycle: float, e_op: float) -> float:
        """After a full close was credited: move min(share x pi, E_op - C_0) to W_cf if pi > 0 and E_op > C_0. Returns the amount."""
        if not (pi_cycle > 0 and e_op > self.c0):
            return 0.0
        amt = min(self.share * pi_cycle, e_op - self.c0)
        self.c_op -= amt
        self.w_cf += amt
        return amt
    def book_gap(self) -> float:
        return abs(self.c_op + self.w_cf - (self.c0 + self.cum_sell - self.cum_buy))