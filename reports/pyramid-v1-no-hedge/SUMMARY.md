# pyramid-v1-no-hedge: spot-only ablation of Strategy v1 (post-hoc, one shot)

Plan: `PLAN.md` (committed before any run). Same data span, windows and gates as Study 3 (`38ac222`); seen data, so every number is a calibration result, not a forecast. Hold-out not run.

Harvester v2.1 (informational): yield 2.9-3.5%, MDD 9.1-17.9%.

- S3: runs 14388 / expected 14388, errors 0, max |cashflow_gap| 4.2e-12, checks PASS
- A: runs 14391 / expected 14391, errors 0, max |cashflow_gap| 4.2e-12, checks PASS
- B: runs 14391 / expected 14391, errors 0, max |cashflow_gap| 5.1e-12, checks PASS
- C: runs 14394 / expected 14394, errors 0, max |cashflow_gap| 4.2e-12, checks PASS

## BTCUSDT

| metric | Study 3 (hedged) | A: 85% spot, X 0.5 | B: 100% spot, X 0.5 | C: 85% spot, X 0.3 | Hold X (0.5) |
|---|---|---|---|---|---|
| Total return | 97.7% | 134.5% | 84.0% | 138.5% | 72.7% / eqMDD 31.8% |
| Cash-Flow Wallet swept (USDT) | 639 | 768 | 898 | 793 |  |
| Simple annualized wallet yield | 18.2% | 21.9% | 25.6% | 22.6% |  |
| Principal integrity ((equity - wallet) / capital, last-window chain) | 1.34 | 1.58 | 0.94 | 1.59 |  |
| Equity MDD | 23.4% | 25.8% | 29.7% | 24.2% |  |
| DDR | 2.12 | 1.59 | 1.77 | 2.80 |  |
| Profit factor | 1.31 | 1.27 | 1.28 | 1.92 |  |
| WFE | 43% | 56% | 33% | 56% |  |
| Stability (±15% W) | FAIL | pass | FAIL | pass |  |
| 1.5x stress (Tier 1) | FAIL | FAIL | FAIL | FAIL |  |
| Windows active / paused | 17 / 4 | 17 / 4 | 17 / 4 | 17 / 4 |  |
| Tier-1 config | none | none | none | none |  |
| OOS auto-rejects | BTCUSDT: profit factor 1.31 < 1.5 | BTCUSDT: profit factor 1.27 < 1.5 | BTCUSDT: profit factor 1.28 < 1.5 | pass |  |
| ALL HARD GATES | NO-GO | NO-GO | NO-GO | NO-GO |  |

## ETHUSDT

| metric | Study 3 (hedged) | A: 85% spot, X 0.5 | B: 100% spot, X 0.5 | C: 85% spot, X 0.3 | Hold X (0.5) |
|---|---|---|---|---|---|
| Total return | -0.6% | -17.1% | -5.3% | 10.0% | 31.8% / eqMDD 37.4% |
| Cash-Flow Wallet swept (USDT) | 612 | 693 | 964 | 703 |  |
| Simple annualized wallet yield | 17.4% | 19.7% | 27.5% | 20.0% |  |
| Principal integrity ((equity - wallet) / capital, last-window chain) | 0.38 | 0.14 | -0.02 | 0.40 |  |
| Equity MDD | 45.9% | 49.1% | 53.4% | 30.9% |  |
| DDR | 3.24 | 2.37 | 2.72 | 1.97 |  |
| Profit factor | 1.90 | 1.54 | 1.89 | 2.16 |  |
| WFE | -0% | -10% | -2% | 6% |  |
| Stability (±15% W) | FAIL | FAIL | FAIL | FAIL |  |
| 1.5x stress (Tier 1) | FAIL | FAIL | FAIL | FAIL |  |
| Windows active / paused | 13 / 8 | 13 / 8 | 13 / 8 | 14 / 7 |  |
| Tier-1 config | none | none | none | none |  |
| OOS auto-rejects | ETHUSDT: equity MDD 45.9% > 30% | ETHUSDT: equity MDD 49.1% > 30% | ETHUSDT: equity MDD 53.4% > 30% | ETHUSDT: equity MDD 30.9% > 30% |  |
| ALL HARD GATES | NO-GO | NO-GO | NO-GO | NO-GO |  |

