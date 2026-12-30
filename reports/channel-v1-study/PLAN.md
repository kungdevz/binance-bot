# channel_v1: one-shot study PLAN (Attempt 2)

Frozen before any price row was read. Spec: `docs/TREND_CHANNEL_V1_SPEC.md`; pre-registration in `.kiro/specs/channel-v1-study/` (committed before this plan). Base commit `43ca9e1`. Backtest only, public market data only.

Run-set hash: `c4f156c048ea92803e8dc8adb56271efc3eff02f9a4546b3107e00d2a1e9ec50`

Run units: 12 (cohort x mode x cost); each unit runs a standalone channel sleeve, the combined 70/30 portfolio and the standalone trend baseline. `run` refuses unless this file and `runs.json` are tracked and clean, this file holds the hash above, the run set rebuilt from current code and data has the same hash, and no `.study_ran` marker exists. A rerun needs `--force --reason "..."` and is appended to the marker.

## Attempt history
Attempt 1 (PLAN commit `154169d`, run-set hash `9c77472a8168418ddaf6af6249de3b844488c24fa93c76e621ebdd1eda308812`, spec constants KC 2.0 ATR, RSI < 35, ER < 0.25, ADX < 22, W_half 0.045-0.150, R:R >= 1.80 to the midline, stop = KC_lower - 1.0 ATR with a 1.2 ATR floor) opened 0 trades in all 12 runs. Two causes. (a) Algebra: with `KC_mid - KC_lower = 2 ATR`, `P_entry > KC_lower` and `delta >= 1.2 ATR` (stop one ATR below the lower band), midline R:R = (2 ATR - x) / (x + ATR) for x = P_entry - KC_lower; the 1.80 hurdle needs x <= 0.07 ATR, so almost no reclaim close qualified (HYBRID: all 10 and 26 signals died on `rr_below_min`). (b) Empirics: on BTCUSDT 2021-2026 the regime gate held on 193 of 1,835 days, the daily low reached KC_lower on 2 of them and daily RSI(14) was below 35 on 0 (SOLUSDT: 70 regime days, 0 and 0); a 2-ATR drop usually breaks the SMA or lifts ER/ADX first. Attempt 1 produced no trade return, but its diagnostic counts WERE read on 2021-2026 BTCUSDT and SOLUSDT data (daily table only) before Attempt 2 was written. Attempt 2 changes, all decided by the user after that read and therefore not out-of-sample for those two symbols: regime `close <= H_20d_prev`, ER <= 0.30, ADX < 28, W_half 0.035-0.180; KC_lower = EMA20 - 1.75 ATR; RSI < 42; stop anchored at the sweep low minus 0.50 ATR, clamped to 0.80-1.50 ATR; R:R 1.40 measured to the 50/50 blend of TP1 and TP2; midline return >= 2.5%; C3 median winner >= 3.5%. Gates C1, C2, C4, C5, C6, the position-level controls, the fee and dust rules, the 70/30 coordinator and the mutex are unchanged; `trend_v1` is untouched. Attempt 1 files are archived as `*_attempt1_deadlock.*` in this folder. The `.study_ran` marker exists, so this plan runs once with `--force --reason`.

## Rules (no sweeps)
- Every strategy constant is locked in `grid_bot/strategy/channel_v1/config.py` and the spec; the CLI accepts none.
- Two pre-registered modes only: `1D_PURE` and `HYBRID_1D_4H`. Costs 1.0x (baseline) and 1.5x (stress), `r_earn` 0.0, taker 0.10% (base-coin on buys), slippage 2 bps per side.
- Cohorts, data files, windows, warm-up (first 120 complete days; P3 `score_from` 2025-12-22) and the flat pre-roll day are those of the closed `trend_v1` study.
- Capital: 10,000 USDT per coin in total; combined = 70% `trend_v1` + 30% `channel_v1`; standalone channel uses its 30% sleeve; standalone trend baseline = full capital.

## Locked interpretations (full text in the spec folder)
- D1-D8 (R1): `H_20d,d-1` = `h_20d_prev` of row d; ADX/RSI Wilder with mean-seeded smoothing (RSI 100 when no losses, 50 when flat); `1D_PURE` triggers on complete days, `HYBRID_1D_4H` on complete 4h blocks with levels of the latest day closed at or before the block close; symbols = ordered subset of 3 or 4 coins (P1 has no SOL data); sleeve capital = 10,000 x coins x 0.30. Attempt 2 regime gate: close > SMA120 and close <= H20_prev and ER <= 0.30 and ADX < 28 and 0.035 <= W_half <= 0.180; KC_lower = EMA20 - 1.75 ATR; RSI < 42.
- D9-D19 (R2, Attempt 2): `delta_stop_0 = min(max(P_entry - (min(L_tau, L_tau-1) - 0.50 ATR), 0.80 ATR), 1.50 ATR)`, initial stop = `P_entry - delta`; skips `tp2_below_tp1`, blended R:R `(0.5 TP1 + 0.5 TP2 - P_entry) / delta < 1.40`, `(TP1 - P_entry)/P_entry < 0.025`; TP/stop/forced fill prices at `max(Open, TP) x (1-s)`, `P_stop x (1-s)`, `Open x (1-s)`; per-bar order gap stop > forced exit at open > entries > intrabar stop > TP1 > TP2 > ratchet (ratchet applies from the next bar); `bars_held` counts the entry bar as 1 and the time stop exits at the next open once it reaches 240; macro exit at the next 00:00 open; dust (step remainder) is carried per symbol, sold with the next final exit and valued 0 in equity; sweep evaluated when a trade closes completely.
- D20-D25 (R3): the trend sleeve (70%, unmodified `TrendV1Session`, scaled capital via a subclass defined in `channel_v1`) runs first and its trade intervals drive the mutex (inclusive entry..exit bar) and the preemption handoff at the trend entry open; combined equity = sum of sleeve `e_total`; overlap = bars where both sleeves hold the same symbol at the bar close; C4 baseline = unmodified portfolio `TrendV1Config` at full capital.
- D26-D33 (R4): gate measurements as in the gate list below; two modes tested, tie rule prefers `1D_PURE`, no multiplicity adjustment.

