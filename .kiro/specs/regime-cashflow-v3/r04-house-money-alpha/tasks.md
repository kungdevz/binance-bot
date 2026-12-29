# R4 – House-money alpha futures pod: tasks (Task 4)

Section R4 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 4.0 O1 resolved (user): unlock lot gate counts downside rungs only; L_rem and the exit cover all held lots; regression tests in `tests/test_regime_v3_r03.py`.
- [x] 4.1 Write `alpha_pod.py` (signals, sizing, stops, Chandelier, funding, liquidation, +3R sweep) and wire it into `RegimeV3Session` / `metrics.py`.
- [x] 4.2 Test file `tests/test_regime_v3_r04.py` (synthetic only): long / short breakouts, V_alpha < 100 block, 3× cap and minimums, monotonic 4h ratchet, entry-bar stop, gap stop, funding, 3.0R / 2.999R sweep boundary, wipeout isolation, cost multiplier, alpha off parity, core isolation in a session run.
- [x] 4.3 Run the R1–R4 test files; update README status and CHANGELOG.
