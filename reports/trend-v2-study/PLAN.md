# Trend v2 (weekly dual-momentum rotation): one-shot study PLAN

Frozen before any price row was read. Spec: `docs/TREND_V2_DUAL_MOMENTUM_SPEC.md`; section M3 in `.kiro/specs/trend-v2-dual-momentum/r03-one-shot-study/`. Backtest only, public market data only.

Run-set hash: `9744ddb1f9688e839672a2304e218e24b99f19e4606616f2217d72d59a8980d5`

Runs: 10. `run` refuses unless this file and `runs.json` are tracked and clean, this file holds the hash above, the run set rebuilt from the current code and data has the same hash, and no `.study_ran` marker exists. A rerun needs `--force --reason "..."` and is appended to the marker.

## Rules (no sweeps)
- Every strategy constant is locked in `grid_bot/strategy/trend_v2/config.py` and the spec; the CLI accepts none. Zero parameter sweeps.
- Venue: Binance TH spot, Crypto/USDT pairs, long-only. No Earn: `r_earn` = 0.0 in every run.
- Two runs per cohort: cost 1.0x (gate baseline) and 1.5x (stress). Taker fee 0.10% (0.0010 and 0.0015), slippage 2 bps per side (0.0002 and 0.0003).
- Capital: `C_0` = 10,000 USDT total per cohort, shared across its coins; at most 2 coins held, each at most 0.48 of equity.
- Decisions use data known at the 23:00 UTC close and fill at the next bar open. Weekly evaluation on Sunday 23:00 UTC, fills Monday 00:00 UTC. (Live scheduling: 23:05 UTC is a pre-close health and preview check with zero orders; evaluation and orders at 00:00:05 UTC.)
- Warm-up and zero pre-score fills: `score_from` = 00:00 UTC of the day after the 100th complete 24-bar UTC day of the earliest-listed coin of the cohort (U1, C1, C2, A1); the first scored bar is the first existing union bar at or after it. The portfolio is 100% USDT at `C_0` until then and no order fills before `score_from`: a Sunday 23:00 UTC signal fills only if the next bar is at or after `score_from` (the Sunday just before a Monday `score_from`). F1: indicators warm on all earlier bars, session flat before 2025-12-22 00:00 UTC (the 2025-12-21 23:00 UTC Sunday signal may fill at 2025-12-22 00:00 UTC), bars `< 2026-12-22 00:00 UTC`.
- Later-listed coins join the rotation once `warm_ready`; the union of hourly timestamps is used, nothing is truncated to the shortest history. Duplicate `Time` rows are dropped (counted).
- Cohort windows end before `end_exclusive` (when set); frames are cut before any indicator is computed.

## Gates (`r_earn` 0.0, cost 1.0x base and 1.5x stress)
1. Core MDD <= 0.20 (1.0x), <= 0.22 (1.5x).
2. I_op min >= 0.80 and I_op end >= 1.00 (1.0x run).
3. Total net CAGR >= 0.15 (1.0x), >= 0.12 (1.5x).
4. Calmar >= 1.00 and profit factor >= 1.50 (1.0x); profit factor >= 1.35 (1.5x).
5. Book and coin conservation gap <= 1e-09 and 0 errors (both runs).

## Verdict rule
GO iff the decisive cohorts U1, C1 and C2 each pass all 5 hard gates (r_earn 0.0, base cost 1.0x and stress cost 1.5x) and every run of the whole run set finished with 0 errors, 0 conservation gaps above 1e-9 and 0 fills before its score_from. A1 and F1 are reported with the same gate flags and do not decide. The report shows X/3 decisive cohorts passed.

## Disclosure
All CSV files in this plan were loaded before in the archived grid `regime_v3` runs. The core files of C1 (`*_1h_pyr_holdout.csv`) and C2 (`*_1h_pyr_calib.csv`, `SOLUSDT_1h_harv_xs.csv`) were also loaded in the `trend_v1` study (closed NO-GO, `docs/BACKTEST_RESULTS.md` section 1). The seven coins of U1 (XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI) have zero prior exposure to any trend-following strategy. `trend_v2` was written and tested on synthetic data only (M1, M2) and uses zero parameter sweeps; its constants were fixed in the spec before this plan. A1 and F1 overlap the data of U1, C2 and `trend_v1` and are informational. F1 is a forward slice by date only.

