# R4 – Cycle end: sell-out, sinking-fund unlock, compounding: requirements

Section R4 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. A cycle SHALL end by organic sell-out only when no base lot, main lot or recycler lot is held (dust below minNotional ignored); armed main and recycler buys are then cancelled and the reserve rolls into operating cash as in v2.
2. Sinking-fund unlock SHALL be evaluated at each closed 1h bar of an ACTIVE cycle: D_ATR(t) > 0, 1 ≤ |Held_all| ≤ 4 lots, L_rem(t) > 0 and R_op ≥ 1.10 × L_rem(t), with L_rem = max(0, Σ cost_k − Σ Q_k × Close_t × (1 − τ_taker − s_slip(t))).
3. When it fires, the remaining lots SHALL be sold as one taker order at Open_{t+1} (with slippage), all resting orders purged, the deficit paid from the reserve only (the wallet is never touched), and the system SHALL return to WAIT.
4. Next-cycle capital SHALL be C_op,next = cash + reserve after the deficit (= C_op,prev + R_op − L_realized); the wallet stays segregated.
