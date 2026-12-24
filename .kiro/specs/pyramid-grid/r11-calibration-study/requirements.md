# R11 – Calibration study: requirements

Section R11 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Tuned settings: W ∈ {80, 168, 336, 720} h, k ∈ {1.6, 2.0, 2.5}, K ∈ {0, 0.2} (K_buy = K_sell = K): 24 settings per coin.
2. Fixed at manual defaults: c 0.65, ADX lock 25 / unlock 22, shock 2.5, fee floor 0.8%, δ 0.03%, X 0.5, ATR/ADX period 14.
3. `PLAN.md` SHALL be committed before any result is read.
4. The winner SHALL be the highest rubric score that is not auto-rejected, on the stitched out-of-sample result.
5. All runs SHALL show 0 errors and a 0 cash-flow gap.


## Amendment 2026-12-24: manual alignment (user decision)
6. c ∈ {0.5, 0.65, 0.8} and θ_lock ∈ {22, 25, 28} (θ_unlock = θ_lock − 3) SHALL be calibrated with W, k and K: 216 settings, selected per coin on each train window; a window whose best setting has train return ≤ 0 SHALL stay flat in USDT.
