# R3 – Sub-floor elastic recycler: requirements

Section R3 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Capital C_rec = α_rec × C_op SHALL be split into N_rec independent slots of q_rec = C_rec / N_rec, each IDLE → ARMED_BUY → HOLDING_LOT → IDLE.
2. Slots SHALL quote only while Close_t < P_floor and −2.2 ≤ D_ATR(t) ≤ 0; the reference is P_ref(t) = min(P_floor, VWAP_7d(t)) and slot j targets P_ref × (1 − j × δ_rec), j = 1..N_rec.
3. An unfilled ARMED_BUY SHALL be re-quoted only when its target has drifted by at least δ_rec; a target within 0.5 × δ_rec × P_target of any held recycler lot's buy price SHALL not be placed (anti-stacking).
4. A filled slot SHALL post one maker sell at ceil(P_buy × (1 + step_pct) / tick) × tick, never cancelled and never stopped out.
5. When Close_t ≥ P_floor, unfilled ARMED_BUY orders SHALL be cancelled to IDLE; HOLDING_LOT lots wait for their sell.
6. The recycler SHALL obey the v2 order rules: fills from the bar after creation, maker penetration δ, buy fee in coin, 80/20 split of each profitable close, gap fills at the open as taker.
7. Recycler capital SHALL never exceed C_rec and shall be part of the buffer-invariant accounting (R2).
