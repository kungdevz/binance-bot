# Study 3 read-only diagnostics

Re-runs of the study-3 configurations (same code, data, windows); no parameter was selected or changed. Selection set, not a live estimate.

## 1. Tier-1 in-sample (2021-11-22 → 2024-12-09): why all 216 settings were rejected

| coin | settings | fail eqMDD > 30% | fail DDR > 3.5 | fail PF < 1.5 | fail fee drag > 30% | fail only eqMDD | fail only DDR | fail only PF | best eqMDD | median eqMDD / DDR / PF | hold X 0.425 eqMDD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 216 | 216 | 0 | 216 | 0 | 0 | 0 | 0 | 36.5% | 46.9% / 1.2 / 0.31 | 31.6% |
| ETHUSDT | 216 | 216 | 1 | 211 | 0 | 5 | 0 | 0 | 32.9% | 48.3% / 1.3 / 0.61 | 36.8% |
| BNBUSDT | 216 | 214 | 0 | 216 | 0 | 0 | 0 | 2 | 26.1% | 45.1% / 1.2 / 0.50 | 32.4% |

Primary blocker (most failures): BTCUSDT eq_mdd, ETHUSDT eq_mdd, BNBUSDT pf. Hold X here = 50% of the 85% spot capital in coin at the first close, the rest and the 15% reserve in USDT.

## 2. BTC walk-forward OOS: spot grid vs perp hedge

Stitched check: final equity 1977 (study 1977), PF 1.31 (study 1.31). Trade values are scaled by the chained window level, as in the stitched metrics.

| part | trades | gross profit | gross loss | net | PF |
|---|---|---|---|---|---|
| spot grid sales (lots and base) | 548 | 639.3 | 435.9 | 203.4 | 1.47 |
| perp hedge (PnL + funding − fees) | 19 | 53.5 | 91.7 | -38.2 | 0.58 |
| all | 567 | 692.8 | 527.6 | 165.2 | 1.31 |

| hedge close reason | count | net | wins |
|---|---|---|---|
| new_base | 9 | 53.5 | 9 |
| reclaim | 10 | -91.7 | 0 |

Cash-Flow Wallet (positive spot realized swept): 639.3 USDT; spot fees 80.7. Hedge: PnL -31.3, funding +0.9, futures fees 8.1.

### 1.5× fees and slippage on the same picks (informational; spot and futures fees and slippage × 1.5)

| run | return | eqMDD | PF | weekly yield | §8.3 pass (PF > 1.5 and weekly yield > 0) |
|---|---|---|---|---|---|
| 1× | 97.7% | 23.4% | 1.31 | 0.092% | FAIL |
| 1.5× | 92.2% | 23.6% | 1.30 | 0.089% | FAIL |

Run checks: 648 in-sample runs, 17 + 17 OOS runs, max |cashflow_gap| 7.67e-13.

