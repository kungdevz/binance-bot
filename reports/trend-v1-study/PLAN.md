# Trend-Following Bot v1: one-shot study PLAN

Frozen before any price row was read. Spec: `docs/TREND_FOLLOWING_V1_SPEC.md`; section T4 in `.kiro/specs/trend-following-v1/r04-one-shot-study/`. Backtest only, public market data only.

Run-set hash: `34686a63a890c4ab2966b7c585955ace616b124b279d25c0057de503d995489f`

Runs: 20. `run` refuses unless this file and `runs.json` are tracked and clean, this file holds the hash above, the run set rebuilt from the current code and data has the same hash, and no `.study_ran` marker exists. A rerun needs `--force --reason "..."` and is appended to the marker.

## Rules (no sweeps)
- Every strategy constant is locked in `grid_bot/strategy/trend_v1/config.py` and the spec; the CLI accepts none.
- Execution venue: Binance TH (`api.binance.th`) spot. Staking / Flexible Earn is not permitted under Thai SEC rules, so `r_earn` = 0.0 in every run; no Earn variant exists in this study.
- Two runs per item: cost 1.0x (gate baseline) and 1.5x (stress), both at `r_earn` 0.0. Gates use these two runs.
- Warm-up: `score_from` = 00:00 UTC of the day after the first 120 complete 24-bar UTC days of the common bars (cohorts P1, P2, S1, S2; no trade can happen earlier). P3: `score_from` = 2025-12-22 00:00 UTC with the daily indicators computed on all earlier bars; its session starts flat one day earlier (no trade in that unscored day), so the first possible entry is at 2025-12-22 00:00 UTC.
- Frames are cut at `end_exclusive` before anything is computed, aligned to the common hours (portfolio), duplicates by `Time` dropped (counted).
- Capital: 10,000 USDT per coin (single 10,000; 3 coins 30,000; 4 coins 40,000). `w_max` 0.95 single, 0.25 portfolio (3 and 4 coins).
- Costs: Binance TH spot Crypto/USDT taker fee 0.10% VAT-inclusive (`f_taker` 0.0010 at 1.0x, 0.0015 at 1.5x) and slippage 2 bps per side (0.0002 at 1.0x, 0.0003 at 1.5x).

## Gates (`r_earn` 0.0, cost 1.0x base and 1.5x stress)
1. Core MDD <= 0.20 (1.0x), <= 0.22 (1.5x).
2. I_op min >= 0.85 and I_op end >= 1.00 (1.0x run).
3. Total net CAGR >= 0.15 (1.0x), >= 0.12 (1.5x).
4. Calmar >= 1.00 and profit factor >= 1.60 (1.0x); profit factor >= 1.40 (1.5x).
5. Book and coin conservation gap <= 1e-09 and 0 errors (both runs).

## Verdict rule
GO iff the decisive cohorts P1 and P2 each pass all 5 hard gates (r_earn 0.0, base cost 1.0x and stress cost 1.5x) and every run of the whole run set finished with 0 errors, 0 conservation gaps above 1e-9 and 0 trades before its score_from. P3, S1 and S2 are reported with the same gate flags and do not decide.

## Disclosure
Data from 2021 to 2025 was seen in earlier grid studies (`docs/BACKTEST_RESULTS.md` sections 11 to 14). The 2017-2021 files `*_1h_pyr_holdout.csv` (P1, S1), `SOLUSDT_1h_harv_xs.csv` (P2, P3, S2) and the 2021-2026 files `*_1h_pyr_calib.csv` (P2, P3, S2) were all loaded before in the archived `regime-v3` hold-out run (`docs/BACKTEST_RESULTS.md` section 14). `trend_v1` is a different pure trend-following architecture (long-only spot, Donchian entry, Chandelier ATR exit) with zero parameter sweeps and locked constants, but none of its windows is unseen data. P3 is a forward slice only in the sense of its dates.

