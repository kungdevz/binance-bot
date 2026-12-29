# Spec: Regime-Adaptive Concentrated LIFO & House-Money Alpha System v3.0 (backtest only)

Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` (English spec) and `docs/Next_Gen_Cashflow_Grid.md` (user's bilingual draft, kept as is). Branch `regime-cashflow-v3`, worktree `.worktrees/regime-cashflow-v3`, from `5f7bbed`.

## Next session (handoff)
**Status (2026-12-28): spec scaffold only, waiting for user review.** No code, no backtest, no hold-out file opened.
- Next: user reviews R1–R5 and answers D1–D8; then R1 requirements → design → code.
- Test (per section, when built): `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_regime3_r0N_*.py`.

## Introduction
Spot LIFO grid that runs only in sideways regimes (ER14d), concentrated in 9 rungs to −18%, with inventory skew; exits to USDT Earn in confirmed bear regimes; 4-vault ledger with a principal-protected profit split; an isolated futures pod funded only from realized profit. Follows the closed NO-GO lines in `docs/BACKTEST_RESULTS.md` §11–§13.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | [Daily indicators, Kaufman ER and 3-state regime machine](r01-regime-er/requirements.md) | `r01-regime-er/` | Not started |
| R2 | [Concentrated 9-rung ladder, ATR profit step, inventory skew](r02-concentrated-skew-grid/requirements.md) | `r02-concentrated-skew-grid/` | Not started |
| R3 | [Capital partition, 4-vault ledger, watermark split, Earn](r03-four-vault-ledger/requirements.md) | `r03-four-vault-ledger/` | Not started |
| R4 | [House-money alpha futures pod](r04-house-money-alpha/requirements.md) | `r04-house-money-alpha/` | Not started |
| R5 | [One-shot hold-out evaluation and documentation](r05-one-shot-holdouts/requirements.md) | `r05-one-shot-holdouts/` | Not started |

## Rules for all sections
- Zero parameter sweeps; every constant comes from the manual.
- Hold-out CSVs (`*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, rows ≥ 2025-12-15) stay unopened until R5 and its committed PLAN.
- Existing engines (Harvester, Pyramid, current engine) and their results stay unchanged.
- One test file per section; run only that file when the section is done.

## Resolved (user, 2026-12-28)
1. Regime timing: daily indicators at the 23:00 UTC bar close; queued taker actions at the 00:00 UTC open.
2. Priority BEAR_CASH_OUT > DEFENSIVE_FREEZE > SIDEWAYS_HARVEST; neutral band 0.30 < ER14d ≤ 0.45 holds the current state (WAIT stays WAIT, ACTIVE keeps quoting); freeze exit at ER14d ≤ 0.35 and D_ATR_1d ≥ −1.80 with bear false; sell-out while frozen → WAIT.
3. Hard gates MDD ≤ 25.0%, yield ≥ 6.5%/yr (1.0×), 1.5× yield ≥ 5.0% and MDD ≤ 25.0%; informational MDD ≤ 20.0%, yield ≥ 8.0%.

## Open decisions (needed before the section named)
| ID | Question | Needed by |
|---|---|---|
| D1 | Meaning of C_op,prev and reserve accounting in the unlock / next-cycle formula (manual §4.1) | R3 |
| D2 | Spacing of the 3 upside lots, which vault funds them, and whether they count toward q | R2 |
| D3 | Earn rate r_earn and its source (B2 used 0.00 and 0.035) | R3 |
| D4 | VWAP7d formula: Σ V_quote / Σ V_base (manual) or Σ(P_typ V_quote) / Σ V_quote (Harvester v2.1 decision 2) | R1 |
| D5 | Is one fixed-parameter run on the seen span 2021-11-22 → 2025-12-15 allowed before R5, and what may it change | R5 |
| D6 | R5 universe and capital: 10,000 USDT per coin or a 100,000 USDT portfolio; which coins | R5 |
| D7 | Consistency gate over all calendar months or only active months | R3 |
| D8 | Code location: new package `grid_bot/strategy/regime_v3/` that imports Harvester modules (proposed, keeps v2.1 hashes) or edits inside `grid_bot/strategy/harvester/` (manual §6.1) | R1 |

## Out of scope
Live or testnet trading, sub-account configs, runbooks, any parameter search, the current engine.
