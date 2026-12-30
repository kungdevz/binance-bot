# Trend v1 breadth study: slot-capped multi-coin portfolio PLAN
Status: DRAFT, not frozen. Written before any price row of the new coins was read (only file names, sizes and `data/SHA256SUMS.txt` lines were read). It freezes when the `Run-set hash` line below holds a real SHA-256 and this file is committed with `runs.json`.
Run-set hash: `TBD` (written by the runs builder, task B2, before the run)
Branch: `feature/trend-v1-breadth` (from `main` at `43ca9e1`). Backtest only, public market data only. Parent spec: `docs/TREND_FOLLOWING_V1_SPEC.md`. This is a new line with its own PLAN; the spans of the closed `trend_v1` study (`reports/trend-v1-study/`) stay spent.

## Question
`trend_v1` trades rarely. Does adding liquid Binance TH USDT coins to the same long-only Donchian/Chandelier engine, with a cap of 4 simultaneous positions and a deterministic ranking of simultaneous breakouts, raise the annual trade count and capital utilization without breaking Core MDD, and does that lift CAGR and Profit Factor? Cross-sectional breadth only. No sideways or grid logic.

## Frozen invariants (no sweeps)
- All `trend_v1` signal, stop, exit, fee, slippage and sweep constants are unchanged (`grid_bot/strategy/trend_v1/config.py` `LOCKED`). `w_max` = 0.25, `r_earn` = 0.0, long-only, USDT pairs.
- The 20 existing run configs of `reports/trend-v1-study/runs.json` keep their config hashes byte-identical. The new fields `max_open_slots` and `capital_override` default to `None` and are left out of `to_json()` at the default, the same way `risk_per_trade` is. A test compares all 20 hashes with `runs.json` before any run (B1 gate). `reports/trend-v1-study/*` is not edited.
- Capital is 40,000 USDT in every arm, so arms differ only in universe and slot rule, not in money.

## Step 1 result: Binance TH availability and depth (public `/api/v1`, 2026-12-30 17:40 UTC, one snapshot)
Raw output: `api_probe_raw.txt`. All 11 pairs are `TRADING` on `api.binance.th`. Depth is the sum of price x qty within 1% of mid over the first 100 levels per side; for BTC and ETH the 100 levels span under 0.1%, so their figures are lower bounds. `qvol24h` is the Binance TH 24h quote volume in USDT.

| Pair | Spread bps | Bid depth 1% USDT | Ask depth 1% USDT | qvol24h USDT |
|---|---|---|---|---|
| BTCUSDT | 0.00 | 1,172,997 | 1,311,592 | 2,446,083 |
| ETHUSDT | 0.06 | 820,944 | 804,911 | 729,004 |
| BNBUSDT | 2.19 | 2,342,604 | 2,382,920 | 96,386 |
| SOLUSDT | 1.69 | 2,945,863 | 1,592,835 | 261,829 |
| XRPUSDT | 1.34 | 2,037,397 | 1,936,282 | 455,033 |
| LINKUSDT | 1.35 | 233,530 | 197,770 | 5,608 |
| UNIUSDT | 2.11 | 626,114 | 370,256 | 35,536 |
| AVAXUSDT | 1.80 | 203,300 | 160,214 | 4,404 |
| NEARUSDT | 4.10 | 834,476 | 350,600 | 421,581 |
| AAVEUSDT | 1.07 | 110,250 | 71,814 | 34,532 |
| SUIUSDT | 1.82 | 808,871 | 699,891 | 21,189 |

Admission rule (frozen now, applied once to this snapshot): status `TRADING`, spread <= 5 bps, both 1% depths >= 50,000 USDT (5x the 10,000 USDT cap of one position at C_0 = 40,000), and `qvol24h` >= 20,000 USDT (2x one position). LINKUSDT (5,608) and AVAXUSDT (4,404) fail the volume test: a 10,000 USDT entry is larger than their whole daily Binance TH turnover. They are excluded and reported, not tested. SUIUSDT passes by a thin margin (21,189). The 24h volume is one day; the rule is not re-run on other days.

Admitted universe: BTC, ETH, BNB, SOL (baseline) + XRP, UNI, NEAR, AAVE, SUI = 9 coins (inside the 8 to 10 request).

## Engine additions (task B1, tests first, hash-neutral)
1. `TrendV1Config.max_open_slots: Optional[int] = None` and `capital_override: Optional[float] = None`. `None` keeps today's behavior and today's hashes.
2. Slot rule at each 00:00 UTC execution: free slots = `max_open_slots` minus open positions. Entry candidates are the coins whose entry signal fired at the 23:00 UTC close. Sort by `ER_14d` descending (value from the same completed day); tie, then symbol name ascending. Take the first `free slots`. Rejected candidates are not queued and not retried; they re-qualify only if their signal holds on a later evaluation. A rejection is logged as `slot_full` with the coin and its `ER_14d`.
3. Per-position size is unchanged: `R_unit = risk_per_trade x E_op`, `w_max` cap 0.25, cash check as today. With 4 slots x 0.25 the book can never exceed 100% invested.
4. No look-ahead: `ER_14d`, ATR and Donchian use bars up to the 23:00 UTC close only.

