# Spec: Pyramid VWAP-ATR-ADX grid (backtest only)

Source manual #[[file:docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md]] · results #[[file:docs/BACKTEST_RESULTS.md]]

## Introduction
The current bot (`BaseGridStrategy`) is a 100% USDT, buy-only grid that recenters with forced sells. Forced sells are its main loss; no tested variant is profitable on average, and over 2021-12 → 2026-12 every variant loses 19–37% (`docs/BACKTEST_RESULTS.md`).

`docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md` (the manual; the Thai copy has the same structure) describes a spot design that never force-sells: it holds coin from the start, one buy and one sell trigger trail the last fill, the center is a rolling VWAP, range and spacing come from ATR, ADX drives a 5-state lock machine, and sell profits go to a cash-flow wallet.

This spec builds that design as a new opt-in strategy and validates it on data no study has used, against the right benchmark. Decisions were agreed with the user on 2026-12-23. Section Rn is implemented by Task n.

Each section has its own folder with three small files: `requirements.md`, `design.md`, `tasks.md`. Folders are numbered `r01`–`r12` so they sort in order.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | [Spec and scope](r01-spec-scope/requirements.md) | `r01-spec-scope/` | In progress |
| R2 | [Data](r02-data/requirements.md) | `r02-data/` | Not started |
| R3 | [Indicators](r03-indicators/requirements.md) | `r03-indicators/` | Not started |
| R4 | [Grid math](r04-grid-math/requirements.md) | `r04-grid-math/` | Not started |
| R5 | [Fills](r05-fills/requirements.md) | `r05-fills/` | Not started |
| R6 | [Engine core and ledger](r06-engine-ledger/requirements.md) | `r06-engine-ledger/` | Not started |
| R7 | [Locks](r07-locks/requirements.md) | `r07-locks/` | Not started |
| R8 | [Base position and resets](r08-base-resets/requirements.md) | `r08-base-resets/` | Not started |
| R9 | [Metrics and benchmarks](r09-metrics-benchmarks/requirements.md) | `r09-metrics-benchmarks/` | Not started |
| R10 | [Validation harness](r10-validation-harness/requirements.md) | `r10-validation-harness/` | Not started |
| R11 | [Calibration study](r11-calibration-study/requirements.md) | `r11-calibration-study/` | Not started |
| R12 | [Hold-out and documentation](r12-holdout-docs/requirements.md) | `r12-holdout-docs/` | Not started |

## Reference
The DGT paper (arXiv:2506.11921) is the reference for the reset and wallet rules, read from the paper text. No external code is copied.

## Out of scope
Live limit orders (post-only, cancel/replace, fill reconcile); a short hedge below the bottom; on-chain data (MVRV); 1m-candle fills; changes to the current engine.
