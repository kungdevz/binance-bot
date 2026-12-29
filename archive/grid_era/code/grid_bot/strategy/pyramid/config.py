"""Pyramid grid R6 – PyramidConfig: every parameter with its manual default; frozen, hashable by content."""
import hashlib
import json
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class PyramidConfig:
    capital: float = 1000.0          # USDT at start
    x: float = 0.5                   # starting coin share, 0..1
    w: int = 168                     # VWAP window (hours) for P_mid
    k: float = 2.0                   # range width: R = k/2 * NATR_w
    k_buy: float = 0.2               # pyramid factor K, buy side
    k_sell: float = 0.2              # pyramid factor K, sell side
    m_min: float = 0.008             # fee floor for spacing
    c_atr: float = 0.65              # spacing = max(m_min, c * ATR_4h / P_mid)
    delta: float = 0.0003            # penetration needed beyond a trigger
    maker_fee: float = 0.001
    taker_fee: float = 0.001
    alpha: float = 0.10              # slippage: ATR_1m term
    eta: float = 0.20                # slippage: size term
    s_spread: dict = field(default_factory=lambda: {"BTCUSDT": 0.00015, "ETHUSDT": 0.00015, "BNBUSDT": 0.0002})
    cost_mult: float = 1.0           # 1.5 in the stress test
    adverse_path: bool = False
    locks_enabled: bool = True       # False = R6 behavior (always S1)
    base_tranche: float = 0.10       # S0: share of the target coin value per tranche
    s0_timeout_bars: int = 336       # S0: 14 days
    resets_enabled: bool = True      # False: no S4 resets (grid never recenters)
    trend_exit: str = "off"         # experiment: "grid" / "all" = sell grid lots (or lots and base) at a buy lock, re-enter at unlock
    exit_trigger: str = "lock"      # experiment: "lock" (buy lock S2), "adx_fast" (ADX >= adx_fast, rising, -DI > +DI), "vwap" (D_ATR < -vwap_exit)
    adx_fast: float = 20.0
    vwap_exit: float = 1.0
    entry_zone_min: float = -2.2      # S0 builds base only while entry_zone_min <= D_ATR <= 0 (manual §2.4)
    below_d: str = "subgrid"         # STATE 4 below D: "subgrid" (wallet sub-grid) or "hedge" (perp short, no sub-grid)
    hedge_share: float = 0.5         # short this share of the coin held
    hedge_leverage: float = 2.0      # isolated
    hedge_enabled: bool = True       # False: below D the grid freezes and resets as in hedge mode but no perp short is ever opened (ablation)
    margin_reserve: float = 0.15     # share of capital moved to the futures wallet at start (hedge mode only)
    fut_taker_fee: float = 0.0005
    fut_maker_fee: float = 0.0002
    maint_margin: float = 0.004
    adx_lock: float = 25.0           # used from R7
    adx_unlock: float = 22.0
    shock: float = 2.5
    atr_unlock_ratio: float = 1.15
    profit_to_wallet: float = 1.0    # share of each sale's positive realized profit moved to the Cash-Flow Wallet; the rest stays in operating cash (barbell Sleeve A: 0.80)

    def to_json(self) -> str:
        d = asdict(self)
        if d["hedge_enabled"]:
            del d["hedge_enabled"]       # default True is omitted so every pre-existing config hash stays unchanged
        if d["profit_to_wallet"] == 1.0:
            del d["profit_to_wallet"]    # same rule: default 1.0 is omitted
        return json.dumps(d, sort_keys=True)

    def hash(self) -> str:
        return hashlib.sha256(self.to_json().encode()).hexdigest()
