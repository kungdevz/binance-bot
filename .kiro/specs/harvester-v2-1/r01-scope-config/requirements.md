# R1 – Scope, constants and config: requirements

Section R1 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. v2.1 SHALL be spot only, backtest only, in the existing package `grid_bot/strategy/harvester/`; v2.0 behavior and results SHALL stay reproducible (default `version = "2.0"`, v2.0 config hashes unchanged).
2. `HarvesterConfig.version = "2.1"` SHALL select the v2.1 tiers: Tier A (BTC) α_init 0.10, M 5 lots, α_main 0.25, N_main 25, floor 0.40, α_rec 0.10, N_rec 8, δ_rec 0.03, α_buf 0.55; Tier B (ETH, BNB and the hold-out alts) α_init 0.08, M 4, α_main 0.22, N_main 22, floor 0.30, α_rec 0.10, N_rec 8, δ_rec 0.04, α_buf 0.60. Capital 10,000 USDT per coin.
3. The shares SHALL sum to 1 per tier (test); coin exposure at cost SHALL never exceed 1 − α_buf.
4. Gate constants SHALL depend on the version: v2.1 yield ≥ 5.0%/yr, stress yield ≥ 4.0%/yr, MDD ≤ 25% (stretch 20%), integrity ≥ 1.00, ≥ 75% active months, tie band 0.5 pp (v2.0: 8% / 6%).
5. The import ban of v2 SHALL stay in force.
6. For version 2.1, D_ATR SHALL be (Close − VWAP_7d) / ATR_1d with VWAP_7d = Σ(P_typ × V_quote) / Σ(V_quote) over 168 hourly bars, P_typ = (H + L + C) / 3 (user decisions 1 and 2); version 2.0 keeps its indicators.

## Acceptance result (2026-12-25)
All R1 criteria met: tests `tests/test_harvester21_r01_config.py` (14) plus the 106 v2.0 tests pass; the data-only diff is in [design](design.md) "As built".
