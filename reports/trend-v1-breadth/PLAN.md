# Trend v1 breadth study: slot-capped multi-coin portfolio PLAN
Status: frozen when the `Run-set hash` line below holds a real SHA-256 and this file is committed together with `runs.json` (written by `python -m grid_bot.tools.trend_v1_breadth plan`). Written before any price row of the new coins was read (only file names, sizes, `data/SHA256SUMS.txt` lines and public order-book snapshots were read).
Run-set hash: `3c50847555c2e3f01c03c5c46fcabf29751f961a2a72c19f3d631fa2432c2678` (filled by the `plan` command)
Branch: `feature/trend-v1-breadth` (from `main` at `43ca9e1`). Backtest only, public market data only. Parent spec: `docs/TREND_FOLLOWING_V1_SPEC.md`. This is a new line with its own PLAN; the spans of the closed `trend_v1` study (`reports/trend-v1-study/`) stay spent.

## Question
`trend_v1` trades rarely. Does adding liquid Binance TH USDT coins to the same long-only Donchian/Chandelier engine, with a limit on simultaneous positions (static 4 slots, or a CTA open-heat cap) and a deterministic ranking of simultaneous breakouts, raise the annual trade count and capital utilization without breaking Core MDD, and does that keep CAGR and Profit Factor at or above the 4-coin baseline? Cross-sectional breadth only. No sideways or grid logic.

## Frozen invariants (no sweeps)
- All `trend_v1` signal, stop, exit, fee, slippage and sweep constants are unchanged (`grid_bot/strategy/trend_v1/config.py` `LOCKED`). `w_max` = 0.25 (0.08 for the thin books UNI, AAVE, SUI), `r_earn` = 0.0, long-only, USDT pairs.
- The 20 existing run configs of `reports/trend-v1-study/runs.json` keep their config hashes byte-identical. The new fields new config fields default to `None` and are left out of `to_json()` at the default, the same way `risk_per_trade` is (details below). A test compares all 20 hashes with `runs.json`. `reports/trend-v1-study/*` is not edited.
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

## Design: single-factor ablation (user decision 2026-12-30)
Signal, stop and exit rules are not touched: Donchian 20d entry / 10d exit, `Close > SMA_120d`, `ER_14d > 0.30`, 3.0 x ATR_14d Chandelier, no mid-trade rotation, execution at the 00:00 UTC open after the 23:00 UTC close. Only the universe, the number of simultaneous positions and the per-coin cap change.

