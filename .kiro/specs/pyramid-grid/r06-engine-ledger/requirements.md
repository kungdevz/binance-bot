# R6 – Engine core and ledger: requirements

Section R6 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. One buy and one sell trigger SHALL trail the last fill (manual §4).
2. Order sizes SHALL be capped by the available cash or coin.
3. After each sell, the positive realized profit (proceeds minus the cost of the coin sold: the lot it closes, or the base average cost) SHALL move to a wallet that is never reinvested.
4. Equity = cash + coin × close + wallet. Every run SHALL reconcile to 0.01 USDT.
5. The backtest SHALL run in memory (no DynamoDB), be deterministic, and finish a 5-year run in seconds.
6. Tests SHALL reproduce the manual's §4 symmetry example.