## Gates
- C1 (P1 and P2, standalone, trades exiting at or after score_from): PF >= 1.35 at 1.0x and >= 1.20 at 1.5x.
- C2 (P1, P2, P3, standalone 1.0x): Core MDD <= 0.12 and I_op min >= 0.88.
- C3 (P1 and P2, standalone 1.0x): median gross return of winning trades (qty-weighted mean exit price / P_entry - 1, before fees) >= 0.045.
- C4 (P1 and P2, costs 1.0x and 1.5x): combined Core MDD <= 0.20 and (combined Calmar > trend baseline Calmar or combined CAGR - baseline CAGR >= 0.015).
- C5 (all runs of the mode): concurrent same-symbol bars == 0, book and coin gaps <= 1e-9, 0 errors, 0 entries before score_from.
- C6: the 20 `TrendV1Config` hashes rebuilt from current code equal `reports/trend-v1-study/runs.json`; `git diff 43ca9e1` on trend_v1, trend_v1_paper.py and that runs.json is empty; full pytest log has 0 failures and >= 275 passed.

## Verdict rule
A mode is GO iff gates C1-C6 all pass (definitions D26-D31 in `.kiro/specs/channel-v1-study/r04-one-shot-study/design.md`). The study is GO iff at least one mode is GO; if both are GO the chosen mode is `1D_PURE`. P1 and P2 decide C1, C3, C4; C2 and C5 use P1, P2 and P3. A NO-GO is reported as NO-GO.

## Disclosure
The same CSV files were loaded in the closed `trend_v1` study and in earlier grid studies (`docs/BACKTEST_RESULTS.md`); no window is unseen. The spec's motivation (idle USDT share of `trend_v1`) comes from the `trend_v1` results. P3 is a forward slice by date only. Two modes are tested without multiplicity adjustment.

## Cohorts
| Cohort | Title | Window end (exclusive) | score_from | Period |
|---|---|---|---|---|
| P1 | 2017-2021 full-cycle shared-cash portfolio (3 coins) | end of file | first 120 complete days | temporal |
| P2 | 2021-2026 full-cycle shared-cash portfolio (4 coins) | 2026-12-22 | first 120 complete days | standard |
| P3 | 2025-12-22 to 2026-12-22 forward slice (4 coins, warm indicators) | 2026-12-22 | 2025-12-22 00:00 UTC | standard |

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

## Run configs
| Run id | Symbols | Channel C_0 | `ChannelV1Config` hash | Trend baseline hash |
|---|---|---|---|---|
| P1:1D_PURE:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT | 9000 | `54fe52c25ec95ba9` | `9487875a77d6404f` |
| P1:1D_PURE:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT | 9000 | `0b7d68d9b767449f` | `09f36a23cf516b3b` |
| P1:HYBRID_1D_4H:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT | 9000 | `bfab75ed019850e3` | `9487875a77d6404f` |
| P1:HYBRID_1D_4H:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT | 9000 | `4ade59de317c2813` | `09f36a23cf516b3b` |
| P2:1D_PURE:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 12000 | `734534a940517e18` | `baf0cf8810c15e12` |
| P2:1D_PURE:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 12000 | `62539da8353f35a5` | `596d744e3a79668c` |
| P2:HYBRID_1D_4H:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 12000 | `c35994b0e80cb72a` | `baf0cf8810c15e12` |
| P2:HYBRID_1D_4H:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 12000 | `e9e5892793746955` | `596d744e3a79668c` |
| P3:1D_PURE:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 12000 | `734534a940517e18` | `baf0cf8810c15e12` |
| P3:1D_PURE:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 12000 | `62539da8353f35a5` | `596d744e3a79668c` |
| P3:HYBRID_1D_4H:x1.0 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 12000 | `c35994b0e80cb72a` | `baf0cf8810c15e12` |
| P3:HYBRID_1D_4H:x1.5 | BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT | 12000 | `e9e5892793746955` | `596d744e3a79668c` |

## Code fingerprint (git ids at HEAD)
- `grid_bot/strategy/channel_v1`: `23d7c9cc9c4dbbda3fed1df1afe8f693aead9925`
- `grid_bot/strategy/trend_v1`: `6fc6fe75c4dcd13e129075c33ea692e5720cdf96`
- `grid_bot/core`: `15900aa0fcf9ffcd3683dc08d39fbba239201670`
- `grid_bot/tools/channel_v1_report.py`: `f485e2723ce1678a75964169024e80b0291d1441`
- `grid_bot/tools/trend_v1_report.py`: `772896f2c54969c50bacb2331040f580c7f09ad6`

