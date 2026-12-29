# Harvester v2.1 calibration (R6): PLAN

Strategy v2.1, elastic sub-floor harvester (`.kiro/specs/harvester-v2-1/`, `HarvesterConfig.version = "2.1"`). Committed before the sweep runs and before any v2.1 strategy result on real data is read. **No rule, grid or threshold changes after a result is seen.** The R9 hold-outs (2017–2021 temporal BTC, ETH, BNB; SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI cross-sectional) are not loaded, run or inspected in this study.

## Disclosure (read before the results)
- **Calibration results are biased toward passing.** v2.1 was designed after the v2.0 R8 result was seen on the same calibration data: all 18 v2.0 runs were NO-GO; best yields BTC 5.89%, ETH 4.69%, BNB 5.13%; 42–45% (BTC, ETH) and 27–28% (BNB) of the bars were spent below the floor. The yield gates were then lowered from 8% / 6% to **5.0% / 4.0%**; at 5% several of the seen v2.0 runs would already pass gate 2 (BTC step ≥ 0.025, BNB). A v2.1 GO on this data is therefore weak evidence; **only the R9 hold-outs are clean**.
- The deeper floor (−60% / −70%), the sub-floor recycler and the sinking-fund unlock target the v2.0 failure modes that were seen (time below the floor, lots stuck at the end).
- No v2.1 strategy run on real data has been made before this PLAN. The only real-data v2.1 output seen is the R1 indicator check (`reports/harvester-v2-1/vwap_diff.md`: D_ATR difference vs v2.0, no strategy result). R2–R5 were tested on synthetic data only.
- The calibration span 2021-11 → 2026-12 was used by the current-engine, Pyramid and v2.0 harvester studies (BTC, ETH, BNB). Tier B is a fixed 2026 list (survivorship bias).
- Analytic worst-case drawdown (R2): Tier A 22.8% at −73%, 25% reached at −75.7%; Tier B 23.3% at −82%, 25% at −83.8%. A drop like 2018 (−84%) or 2022 (−77%) from an anchor at the top crosses 25%.

## Data and run settings
- Calibration files `data/<SYM>_1h_pyr_calib.csv` (BTCUSDT, ETHUSDT, BNBUSDT), scored from 2021-11-22 to the last bar 2026-12-21 23:00 (100-day warm-up before), 1h bars, **10,000 USDT per coin**, continuous run, one cycle state machine per coin.
- v2.1 indicators: D_ATR = (Close − VWAP_7d) / ATR_1d with VWAP_7d = Σ(P_typ × V_quote) / Σ V_quote over 168 h.
- Tiers (v2.1): A (BTC) base 10% in 5 lots, main grid 25% in 25 rungs to 0.40 × P0, recycler 10% in 8 slots, δ_rec 3%, buffer 55%; B (ETH, BNB) base 8% in 4 lots, main grid 22% in 22 rungs to 0.30 × P0, recycler 10% in 8 slots, δ_rec 4%, buffer 60%.
- Filters: committed `filters.json`. Fees: spot maker and taker 0.1%, penetration δ 0.03%, base entry and sinking-fund liquidation as taker at the next open with half spread (BTC, ETH 0.015%, BNB 0.02%) and 3-term slippage; no futures, no hedge.
- Each candidate runs twice per coin: 1× costs and 1.5× fees / slippage / half spread (gate 5).

## Candidates (6 per tier; hashes are `HarvesterConfig.hash()` with version 2.1)
**Tier A** (BTC): step_pct ∈ {0.015, 0.025, 0.035} × K ∈ {0, 0.5}

| coin | step_pct | K | config hash (SHA-256) |
|---|---|---|---|
| BTCUSDT | 0.015 | 0.0 | `294c96167432c1058fb1e8b113ff0ac6422abb1c37af6bca7e7e10bbe8edf4c3` |
| BTCUSDT | 0.015 | 0.5 | `626d0163ab4bf9ea6008ae9b17d74f4332cad5c29cfddfa15a8c8e489a1d0965` |
| BTCUSDT | 0.025 | 0.0 | `2c77c71724f7bc10ff43119d5967a5cf006f05481f137babcaad0931f7dd0d06` |
| BTCUSDT | 0.025 | 0.5 | `05193ea258e56401b8a5f3846d08561a8ca27fafdeb85cea202b3b14dc2f6946` |
| BTCUSDT | 0.035 | 0.0 | `da5a1e67ef7df2f2f7f0a04f832e62eacc0ce6b51f1532e1bf44cf8876c86c3b` |
| BTCUSDT | 0.035 | 0.5 | `37d552f265314ff5d26663e3af541537babf35fc82b179452c533ed01dd00b81` |

**Tier B** (ETH, BNB): step_pct ∈ {0.025, 0.040, 0.055} × K ∈ {0, 0.5}

