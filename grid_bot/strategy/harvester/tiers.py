"""Harvester R1 – risk tiers (user spec, 10,000 USDT per coin) and the coin → tier map."""
from dataclasses import dataclass

CAPITAL = 10_000.0


@dataclass(frozen=True)
class Tier:
    name: str
    x_init: float         # base inventory share of capital
    grid: float           # buy-grid share of capital
    n_rungs: int
    floor: float          # lowest rung = floor x P0
    base_lots: int = 5

    @property
    def ceiling(self) -> float:
        """Max coin exposure at cost (share of capital)."""
        return self.x_init + self.grid

    @property
    def buffer(self) -> float:
        """USDT safety buffer that no order can spend."""
        return 1.0 - self.ceiling


TIER_A = Tier("A", x_init=0.15, grid=0.45, n_rungs=15, floor=0.65)
TIER_B = Tier("B", x_init=0.10, grid=0.30, n_rungs=12, floor=0.50)

TIER_A_COINS = ("BTCUSDT",)
TIER_B_COINS = ("ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "LINKUSDT", "UNIUSDT", "AVAXUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")
CALIBRATION = {"A": ("BTCUSDT",), "B": ("ETHUSDT", "BNBUSDT")}
CROSS_SECTIONAL = ("SOLUSDT", "XRPUSDT", "LINKUSDT", "UNIUSDT", "AVAXUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")
TEMPORAL = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
ALL_COINS = TIER_A_COINS + TIER_B_COINS


def tier_of(symbol: str) -> Tier:
    if symbol in TIER_A_COINS:
        return TIER_A
    if symbol in TIER_B_COINS:
        return TIER_B
    raise KeyError(f"{symbol} is not in the harvester universe")
