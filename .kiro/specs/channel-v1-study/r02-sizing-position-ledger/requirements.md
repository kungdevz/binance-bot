Spec index: [README](../README.md). Source: `docs/TREND_CHANNEL_V1_SPEC.md` sections 4 and 5.1.

# R2 Requirements: sizing, position lifecycle, sleeve ledger

1. Sizing (4.1, Attempt 2): `P_entry = Open*(1+s)`, `Delta = min(max(P_entry - (sweep_low - 0.50 ATR), 0.80 ATR), 1.50 ATR)`, skip when `(TP_blend - P_entry)/Delta < 1.40`, `(TP1 - P_entry)/P_entry < 0.025` or `TP2 <= TP1`; `Q_gross = floor_step(min(budget/P_entry, R_unit/Delta))`; reject below `minQty` / `minNotional`.
2. Base-coin fee: buy cash cost = `Q_gross * P_entry`; coins received `Q_net = Q_gross (1 - f_taker)`; sells pay `f_taker` in USDT.
3. Exits: TP1 half (or 100% when the remainder violates filters), TP2 for the rest, stop (gap and intrabar) evaluated before targets, monotonic breakeven ratchet, 240h time stop, macro breakdown exit, preempt exit.
4. Dust: sell quantities are floored to `stepSize`; the remainder per symbol is carried and sold with the next final exit of that symbol. Coin conservation includes dust.
5. Sleeve ledger: `C_op`, `W_cf`, profit sweep (50% of net profit when `Pi_net >= 2.5 R_unit` and `E_op > C_0`), cash identity `|(C_op + W_cf) - (C_0 + sum net_proceeds - sum entry_cost)| <= 1e-9`.
