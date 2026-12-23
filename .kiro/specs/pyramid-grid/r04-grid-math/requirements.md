# R4 – Grid math: requirements

Section R4 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Range R = k/2 × NATR_w; top T = P_mid / (1 − R); bottom D = P_mid × (1 − R).
2. Spacing M = max(0.8%, 0.65 × ATR_4h / P_mid).
3. Layer counts N_buy and N_sell SHALL use the manual's log formula.
4. Pyramid sizes Q(i) = Base_Qty × (1 + K·i). Before rounding, the sizes on each side SHALL sum exactly to the available cash or coin; after rounding, to at most that amount.
5. Quantities SHALL be floored to `stepSize` and prices rounded to `tickSize`. If layer 1 is below the minimum notional, M SHALL be widened (manual §3.4); single orders still below it are skipped.
6. Tests SHALL reproduce the manual's Case 2. Where Case 2 differs from the formulas, the formulas win and the difference is recorded in the design.
