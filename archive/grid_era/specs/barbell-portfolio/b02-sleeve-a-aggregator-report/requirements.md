# B2 – Continuous Sleeve A runner, synchronized aggregator, foreground verification report: requirements

Section B2 of [barbell-portfolio](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- Sleeve A: one continuous Pyramid run on BTCUSDT (40,000 USDT, `hedge_enabled=False`, 15% idle, X 0.30 (not 0.50); W168, k2.0, K0.2, c0.65, θ_lock 25, θ_unlock 22), no walk-forward windows, no resets of capital, wallet tracked continuously. No parameter sweep.
- Sleeve B: three continuous Harvester v2.1 runs (BTC 20,000 Tier A, ETH 20,000 and BNB 20,000 Tier B; `step_pct` 0.025 BTC / 0.040 ETH, BNB; K 0.5), 80/20 wallet sweep. Sleeve A also sweeps 80/20 (`profit_to_wallet` 0.80).
- Aggregator on a synchronized hourly ledger: operating equity, Cash-Flow Wallet, optional Earn overlay on unencumbered Sleeve B USDT (`earn_apr` 0.00 and 0.035; simple interest accrued hourly, swept monthly), on the Sleeve B safety buffer only; Sleeve A idle reserve reported separately.
- Portfolio gates: equity MDD ≤ 25%; operating capital ratio ≥ 0.75 throughout and final integrity (operating equity + wallet) / initial ≥ 1.00; annualized wallet yield ≥ 6.0% (both `earn_apr`) and ≥ 4.5% under 1.5× fee + slippage; ≥ 80% of active UTC months with positive net wallet inflow.
- `reports/barbell-portfolio-v1/PLAN.md` committed before the run, disclosing the post-hoc use of the seen span 2021-11-22 → 2025-12-15. Foreground runs only. No hold-out file is loaded (2017–2021, the 8 unseen Tier B altcoins, 2025-12-22 → 2026-12-22).
