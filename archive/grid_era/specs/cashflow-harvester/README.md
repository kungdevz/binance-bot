# Spec: Strategy v2 – Pure Cash-Flow Engine (spot LIFO harvester), backtest only

User specification of 2026-12-24 (this session), with the user's answers to decisions 1–10. Branch `cashflow-harvester`, worktree `.worktrees/cashflow-harvester`, code in `grid_bot/strategy/harvester/`.

## Next session (handoff)
- State: R1–R8 done; harvester tests 106 pass. **R8 result (PLAN `bb90066`, outputs `reports/harvester-calibration-A/` and `-B/`): all 18 candidate-coin runs are NO-GO; no candidate is eligible in either tier; nothing frozen; the R9 hold-outs are not run and were never loaded.**
- Why (calibration, unchanged rules): gate 2 fails everywhere (best yields BTC 5.89%, ETH 4.69%, BNB 5.13% vs 8%; none would pass even a 6% bar); gate 5 fails everywhere; BTC also fails MDD (32.5–34.7%), months (63–65%) and, at step 0.015, integrity; ETH fails months (65%); BNB passes gates 1, 3 and 4. Structural reason: 42–45% (BTC, ETH) and 27–28% (BNB) of the bars sit below the floor with every rung filled, so nothing harvests; 13–19 lots are still held at the end (−1.5k to −3.3k USDT).
- Next: user decision. Options: (1) close v2 as NO-GO and write the R10 docs; (2) a new design with a new PLAN (any change is new selection on the same calibration data; the R9 hold-outs stay unused).
- Test (per section): `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_harvester_rNN_*.py`
- Data CSVs live in the root checkout's `data/`; symlink the needed files into the worktree's `data/` (gitignored).

## Introduction
Strategy v1 (Pyramid VWAP-ATR-ADX grid) is closed as NO-GO (`docs/BACKTEST_RESULTS.md` §11). v2 drops capital-gain trend riding: a small base, a fixed downside ladder of paired buy/sell rungs (each filled rung sells its own lot one step higher and re-arms), uncapped selling into rallies, and an 80/20 split of every profit between a segregated Cash-Flow Wallet and operating cash. Drawdown is capped by construction: a hard coin-exposure ceiling (60% BTC, 40% alts) and an untouched USDT buffer. Goal: steady realized USDT, principal kept over full cycles; beating buy-and-hold is not a goal.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | [Spec and scope](r01-spec-scope/requirements.md) | `r01-spec-scope/` | Done |
| R2 | [Data](r02-data/requirements.md) | `r02-data/` | Done (BNB temporal tick override open) |
| R3 | [Ladder math and exchange precision](r03-ladder/requirements.md) | `r03-ladder/` | Done |
| R4 | [Lot engine, fills and wallet](r04-lot-engine/requirements.md) | `r04-lot-engine/` | Done |
| R5 | [Entry, sell-out and re-anchoring](r05-cycles/requirements.md) | `r05-cycles/` | Done |
| R6 | [Metrics and hard gates](r06-metrics-gates/requirements.md) | `r06-metrics-gates/` | Done |
| R7 | [Benchmarks and report tool](r07-report/requirements.md) | `r07-report/` | Done |
| R8 | [Calibration study](r08-calibration/requirements.md) | `r08-calibration/` | Done: NO-GO both tiers |
| R9 | [Hold-outs](r09-holdouts/requirements.md) | `r09-holdouts/` | Not run (no tier passed R8); data untouched |
| R10 | [Documentation](r10-docs/requirements.md) | `r10-docs/` | Draft |

## Universe and capital (user, 2026-12-24, second update)
- **Capital: 10,000 USDT per coin** (was 1,000). All allocations scale ×10; gate 2 yield = wallet inflows / 10,000 / years.
- **Coins: BTC (Tier A); ETH, BNB, SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI (Tier B).** ADA and DOGE dropped. Calibration Tier B on ETH + BNB; cross-sectional hold-out on the other 8.
- SUI spot trading starts 2023-05 (shorter history, scored after its own 100-day warm-up); UNI, AVAX, NEAR, AAVE start 2020-09/10 (full 2021-11 → 2026-12 span). Survivorship bias of the fixed list is disclosed.

## Decisions (user, 2026-12-24)
1. **Selection** (R8): eligible = passes all 5 gates on calibration (Tier B on both ETH and BNB); highest annualized cash yield, tie → lower equity MDD; none eligible → tier NO-GO. **Gate 2 yield ≥ 8.0%/yr and gate 5 stress yield ≥ 6.0%/yr** (lowered from 10% / 7% before any run because 40–60% of capital is a 0%-yield USDT buffer); MDD ≤ 25% and integrity ≥ 1.00 unchanged.
2. **Hold-out outcome** (R9): one frozen config per tier, eligibility **per coin**. Temporal hold-out: a coin that passes gates 2–5 and breaches the 25% MDD only, with MDD < 40% and below its hold-ceiling MDD on both runs (no calendar-year condition, user 2026-12-24), is **CONDITIONAL GO (extreme-crash regime bounded)**. Mechanics are not changed to fit 2018.
3. **Active calendar month** (R6, gate 4): at least 7 days (42 4h bars = 168 h) in ACTIVE within the month; other months are WAIT / transitional and counted separately.
4. **Base purchase** (R5): X_init is a taker order at open_{t+1} after a qualifying close t (taker fee + half spread + 3-term slippage); P0 = that fill price; then the 5 base-lot sells and N rung buys are placed.
5. **Dust** (R3): pooled, attached to a later sell once it crosses stepSize; residual below MIN_NOTIONAL never blocks a sell-out.
6. **Exchange filters** (R2/R3): LOT_SIZE (stepSize, minQty), PRICE_FILTER (tickSize) and NOTIONAL / MIN_NOTIONAL for all 11 coins fetched from public spot `exchangeInfo` and committed as a snapshot before any simulation.
7. **2018 crash note** (R3): the structural bound reaches 25% at about −51% (BTC) / −72% (alts) from the anchor; no change to mechanics, handled by decision 2.

## Out of scope
Futures, hedges, funding, trend locks, live or paper orders, market-cap screening (fixed list), changes to the current engine or to v1.