## BNBUSDT

| metric | Study 3 (hedged) | A: 85% spot, X 0.5 | B: 100% spot, X 0.5 | C: 85% spot, X 0.3 | Hold X (0.5) |
|---|---|---|---|---|---|
| Total return | -3.9% | 42.9% | 63.6% | 25.5% | 53.5% / eqMDD 31.4% |
| Cash-Flow Wallet swept (USDT) | 306 | 546 | 652 | 420 |  |
| Simple annualized wallet yield | 8.7% | 15.6% | 18.6% | 12.0% |  |
| Principal integrity ((equity - wallet) / capital, last-window chain) | 0.65 | 0.88 | 0.98 | 0.84 |  |
| Equity MDD | 30.1% | 30.6% | 27.0% | 25.9% |  |
| DDR | 1.75 | 2.24 | 3.97 | 3.02 |  |
| Profit factor | 0.72 | 1.65 | 1.77 | 1.72 |  |
| WFE | -2% | 20% | 26% | 13% |  |
| Stability (±15% W) | FAIL | FAIL | pass | pass |  |
| 1.5x stress (Tier 1) | FAIL | FAIL | FAIL | FAIL |  |
| Windows active / paused | 14 / 7 | 15 / 6 | 15 / 6 | 15 / 6 |  |
| Tier-1 config | none | none | none | none |  |
| OOS auto-rejects | BNBUSDT: equity MDD 30.1% > 30%; BNBUSDT: profit factor 0.72 < 1.5 | BNBUSDT: equity MDD 30.6% > 30% | BNBUSDT: DDR 3.97 > 3.5 | pass |  |
| ALL HARD GATES | NO-GO | NO-GO | NO-GO | NO-GO |  |

## Decision

- Study 3 (hedged): GO coins = none
- A: 85% spot, X 0.5: GO coins = none
- B: 100% spot, X 0.5: GO coins = none
- C: 85% spot, X 0.3: GO coins = none

## Reading (post-hoc, seen data)
- **No variant passes all hard gates on any coin.** The Tier-1 config is `none` for every variant and coin (in-sample and validation auto-rejects), and the 1.5× stress fails everywhere. Removing the hedge does not change the NO-GO.
- The S3 control reproduces Study 3 exactly (stitched return, equity MDD, picks identical on all coins), so the `hedge_enabled=True` path is unchanged.
- Removing the short helped BTC and BNB return (BTC 97.7% → 134.5% A, BNB −3.9% → 42.9% A). ETH got worse at X 0.5 (−17.1% A, equity MDD 49%).
- **Variant C (X 0.3)** is the only one with all three OOS auto-rejects clear on BTC (PF 1.92, MDD 24.2%) and BNB (PF 1.72, MDD 25.9%). ETH still fails: MDD 30.9% > 30% (barely), WFE 6%, stability FAIL. BTC and BNB fail on Tier 1, 1.5× stress and (BNB) WFE 13%.
- Hold X at X 0.3 (C): BTC 43.3% / eqMDD 20.2%, ETH 22.6% / 24.2%, BNB 32.5% / 20.2%. Hold X at 0.5 is in the tables.
- Cash-Flow Wallet yield (swept / 1,000 / OOS years) is 8.7–27.5% annualized, above Harvester v2.1's 2.9–3.5%, but equity MDD 24–53% is far above its 9.1–17.9%, and principal integrity is below 1.0 for ETH A/B/C and BNB A/B/C (wallet inflow does not offset principal loss). Not comparable one to one: different strategy, data and windows.
- Window counts: active / paused 13–17 / 4–8 of 21; pausing is identical or nearly so across variants.
- Caveat: C was motivated by earlier diagnostics on the same data; it is one of three pre-registered variants, not a tuned winner. Any follow-up needs new data (post-2026-12) and a new PLAN.