## Cohorts
| Cohort | Title | Decisive | Window end (exclusive) | score_from | Period |
|---|---|---|---|---|---|
| U1 | Unseen trend altcoins 2021-2026 (7 coins) | yes | 2026-12-22 | day after the 100th complete day | standard |
| C1 | 2017-2021 core (BTC, ETH, BNB) | yes | end of file | day after the 100th complete day | temporal |
| C2 | 2021-2026 core + SOL (4 coins) | yes | 2026-12-22 | day after the 100th complete day | standard |
| A1 | All 11 coins 2021-2026 (informational) | no | 2026-12-22 | day after the 100th complete day | standard |
| F1 | All 11 coins, 2025-12-22 to 2026-12-22 forward slice, warm indicators (informational) | no | 2026-12-22 | 2025-12-22 00:00 UTC | standard |

## Data files (SHA-256 from `data/SHA256SUMS.txt`, verified again at run time)
| Cohort | Symbol | File | SHA-256 |
|---|---|---|---|
| U1 | XRPUSDT | `data/XRPUSDT_1h_harv_xs.csv` | `96e6fc8455c5baf23a65573b3292ad98243c9deb0d139a7257d1800154b7e808` |
| U1 | LINKUSDT | `data/LINKUSDT_1h_harv_xs.csv` | `24c0ee05bc81b1741d47636ae67950a54dcbdbf4bd1bb9b33005371d8de184a8` |
| U1 | UNIUSDT | `data/UNIUSDT_1h_harv_xs.csv` | `fec3a0803639a0e3322488f5e0b5a8baf2d50418e3f1402ec1170c924b274931` |
| U1 | AVAXUSDT | `data/AVAXUSDT_1h_harv_xs.csv` | `96e949777942143c2e051c4fe26ea1b673b26cfa91159e4865d49445c89c3d09` |
| U1 | NEARUSDT | `data/NEARUSDT_1h_harv_xs.csv` | `cc2c989a70420406db52674c91c77dcb54cc28293766350dc3a9f5a901b5c0b7` |
| U1 | AAVEUSDT | `data/AAVEUSDT_1h_harv_xs.csv` | `8abee3645c09442948ec18d20858f885640069316099043144598e7786fe9ee6` |
| U1 | SUIUSDT | `data/SUIUSDT_1h_harv_xs.csv` | `bc968c9f33ea05c4e27c50e5c4cbff47e188797ab1677f48a2bf3e5707a0ec92` |
| C1 | BTCUSDT | `data/BTCUSDT_1h_pyr_holdout.csv` | `3e32304e9117a78e77e073f9616db415d0fb5705768d3710b7b787467b05e9bf` |
| C1 | ETHUSDT | `data/ETHUSDT_1h_pyr_holdout.csv` | `f0e53f59b9fbc1fe07c9bdee4cbdf6922345adb9358ba39eb2a7b19ce4ec9705` |
| C1 | BNBUSDT | `data/BNBUSDT_1h_pyr_holdout.csv` | `539becade87674b104696e6e947a7b4e8687402e92e47b731a878581a62df046` |
| C2 | BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| C2 | ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| C2 | BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |
| C2 | SOLUSDT | `data/SOLUSDT_1h_harv_xs.csv` | `cb9d8808c493c2250576ce98b128e09383abf94fdd9457de3605ce09357b613c` |
| A1 | BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| A1 | ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| A1 | BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |
| A1 | SOLUSDT | `data/SOLUSDT_1h_harv_xs.csv` | `cb9d8808c493c2250576ce98b128e09383abf94fdd9457de3605ce09357b613c` |
| A1 | XRPUSDT | `data/XRPUSDT_1h_harv_xs.csv` | `96e6fc8455c5baf23a65573b3292ad98243c9deb0d139a7257d1800154b7e808` |
| A1 | LINKUSDT | `data/LINKUSDT_1h_harv_xs.csv` | `24c0ee05bc81b1741d47636ae67950a54dcbdbf4bd1bb9b33005371d8de184a8` |
| A1 | UNIUSDT | `data/UNIUSDT_1h_harv_xs.csv` | `fec3a0803639a0e3322488f5e0b5a8baf2d50418e3f1402ec1170c924b274931` |
| A1 | AVAXUSDT | `data/AVAXUSDT_1h_harv_xs.csv` | `96e949777942143c2e051c4fe26ea1b673b26cfa91159e4865d49445c89c3d09` |
| A1 | NEARUSDT | `data/NEARUSDT_1h_harv_xs.csv` | `cc2c989a70420406db52674c91c77dcb54cc28293766350dc3a9f5a901b5c0b7` |
| A1 | AAVEUSDT | `data/AAVEUSDT_1h_harv_xs.csv` | `8abee3645c09442948ec18d20858f885640069316099043144598e7786fe9ee6` |
| A1 | SUIUSDT | `data/SUIUSDT_1h_harv_xs.csv` | `bc968c9f33ea05c4e27c50e5c4cbff47e188797ab1677f48a2bf3e5707a0ec92` |
| F1 | BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| F1 | ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| F1 | BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |
| F1 | SOLUSDT | `data/SOLUSDT_1h_harv_xs.csv` | `cb9d8808c493c2250576ce98b128e09383abf94fdd9457de3605ce09357b613c` |
| F1 | XRPUSDT | `data/XRPUSDT_1h_harv_xs.csv` | `96e6fc8455c5baf23a65573b3292ad98243c9deb0d139a7257d1800154b7e808` |
| F1 | LINKUSDT | `data/LINKUSDT_1h_harv_xs.csv` | `24c0ee05bc81b1741d47636ae67950a54dcbdbf4bd1bb9b33005371d8de184a8` |
| F1 | UNIUSDT | `data/UNIUSDT_1h_harv_xs.csv` | `fec3a0803639a0e3322488f5e0b5a8baf2d50418e3f1402ec1170c924b274931` |
| F1 | AVAXUSDT | `data/AVAXUSDT_1h_harv_xs.csv` | `96e949777942143c2e051c4fe26ea1b673b26cfa91159e4865d49445c89c3d09` |
| F1 | NEARUSDT | `data/NEARUSDT_1h_harv_xs.csv` | `cc2c989a70420406db52674c91c77dcb54cc28293766350dc3a9f5a901b5c0b7` |
| F1 | AAVEUSDT | `data/AAVEUSDT_1h_harv_xs.csv` | `8abee3645c09442948ec18d20858f885640069316099043144598e7786fe9ee6` |
| F1 | SUIUSDT | `data/SUIUSDT_1h_harv_xs.csv` | `bc968c9f33ea05c4e27c50e5c4cbff47e188797ab1677f48a2bf3e5707a0ec92` |

