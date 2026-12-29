# Spec: Barbell Cash-Flow Portfolio v1.0 (backtest verification, then sub-account paper/testnet prep)

Branch `barbell-portfolio`, worktree `.worktrees/barbell-portfolio` (from `main` d5a6224, merged with `harvester-v2-1` dd28df6). Data CSVs stay in the main checkout's `data/`.

## Next session (handoff)
**Status: closed (NO-GO), 2026-12-28.** B1 and B2 done; B3 not applicable (skipped).
- B2 verdict NO-GO (`reports/barbell-portfolio-v1/SUMMARY.md`, `docs/BACKTEST_RESULTS.md` §13): yield 2.12% / 3.35% (earn 0 / 0.035) vs 6.0%, MDD 31.5% vs 25%, min operating ratio 0.674 vs 0.75; only months-with-inflow passes. Sleeve A (continuous Pyramid) failed; Sleeve B coins ran 3.2-3.7% yield with MDD 9-18%.
- Next design (proposal only, needs its own spec and user approval): `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` (v3.0).
- No rescue variant and no re-tuning on this span. Any new portfolio design (for example Harvester-only) is a new post-hoc spec on seen data; hold-outs stay unloaded.
- Test: `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest --with requests python -m pytest -q -p no:cacheprovider tests/test_pyramid_r*.py tests/test_harvester*.py tests/test_barbell_r02.py` -> 454 passed.

## Introduction
Two existing, tested spot engines combined at portfolio level with zero parameter sweeps, judged by one unified cash-flow framework. Reference capital 100,000 USDT in two isolated sleeves (two Binance sub-accounts, so BTCUSDT orders and balances never collide). Both source strategies were closed NO-GO on their own gates; this portfolio test is a post-hoc verification on the already seen span 2021-11-22 → 2025-12-15, not a new out-of-sample test.

- **Sleeve A (40%, 40,000 USDT, BTCUSDT):** Pyramid v1, `hedge_enabled=False`, 85% spot / 15% idle USDT, X 0.30; fixed W168, k2.0, K0.2, c0.65, ADX 25 / 22; 80/20 sweep; continuous run.
- **Sleeve B (60%, 60,000 USDT):** Harvester v2.1, 20,000 each on BTCUSDT (Tier A), ETHUSDT and BNBUSDT (Tier B); `step_pct` 0.025 (BTC) / 0.040 (ETH, BNB), K 0.5; 80/20 wallet sweep; optional Earn overlay (`earn_apr` 0.00 / 0.035) on the Sleeve B safety buffer.
- **Portfolio gates:** equity MDD ≤ 25%; operating ratio ≥ 0.75 and final integrity ≥ 1.00; annualized wallet yield ≥ 6.0% (≥ 4.5% at 1.5× costs); ≥ 80% active months with positive wallet inflow.
- **Data discipline:** no hold-out file loaded (2017–2021, 8 unseen Tier B altcoins, 2025-12-22 → 2026-12-22).

| Section | Title | Folder | Status |
|---|---|---|---|
| B1 | [Workspace and spec](b01-workspace-spec/requirements.md) | `b01-workspace-spec/` | Done |
| B2 | [Continuous Sleeve A runner, synchronized aggregator, foreground verification report](b02-sleeve-a-aggregator-report/requirements.md) | `b02-sleeve-a-aggregator-report/` | Done (NO-GO) |
| B3 | [Sub-account configs and runbook](b03-subaccount-runbook/requirements.md) | `b03-subaccount-runbook/` | Skipped (line closed NO-GO) |

## Decisions (confirmed by the user before B2)
- **D-B1 Sleeve A sweep share:** opt-in `PyramidConfig.profit_to_wallet` (default 1.0, omitted from `to_json()` at default, so old hashes are unchanged). Sleeve A uses 0.80: 80% of each sale's positive realized profit goes to the Cash-Flow Wallet, 20% stays in operating cash.
- **D-B2 Sleeve A:** `below_d="hedge"`, `hedge_enabled=False`, `margin_reserve=0.15`, **X = 0.30** (variant C of `reports/pyramid-v1-no-hedge`: 85% active spot, 15% idle USDT). W168, k2.0, K0.2, c0.65, theta_lock 25 / unlock 22.
- **D-B3 Sleeve B:** v2.1, K 0.5, 20,000 USDT each, `step_pct` on the tier's grid center: BTCUSDT Tier A 0.025; ETHUSDT and BNBUSDT Tier B 0.040.
- **D-B4 Capital:** one continuous run 2021-11-22 -> 2025-12-15 at 40,000 (A) and 3 x 20,000 (B); size-dependent slippage and minNotional act at real size. This differs on purpose from Study 3's 2-month 1,000 USDT windows. Earn overlay (`earn_apr` 0.00 / 0.035) only on the Sleeve B safety buffer (primary gate metric); Sleeve A's 6,000 USDT idle reserve earns 0% in the gate and is reported separately as information.
- **D-B5 B3 scope:** frozen sub-account JSON/YAML configs, `docs/BARBELL_PORTFOLIO_RUNBOOK.md`, adapter interface specification (design only). No live exchange runner before the B2 results are reviewed.

## Out of scope
Parameter sweeps or re-tuning, hold-out runs, live or mainnet orders, changes to either engine's default behavior, the current engine (`BaseGridStrategy`).
