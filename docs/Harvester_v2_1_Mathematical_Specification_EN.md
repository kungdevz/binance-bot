# Complete Mathematical Specification: Strategy v2.1 — Pure Cash-Flow Harvester

## 1. Executive Summary & Structural Evolution (v1 vs. v2.0 vs. v2.1)
Strategy v2.1 is engineered as a 100% Spot-Only Volatility-to-USDT Cash-Flow Harvester. It synthesizes quantitative finance and discrete mathematics across 8 core disciplines to structurally cap maximum portfolio drawdown via balance-sheet partitioning (Structural Bounded Drawdown), eliminating reliance on directional price prediction or perpetual futures short hedging.

| Quantitative Dimension | Strategy v1 (Hybrid) | Strategy v2.0 (Pure Spot) | Strategy v2.1 (Elastic Sub-Floor) |
|---|---|---|---|
| **1. Entry Filter** | Statistical zone -2.2 <= D_ATR <= 0 | Statistical zone -2.2 <= D_ATR <= 0 | Statistical zone -2.2 <= D_ATR <= 0 (Identical baseline using ATR_1d) |
| **2. Max Coin Exposure** | 85% to 100% (X=0.50) | 60% (Tier A) / 40% (Tier B) | 45% (Tier A) / 40% (Tier B) (Base + Main Grid + Recycler) |
| **3. Safety Buffer (C_buf)** | 0% to 15% (Short Margin) | 40% (Tier A) / 60% (Tier B) | 55% (Tier A) / 60% (Tier B) (Strictly locked uninvested USDT) |
| **4. Main Grid Span** | Narrow weekly channel | Geometric to -35% / -50% | Dense geometric down to -60% (25 rungs) / -70% (22 rungs) |
| **5. Downside Protection**| Perpetual Short Hedge | Trading halts below floor | Mathematically enforced MDD <= 25% via cash buffer |
| **6. Behavior Below Floor** | Await trend exhaustion | Inactive dead zone (42-45%) | Sub-Floor Elastic Recycler tracks VWAP_7d for perpetual cash |
| **7. Upside Trend Behavior**| Cancel sell orders (STATE 3)| Gradual limit scale-out | Scale-out limit sells; locks volatile spikes into realized USDT |
| **8. Bag Disposal** | Market-sell all inventory | Wait for all-time highs | Sinking-Fund Unlock: 20% reserve offsets remaining 1-4 lots |

## 2. Notation & System Constants (Per-Coin Base Capital C_op(0) = 10,000 USDT)
- **Tier A (BTC):** alpha_init = 0.10 (5 lots of 200 USDT), alpha_main = 0.25 (2,500 USDT, N_main = 25, f = 0.40), alpha_rec = 0.10 (1,000 USDT, N_rec = 8, delta_rec = 0.03), alpha_buf = 0.55 (5,500 USDT).
- **Tier B (ETH, BNB, Hold-out Alts):** alpha_init = 0.08 (4 lots of 200 USDT), alpha_main = 0.22 (2,200 USDT, N_main = 22, f = 0.30), alpha_rec = 0.10 (1,000 USDT, N_rec = 8, delta_rec = 0.04), alpha_buf = 0.60 (6,000 USDT).
- **Calibration Grid:** step_pct in {0.015, 0.025, 0.035} (Tier A) / {0.025, 0.040, 0.055} (Tier B); K in {0.0, 0.5}.

## 3. Core Mathematical Formulations (8 Phases)
1. **Entry Filter:** D_ATR(t) = (Close_t - VWAP_7d(t)) / ATR_1d(t). 
   * VWAP_7d uses quote volume weighting: sum(P_typ * V_quote) / sum(V_quote).
   * Gate: -2.2 <= D_ATR(t) <= 0. Execution: P_0 = Open_{t+1} * (1 + s_slip(t)).
2. **Capital Partition:** C_op = C_init + C_main + C_rec + C_buf. Cash invariant: Cash(t) >= C_buf.
3. **Geometric Rungs:** P_buy,i^main = P_0 * f^(i / N_main). Scale-out: P_sell,m^base = P_0 * (1 + m * step_pct).
4. **Pyramid Sizing:** q_main,i = [C_main / (N_main * (1 + K/2))] * [1 + K * (i - 1) / (N_main - 1)].
5. **LIFO & Ledger:** Pi_i = Net_Proceeds_i - Cost_i. 80% to CashFlowWallet, 20% to Operating_Reserve.
6. **Sub-Floor Recycler:** Active when Close_t < P_floor and -2.2 <= D_ATR(t) <= 0. 
   * Quotes 8 slots at P_ref(t) * (1 - j * delta_rec). Re-quotes on unsigned drift: |P_target - P_armed| / P_armed >= delta_rec. 
   * Purges resting unfilled bids back to IDLE when D_ATR exits [-2.2, 0] or Close >= P_floor.
7. **Sinking-Fund Unlock:** Triggered when D_ATR(t) > 0 and held lots between 1 and 4. If Operating_Reserve >= 1.10 * L_rem, liquidate at Open_{t+1}, absorb loss from reserve (Wallet untouched), and reset to WAIT.
8. **Drawdown Bounds & Gates:** 
   * MDD_worst(P_crash) = 1 - (C_buf + Q_max * P_crash) / C_op. 
   * Tier A (BTC -73% Crash): MDD_worst = 22.8% (Holds <= 25% down to -75.7%). 
   * Tier B (Alts -82% Crash): MDD_worst = 23.3% (Holds <= 25% down to -83.8%). Note: Absolute peak drops like 2018 (-84%) cross 25%.
   * Hard Gates: Combined MDD <= 25.0%, Cash Yield >= 5.0%/yr, Integrity >= 1.00, Active Months >= 75%, 1.5x Stress Yield >= 4.0%/yr. (Yield gates adjusted post-v2.0 observation; R9 hold-outs remain 100% unseen. Temporal hold-out uses CONDITIONAL GO).

## 4. R1 As-Built Design & Implementation Architecture
*Commit: 7bbb3f9 (2026-12-25)*

### 4.1 Code Change Map & Invariants
- **`tiers.py`**: Added `rec`, `n_rec`, `delta_rec` to `Tier`. Defined `TIER_A_V21`, `TIER_B_V21`. Exposure ceiling = `x_init + grid + rec`.
- **`config.py`**: Added `version` field (default "2.0"). Preserves historical R8 candidate hashes by dropping `"version": "2.0"` during serialization.
- **`indicators21.py`**: Implemented `vwap_typ_quote` and `indicators_v21` at the frame level (functionally identical to separate `d_atr_21`).
- **`harvester_data.py`**: Added `vwapdiff` command for data-only calibration diff inspection without strategy execution.

### 4.2 Empirical VWAP Difference (Calibration Files Data-Only Check)
| Coin | Mean |ΔD_ATR| | p99 | Max | VWAP Ratio (v2.1/v2.0) | Zone Membership Changed |
|---|---|---|---|---|---|
| BTCUSDT | 0.0213 | 0.1485 | 0.231 | 1.00092 | 0.64% |
| ETHUSDT | 0.0273 | 0.1811 | 0.369 | 1.00160 | 0.95% |
| BNBUSDT | 0.0221 | 0.1472 | 0.312 | 1.00110 | 0.75% |
*Conclusion:* Quote-turnover VWAP weighting shifts D_ATR by ~0.02 on average, flipping entry-zone membership on less than 1% of historical bars. It is not a material rule change.