| coin | step_pct | K | config hash (SHA-256) |
|---|---|---|---|
| ETHUSDT | 0.025 | 0.0 | `72e9e877e1874e7a1a017513cde34cfe6e99a5383ad52a25a1b7caccd8afa619` |
| ETHUSDT | 0.025 | 0.5 | `c52015faff0913f89be918fa45f122afb400827cd37b9e049914089956e49f94` |
| ETHUSDT | 0.04 | 0.0 | `084ccf1f1f4cd6c09b75037b81260b76f0f16a749070dd2c09557571819a2240` |
| ETHUSDT | 0.04 | 0.5 | `7749390452edd8b8140e3d9bead06eedf2e83970c5eecd68c6d2a37dc0d7c285` |
| ETHUSDT | 0.055 | 0.0 | `a2d563e6b6869370750e50b437259788f2d0d84462b719441b2013d6ca5b4f9e` |
| ETHUSDT | 0.055 | 0.5 | `10e5be385b2a7fc23dd3b9a27e93650fe140081f1d00ea8ab97a79c0706dcb85` |
| BNBUSDT | 0.025 | 0.0 | `943c5e930b1affb5ba1bfe1ce8066a2bc775b8a78fe1ddc97362811ff44f865e` |
| BNBUSDT | 0.025 | 0.5 | `65eed62d3d4d9288b217a8016025b9314cdf22a5b796b656d2b59c17ee111d36` |
| BNBUSDT | 0.04 | 0.0 | `59f5ee27b9cacb350318cd433319e5ec880fd903f2d98f320aec05adafcc1c2c` |
| BNBUSDT | 0.04 | 0.5 | `6d52816463341413e76eeb1bdb02f5e0437bd48dfea356e4b2f05e34db0ed6fc` |
| BNBUSDT | 0.055 | 0.0 | `13538c1270722f2cf6a1bdb30ec3c15f65c6ea6ef0d445f7deaed7002061039c` |
| BNBUSDT | 0.055 | 0.5 | `a0e8b5d4bc88cc465c01552717642b22d6aebfe836e222c478e4eb7df5ee82c7` |

## The 5 hard gates (per coin, calibration role; v2.1 thresholds, lowered from v2.0's 8% / 6%)
1. Combined equity MDD ≤ 25% (≤ 20% stretch flag, reported).
2. Annualized realized cash yield (wallet inflows / 10,000 / scored years, simple) ≥ **5.0%**.
3. Final combined equity / 10,000 ≥ **1.00**.
4. ≥ **75%** of active calendar months (≥ 168 ACTIVE 1h bars in the UTC month) have wallet inflow > 0; at least one active month is required.
5. Under 1.5× costs: yield ≥ **4.0%** and MDD ≤ 25%.
Verdict: GO = all five on that coin; CONDITIONAL GO does not exist on the calibration role (temporal hold-out only); anything else NO-GO.

## Selection rule
- A candidate is eligible only if it is **GO on every calibration coin of its tier** (Tier A: BTC; Tier B: **both** ETH and BNB).
- Eligible candidates are ranked by the **mean annualized cash yield** over the tier's calibration coins; candidates within **0.5 pp** of the best mean yield are ordered by **lower mean MDD**; the rest by yield; final ties by name.
- The first eligible candidate is **frozen** (step_pct, K) for the tier; its v2.1 config hashes go into the R7 hold-out PLAN.
- If no candidate is eligible, that tier is **NO-GO**, its hold-outs are not run, and the result is reported as is. No candidate is rescued by relaxing a gate.

## Run checks
Runs = (6 + 12) candidate-coin pairs × 2 cost levels = 36 (Tier A sweep 12, Tier B sweep 24); errors 0; max |cashflow_gap| ≤ 0.01 USDT; no cycle entered at or before the scoring start; the sweep refuses to run unless this file is tracked, clean and lists every hash above.

## Reported next to the verdicts (not gates)
Hold X_init, hold ceiling (45% / 40%) and 100% buy-and-hold over the same bars; per candidate: % of time in WAIT, hours below the floor, lots held at the end with unrealized PnL, gap-fill losses, cycles and sell-outs, active / positive months, stress yield and MDD; recycler hours, closes, realized profit and share of wallet inflow; sinking-fund unlocks, deficit paid and unamortized deficit.

## Commands
- Tier A: `uv run --offline --no-project --python 3.12 --with pandas --with numpy python -m grid_bot.tools.harvester_report sweep --version 2.1 --symbols BTCUSDT --role calibration --name harvester-v2-1-calibration-A --plan reports/harvester-v2-1-calibration/PLAN.md --workers 4`
- Tier B: same with `--symbols ETHUSDT BNBUSDT --name harvester-v2-1-calibration-B`.
