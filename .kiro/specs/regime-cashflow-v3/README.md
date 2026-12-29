# Spec: Regime-Adaptive Concentrated LIFO & House-Money Alpha System v3.0 (backtest only)

Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` (English spec) and `docs/Next_Gen_Cashflow_Grid.md` (user's bilingual draft, kept as is). Branch `regime-cashflow-v3`, worktree `.worktrees/regime-cashflow-v3`, from `5f7bbed`.

## Next session (handoff)
**Moving to a new Windows / PowerShell computer (2026-12-28):** read `docs/HANDOFF_REGIME_V3_R5.md` first (repo and data setup, R5 steps, open decisions, memories to recreate).
**Reminder:** data comes from the TEMPORARY branch `regime-v3-data-transfer`; delete it (`git push origin --delete regime-v3-data-transfer`) when R5 testing is complete.
**Status (2026-12-28): R1–R4 done.** R4 = `grid_bot/strategy/regime_v3/alpha_pod.py` (isolated house-money perp breakout pod, wired into `RegimeV3Session`); O1 resolved (unlock gate counts downside rungs only). 159 synthetic tests green (R1 69, R2 32, R3 41, R4 17). No real-data run, no hold-out file opened.
- Next: R5 (one-shot hold-outs): update `r05-one-shot-holdouts/` requirements → design → PLAN.md (committed before any run) → runner. Needs: the data list per D6 cohort (spot `QuoteVolume` CSVs, perp klines + funding where they exist), a committed public snapshot of USD-M perp filters (`PerpFilters`; no exchange call from the dev Mac), config hashes for 1.0× / 1.5× and r_earn 0.035 / 0.00, warm-up rule (`score_from`), and the hold-out guard (`load_hourly(path, plan_path)`). D5: the seen 2021-11-22 → 2025-12-15 span runs once after PLAN.md as an information row only.
- Runner API: `RegimeV3Session(RegimeV3Config(symbol, r_earn, cost_mult, alpha_enabled, period), flt, perp_flt=...)`, `.run(df_1h, score_from, perp, funding)`; `metrics.run_metrics(tel, c0, session.pod)`, `metrics.gates(base, stress)`.
- Test (per section): `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_regime_v3_r0N.py`.

## Introduction
Spot LIFO grid that runs only in sideways regimes (ER14d), concentrated in 9 rungs to −18%, with inventory skew; exits to USDT Earn in confirmed bear regimes; 4-vault ledger with a principal-protected profit split; an isolated futures pod funded only from realized profit. Follows the closed NO-GO lines in `docs/BACKTEST_RESULTS.md` §11–§13.

| Section | Title | Folder | Status |
|---|---|---|---|
| R1 | [Daily indicators, Kaufman ER and 3-state regime machine](r01-regime-er/requirements.md) | `r01-regime-er/` | Done (2026-12-28) |
| R2 | [Concentrated 9-rung ladder, ATR profit step, inventory skew](r02-concentrated-skew-grid/requirements.md) | `r02-concentrated-skew-grid/` | Done (2026-12-28) |
| R3 | [Capital partition, 4-vault ledger, watermark split, Earn](r03-four-vault-ledger/requirements.md) | `r03-four-vault-ledger/` | Done (2026-12-28) |
| R4 | [House-money alpha futures pod](r04-house-money-alpha/requirements.md) | `r04-house-money-alpha/` | Done (2026-12-28) |
| R5 | [One-shot hold-out evaluation and documentation](r05-one-shot-holdouts/requirements.md) | `r05-one-shot-holdouts/` | Done (2026-12-29): NO-GO, see `docs/BACKTEST_RESULTS.md` §14 |

## Rules for all sections
- Zero parameter sweeps; every constant comes from the manual.
- Hold-out CSVs (`*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, rows ≥ 2025-12-15) stay unopened until R5 and its committed PLAN.
- Existing engines (Harvester, Pyramid, current engine) and their results stay unchanged.
- One test file per section; run only that file when the section is done.
- Code location (D8): `grid_bot/strategy/regime_v3/`; Harvester and Pyramid modules are imported, never edited. Test file per section: `tests/test_regime_v3_r0N.py`.

## Resolved (user, 2026-12-28)
1. Regime timing: daily indicators at the 23:00 UTC bar close; queued taker actions at the 00:00 UTC open.
2. Priority BEAR_CASH_OUT > DEFENSIVE_FREEZE > SIDEWAYS_HARVEST; neutral band 0.30 < ER14d ≤ 0.45 holds the current state (WAIT stays WAIT, ACTIVE keeps quoting); freeze exit at ER14d ≤ 0.35 and D_ATR_1d ≥ −1.80 with bear false; sell-out while frozen → WAIT.
3. Hard gates MDD ≤ 25.0%, yield ≥ 6.5%/yr (1.0×), 1.5× yield ≥ 5.0% and MDD ≤ 25.0%; informational MDD ≤ 20.0%, yield ≥ 8.0%.

