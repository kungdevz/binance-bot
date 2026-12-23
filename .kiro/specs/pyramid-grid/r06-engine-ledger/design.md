# R6 – Engine core and ledger: design

Section R6 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Config
`grid_bot/strategy/pyramid/config.py` (owned by this section): `PyramidConfig` dataclass with every parameter and its manual default (capital 1,000 USDT, X 0.5, W, k, c, K, M_min, δ, fees, slippage constants, ADX thresholds, symbol filters from R4). Frozen; a run's config is hashed (SHA-256 of its sorted JSON) and the hash is stored with every result.

## State kept by the engine
cash, wallet, anchor P0, layer index p (0 at P0; −1 per buy, +1 per sell), triggers S and B, schedules Q_buy[1..N_buy], Q_sell[1..N_sell], and inventory:
- **base inventory**: coin from the base position and from merges, with its total cost (USDT, fees included);
- **lot stack**: one lot per grid buy, each with its level, net coin and cost (cash paid). Last in, first out.

## Trailing triggers (manual §4)
- Start: S = P0 / (1 − M), B = P0 × (1 − M).
- Sell fill at S: S ← S / (1 − M); B ← S_filled × (1 − M); p += 1.
- Buy fill at B: B ← B × (1 − M); S ← B_filled / (1 − M); p −= 1.

## Order size by layer
- **Buy** when p ≤ 0: Q_buy(1 − p) coin, priced at B. When p > 0 (price above the anchor after sells): rebuy the quantity sold at that level, Q_sell(p).
- **Sell** when p < 0: the top lot of the stack (its net coin, so the buy fee taken in coin is respected). When p ≥ 0: Q_sell(p + 1) from base inventory.
- Beyond the last layer that side stops until the grid resets (R8).
- Caps: a buy is capped by cash (cost incl. nothing extra: fee is taken in coin); a sell by the coin it sells from. A capped buy creates a smaller lot; a capped sell leaves the rest of the lot on the stack. Then rounding (R4); below minimum notional the order is skipped and counted.

## Realized PnL and wallet (manual §4 "net spread profit")
- Sell of a lot: realized = proceeds − lot cost, where proceeds = Q × S × (1 − f). This is the spread of that buy/sell pair after both fees.
- Sell from base inventory: realized = proceeds − Q × base average cost.
- Wallet: wallet += max(0, realized); cash −= the same amount. A negative realized stays in cash (it is a loss of the grid, not of the wallet). The wallet never pays for main-grid buys.
- Rebuy at p > 0 (after base sells): coin goes back to base inventory at its cash cost.

## Ledger identity
equity = cash + wallet + coin × close (coin = base + all lots).
equity_end − capital = Σ realized + (coin × close − cost of remaining coin), to 0.01 USDT. Reported as `cashflow_gap`.

## I/O split
`PyramidGridEngine` emits order intents (side, price, quantity, kind = grid | base | bulk) at each bar close; `BacktestPyramidIO` turns them into fills with `fills.py` during the next bar. In this section the state is forced to ACTIVE (S1).

## Rules
- No imports from `grid_bot/base_strategy.py` or `grid_bot/database/` (checked by a test).
- Deterministic: same input and config give byte-identical results.
- Speed: pure Python over precomputed indicator arrays; 5 years of 1h bars in < 5 s.
