# B3 – Sub-account configs and runbook: requirements

Section B3 of [barbell-portfolio](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- Per-sleeve configuration files for two Binance sub-accounts (A: BTCUSDT Pyramid; B: BTC/ETH/BNB Harvester), env/secret-store key names only, no keys in the repo.
- `docs/BARBELL_PORTFOLIO_RUNBOOK.md`: paper/testnet procedure, preflight, monitoring, stop rules, rollout order (unit tests → backtest → testnet/demo → mainnet only on explicit user approval).
- One live bot instance per symbol per sub-account.

- D-B5 (decided): configs, runbook and an adapter interface specification only (design). No live exchange runner is built before the B2 results are reviewed.