## Run configs (`TrendV2Config` hash)
| Run id | Symbols | C_0 | r_earn | Cost | Period | Config hash |
|---|---|---|---|---|---|---|
| U1:x1.0 | XRPUSDT, LINKUSDT, UNIUSDT, AVAXUSDT, NEARUSDT, AAVEUSDT, SUIUSDT | 10000 | 0.0 | 1.0x | standard | `32c1ef48d3b44640` |
| U1:x1.5 | XRPUSDT, LINKUSDT, UNIUSDT, AVAXUSDT, NEARUSDT, AAVEUSDT, SUIUSDT | 10000 | 0.0 | 1.5x | standard | `43104e61651d6408` |
| C1:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT | 10000 | 0.0 | 1.0x | temporal | `2346616af410936b` |
| C1:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT | 10000 | 0.0 | 1.5x | temporal | `6462776cbfa3424c` |
| C2:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 10000 | 0.0 | 1.0x | standard | `8281f4856cb98aaa` |
| C2:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 10000 | 0.0 | 1.5x | standard | `c9b29a88c4cfd8d3` |
| A1:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, XRPUSDT, LINKUSDT, UNIUSDT, AVAXUSDT, NEARUSDT, AAVEUSDT, SUIUSDT | 10000 | 0.0 | 1.0x | standard | `9453e29475f5056c` |
| A1:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, XRPUSDT, LINKUSDT, UNIUSDT, AVAXUSDT, NEARUSDT, AAVEUSDT, SUIUSDT | 10000 | 0.0 | 1.5x | standard | `453b2367065491f4` |
| F1:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, XRPUSDT, LINKUSDT, UNIUSDT, AVAXUSDT, NEARUSDT, AAVEUSDT, SUIUSDT | 10000 | 0.0 | 1.0x | standard | `9453e29475f5056c` |
| F1:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, XRPUSDT, LINKUSDT, UNIUSDT, AVAXUSDT, NEARUSDT, AAVEUSDT, SUIUSDT | 10000 | 0.0 | 1.5x | standard | `453b2367065491f4` |

## Code fingerprint (git ids at HEAD)
- `grid_bot/strategy/trend_v2`: `653b33df024d6edd89c71c1cd63a9f550d9701ae`
- `grid_bot/core`: `950c7b843e0d1a79a75601aeb008286f4035b067`
- `grid_bot/tools/trend_v2_report.py`: `91d7e3a8cc9127a3479758eb3a500f714d371a68`

