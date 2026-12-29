"""Harvester R1 – risk tiers (10,000 USDT per coin) and the coin → tier map. v2.0 tiers are unchanged; v2.1 adds the sub-floor recycler."""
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
    rec: float = 0.0      # v2.1: sub-floor recycler share of capital
    n_rec: int = 0        # v2.1: recycler slots
    delta_rec: float = 0.0  # v2.1: recycler spacing

    @property
    def ceiling(self) -> float:
        """Max coin exposure at cost (share of capital)."""
        return self.x_init + self.grid + self.rec

    @property
    def buffer(self) -> float:
        """USDT safety buffer that no order can spend."""
        return 1.0 - self.ceiling


TIER_A = Tier("A", x_init=0.15, grid=0.45, n_rungs=15, floor=0.65)
TIER_B = Tier("B", x_init=0.10, grid=0.30, n_rungs=12, floor=0.50)

# v2.1 (PDF section 2): deeper main grid, smaller base, sub-floor recycler, larger buffer
TIER_A_V21 = Tier("A", x_init=0.10, grid=0.25, n_rungs=25, floor=0.40, base_lots=5, rec=0.10, n_rec=8, delta_rec=0.03)
TIER_B_V21 = Tier("B", x_init=0.08, grid=0.22, n_rungs=22, floor=0.30, base_lots=4, rec=0.10, n_rec=8, delta_rec=0.04)
TIERS = {"2.0": {"A": TIER_A, "B": TIER_B}, "2.1": {"A": TIER_A_V21, "B": TIER_B_V21}}
VERSIONS = tuple(TIERS)

TIER_A_COINS = ("BTCUSDT",)
TIER_B_COINS = ("ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "LINKUSDT", "UNIUSDT", "AVAXUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")
CALIBRATION = {"A": ("BTCUSDT",), "B": ("ETHUSDT", "BNBUSDT")}
CROSS_SECTIONAL = ("SOLUSDT", "XRPUSDT", "LINKUSDT", "UNIUSDT", "AVAXUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")
TEMPORAL = ("BTCUSDT", "ETHUSDT", "BNBUSDT")
ALL_COINS = TIER_A_COINS + TIER_B_COINS


def tier_of(symbol: str, version: str = "2.0") -> Tier:
    if version not in TIERS:
        raise ValueError(f"unknown version {version!r}")
    if symbol in TIER_A_COINS:
        return TIERS[version]["A"]
    if symbol in TIER_B_COINS:
        return TIERS[version]["B"]
    raise KeyError(f"{symbol} is not in the harvester universe")
