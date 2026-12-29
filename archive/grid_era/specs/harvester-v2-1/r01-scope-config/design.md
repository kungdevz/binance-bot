# R1 – Scope, constants and config: design

Section R1 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Constants (PDF section 2, 10,000 USDT per coin)
| | Tier A (BTC) | Tier B (ETH, BNB, hold-out alts) |
|---|---|---|
| α_init / USDT | 0.10 / 1,000 | 0.08 / 800 |
| base lots M | 5 × 200 | 4 × 200 |
| α_main / USDT, N_main | 0.25 / 2,500, 25 rungs | 0.22 / 2,200, 22 rungs |
| floor f = P_floor / P0 | 0.40 (−60%) | 0.30 (−70%) |
| α_rec / USDT, N_rec | 0.10 / 1,000, 8 slots × 125 | 0.10 / 1,000, 8 slots × 125 |
| δ_rec | 0.03 | 0.04 |
| α_buf / USDT | 0.55 / 5,500 | 0.60 / 6,000 |
| max coin exposure at cost | 45% | 40% |
| step_pct candidates | 0.015, 0.025, 0.035 | 0.025, 0.040, 0.055 |
| K candidates | 0, 0.5 | 0, 0.5 |
Rung spacing: 1 − 0.40^(1/25) = 3.60% (A), 1 − 0.30^(1/22) = 5.33% (B).

## Code change map (PDF step → file)
| PDF | Today (v2.0) | v2.1 change |
|---|---|---|
| §2 constants | `tiers.py` `Tier` (x_init, grid, n_rungs, floor, base_lots) | add α_rec, N_rec, δ_rec to `Tier`; new `TIER_A_V21`, `TIER_B_V21`; `tier_of(symbol, version)`; keep v2.0 tiers |
| config | `config.py` | `version` field, omitted from `to_json` when "2.0" (keeps old hashes); `tier` property by version |
| §3 steps 1–2 | `session.py` entry, `engine.py` | unchanged logic, new partition (buffer 55% / 60%) |
| §3 steps 3–5 | `ladder.py` | N_main 25 / 22, floor 0.40 / 0.30, M 5 / 4, recycler slot notionals |
| §3 step 6 | – | new `recycler.py` + engine hooks (R3) |
| §3 step 7 | `session.py` sell-out | recycler lots in the sell-out test; sinking-fund unlock (R4) |
| §3 step 8 | `metrics.py` | version-dependent thresholds (R5) |

## Indicator decisions (user, 2026-12-25)
- D_ATR denominator: ATR_1d (as v1 / v2.0). VWAP_7d = Σ(P_typ × V_quote) / Σ(V_quote), P_typ = (H + L + C) / 3: a new function `indicators21.vwap_typ_quote` (the v2.0 `compute_indicators` path stays unchanged) and `d_atr_21(df)` using it with the existing ATR_1d and the same "closed bars only" visibility rule.
- The formula differs from the manual's primary (Σ V_quote / Σ V_coin). Weights ∝ P² × V_coin, so it is slightly above the exact average cost. R1 reports, on the calibration files and without any strategy run, the mean and the 99th percentile of |D_ATR(v2.1) − D_ATR(v2.0)| and the share of bars whose entry-zone membership [−2.2, 0] differs.
- Recycler P_ref uses the same VWAP_7d.
- Gate thresholds were lowered from 8% / 6% to 5% / 4% after the v2.0 R8 result was seen (R6 disclosure).
- Analytical drawdown bound: see R2 (accepted).

## As built (2026-12-25, commit `1e2ca40`)
- `tiers.py`: `Tier` gains `rec`, `n_rec`, `delta_rec` (default 0, so v2.0 tiers are unchanged). `TIER_A_V21`, `TIER_B_V21`, `TIERS` by version, `VERSIONS`, `tier_of(symbol, version="2.0")`. Exposure ceiling = x_init + grid + rec.
- `config.py`: `version` ("2.0" default), validated against `VERSIONS`. `to_json` drops `version` when "2.0", so the 18 R8 PLAN hashes stay valid (tested against `reports/harvester-calibration/PLAN.md`). `candidates(symbol, period, version)`.
- `indicators21.py`: `vwap_typ_quote`, `indicators_v21` (replaces only `vwap_168` and `d_atr`), `indicators_for(cfg, df)` (v2.0 returns `compute_indicators` unchanged), `zone_diff`. `session.run` and `metrics.assess` call `indicators_for`. Import rule: only `pyramid.indicators` is used from v1.
- `grid_bot/tools/harvester_data.py vwapdiff`: calibration files only, no strategy run; writes `reports/harvester-v2-1/vwap_diff.{json,md}`.
- Implemented as `indicators_v21` (frame-level) instead of a separate `d_atr_21` function; same result.

### Measured difference (calibration files, data only)
| coin | mean abs ΔD_ATR | p99 | max | VWAP ratio v2.1/v2.0 | zone membership changed |
|---|---|---|---|---|---|
| BTCUSDT | 0.0213 | 0.1485 | 0.231 | 1.00092 | 0.64% |
| ETHUSDT | 0.0273 | 0.1811 | 0.369 | 1.00160 | 0.95% |
| BNBUSDT | 0.0221 | 0.1472 | 0.312 | 1.00110 | 0.75% |
Conclusion: the VWAP choice moves D_ATR by about 0.02 on average and the entry zone by under 1% of bars. It is not a material rule change.