## Engineering decisions D1–D8 (user, 2026-12-28, exact wording)
- **D1 (Sinking-Fund & Cash-Out Settlement — R3):** Let `C_op_start` be operating cash entering a cycle. At any Taker liquidation (`Sinking-Fund Unlock` or `BEAR_CASH_OUT`), all held lots sell at `Open_{t+1} * (1 - s)` for net proceeds `S_exit = Q_held * P_exit * (1 - f_t)` (realizing loss `L_actual = Cost_held - S_exit`). Unfilled buys cancel, `S_exit` credits `C_op`, and `R_op` merges into `C_op` (`R_op_next = 0`): `C_op_next = C_op_t + S_exit + R_op_t = C_op_start + R_op_retained - L_actual`. `W_cf` and `V_alpha` are never touched. Any excess loss where `L_actual > R_op_t` increments `unamortized_deficit` and naturally triggers Principal Recovery Mode (`I_op < 1.00` -> `40/60/0` split) until `C_0` is restored.
- **D2 (3 Upside Base Lots — R2):** Funded from `C_op` within `C_alloc = mu_d * 0.45 * C_op_start` (`x_init = 0.20 * C_alloc`). Split into 3 equal-quantity static `LIMIT_SELL` lots at `ceil(P_entry_0 * (1 + delta_base_0)^k / tickSize) * tickSize` for `k in {1, 2, 3}`, using `delta_base_0` locked at entry. They are never re-bought in-cycle, DO count toward `Cost_held` in inventory ratio `q_t = Cost_held / C_alloc`, and are EXEMPT from `skew.py` sell-target compression (only downside LIFO rungs compress).
- **D3 (Earn Rate & Settlement — R3):** Deterministic constant rate `r_earn = 0.035` (`3.5%` APR) is the primary gate baseline, accrued hourly on unencumbered `C_op` cash (excluding notional locked in open `ARMED_BUY` orders) and settled through the Watermark Split on the final hour of each UTC calendar month. Always run and report `r_earn = 0.00` (`0.0%` APR) side-by-side as the pure-trading diagnostic.
- **D4 (`VWAP_7d` & `VWAP_28d` Formula — R1):** Use Harvester `v2.1`'s exact quote-turnover weighted typical-price formula `sum(TP_i * V_quote_i) / sum(V_quote_i)` (over `168` and `672` hourly bars) for 100% continuity with tested primitives; compute `ATR_1w` via causal 14-period Wilder smoothing on completed 7-day bars.
- **D5 (Seen `2021–2025` Reference Run — R5):** Zero real-data runs during `R1–R4`. In `R5`, after `PLAN.md` is committed, the seen `2021-11-22` to `2025-12-15` span may be run once strictly as an informational reference row with zero parameter changes permitted; the `GO / NO-GO` verdict depends solely on the untouched hold-out cohorts.
- **D6 (`R5` Universe, Scale & Perp Availability Fallback — R5):** Run per-coin at `C_0 = 10,000 USDT` across all 3 untouched hold-out cohorts (`2017-08` to `2021-10` on `BTC/ETH/BNB` with `BNB tickSize = 0.0001`; `2025-12-22` to `2026-12-22` on `BTC/ETH/BNB`; and the 8 unseen XS coins `SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI`), plus an equal-weight `BTC+ETH+BNB` portfolio rollup on shared temporal spans. Where historical perpetual/funding CSVs exist (e.g., `2025–2026` hold-out), `alpha_enabled = True` (`70/15/15` split); on spans/files without perp data (`2017–2019` and spot-only `*_harv_xs.csv`), `alpha_enabled = False` cleanly (`70% W_cf / 30% R_op / 0% V_alpha`).
- **D7 (`>= 90%` Positive-Months Gate Denominator — R3):** Denominator is **all full scored UTC calendar months** (`>= 672` scored hours in the month, including `WAIT` and `BEAR_CASH_OUT` months). Also report active-month inflow share alongside as informational.
- **D8 (Code Location — R1):** Approved — place all new v3.0 code in `grid_bot/strategy/regime_v3/`, importing existing primitives without modifying `harvester` or `pyramid` modules.

## R1 design choices (user-confirmed 2026-12-28)
Complete-24h-day gap rule; Monday 00:00 → Sunday 23:00 UTC weekly bars for ATR1w; BEAR_CASH_OUT → WAIT on the first complete day with the bear condition false (same-close entry allowed); "bear rule false" = 2-day signal not yet fired, so day 1 of a crash (ER14d > 0.45 or D_ATR_1d < −2.20) freezes and cancels armed buys.

## R2 design choices (user-confirmed 2026-12-28)
Skew compression uses each lot's entry-locked δ_base (continuous at q = 0.50; practical minimum 1.32% clears 1.5× stress fees; 1.0% floor kept as a guard); widened buys keep the USDT budget u_m (C_alloc ceiling); sell targets use the actual fill price (gap-down opens included). Unlock check moved to R3 requirement 6b.

## O1 resolution (user, 2026-12-28)
Sinking-fund unlock lot gate: 1 ≤ N_downside_held ≤ 3 (held downside rungs only; the 3 D2 upside lots and dust excluded, so a cycle with no downside lot never unlocks). L_rem and `exit_all` stay over all held lots (downside + upside, dust excluded): L_rem = Cost_held_all − Q_held_all × Close × (1 − f_taker − s) > 0 and R_op ≥ 1.10 × L_rem.

## Out of scope
Live or testnet trading, sub-account configs, runbooks, any parameter search, the current engine.