## Attempt history
Attempt 1 (PLAN commit `42c57c5`, run-set hash `1a76afd7e327dedd9d07aab1150e24f9c1b019fc3622b02ea5be46ce550ceb47`) failed on a tool bug: `score_from_of` used the first complete UTC day + 120 calendar days instead of the approved rule, so fewer than 120 complete days preceded `score_from` and the pre-run check refused 18 of 20 runs (only P3 ran). The fix (commit `212952a`) implements the rule as written: 00:00 UTC of the day after the 120th complete day; scoring starts at the first existing bar at or after it. No strategy constant, cohort, fee, gate or verdict rule changed. Attempt 1 results (`results_attempt1.json`) were not read and are kept unread with the `.study_ran` marker. This plan (attempt 2) runs once with `--force --reason`.

## Cohorts
| Cohort | Title | Decisive | Window end (exclusive) | score_from | Period |
|---|---|---|---|---|---|
| P1 | 2017-2021 full-cycle shared-cash portfolio (3 coins) | yes | end of file | first 120 complete days | temporal |
| P2 | 2021-2026 full-cycle shared-cash portfolio (4 coins) | yes | 2026-12-22 | first 120 complete days | standard |
| P3 | 2025-12-22 to 2026-12-22 forward slice (4 coins, warm indicators) | no | 2026-12-22 | 2025-12-22 00:00 UTC | standard |
| S1 | 2017-2021 single-coin attribution | no | end of file | first 120 complete days | temporal |
| S2 | 2021-2026 single-coin attribution | no | 2026-12-22 | first 120 complete days | standard |

## Data files (SHA-256 from `data/SHA256SUMS.txt`, verified again at run time)
| Cohort | Symbol | File | SHA-256 |
|---|---|---|---|
| P1 | BTCUSDT | `data/BTCUSDT_1h_pyr_holdout.csv` | `3e32304e9117a78e77e073f9616db415d0fb5705768d3710b7b787467b05e9bf` |
| P1 | ETHUSDT | `data/ETHUSDT_1h_pyr_holdout.csv` | `f0e53f59b9fbc1fe07c9bdee4cbdf6922345adb9358ba39eb2a7b19ce4ec9705` |
| P1 | BNBUSDT | `data/BNBUSDT_1h_pyr_holdout.csv` | `539becade87674b104696e6e947a7b4e8687402e92e47b731a878581a62df046` |
| P2 | BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| P2 | ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| P2 | BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |
| P2 | SOLUSDT | `data/SOLUSDT_1h_harv_xs.csv` | `cb9d8808c493c2250576ce98b128e09383abf94fdd9457de3605ce09357b613c` |
| P3 | BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| P3 | ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| P3 | BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |
| P3 | SOLUSDT | `data/SOLUSDT_1h_harv_xs.csv` | `cb9d8808c493c2250576ce98b128e09383abf94fdd9457de3605ce09357b613c` |
| S1 | BTCUSDT | `data/BTCUSDT_1h_pyr_holdout.csv` | `3e32304e9117a78e77e073f9616db415d0fb5705768d3710b7b787467b05e9bf` |
| S1 | ETHUSDT | `data/ETHUSDT_1h_pyr_holdout.csv` | `f0e53f59b9fbc1fe07c9bdee4cbdf6922345adb9358ba39eb2a7b19ce4ec9705` |
| S1 | BNBUSDT | `data/BNBUSDT_1h_pyr_holdout.csv` | `539becade87674b104696e6e947a7b4e8687402e92e47b731a878581a62df046` |
| S2 | BTCUSDT | `data/BTCUSDT_1h_pyr_calib.csv` | `a31afd52e927b8d595b1c2b8e442e5bb53c87ff5a8e9ba07d133bfa56595f6c9` |
| S2 | ETHUSDT | `data/ETHUSDT_1h_pyr_calib.csv` | `3751a64d8bb67fe088482c6da4638be3b6f543f7b85c84325f112131d77ade1d` |
| S2 | BNBUSDT | `data/BNBUSDT_1h_pyr_calib.csv` | `6edbea9db7336653035794c63517238fd3cc2ef6582c271680ed3ebf408a6925` |
| S2 | SOLUSDT | `data/SOLUSDT_1h_harv_xs.csv` | `cb9d8808c493c2250576ce98b128e09383abf94fdd9457de3605ce09357b613c` |

