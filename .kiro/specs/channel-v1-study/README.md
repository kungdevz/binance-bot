# channel_v1 study (Regime-Gated Keltner Range-Bounce sleeve)

Source spec: `docs/TREND_CHANNEL_V1_SPEC.md` (authoritative for every number). Branch `feature/channel-v1-study`, base commit `43ca9e1`.
Offline backtest only, public data only, no exchange call. This folder and `reports/channel-v1-study/PLAN.md` are committed before any market CSV is read.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | Config, indicators, signals | `r01-config-indicators/` | done, study NO-GO |
| R2 | Sizing, position lifecycle, sleeve ledger | `r02-sizing-position-ledger/` | done, study NO-GO |
| R3 | Session and coordinator (mutex, preemption) | `r03-session-coordinator/` | done, study NO-GO |
| R4 | One-shot study, gates C1-C6, report | `r04-one-shot-study/` | done, study NO-GO |

## Hard constraints
- Zero edits to `grid_bot/strategy/trend_v1/`, `grid_bot/tools/trend_v1_paper.py`, `reports/trend-v1-study/runs.json`. The 20 config hashes and all existing tests (279 passed at the base commit; spec text says 275+) stay green.
- `channel_v1` imports `trend_v1` read-only (shared daily indicators, `TrendV1Session`). It never edits it.
- No sweeps. Two pre-registered modes (`1D_PURE`, `HYBRID_1D_4H`), one run each per cohort and cost. A mode change or a parameter change is a new line with its own PLAN.

## Out of scope
- Live or paper runner, SQLite persistence (`trend_store.py` mapping in spec section 6), sub-account setup (spec 5.3). Offline study only.
- Any change to `trend_v1` sizing or signals.

## Next session
Study closed NO-GO (0 trades; see `docs/BACKTEST_RESULTS.md` section 3). Any loosened gate, band, RSI or R:R is a new line with its own PLAN.
