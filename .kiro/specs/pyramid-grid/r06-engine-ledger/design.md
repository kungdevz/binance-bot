# R6 – Engine core and ledger: design

Section R6 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## State kept by the engine
cash, coin, avg_cost (USDT per coin, fees included), wallet, anchor P0, layer index p (0 at P0; −1 per buy, +1 per sell), triggers S and B, schedules Q_buy[·], Q_sell[·].

## Trailing triggers (manual §4)
- Start: S = P0 / (1 − M), B = P0 × (1 − M).
- Sell fill at S: S ← S / (1 − M); B ← S_filled × (1 − M); p += 1.
- Buy fill at B: B ← B × (1 − M); S ← B_filled / (1 − M); p −= 1.

## Order size by layer
- Sell when p ≥ 0: Q_sell(p + 1). Sell when p < 0: the lot bought at that level, Q_buy(−p).
- Buy when p ≤ 0: Q_buy(1 − p). Buy when p > 0: the lot sold at that level, Q_sell(p).
- Beyond the last layer the side stops (no order) until the grid resets.
- Each size is capped by available cash (buy) or coin (sell), then rounded (R4).

## Ledger and wallet
- Buy: cash −= Q × price; coin += Q × (1 − f); avg_cost updated with the cash paid.
- Sell: proceeds = Q × price × (1 − f); realized = proceeds − Q × avg_cost; cash += proceeds; then wallet += max(0, realized) and cash −= the same amount.
- Wallet money never returns to the main grid (requirement R6.3).
- Equity = cash + coin × close + wallet.
- Identity per run: equity_end − capital = Σ realized + coin × (close − avg_cost), to 0.01 USDT. Reported as `cashflow_gap`.

## I/O split
`PyramidGridEngine` emits order intents; `BacktestPyramidIO` turns them into fills with `fills.py`. In this task the state is forced to ACTIVE (S1).

## Speed
Pure Python loop over bars with precomputed indicator arrays; target < 5 s for 5 years of 1h bars.
