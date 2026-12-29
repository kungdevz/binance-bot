# barbell-portfolio-v1: PLAN (committed before the run)

Spec: `.kiro/specs/barbell-portfolio/` (B2). Tool: `python -m grid_bot.tools.barbell_report run --plan reports/barbell-portfolio-v1/PLAN.md`.

## Disclosure
**Post-hoc verification on seen data.** Span 2021-11-22 -> 2025-12-15 (end exclusive) is the span of Study 3, the Pyramid no-hedge ablation and the Harvester v2.1 calibration. Their results, including per-coin yield and drawdown, were read before this plan. Both source strategies were closed NO-GO on their own gates. This run is not an out-of-sample test and its numbers are calibration results, not a forecast.

**Hold-outs:** none loaded (2017-2021 files, the 8 unseen Tier B altcoins, 2025-12-22 -> 2026-12-22). The calibration CSVs (`*_1h_pyr_calib.csv`) physically contain rows after 2025-12-15; the loader drops every row with `Time >= 2025-12-15` immediately after reading, before indicators or any engine see them, and refuses paths containing `holdout` or `harv_xs`. No parameter is searched; every value below is fixed.

## Portfolio (100,000 USDT, two sub-accounts, continuous, no resets of capital)
| sleeve | engine | symbol | capital | fixed parameters |
|---|---|---|---|---|
| A (40%) | Pyramid v1 | BTCUSDT | 40,000 | X 0.30, `below_d="hedge"`, `hedge_enabled=False`, `margin_reserve` 0.15 (6,000 idle), W168, k2.0, K0.2, c0.65, ADX lock 25 / unlock 22, `profit_to_wallet` 0.80 |
| B1 | Harvester v2.1, Tier A | BTCUSDT | 20,000 | `step_pct` 0.025, K 0.5, wallet sweep 0.80 |
| B2 | Harvester v2.1, Tier B | ETHUSDT | 20,000 | `step_pct` 0.040, K 0.5, wallet sweep 0.80 |
| B3 | Harvester v2.1, Tier B | BNBUSDT | 20,000 | `step_pct` 0.040, K 0.5, wallet sweep 0.80 |

Capital is the true target allocation, so slippage (size term) and `minNotional` act at real order size. This differs on purpose from Study 3's 2-month, 1,000 USDT reset windows; results are not a rescale of earlier studies.

## Method
- Sleeve A: one continuous `run_backtest` from 2021-11-22 (first bar with complete indicators), no walk-forward windows. BTC perp klines are passed only because `below_d="hedge"` requires them; no short is ever opened.
- Sleeve B: three continuous `harvester.session.run` calls, scored from 2021-11-22.
- Aggregator: pure post-processing on a common hourly index from the latest sleeve start to 2025-12-15. Operating equity = equity without the Cash-Flow Wallet. Wallet = engine wallets + swept Earn interest.
- Earn overlay `earn_apr` in {0.00, 0.035}: simple interest accrued hourly (apr / 8760) on the Sleeve B safety buffer (tier buffer x capital: 11,000 + 12,000 + 12,000 = 35,000 USDT, constant), swept to the wallet at each UTC month end. Sleeve A's 6,000 USDT idle reserve earns 0% in the gates; a 0.035 variant including it is reported as information only.
- Costs: 1.0x and 1.5x (fees and slippage) for every engine.

## Gates (frozen; all at both earn_apr unless noted)
1. Combined equity (operating + wallet + accrued interest) MDD <= 25%.
2. Operating equity / 100,000 >= 0.75 at every bar, and final (operating + wallet) / 100,000 >= 1.00.
3. Annualized wallet yield (wallet inflows / 100,000 / years) >= 6.0%.
4. >= 80% of active UTC months (any component with >= 168 active hours) have net wallet inflow > 0.
5. 1.5x costs: yield >= 4.5% and MDD <= 25%.
Verdict GO = all five; otherwise NO-GO. No rescue variant is added after the result is read.

Run checks: max |cashflow_gap| over all sleeves <= 0.01 USDT.

## Config hashes (SHA-256 of the sorted JSON)
- A 1.0x `c7e7960971761d6fc79943e7ef1ec8abe7e2703d6bf75226817c6c463eb77917`
- A 1.5x `37c3493fe24d6203e86878da77858ead0e588a41bc9e48c0f153b918f16a5b6f`
- B BTCUSDT 1.0x `7593b3cace73ff7107fe21bf2d38ea80bc3335ed2d376e31fe0cc256e3032280`
- B BTCUSDT 1.5x `fd0169b127974ab62ecb1afa663125494bf8d401f50ecfff621067c82043073d`
- B ETHUSDT 1.0x `7ee4f4a12a5347dc21ed98724e899f936bf33f3a7dd87c9b269991b4e64faaa8`
- B ETHUSDT 1.5x `b14ff19f9e9ad8ffe3c0aca8cf485d162f194d92211190ae8641e5adf2a3a09a`
- B BNBUSDT 1.0x `a819dcaae6d80bbbdc2a6e1f5c1703167427f189f0a62243fb4c4a7608c77074`
- B BNBUSDT 1.5x `43bf3acdabd1c56a8518d54522b058bbd1e6c8e900fed3f07652b6da1f8de823`
