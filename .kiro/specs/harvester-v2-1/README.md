# Spec: Strategy v2.1 – elastic sub-floor harvester (spot, backtest only)

Source: `docs/Harvester_v2_1_Mathematical_Specification_EN.pdf` (user, 2026-12-25). Builds on `.kiro/specs/cashflow-harvester/` (v2.0, closed NO-GO at R8). Branch `harvester-v2-1`, worktree `.worktrees/harvester-v2-1`, same package `grid_bot/strategy/harvester/` (v2.0 stays reproducible).

## Next session (handoff)
- State: requirements, design and tasks R1–R7 drafted from the PDF for user review; no code yet.
- Next: user answers to the open points below; then R1 (tiers, config version), R2 (ladder), R3 (recycler), R4 (cycle end), R5 (gates), R6 (PLAN, then sweep), R7.
- Test: `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_harvester21_rNN_*.py`; the v2.0 tests (`tests/test_harvester_r0*.py`, 106) must stay green.
- Data: unchanged (symlinks in the worktree's `data/`); hold-out files are not to be loaded before R7.

## What changes versus v2.0 (PDF §1)
Deeper main grid (floor −60% A / −70% B, 25 / 22 rungs), smaller base (10% / 8%, 5 / 4 lots), a sub-floor **elastic recycler** (10% of capital, 8 slots, quotes below the floor around min(P_floor, VWAP_7d) so the 42–45% "dead" hours can earn), a **sinking-fund unlock** (the 20% reserve pays off at most 4 remaining lots when price is back above the weekly VWAP), a larger cash buffer (55% / 60%), lower yield gates (5% / 4%).

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | [Scope, constants and config](r01-scope-config/requirements.md) | `r01-scope-config/` | Draft |
| R2 | [Ladder, partition and drawdown bound](r02-ladder/requirements.md) | `r02-ladder/` | Draft |
| R3 | [Sub-floor elastic recycler](r03-recycler/requirements.md) | `r03-recycler/` | Draft |
| R4 | [Cycle end: sell-out, sinking-fund unlock, compounding](r04-cycle-end/requirements.md) | `r04-cycle-end/` | Draft |
| R5 | [Metrics and gates v2.1](r05-metrics-gates/requirements.md) | `r05-metrics-gates/` | Draft |
| R6 | [Calibration study](r06-calibration/requirements.md) | `r06-calibration/` | Draft |
| R7 | [Hold-outs and documentation](r07-holdouts-docs/requirements.md) | `r07-holdouts-docs/` | Draft |

## Open points for the user (agent defaults in brackets; nothing is coded on them yet)
1. **D_ATR denominator:** PDF text says ATR_4h; its own table says "identical baseline" to v1 / v2.0 (ATR_1d, manual). [keep ATR_1d]
2. **VWAP:** PDF uses typical price × base volume; code uses exact USDT quote volume. [keep quote volume]
3. **Gate thresholds 5% / 4%** were lowered after the v2.0 R8 result was seen on the same calibration data; the PLAN will disclose it, and only the untouched R9 hold-outs are clean. [as specified]
4. **Drawdown bound:** the PDF's 21.8% / 22.7% do not reproduce; recomputed 22.8% / 23.3% (≤ 25%), valid to −75.7% (A) / −83.8% (B) from P0; BTC 2022 and 2018 from a top anchor would exceed 25%. [no change]
5. **Recycler:** absolute drift for re-quotes; cancel resting recycler bids when D_ATR leaves [−2.2, 0]. [as written]
6. **Sinking fund:** fires only with ≤ 4 lots held; executes at the next open as a taker; the cost estimate is not re-checked. [as written]
7. **CONDITIONAL GO** for the temporal hold-out: PDF silent. [keep the v2 rule at the v2.1 thresholds]
8. **Hold-outs:** the v2.0 hold-out sets were never loaded and are reused once for v2.1. [yes]

## Out of scope
Futures, hedges, funding, live or paper orders, changes to the current engine, v1 and v2.0 results.
