# R4 – Lot engine, fills and wallet: requirements

Section R4 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Each downside rung i SHALL have one resting limit buy at P_buy[i] while it holds no lot; once filled, it SHALL hold one lot and one paired limit sell at P_sell[i]; once that fills, it SHALL re-arm its buy at P_buy[i] with the same q_usdt[i].
2. The 5 base lots SHALL be bought at the anchor and each SHALL rest as a limit sell at P0 × (1 + m × step_pct); a sold base lot SHALL NOT be re-bought within the cycle.
3. Resting sells SHALL never be cancelled by any trend or volatility condition.
4. Fills SHALL use v1 R5 rules: maker fill with 0.03% penetration at the order price, gap fill at the next open with taker fee, bar path up O-L-H-C / down O-H-L-C, several fills per bar, no buy and sell of the same lot in one bar, buy fee in coin.
5. On every profitable lot close, net profit (proceeds − lot cost, both fees included) SHALL be split 80% to the segregated Cash-Flow Wallet and 20% to operating cash. The wallet SHALL never fund an order.
6. Ledger: combined equity = operating cash + wallet + coin × close; equity_end − capital = Σ realized + (coin × close − cost of open lots) to 0.01 USDT.
