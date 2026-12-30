# channel_v1 study (Regime-Gated Keltner Range-Bounce sleeve)

Source spec: `docs/TREND_CHANNEL_V1_SPEC.md` (authoritative for every number). Branch `feature/channel-v1-study`, base commit `43ca9e1`.
Offline backtest only, public data only, no exchange call. This folder and `reports/channel-v1-study/PLAN.md` are committed before any market CSV is read.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | Config, indicators, signals | `r01-config-indicators/` | Attempt 2 done, NO-GO (C1 fails) |
| R2 | Sizing, position lifecycle, sleeve ledger | `r02-sizing-position-ledger/` | Attempt 2 done, NO-GO (C1 fails) |
| R3 | Session and coordinator (mutex, preemption) | `r03-session-coordinator/` | Attempt 2 done, NO-GO (C1 fails) |
| R4 | One-shot study, gates C1-C6, report | `r04-one-shot-study/` | Attempt 2 done, NO-GO (C1 fails) |

## Hard constraints
- Zero edits to `grid_bot/strategy/trend_v1/`, `grid_bot/tools/trend_v1_paper.py`, `reports/trend-v1-study/runs.json`. The 20 config hashes and all existing tests (279 passed at the base commit; spec text says 275+) stay green.
- `channel_v1` imports `trend_v1` read-only (shared daily indicators, `TrendV1Session`). It never edits it.
- No sweeps. Two pre-registered modes (`1D_PURE`, `HYBRID_1D_4H`), one run each per cohort and cost. A mode change or a parameter change is a new line with its own PLAN.

## Out of scope
- Live or paper runner, SQLite persistence (`trend_store.py` mapping in spec section 6), sub-account setup (spec 5.3). Offline study only.
- Any change to `trend_v1` sizing or signals.

## Next session
Study closed NO-GO (0 trades; see `docs/BACKTEST_RESULTS.md` section 3). Any loosened gate, band, RSI or R:R is a new line with its own PLAN.

## Attempt history (transparency)
- Attempt 1: 0 trades in 12 runs, NO-GO, archived as `reports/channel-v1-study/*_attempt1_deadlock.*`. Cause: midline R:R algebra (<= 2 at best, 1.80 hurdle needs entry within 0.07 ATR of the band) and bull-regime RSI never below 35 (see `docs/TREND_CHANNEL_V1_SPEC.md` section 0).
- Attempt 2: user-decided unlocks (regime incl. `C <= H20_prev`, ER <= 0.30, ADX < 28, W_half 0.035-0.180, KC 1.75 ATR, RSI < 42, sweep-low stop with 0.80-1.50 ATR clamp, blended R:R 1.40, midline return >= 2.5%, C3 >= 3.5%). Chosen after a daily-table diagnostic on BTCUSDT and SOLUSDT 2021-2026, so not out-of-sample for those symbols. In-place edits, no `channel_v2` package. Locked interpretations D35-D40 in `r01` and `r02` design files.
