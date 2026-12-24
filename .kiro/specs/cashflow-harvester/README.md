# Spec: Strategy v2 – Pure Cash-Flow Engine (spot LIFO harvester), backtest only

User specification of 2026-12-24 (this session), with the user's answers to decisions 1–10. Branch `cashflow-harvester`, worktree `.worktrees/cashflow-harvester`, code in `grid_bot/strategy/harvester/`.

## Next session (handoff)
- State: README, requirements and design R1–R10 drafted for user review; no code yet.
- Next: user review of the open points below; then R1 code (package skeleton, import ban), R2 data download.
- Test (per section): `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_harvester_rNN_*.py`
- Data CSVs live in the root checkout's `data/`; symlink the needed files into the worktree's `data/` (gitignored).

## Introduction
Strategy v1 (Pyramid VWAP-ATR-ADX grid) is closed as NO-GO (`docs/BACKTEST_RESULTS.md` §11). v2 drops capital-gain trend riding: a small base, a fixed downside ladder of paired buy/sell rungs (each filled rung sells its own lot one step higher and re-arms), uncapped selling into rallies, and an 80/20 split of every profit between a segregated Cash-Flow Wallet and operating cash. Drawdown is capped by construction: a hard coin-exposure ceiling (60% BTC, 40% alts) and an untouched USDT buffer. Goal: steady realized USDT, principal kept over full cycles; beating buy-and-hold is not a goal.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | [Spec and scope](r01-spec-scope/requirements.md) | `r01-spec-scope/` | Draft |
| R2 | [Data](r02-data/requirements.md) | `r02-data/` | Draft |
| R3 | [Ladder math and exchange precision](r03-ladder/requirements.md) | `r03-ladder/` | Draft |
| R4 | [Lot engine, fills and wallet](r04-lot-engine/requirements.md) | `r04-lot-engine/` | Draft |
| R5 | [Entry, sell-out and re-anchoring](r05-cycles/requirements.md) | `r05-cycles/` | Draft |
| R6 | [Metrics and hard gates](r06-metrics-gates/requirements.md) | `r06-metrics-gates/` | Draft |
| R7 | [Benchmarks and report tool](r07-report/requirements.md) | `r07-report/` | Draft |
| R8 | [Calibration study](r08-calibration/requirements.md) | `r08-calibration/` | Draft |
| R9 | [Hold-outs](r09-holdouts/requirements.md) | `r09-holdouts/` | Draft |
| R10 | [Documentation](r10-docs/requirements.md) | `r10-docs/` | Draft |

## Open points for the user (agent proposals; nothing is implemented on them yet)
1. **Selection rule for the 6 candidates** (R8): eligible = passes all 5 gates on the calibration coin(s); pick the highest yield, tie → lower MDD; no eligible candidate → that tier NO-GO.
2. **Hold-out outcome** (R9): a tier becomes a paper-trading candidate only if it passes all 5 gates on every hold-out coin of the tier.
3. **"Active calendar month"** (R6, gate 4): a month with at least one hour in ACTIVE; months fully in WAIT excluded.
4. **2018 bear market vs the 25% gate** (R3): the bound holds for falls to about −51% (BTC) / −72% (alts) from the anchor; BTC −84% / ETH −94% in 2018 would give about 48% / 37% MDD from a top anchor. The temporal hold-out will show it; no change proposed.
5. **Exchange filters** for SOL, XRP, DOGE, ADA (R3) are from memory; they are verified from public exchangeInfo before any run.
6. **Base purchase at a cycle start** (R5): a maker limit at the entry close for the next bar with the spread (v1 S0 rule), retried at the next qualifying close if unfilled.
7. **Dust** (R3): residual coin below one step pools and is added to a later sell; below MIN_NOTIONAL it never blocks a sell-out.

## Out of scope
Futures, hedges, funding, trend locks, live or paper orders, market-cap screening (fixed list), changes to the current engine or to v1.
