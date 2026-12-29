# R7 – Locks: requirements

Section R7 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Buys SHALL lock when ADX_4h ≥ 25 and rising with −DI > +DI, or when D_ATR < −2.5.
2. Sells SHALL lock when ADX_4h ≥ 25 and rising with +DI > −DI, or when D_ATR > +2.5.
3. Unlock SHALL require |D_ATR| ≤ 2.5, ATR_4h ≤ 1.15 × its 50-bar mean, and either ADX < 22 or ADX falling for 2 bars. A direct switch between the two locks SHALL be allowed; the price-shock rule has priority.
4. Levels skipped during a lock SHALL be queued and filled as one taker order at the next trigger after unlock.
5. State SHALL be decided at a bar's close and apply from the next bar.
