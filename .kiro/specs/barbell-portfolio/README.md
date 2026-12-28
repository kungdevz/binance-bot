# Spec: Barbell Cash-Flow Portfolio v1.0 (backtest verification, then sub-account paper/testnet prep)

Branch `barbell-portfolio`, worktree `.worktrees/barbell-portfolio` (from `main` d5a6224, merged with `harvester-v2-1` dd28df6). Data CSVs stay in the main checkout's `data/`.

## Next session (handoff)
- B1 done. Start **B2** in a new session, but first answer D-B1..D-B4 (below).
- Test (both engines): `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest --with requests python -m pytest -q -p no:cacheprovider tests/test_pyramid_r*.py tests/test_harvester*.py` → 443 passed at B1.
- Runs are foreground only (user rule for this spec); runs over the tool limit need the user's terminal.

## Introduction
Two existing, tested spot engines combined at portfolio level with zero parameter sweeps, judged by one unified cash-flow framework. Reference capital 100,000 USDT in two isolated sleeves (two Binance sub-accounts, so BTCUSDT orders and balances never collide). Both source strategies were closed NO-GO on their own gates; this portfolio test is a post-hoc verification on the already seen span 2021-11-22 → 2025-12-15, not a new out-of-sample test.

- **Sleeve A (40%, 40,000 USDT, BTCUSDT):** Pyramid v1, `hedge_enabled=False`, 85% spot / 15% idle USDT, X 0.30; fixed W168, k2.0, K0.2, c0.65, ADX 25 / 22; continuous run.
- **Sleeve B (60%, 60,000 USDT):** Harvester v2.1, 20,000 each on BTCUSDT (Tier A), ETHUSDT and BNBUSDT (Tier B); `step_pct` 0.020, K 0.5; 80/20 wallet sweep; optional Earn overlay (`earn_apr` 0.00 / 0.035) on unencumbered Sleeve B USDT.
- **Portfolio gates:** equity MDD ≤ 25%; operating ratio ≥ 0.75 and final integrity ≥ 1.00; annualized wallet yield ≥ 6.0% (≥ 4.5% at 1.5× costs); ≥ 80% active months with positive wallet inflow.
- **Data discipline:** no hold-out file loaded (2017–2021, 8 unseen Tier B altcoins, 2025-12-22 → 2026-12-22).

| Section | Title | Folder | Status |
|---|---|---|---|
| B1 | [Workspace and spec](b01-workspace-spec/requirements.md) | `b01-workspace-spec/` | Done |
| B2 | [Continuous Sleeve A runner, synchronized aggregator, foreground verification report](b02-sleeve-a-aggregator-report/requirements.md) | `b02-sleeve-a-aggregator-report/` | Open |
| B3 | [Sub-account configs and runbook](b03-subaccount-runbook/requirements.md) | `b03-subaccount-runbook/` | Open |

## Open decisions (found while reading the code; answer before B2)
- **D-B1 Pyramid sweep share.** The engine moves 100% of each sale's realized profit to the Cash-Flow Wallet (`max(0, realized)`); Harvester moves 80% (`profit_to_wallet=0.8`). The brief asks 80/20 for Sleeve A. Options: add an opt-in `profit_to_wallet` to `PyramidConfig` (default 1.0, hash omitted at default, like `hedge_enabled`), or accept 100% for Sleeve A.
- **D-B2 `spot_share`.** There is no `spot_share` field. 85% spot / 15% idle equals `below_d="hedge"`, `hedge_enabled=False`, `margin_reserve=0.15` (variant A of `reports/pyramid-v1-no-hedge`). Use that, no new field.
- **D-B3 Harvester `step_pct` 0.020.** Not in the calibrated grids (Tier A 0.015/0.025/0.035, Tier B 0.025/0.040/0.055); allowed by the constructor (> 2 × maker fee). Confirm the value is intended and that ETH/BNB are Tier B in v2.1. K 0.5 is in the grid.
- **D-B4 Capital scaling.** Harvester `CAPITAL` default is 10,000; Pyramid default is 1,000. Both take `capital`; B2 runs them at 40,000 / 20,000. Minimum-notional and slippage terms scale with order size, so results are not a pure rescale of the 1,000 / 10,000 studies. Continuous runs also differ from the 2-month fresh-capital windows of Study 3.
- **D-B5 Live adapters.** Neither engine has a live runner; B3 scope (configs and runbook only, or adapter specs) needs a decision.

## Out of scope
Parameter sweeps or re-tuning, hold-out runs, live or mainnet orders, changes to either engine's default behavior, the current engine (`BaseGridStrategy`).
