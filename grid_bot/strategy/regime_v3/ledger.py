"""Regime v3.0 R3 – four-vault ledger: C_op, R_op, W_cf (one-way), V_alpha (profit-funded), watermark split, Earn, D1 exits.

C_op = `c_free` + the active cycle's cash (passed in by the session). Book identity, checked by the session every bar:
    C_0 + realized + earn_settled + alpha_pnl_total = C_op + R_op + W_cf + V_alpha + Cost_held (lots and dust)
Split of a positive net profit pi (lot close or Earn settlement), by I_op = (C_op + R_op + coin x mark) / C_0 just before it:
    I_op >= 1.00 -> 70/15/15 (alpha on) or 70/30/0 (alpha off, D6); I_op < 1.00 -> 40/60/0 (recovery).
Taker exit (D1): C_op_next = C_op_t + S_exit + R_op_t, R_op_next = 0; W_cf and V_alpha untouched.
"""
from dataclasses import dataclass, field
from typing import List, Tuple

from . import config as C


@dataclass(frozen=True)
class SplitRec:
    source: str            # "close" | "earn"
    pi: float
    i_op: float
    recovery: bool
    w_cf: float
    r_op: float
    v_alpha: float


@dataclass
class Ledger:
    c0: float
    alpha_enabled: bool = True
    c_free: float = field(default=None)
    r_op: float = 0.0
    w_cf: float = 0.0
    v_alpha: float = 0.0
    realized: float = 0.0
    earn_accrued: float = 0.0
    earn_settled: float = 0.0
    alpha_pnl_total: float = 0.0
    alpha_swept: float = 0.0
    deficit_paid: float = 0.0
    unamortized_deficit: float = 0.0
    sinking_unlocks: int = 0
    bear_cashouts: int = 0
    organic_sellouts: int = 0
    splits: List[SplitRec] = field(default_factory=list)

    def __post_init__(self):
        if self.c_free is None:
            self.c_free = float(self.c0)

    # ---- integrity and split ----------------------------------------------------------------------------------------
    def c_op(self, cycle_cash: float = 0.0) -> float:
        return self.c_free + cycle_cash

    def i_op(self, cycle_cash: float, coin: float, mark: float) -> float:
        return (self.c_op(cycle_cash) + self.r_op + coin * mark) / self.c0

    def shares(self, i_op: float) -> Tuple[float, float, float]:
        if i_op < 1.0:
            return C.SPLIT_RECOVERY
        return C.SPLIT_HEALTHY if self.alpha_enabled else C.SPLIT_HEALTHY_NO_ALPHA

    def split(self, pi: float, i_op: float, source: str) -> SplitRec:
        """Distribute a positive net profit to W_cf / R_op / V_alpha (exactly: the R_op share takes the rounding rest)."""
        if not pi > 0:
            raise ValueError(f"split needs a positive profit, got {pi}")
        sw, _, sv = self.shares(i_op)
        w, v = sw * pi, sv * pi
        r = pi - w - v
        self.w_cf += w
        self.r_op += r
        self.v_alpha += v
        if self.unamortized_deficit > 0:
            self.unamortized_deficit = max(0.0, self.unamortized_deficit - r)
        rec = SplitRec(source, pi, i_op, i_op < 1.0, w, r, v)
        self.splits.append(rec)
        return rec

    def book_close(self, realized: float, i_op: float) -> None:
        """A lot close: a profit is split; a loss (proceeds already in the cycle cash) only changes the realized total."""
        self.realized += realized
        if realized > 0:
            self.split(realized, i_op, "close")

    # ---- Earn (D3) ------------------------------------------------------------------------------------------------------
    def accrue(self, idle: float, r_earn: float) -> float:
        x = max(0.0, idle) * r_earn / C.HOURS_PER_YEAR
        self.earn_accrued += x
        return x

    def settle_earn(self, i_op: float) -> float:
        pi, self.earn_accrued = self.earn_accrued, 0.0
        if pi > 0:
            self.earn_settled += pi
            self.split(pi, i_op, "earn")
        return pi

    # ---- cycle money flows -----------------------------------------------------------------------------------------
    def fund_cycle(self, alloc: float) -> None:
        if alloc > self.c_free + 1e-9:
            raise RuntimeError("C_alloc exceeds free operating cash")
        self.c_free -= alloc

    def roll_reserve(self) -> None:
        self.c_free += self.r_op
        self.r_op = 0.0

    def settle_sellout(self, cycle_cash: float) -> None:
        """Organic sell-out: the cycle cash returns to C_op and R_op rolls into C_op (next cycle's C_op_start)."""
        self.c_free += cycle_cash
        self.roll_reserve()
        self.organic_sellouts += 1

    def settle_exit(self, cycle_cash: float, loss: float, kind: str, realized: float) -> None:
        """D1 taker exit ("unlock" or "bear"): cycle cash (incl. S_exit) to C_op, R_op merges into C_op, deficit counters."""
        if kind not in ("unlock", "bear"):
            raise ValueError(kind)
        self.realized += realized
        if loss > 0:
            self.deficit_paid += min(loss, self.r_op)
            self.unamortized_deficit += max(0.0, loss - self.r_op)
        self.c_free += cycle_cash
        self.roll_reserve()
        if kind == "unlock":
            self.sinking_unlocks += 1
        else:
            self.bear_cashouts += 1

    # ---- R4 hooks -------------------------------------------------------------------------------------------------------
    def alpha_pnl(self, x: float) -> None:
        """Realized PnL of the isolated futures pod: only V_alpha moves (never below 0)."""
        if self.v_alpha + x < -1e-9:
            raise RuntimeError("alpha loss exceeds V_alpha")
        self.v_alpha = max(0.0, self.v_alpha + x)
        self.alpha_pnl_total += x

    def sweep_alpha(self, amount: float) -> None:
        """Move part of V_alpha to the wallet (e.g. 50% of a +3R trade)."""
        if amount < 0 or amount > self.v_alpha + 1e-9:
            raise ValueError("sweep must be within [0, V_alpha]")
        amount = min(amount, self.v_alpha)
        self.v_alpha -= amount
        self.w_cf += amount
        self.alpha_swept += amount

    # ---- identity ---------------------------------------------------------------------------------------------------------
    def book_gap(self, cycle_cash: float, cost_held: float) -> float:
        lhs = self.c0 + self.realized + self.earn_settled + self.alpha_pnl_total
        rhs = self.c_op(cycle_cash) + self.r_op + self.w_cf + self.v_alpha + cost_held
        return lhs - rhs
