"""Pyramid grid – STATE 4 perpetual futures short hedge below the bottom boundary (manual §5 / math spec Category 5, 7.1).

Isolated USDⓈ-M perp short, priced from perp klines, funding every 8 h. The futures wallet is funded once from operating capital
(margin reserve); the Cash-Flow Wallet is never touched. Orders are market orders at the next bar's perp open (decided at a close),
taker fee 0.05% and the half spread. Liquidation (isolated): when the loss at the bar's perp high leaves less than the maintenance
margin, the position margin is lost.
"""
import math
from dataclasses import dataclass, field

from .grid_math import floor_to


@dataclass
class FuturesHedge:
    reserve: float                      # USDT moved from operating capital into the futures wallet at start
    leverage: float = 2.0
    share: float = 0.5                  # short this share of the coin held when close <= D
    taker_fee: float = 0.0005
    maint_margin: float = 0.004         # maintenance margin rate (Binance tier 1 for BTC/ETH/BNB perps)
    spread: float = 0.00015
    cost_mult: float = 1.0
    step: float = 0.00001
    min_notional: float = 5.0
    wallet: float = field(init=False)   # futures wallet balance (margin included), USDT
    qty: float = 0.0                    # short size, coin
    entry: float = 0.0
    margin: float = 0.0                 # isolated margin locked for the position
    pending: str = ""                   # "open" / "close" at the next bar's open
    pending_qty: float = 0.0
    last_px: float = float("nan")
    realized: float = 0.0               # closed hedge PnL (excl. fees and funding)
    funding: float = 0.0
    fees: float = 0.0
    opens: int = 0
    closes: int = 0
    liquidations: int = 0
    skipped: int = 0
    hours_open: int = 0
    trade_reasons: list = field(default_factory=list)   # why each closed hedge closed: new_base / reclaim / liquidation / other
    close_reason: str = ""
    trades: list = field(default_factory=list)   # net result of each closed hedge (PnL + funding - fees), USDT
    _acc: float = 0.0                            # funding minus fees of the open position

    def __post_init__(self):
        self.wallet = self.reserve

    @property
    def is_open(self) -> bool:
        return self.qty > 0

    def unrealized(self) -> float:
        if not self.is_open or math.isnan(self.last_px):
            return 0.0
        return self.qty * (self.entry - self.last_px)

    def equity(self) -> float:
        return self.wallet + self.unrealized()

    def request_open(self, coin_held: float, px_ref: float) -> None:
        """At a close with close <= D: short share x coin held, capped by the free margin x leverage."""
        if self.is_open or px_ref <= 0:
            return
        q = self.share * coin_held
        q = min(q, self.wallet * self.leverage / (px_ref * (1 + self.taker_fee * self.leverage * self.cost_mult)))
        q = floor_to(q, self.step)
        if q <= 0 or q * px_ref < self.min_notional:
            self.skipped += 1
            return
        self.pending, self.pending_qty = "open", q

    def request_close(self, reason: str = "") -> None:
        if self.is_open:
            if self.pending != "close" or not self.close_reason:
                self.close_reason = reason or self.close_reason or "other"
            self.pending = "close"
        elif self.pending == "open":
            self.pending = ""

    def on_bar(self, o: float, h: float, c: float, funding_rate: float = 0.0) -> None:
        """One perp bar: pending order at the open, funding at the open (rate > 0: the short receives), liquidation check, mark."""
        if math.isnan(o):
            return                                     # no perp bar: keep pending orders for the next bar
        cm = self.cost_mult
        if self.pending == "open" and not self.is_open:
            px = o * (1 - self.spread * cm)
            fee = self.pending_qty * px * self.taker_fee * cm
            self.qty, self.entry = self.pending_qty, px
            self.margin = self.qty * px / self.leverage
            self.wallet -= fee
            self.fees += fee
            self._acc = -fee
            self.opens += 1
        elif self.pending == "close" and self.is_open:
            px = o * (1 + self.spread * cm)
            fee = self.qty * px * self.taker_fee * cm
            pnl = self.qty * (self.entry - px)
            self.wallet += pnl - fee
            self.realized += pnl
            self.fees += fee
            self.trades.append(pnl + self._acc - fee)
            self.trade_reasons.append(self.close_reason or "other")
            self.close_reason = ""
            self.qty = self.entry = self.margin = 0.0
            self.closes += 1
        self.pending = ""
        if self.is_open:
            if funding_rate:
                f = funding_rate * self.qty * o
                self.wallet += f
                self.funding += f
                self._acc += f
            loss = self.qty * (h - self.entry)
            if self.margin - loss <= self.maint_margin * self.qty * h:
                self.wallet -= self.margin                 # isolated: the position margin is lost
                self.realized -= self.margin
                self.trades.append(-self.margin + self._acc)
                self.trade_reasons.append("liquidation")
                self.close_reason = ""
                self.qty = self.entry = self.margin = 0.0
                self.liquidations += 1
            else:
                self.hours_open += 1
        if not math.isnan(c):
            self.last_px = c

    def ledger_gap(self) -> float:
        """Futures wallet identity: wallet = reserve + realized + funding - fees."""
        return self.wallet - (self.reserve + self.realized + self.funding - self.fees)