| Arm | Name | Coins | Position limit | Per-coin cap |
|---|---|---|---|---|
| A0 | baseline_4c | BTC, ETH, BNB, SOL | none (4 coins x 0.25 = 100%) | `w_max` 0.25 (existing config; at risk 0.01 its hashes equal the closed study's P2 hashes) |
| A1 | breadth_slot_cap | cohort coins | `max_open_slots` = 4 | 0.25; 0.08 (3,200 USDT at C_0 = 40,000) for the thin books UNI, AAVE (and SUI in B2) |
| A2 | breadth_open_heat | cohort coins | `max_open_slots` = 6 (ceiling) and open heat <= `max_portfolio_heat` = 4.0 x `risk_per_trade` x E_op | same as A1 |

Majors with `w_max` 0.25: BTC, ETH, BNB, SOL, NEAR, XRP. Thin books with `w_max_thin` 0.08: UNI, AAVE, SUI.

Cohorts (decisive = B1). Scoring window: 00:00 UTC of the day after the first 120 complete UTC days of the common hours of the cohort's coins; end exclusive 2026-12-22; frames cut and aligned across the cohort's coins before anything is computed, so A0, A1 and A2 of a cohort are scored on identical bars. A0 uses only its own 4 coins on those bars.

| Cohort | Coins | Decisive |
|---|---|---|
| B1 | BTC, ETH, BNB, SOL, XRP, UNI, NEAR, AAVE (8) | yes |
| B2 | B1 + SUI (9; SUI history is shorter, so the common window starts later) | no, reporting only |

Core runs: 2 cohorts x 3 arms x `risk_per_trade` {0.01, 0.02} x `cost_mult` {1.0, 1.5} = 24. `r_earn` = 0.0, C_0 = 40,000 in every run. `risk_per_trade` 0.01 is the primary mechanism gate; 0.02 is reported only.

### Engine rules (code: `grid_bot/strategy/trend_v1/{config,session,position,breadth}.py`)
1. New `TrendV1Config` fields, all default `None` / `()` and left out of `to_json()` at the default: `capital_override`, `max_open_slots`, `heat_cap_r`, `w_max_thin`, `thin_symbols`, valid only in the new mode `"breadth"`. None of them enters `LOCKED`. A test compares all 20 hashes of `reports/trend-v1-study/runs.json` with the rebuilt configs, and a one-off comparison against the code at `43ca9e1` on synthetic data gave identical telemetry and trades for the portfolio config (risk 0.01 and 0.02, cost 1.0 and 1.5).
2. Candidates at a 00:00 UTC execution are the coins whose entry signal fired at the 23:00 UTC close of the previous day and that are flat. With `max_open_slots` set they are ranked by `(-ER_14d, symbol)` where `ER_14d` is the value of the signal day (known at the close). Candidates are tried in that order. A candidate is rejected (`slot_full`) when the open positions at that moment (after the 00:00 gap exits) already equal `max_open_slots`. A rejected candidate is not queued and not retried; it can only enter later through a new signal. Without `max_open_slots` the order stays the config symbol order, exactly as before.
3. Sizing is unchanged: `R_unit = risk_per_trade x E_op`, quantity = min(risk size, `w_max`(coin) x E_op, cash) rounded to the exchange step; `w_max`(coin) is 0.08 for thin coins.
4. A2 open heat: `open_risk_i = max(0, entry_cost_i - Q_net_i x P_stop_i x (1 - s) x (1 - f_taker))` with `entry_cost_i` = notional + entry fee, `s` the run slippage of the coin, `P_stop_i` the stop in force (after the last 23:00 UTC ratchet). A candidate is sized first; it is rejected (`heat_full`) when `sum(open_risk of open positions) + open_risk(candidate at its initial stop) > 4.0 x risk_per_trade x E_op`, `E_op` at the 00:00 open. Once a ratchet lifts `P_stop` past break-even, `open_risk_i` is 0 and the freed heat admits new ranked breakouts up to the 6-slot ceiling. A new position carries about 1.0R minus the effect of the `w_max` cap, plus entry and exit costs, so the 4th simultaneous fresh entry can be blocked by heat before any stop has ratcheted. This is the rule as specified, not tuned.
5. Rejections are counted per run (`slot_full`, `heat_full`) and logged as events with the coin and its `ER_14d`.

## Metrics
Per run: net CAGR, Core MDD, I_op min and end, profit factor, Calmar, trade count, conservation gaps, errors, as in `metrics.py`. New: trades per year = closed trades in the scored window / scored years; capital utilization = mean over scored bars of held value / E_op; max concurrent positions; rejections.

## Validation suite (decisive cohort B1, risk 0.01, fixed seed 20261230)
- V1, joint moving-block bootstrap, 5,000 trials: daily returns of `E_total` over the scored window (the whole book's return for each calendar day, so all coins move together), moving blocks of 30 consecutive days drawn with replacement to the original length, equity rebuilt, Core MDD per trial; reported statistic `MDD_95pct`. Run for every B1 core run. The strategy is not re-simulated.
- V2, altcoin slippage Monte Carlo, 1,000 trials per config for A1 and A2 at cost 1.0x and 1.5x (4 configs, 4,000 full re-simulations): per trial one slippage factor `Uniform(2.0, 6.0)` for each of XRP, UNI, NEAR, AAVE (4 draws), multiplying that coin's slippage of the run (2 bps x cost_mult, applied to entry and exit fills and to the sizing price). The draws come from `numpy.random.default_rng([seed, config index, trial])`, independent of worker scheduling. Reported: CAGR and MDD percentiles; the gate uses the 25th-percentile CAGR.
- V3, leave-one-coin-out jackknife over XRP, UNI, NEAR, AAVE: A1 and A2 re-run with 7 coins on the same bars and window, risk 0.01, cost 1.0x and 1.5x (16 runs). `drop` coins also leave `thin_symbols`.
- Reproduction: A0 at risk 0.01 on the P2 window of the closed study (4 coins, cost 1.0x and 1.5x; 2 extra runs) must equal `reports/trend-v1-study/results.json` runs `P2:e0.000:x1.0` / `x1.5` exactly in config hash, years, CAGR, Core MDD, I_op min / end, Calmar, profit factor, trade count, wallet end, gaps and errors. Any difference makes the study INVALID.

Total: 24 core + 2 reproduction + 16 jackknife + 4 x 1,000 Monte Carlo trials + 12 bootstraps x 5,000 trials.

## Decision rule (decisive B1, risk 0.01; A1 and A2 judged separately against the matched A0 of the same window, risk and cost)
Hard safety (1.0x / 1.5x): Core MDD <= 0.20 / 0.22; bootstrap `MDD_95pct` <= 0.25 / 0.30; I_op min >= 0.85 / 0.80 and I_op end >= 1.00 (1.0x run); profit factor >= 1.30 / 1.20; book and coin gaps <= 1e-9 and 0 errors in both runs.
Matched-baseline uplift: trades per year >= 1.4 x A0 (1.0x); utilization above A0 (1.0x); CAGR >= A0 at 1.0x, at 1.5x, and at the V2 25th percentile (each cost level against its own A0 CAGR); Core MDD <= A0 + 3.0 pp (1.0x) and <= A0 + 4.0 pp (1.5x); and at least 3 of the 4 jackknife drops pass, where a drop passes when at both costs its CAGR >= A0 CAGR and its Core MDD <= A0 + 3.0 pp (1.0x) / + 4.0 pp (1.5x).
An arm that meets every condition ADVANCES. If both advance, the arm with the higher 1.5x Calmar wins (tie: A1). If neither does, the line closes NO-GO. The study is INVALID (no verdict) if any run errors, any run has a conservation gap above 1e-9, any trade occurs before `score_from`, the reproduction differs, or a Monte Carlo set is incomplete. B2, risk 0.02, per-coin attribution and rejection counts are reported only. The absolute CAGR / Calmar gates of the closed study (CAGR >= 15%, Calmar >= 1.0, PF >= 1.60) are not used here; this line tests the breadth mechanism against its own baseline.

## Disclosure
The `*_1h_harv_xs.csv` files of the 5 added coins (XRP, UNI, NEAR, AAVE, SUI) and `SOLUSDT_1h_harv_xs.csv` belong to the archived grid-era studies and count as seen (`docs/BACKTEST_RESULTS.md` sections 11 to 14). The 2021-2026 window is not unseen data. The spent closed-line results (`trend_v1` CAGR 4.2% on P2 at 4 coins, MDD <= 7.6%) are known, so the study is a hypothesis about trade frequency, not a blind test. The liquidity snapshot is current (2026-12-30) and says nothing about 2021-2024 liquidity of the added coins; backtest fills use the standard 2 bps slippage regardless. This is a known optimistic bias for the thinnest coins (UNI, AAVE, SUI) and is stated, not modeled.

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
1. Engine, tool and tests (hash-neutral, 20-hash test), committed. 2. `plan`: `runs.json` and the hash line, committed with this file; no CSV row is read before this commit. 3. One foreground-equivalent `run` (guarded by `.study_ran`; a rerun needs `--force --reason`). 4. `summarize`, then `docs/BACKTEST_RESULTS.md` section and `CHANGELOG.md`.
