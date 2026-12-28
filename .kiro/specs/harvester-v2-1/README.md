# Spec: Strategy v2.1 – elastic sub-floor harvester (spot, backtest only)

Source: `docs/Harvester_v2_1_Mathematical_Specification_EN.pdf` (user, 2026-12-25). Builds on `.kiro/specs/cashflow-harvester/` (v2.0, closed NO-GO at R8). Branch `harvester-v2-1`, worktree `.worktrees/harvester-v2-1`, same package `grid_bot/strategy/harvester/` (v2.0 stays reproducible).

## Status: closed (NO-GO, 2026-12-25)
- **v2.1 is closed as NO-GO under the pre-committed gates** (user decision 2026-12-25). R1–R5 code done and tested (187 harvester tests); R6 calibration (PLAN `reports/harvester-v2-1-calibration/PLAN.md`, commit `0fae511`): no candidate eligible in Tier A or Tier B; all 18 runs pass MDD (9–18%), integrity (1.05–1.09) and months (95–100%) and fail yield (2.9–3.5%/yr vs 5%) and stress yield (vs 4%). R7 is documentation only.
- **Hold-outs clean:** no hold-out PLAN exists and no hold-out file (2017–2021 BTC/ETH/BNB; SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI) was loaded by v2.0 or v2.1.
- Summary and v2.0 vs v2.1 comparison: `docs/BACKTEST_RESULTS.md` §12 (including the capital-density dilution finding).
- Not done: grid-reviewer review of the v2.1 code and results; harvester charts. Branch `harvester-v2-1` is not merged or pushed (user's decision).
- Test (to reproduce): `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_harvester_r0*.py tests/test_harvester21_r0*.py`.
- Next: none in this line. A new design needs a new spec and PLAN; it would be selected after two seen calibration results on 2021–2026, so only the hold-outs or data after 2026-12 would test it cleanly.

## What changes versus v2.0 (PDF §1)
Deeper main grid (floor −60% A / −70% B, 25 / 22 rungs), smaller base (10% / 8%, 5 / 4 lots), a sub-floor **elastic recycler** (10% of capital, 8 slots, quotes below the floor around min(P_floor, VWAP_7d) so the 42–45% "dead" hours can earn), a **sinking-fund unlock** (the 20% reserve pays off at most 4 remaining lots when price is back above the weekly VWAP), a larger cash buffer (55% / 60%), lower yield gates (5% / 4%).

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | [Scope, constants and config](r01-scope-config/requirements.md) | `r01-scope-config/` | Done |
| R2 | [Ladder, partition and drawdown bound](r02-ladder/requirements.md) | `r02-ladder/` | Done |
| R3 | [Sub-floor elastic recycler](r03-recycler/requirements.md) | `r03-recycler/` | Done |
| R4 | [Cycle end: sell-out, sinking-fund unlock, compounding](r04-cycle-end/requirements.md) | `r04-cycle-end/` | Done |
| R5 | [Metrics and gates v2.1](r05-metrics-gates/requirements.md) | `r05-metrics-gates/` | Done |
| R6 | [Calibration study](r06-calibration/requirements.md) | `r06-calibration/` | Done (NO-GO both tiers) |
| R7 | [Hold-outs and documentation](r07-holdouts-docs/requirements.md) | `r07-holdouts-docs/` | Done (documentation only, hold-outs not run) |

## Decisions (user, 2026-12-25)
1. **D_ATR = (Close − VWAP_7d) / ATR_1d** (identical to v1 / v2.0; no ATR_4h distortion).
2. **VWAP_7d = Σ(P_typ × V_quote) / Σ(V_quote)** over 168 hourly bars, P_typ = (H + L + C) / 3. Agent note: this is neither the manual's primary (Σ V_quote / Σ V_coin, what v1 / v2.0 code uses) nor its fallback (P_typ weighted by base volume); it weights hours by quote turnover, so it sits slightly above the exact average cost. It moves D_ATR a little against v2.0. R1 adds a data-only check of the difference (no strategy result) and the v2.0 code path stays as it is.
3. **Worst-case drawdown bounds** as recomputed: Tier A 22.8% at −73% (holds to −75.7%), Tier B 23.3% at −82% (holds to −83.8%); a monotonic drop like 2022 (−77%) or 2018 (−84%) crosses 25% if entered at the absolute peak.
4. **Recycler:** re-quote when |P_target,j − P_armed,j| / P_armed,j ≥ δ_rec (unsigned); resting ARMED_BUY orders are purged to IDLE when D_ATR leaves [−2.2, 0] or Close ≥ P_floor.
5. **Sinking fund:** fires when D_ATR > 0 and the remaining lots are between 1 and 4 inclusive, with solvency guard R_op ≥ 1.10 × L_rem; the loss comes only from the operating reserve, the Cash-Flow Wallet is never touched.
6. **Gates:** yield ≥ 5.0%/yr, 1.5× stress yield ≥ 4.0%/yr (MDD ≤ 25%, integrity ≥ 1.00, ≥ 75% active months unchanged). The temporal hold-out (2017–2021) is evaluated under CONDITIONAL GO (v2 rule at these thresholds); the R9 hold-out sets stay completely untouched until a tier is frozen.

## Out of scope
Futures, hedges, funding, live or paper orders, changes to the current engine, v1 and v2.0 results.
