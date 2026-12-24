# R8 – Base position and resets: requirements

Section R8 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. The base position X SHALL be built in maker tranches only while D_ATR ≤ 0 and there is no strong downtrend, with a 14-day timeout. The target SHALL use cash + coin value (not the wallet). X = 0 skips this step.
2. Above the top T: no forced sell; the grid recenters at VWAP and the bot rebuilds X.
3. Below the bottom D: the main grid SHALL NOT sell. A sub-grid runs on wallet USDT only (if the wallet allows one minimum order), with no hedge. When the close returns to D × (1 + M) or above, its coin merges into the main inventory.
4. Cash flow SHALL stay reconciled across resets.
