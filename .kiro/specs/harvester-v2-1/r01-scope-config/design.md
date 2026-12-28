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

## Discrepancies inside or against the PDF (agent defaults; please confirm)
1. **D_ATR denominator.** The PDF text gives D_ATR = (Close − VWAP_7d) / ATR_4h, while its own table calls the entry filter "identical baseline" to v1 / v2.0 and the manual uses ATR_1d. They differ by about 2.4× in price distance. Default: keep ATR_1d (code unchanged).
2. **VWAP.** The PDF defines VWAP_7d with the typical price × base volume (the manual's fallback); the code uses exact USDT quote volume (the manual's primary). Default: keep quote volume.
3. **Gate thresholds** 8% / 6% → 5% / 4% were set after the R8 result was seen (see R6 disclosure).
4. **Drawdown bound numbers** do not reproduce (R2).