## Run configs (`TrendV1Config` hash)
| Run id | Mode | Symbols | C_0 | w_max | r_earn | Cost | Config hash |
|---|---|---|---|---|---|---|---|
| P1:e0.000:x1.0 | portfolio | BTCUSDT, ETHUSDT, BNBUSDT | 30000 | 0.25 | 0.0 | 1.0x | `9487875a77d6404f` |
| P1:e0.000:x1.5 | portfolio | BTCUSDT, ETHUSDT, BNBUSDT | 30000 | 0.25 | 0.0 | 1.5x | `09f36a23cf516b3b` |
| P2:e0.000:x1.0 | portfolio | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 40000 | 0.25 | 0.0 | 1.0x | `baf0cf8810c15e12` |
| P2:e0.000:x1.5 | portfolio | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 40000 | 0.25 | 0.0 | 1.5x | `596d744e3a79668c` |
| P3:e0.000:x1.0 | portfolio | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 40000 | 0.25 | 0.0 | 1.0x | `baf0cf8810c15e12` |
| P3:e0.000:x1.5 | portfolio | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 40000 | 0.25 | 0.0 | 1.5x | `596d744e3a79668c` |
| S1:BTCUSDT:e0.000:x1.0 | single | BTCUSDT | 10000 | 0.95 | 0.0 | 1.0x | `4bf74fd0f56a440c` |
| S1:BTCUSDT:e0.000:x1.5 | single | BTCUSDT | 10000 | 0.95 | 0.0 | 1.5x | `4008fbf28c07750a` |
| S1:ETHUSDT:e0.000:x1.0 | single | ETHUSDT | 10000 | 0.95 | 0.0 | 1.0x | `31d608d2d1d385fe` |
| S1:ETHUSDT:e0.000:x1.5 | single | ETHUSDT | 10000 | 0.95 | 0.0 | 1.5x | `981bb3ed802c8a3b` |
| S1:BNBUSDT:e0.000:x1.0 | single | BNBUSDT | 10000 | 0.95 | 0.0 | 1.0x | `e2cc03a56c0e2a35` |
| S1:BNBUSDT:e0.000:x1.5 | single | BNBUSDT | 10000 | 0.95 | 0.0 | 1.5x | `0d2a87881bb4f8e2` |
| S2:BTCUSDT:e0.000:x1.0 | single | BTCUSDT | 10000 | 0.95 | 0.0 | 1.0x | `1f9749840a52fb13` |
| S2:BTCUSDT:e0.000:x1.5 | single | BTCUSDT | 10000 | 0.95 | 0.0 | 1.5x | `9fcdd6b037e1b3f2` |
| S2:ETHUSDT:e0.000:x1.0 | single | ETHUSDT | 10000 | 0.95 | 0.0 | 1.0x | `2b947b7ba3e74014` |
| S2:ETHUSDT:e0.000:x1.5 | single | ETHUSDT | 10000 | 0.95 | 0.0 | 1.5x | `bbda6011aaaed76c` |
| S2:BNBUSDT:e0.000:x1.0 | single | BNBUSDT | 10000 | 0.95 | 0.0 | 1.0x | `ccc723825105bb93` |
| S2:BNBUSDT:e0.000:x1.5 | single | BNBUSDT | 10000 | 0.95 | 0.0 | 1.5x | `3c60e0897560a2e1` |
| S2:SOLUSDT:e0.000:x1.0 | single | SOLUSDT | 10000 | 0.95 | 0.0 | 1.0x | `d0cb8986ed21beb1` |
| S2:SOLUSDT:e0.000:x1.5 | single | SOLUSDT | 10000 | 0.95 | 0.0 | 1.5x | `92a1f254e91a2bce` |

## Code fingerprint (git ids at HEAD)
- `grid_bot/strategy/trend_v1`: `fc885164df31e31514e7cca56e0ad1c101e6886d`
- `grid_bot/strategy/harvester`: `e664bb7f47d10f6724d3119bf39840d065c5e4af`
- `grid_bot/strategy/pyramid`: `512ed8ef5224a2f87f3318b3b9107eedfda8cb8d`
- `grid_bot/tools/trend_v1_report.py`: `23633225ebd5a61d1924f529ff32b3b212ed8759`