## Cohorts and arms
Scoring window rule is the P2 rule: `score_from` = 00:00 UTC of the day after the first 120 complete UTC days of the common hours of the cohort's coins; end exclusive 2026-12-22; frames cut and aligned before anything is computed.

| Cohort | Coins | Decisive |
|---|---|---|
| B1 | BTC, ETH, BNB, SOL, XRP, UNI, NEAR, AAVE (8) | yes |
| B2 | B1 + SUI (9; SUI history is shorter, so the common window starts later) | no |

Arms per cohort (each at cost 1.0x and 1.5x, `r_earn` 0.0, C_0 = 40,000):

| Arm | Coins | max_open_slots | risk_per_trade |
|---|---|---|---|
| A1 | BTC, ETH, BNB, SOL, same window | None (baseline) | 0.01 |
| A2 | same | None (baseline) | 0.02 |
| X1 | cohort coins | 4 | 0.01 |
| X2 | cohort coins | 4 | 0.02 |

Runs: 2 cohorts x 4 arms x 2 costs = 16. Arms A1 and A2 are re-run on each cohort's window so every comparison uses the same scored dates. Baseline A1 on its own P2 window must also reproduce `reports/trend-v1-study/results.json` run `P2:e0.000:x1.0` to the cent when given the P2 window (B1 gate; a mismatch stops the study).

## Metrics (per run, from the existing ledger and `metrics.py`; new ones defined here)
- Annual trade count = closed trades / scored years.
- Capital utilization = time-weighted mean of (sum of open position market value / total equity) over scored hours.
- Net CAGR, Core MDD, Profit Factor, Calmar, I_op min / end, conservation gap: as defined in `metrics.py` and the spec.
- Also reported: `slot_full` rejection count, per-coin trade count and PnL share, max concurrent positions.

## Decision rule (proposed; user may amend before the hash is written)
ADVANCE to a paper-profile spec iff, on decisive cohort B1, for at least one of X1 or X2 (risk matched to A1 or A2 respectively):
1. Existing hard gates pass at 1.0x and 1.5x: Core MDD <= 0.20 / 0.22; CAGR >= 0.15 / 0.12; Calmar >= 1.00; PF >= 1.60 / 1.40; I_op min >= 0.85 and end >= 1.00; conservation <= 1e-9, 0 errors.
2. Annual trade count >= 1.5x the matched baseline arm, and capital utilization above the matched baseline arm.
3. CAGR at 1.0x >= matched baseline CAGR and Core MDD at 1.0x <= matched baseline MDD + 0.03.
Otherwise NO-GO and the line closes. B2 and per-coin attribution are reported only. Because X1 and X2 are two looks, a pass needs both gates 1 to 3 on the same arm; no other combination is read.

## Disclosure
The `*_1h_harv_xs.csv` files of the 7 new coins and `SOLUSDT_1h_harv_xs.csv` belong to the archived grid-era studies and count as seen (`docs/BACKTEST_RESULTS.md` sections 11 to 14). The 2021-2026 window is not unseen data. The spent closed-line results (`trend_v1` CAGR 4.2% on P2 at 4 coins, MDD <= 7.6%) are known, so the study is a hypothesis about trade frequency, not a blind test. The liquidity snapshot is current (2026-12-30) and says nothing about 2021-2024 liquidity of the added coins; backtest fills use the standard 2 bps slippage regardless. This is a known optimistic bias for the thinnest coins (UNI, AAVE, SUI) and is stated, not modeled.

## Data files (SHA-256 from `data/SHA256SUMS.txt`, verified again at run time)
| Symbol | File | SHA-256 |
|---|---|---|
| BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |
| SOLUSDT | `data/SOLUSDT_1h_harv_xs.csv` | `cb9d8808c493c2250576ce98b128e09383abf94fdd9457de3605ce09357b613c` |
| XRPUSDT | `data/XRPUSDT_1h_harv_xs.csv` | `96e6fc8455c5baf23a65573b3292ad98243c9deb0d139a7257d1800154b7e808` |
| UNIUSDT | `data/UNIUSDT_1h_harv_xs.csv` | `fec3a0803639a0e3322488f5e0b5a8baf2d50418e3f1402ec1170c924b274931` |
| NEARUSDT | `data/NEARUSDT_1h_harv_xs.csv` | `cc2c989a70420406db52674c91c77dcb54cc28293766350dc3a9f5a901b5c0b7` |
| AAVEUSDT | `data/AAVEUSDT_1h_harv_xs.csv` | `8abee3645c09442948ec18d20858f885640069316099043144598e7786fe9ee6` |
| SUIUSDT | `data/SUIUSDT_1h_harv_xs.csv` | `bc968c9f33ea05c4e27c50e5c4cbff47e188797ab1677f48a2bf3e5707a0ec92` |
| LINKUSDT, AVAXUSDT | excluded by the admission rule | not used |

## Task order
B1 engine + tests (hash-neutral, 20-hash test, P2 reproduction) -> B2 runs builder writes `runs.json`, hash into this file, commit -> B3 one foreground run with the `.study_ran` guard -> B4 SUMMARY and `docs/BACKTEST_RESULTS.md` section. No CSV row is read before B2 is committed.
