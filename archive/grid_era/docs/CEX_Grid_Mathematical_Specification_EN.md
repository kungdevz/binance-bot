# Complete Mathematical & Architectural Reference Guide for Coding Agents
**Source Authority:** `CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md` (Categories 1–10, All 42 System Variables)  
**Purpose:** Golden mathematical specification, implementation alignment rules, and exact unit-test benchmarks for coding and review agents. **Zero improvisation is permitted outside these equations and gates.**

---

## 0. Iron Rules for Unit & Equation Hygiene (Category 10)

Before implementing or auditing any formula, enforce these four non-negotiable rules across the entire codebase:

1. **Decimal Conversion Rule:** Every proportional variable added to or subtracted from `1` inside algebraic formulas—specifically **$R_t, M_t, X, f_{\text{maker}}, f_{\text{taker}}, \delta, S_{\text{total}, t}$**—**must strictly be in decimal form** (e.g., $8\% = 0.08$, $0.10\% = 0.001$, $0.03\% = 0.0003$). Never plug raw percentage numbers directly into equations.
2. **Symbol Disambiguation ($D_t$ vs. $D_{\text{ATR}, t}$):**
   - $D_t$ is the **Bottom Grid Price Boundary** measured in **USDT** (e.g., $2,300.00\text{ USDT}$), used for STATE 4 boundary breach checks ($C_t \le D_t$).
   - $D_{\text{ATR}, t}$ is the **Volatility-Normalized Cost Deviation** measured in **dimensionless ATR multiples** (e.g., $-1.15\text{x}$ or $-2.50\text{x}$), used for STATE 0 entry zone checks and STATE 2/3 flash-shock locks.
3. **Volume Unit Matching in Square-Root Slippage:** Inside $\sqrt{Q_{\text{order}} / V_{1m, t}}$, since $Q_{\text{order}}$ is denominated in **Base Coins** (e.g., BTC, ETH, BNB), $V_{1m, t}$ **must pull Base Asset Volume (coins)**—never Quote Asset Volume (USDT).
4. **24/7 Crypto Calendar Scaling:** Weekly volatility projection must multiply Daily ATR by **$\sqrt{7}$** (never $\sqrt{5}$), and annualized Volatility, Sharpe, and Sortino ratios must multiply daily figures by **$\sqrt{365}$** (never $\sqrt{252}$).

---

## Category 1: CEX Asset Screening & Entry Positioning Equations

Every trading pair (`BTC/USDT`, `ETH/USDT`, `BNB/USDT`, etc.) must satisfy:

1. **365-Day Annualized Volatility Filter:**
   Let $r_d = \ln(C_d / C_{d-1})$ (or daily percentage return) over the trailing 365 days:
   $$\text{Annualized Volatility}_{365} = \sigma(r_d) \times \sqrt{365} \ge 0.20 \quad (20\%)$$
2. **Liquidity & Listing Age Filters:**
   - $\text{Market Cap} \ge 70\text{–}100\text{ million USD}$ (with deep 24h USDT Quote Volume $V_{\text{USDT}, 24h}$).
   - $\text{Listing Age} \ge 3\text{ years}$ of continuous active candlestick history on the CEX.
3. **Cost-Basis Entry Gate (Paired with Category 2.4 Advantageous Entry Zone):**
   Base position accumulation ($X$) is permitted **if and only if** price sits at or below the 7-day exchange cost basis **and** inside the Advantageous Entry Zone:
   $$-2.2 \le D_{\text{ATR}, t} \le 0 \quad \Longleftrightarrow \quad \text{VWAP}_{7d, t} - 2.2 \cdot \text{ATR}_{1d, t}(14) \le C_t \le \text{VWAP}_{7d, t}$$
   *(Critical Fix: Do NOT accumulate initial base inventory if $D_{\text{ATR}, t} < -2.2$, as this indicates an extreme downward dislocation / falling knife.)*

---

## Category 2: The 3 Orthogonal Mathematical Pillars (VWAP + ATR + ADX)

### 2.1 Pillar 1 — Exact Notional Rolling VWAP (`1h` Timeframe, Sliding Window $W$)
Never use 00:00 UTC session-resetting VWAP. Use a continuously sliding window of $W$ hourly bars (baseline $W = 168\text{h}$, swept across $W \in \{80, 168, 336, 720\}$):

- **Primary Formula (100% Tick-Exact CEX Quote Volume):**
  $$\text{VWAP}_t(W) = \frac{\sum_{i=t-W+1}^{t} V_{\text{USDT}, i}}{\sum_{i=t-W+1}^{t} V_{\text{coin}, i}}$$
- **Fallback Formula (Only if Quote Asset Volume $V_{\text{USDT}, i}$ is missing):**
  $$TP_i = \frac{H_i + L_i + C_i}{3}, \qquad \text{VWAP}_{\text{approx}, t}(W) = \frac{\sum_{i=t-W+1}^{t} \left( TP_i \times V_{\text{coin}, i} \right)}{\sum_{i=t-W+1}^{t} V_{\text{coin}, i}}$$

### 2.2 Pillar 2 — Wilder's Recursive ATR (`1d` and `4h` Timeframes, $n = 14$)
Requires a **minimum 100-day historical warm-up buffer** before evaluation start so Wilder's infinite-memory smoothing stabilizes:

1. **True Range ($TR_t$):**
   $$TR_t = \max\Big( H_t - L_t, \; |H_t - C_{t-1}|, \; |L_t - C_{t-1}| \Big)$$
2. **Wilder's Smoothing ($n = 14$):**
   $$\text{ATR}_{14} = \frac{1}{14}\sum_{i=1}^{14} TR_i, \qquad \text{ATR}_t = \frac{13 \cdot \text{ATR}_{t-1} + TR_t}{14}$$
   - Compute $\text{ATR}_{1d, t}(14)$ on `1d` bars for outer envelope sizing and $D_{\text{ATR}, t}$.
   - Compute $\text{ATR}_{4h, t}(14)$ on `4h` bars for adaptive step spacing $M_t$ and unlock cooldown $\overline{\text{ATR}}_{4h, 50} = \frac{1}{50}\sum_{k=0}^{49}\text{ATR}_{4h, t-k}$.
3. **Lag-Free Weekly Volatility Projection ($\text{ATR}_{\text{weekly}, t}$ & $\text{NATR}_{w, t}$):**
   $$\text{ATR}_{\text{weekly}, t} = \text{ATR}_{1d, t}(14) \times \sqrt{7}, \qquad \text{NATR}_{w, t} = \frac{\text{ATR}_{\text{weekly}, t}}{\text{VWAP}_{7d, t}}$$

### 2.3 Pillar 3 — Directional Movement Index & ADX (`4h` Timeframe, $n = 14$)
Let $\Delta H_t = H_t - H_{t-1}$ and $\Delta L_t = L_{t-1} - L_t$ on `4h` bars:

1. **Raw Directional Movement:**
   $$+DM_t = \begin{cases} \Delta H_t, & \text{if } \Delta H_t > \Delta L_t \text{ and } \Delta H_t > 0 \\ 0, & \text{otherwise} \end{cases}$$
   $$-DM_t = \begin{cases} \Delta L_t, & \text{if } \Delta L_t > \Delta H_t \text{ and } \Delta L_t > 0 \\ 0, & \text{otherwise} \end{cases}$$
2. **First-Stage Wilder's Smoothing:**
   $$\widetilde{+DM}_t = \frac{13 \cdot \widetilde{+DM}_{t-1} + (+DM_t)}{14}, \qquad \widetilde{-DM}_t = \frac{13 \cdot \widetilde{-DM}_{t-1} + (-DM_t)}{14}$$
3. **Directional Indicators ($+DI_t, -DI_t$):**
   $$+DI_t = 100 \times \frac{\widetilde{+DM}_t}{\text{ATR}_{4h, t}}, \qquad -DI_t = 100 \times \frac{\widetilde{-DM}_t}{\text{ATR}_{4h, t}}$$
4. **Directional Index ($DX_t$) & Second-Stage Wilder's Smoothing ($\text{ADX}_{4h, t}$):**
   $$DX_t = 100 \times \frac{|(+DI_t) - (-DI_t)|}{(+DI_t) + (-DI_t)}, \qquad \text{ADX}_t = \frac{13 \cdot \text{ADX}_{t-1} + DX_t}{14}$$
   *(Rule: Never trigger directional state changes on $+DI/-DI$ crossovers when $\text{ADX}_t < 20$; $+DI/-DI$ directionality is valid only at or above the calibrated ADX lock threshold, baseline $\ge 25$.)*

### 2.4 Volatility-Normalized Exchange Cost Deviation ($D_{\text{ATR}, t}$)
$$D_{\text{ATR}, t} = \frac{C_t - \text{VWAP}_{7d, t}}{\text{ATR}_{1d, t}(14)}$$
- **Equilibrium Zone ($-1.0 \le D_{\text{ATR}, t} \le +1.0$):** Normal two-way cash-flow oscillation.
- **Advantageous Entry Zone ($-2.2 \le D_{\text{ATR}, t} \le 0$):** Valid entry window for STATE 0 base accumulation (when no strong bear trend is active).
- **Dislocation Shock Zone ($|D_{\text{ATR}, t}| > 2.5$):** Immediate emergency Lock-Up ($D_{\text{ATR}, t} < -2.5 \to \text{STATE 2}$; $D_{\text{ATR}, t} > +2.5 \to \text{STATE 3}$) bypassing ADX lag.

---

## Category 3: Grid Envelope Boundaries, Logarithmic Layers, and Pyramid Sizing

### 3.1 Central Anchor & Symmetric Price Boundaries ($T_t, D_t$)
Given central pivot $P_{\text{mid}} = \text{VWAP}_{7d, t}$, launch price $P_0$, initial coin holding ratio $X \in [0, 1]$ (baseline $X = 0.50$), and envelope multiplier $k$ ($1.5\text{–}1.6$ tight sideways, $2.0$ baseline, $2.5$ high vol):

1. **Half-Width Range Radius ($R_t$ — always divide by 2):**
   $$R_t = \frac{k}{2} \times \text{NATR}_{w, t}$$
2. **Upper ($T_t$) and Lower ($D_t$) Price Boundaries (in USDT):**
   $$T_t = \frac{P_{\text{mid}}}{1 - R_t}, \qquad D_t = P_{\text{mid}} \times (1 - R_t)$$

### 3.2 Adaptive Grid Step ($M_t$) & Layer Counts ($N_{\text{buy}}, N_{\text{sell}}$)
1. **Fee-Clearing Adaptive Grid Spacing ($M_t$):**
   With minimum fee floor $M_{\text{min\_fee}} \in [0.008, 0.010]$ ($4\text{x–}6\text{x}$ round-trip Maker fees) and calibrated short-term volatility scalar $c \in [0.50, 0.80]$:
   $$M_t = \max\left( M_{\text{min\_fee}}, \; c \times \frac{\text{ATR}_{4h, t}(14)}{P_{\text{mid}}} \right)$$
2. **Logarithmic Buy & Sell Layer Counts (strictly `floor` to integer):**
   $$N_{\text{buy}} = \left\lfloor \frac{\ln\left(\frac{D_t}{P_0}\right)}{\ln(1 - M_t)} \right\rfloor, \qquad N_{\text{sell}} = \left\lfloor \frac{\ln\left(\frac{P_0}{T_t}\right)}{\ln(1 - M_t)} \right\rfloor$$

### 3.3 Exact Zero-Exhaustion Pyramid Order Sizing ($Q_{\text{sell}}, Q_{\text{buy}}$)
Given total operating capital $C_{\text{total}}$ (USDT), initial coin inventory $Q_{\text{inventory}} = \frac{C_{\text{total}} \times X}{P_0}$, cash reserve $C_{\text{cash}} = C_{\text{total}} \times (1 - X)$, and linear Soft Martingale slopes $K_{\text{buy}}, K_{\text{sell}} \in [0.15, 0.25]$ ($0$ = flat):

1. **Sell Pyramid Schedule ($i = 1, 2, \dots, N_{\text{sell}}$):**
   $$\text{Base\_Qty}_{\text{sell}} = \frac{Q_{\text{inventory}}}{N_{\text{sell}} + K_{\text{sell}} \frac{N_{\text{sell}}(N_{\text{sell}} + 1)}{2}}, \qquad Q_{\text{sell}}(i) = \text{Base\_Qty}_{\text{sell}} \times (1 + K_{\text{sell}} \cdot i)$$
2. **Buy Pyramid Schedule ($j = 1, 2, \dots, N_{\text{buy}}$ at prices $B_j = P_0(1 - M_t)^j$):**
   $$\text{Base\_Qty}_{\text{buy}} = \frac{C_{\text{cash}}}{\sum_{j=1}^{N_{\text{buy}}} \Big[ (1 + K_{\text{buy}} \cdot j) \times P_0 (1 - M_t)^j \Big]}, \qquad Q_{\text{buy}}(j) = \text{Base\_Qty}_{\text{buy}} \times (1 + K_{\text{buy}} \cdot j)$$
3. **Optional Exponential Martingale Variant:**
   $$Q_{\text{sell}}(i) = \text{Base\_Qty}_{\text{sell, exp}} \times \gamma^i, \qquad Q_{\text{buy}}(j) = \text{Base\_Qty}_{\text{buy, exp}} \times \gamma^j$$
   *(Solve $\text{Base\_Qty}$ by dividing $Q_{\text{inventory}}$ and $C_{\text{cash}}$ by the corresponding exact geometric series sums $\sum_{i=1}^{N_{\text{sell}}} \gamma^i$ and $\sum_{j=1}^{N_{\text{buy}}} \gamma^j P_0(1-M_t)^j$.)*
4. **Exchange Filters:** Round all $Q$ **down (`floor`)** to `stepSize`, round trigger prices to `tickSize`, and verify $Q_{\text{buy}}(1) \times B_1 \ge \text{MIN\_NOTIONAL}$ ($5\text{–}10\text{ USDT}$; if violated, widen $M_t$).

---

## Category 4: Symmetric Dynamic Recursive Grid Execution

Active resting Limit Maker triggers trail the most recently filled execution price symmetrically so any 1-step rebound immediately realizes spread cash flow:

1. **Initial Triggers at Launch ($P_0$):**
   $$S_1 = \frac{P_0}{1 - M_t}, \qquad B_1 = P_0 \times (1 - M_t)$$
2. **On Sell Fill at $S_{\text{current}}$:**
   Sweep realized net spread profit into the segregated **Weekly Cash-Flow Wallet**, then update:
   $$S_{\text{next}} = \frac{S_{\text{current}}}{1 - M_t}, \qquad B_{\text{next}} = S_{\text{current}} \times (1 - M_t)$$
3. **On Buy Fill at $B_{\text{current}}$:**
   Accumulate net coin inventory $Q_{\text{received}}$, then pull the next sell target down symmetrically:
   $$B_{\text{next}} = B_{\text{current}} \times (1 - M_t), \qquad S_{\text{next}} = \frac{B_{\text{current}}}{1 - M_t}$$

*(Exact Symmetry Identity: $B_{\text{current}} / (1 - M_t) = [P_0(1 - M_t)] / (1 - M_t) = P_0$.)*

---

## Category 5: 5-Mode State Machine, Hysteresis Lock-Up & Downside Hedge

Let $\theta_{\text{lock}}$ (baseline $25$) and $\theta_{\text{unlock}}$ (baseline $22$) denote the calibrated 4h ADX hysteresis thresholds:

| State | Mathematical Transition Condition | Required Engine Action |
|:---|:---|:---|
| **STATE 0: Init & Base** | $-2.2 \le D_{\text{ATR}, t} \le 0 \;\land\; \neg\big(\text{ADX}_{4h, t} \ge \theta_{\text{lock}} \text{ rising} \land -DI_t > +DI_t\big)$ | Acquire initial coin ratio $X$ via Limit Maker tranches; compute $P_{\text{mid}}, R_t, T_t, D_t, M_t, N, Q$; transition to STATE 1. |
| **STATE 1: Active Grid** | $D_t < C_t < T_t \;\land\; |D_{\text{ATR}, t}| \le 2.5 \;\land\; \text{ADX}_{4h, t} < \theta_{\text{lock}}$ | Run symmetric Dynamic Recursive Grid; sweep realized spread profits from every sell fill into the segregated **DGT Cash-Flow Wallet**. |
| **STATE 2: Lock Buy** | $D_{\text{ATR}, t} < -2.5 \;\lor\; \big(\text{ADX}_{4h, t} \ge \theta_{\text{lock}} \text{ rising} \land -DI_t > +DI_t\big)$ | Cancel all open buy orders immediately; log crossed buy levels/quantities into `Skipped_Buy_Queue`. |
| **STATE 3: Lock Sell** | $D_{\text{ATR}, t} > +2.5 \;\lor\; \big(\text{ADX}_{4h, t} \ge \theta_{\text{lock}} \text{ rising} \land +DI_t > -DI_t\big)$ | Cancel all open sell orders immediately; log crossed sell levels/quantities into `Skipped_Sell_Queue`. |
| **Unlock (S2/S3 $\to$ S1)** | $\text{ATR}_{4h, t} \le 1.15 \times \overline{\text{ATR}}_{4h, 50} \;\land\; \big(\text{ADX}_{4h, t} < \theta_{\text{unlock}} \;\lor\; \text{ADX}_t < \text{ADX}_{t-1} < \text{ADX}_{t-2}\big)$ | Volatility cooled and trend exhausted: return to STATE 1 and bulk-execute queued skipped orders on next trigger using Category 7.2 Taker + 3-term Slippage. |
| **STATE 4: Boundary Reset** | $C_t \ge T_t$ **OR** $C_t \le D_t$ | **Above $T_t$:** Reclaim principal, finalize cash-flow wallet sweep, recenter $P_{\text{mid}} = \text{VWAP}_{7d, t}$.<br>**Below $D_t$:** Never panic-liquidate spot coins at the bottom; deploy segregated Cash-Flow Wallet USDT into a lower sub-grid **AND/OR activate a partial Perpetual Futures Short Hedge** to cap floating Equity MDD until a new base forms. |

---

## Category 6: Golden Numerical Benchmarks for Unit Tests

Coding agents must verify exact numerical agreement against both manual walkthroughs:

### Benchmark Case 1 — 3D Indicator & Bear-Trap Lock Verification (`ETH/USDT`)
- **Inputs:** $\sum_{168\text{h}} V_{\text{USDT}} = 4,080,000,000$, $\sum_{168\text{h}} V_{\text{coin}} = 1,600,000$; Daily $C_{t-1}=2,560, H_t=2,540, L_t=2,430, \text{ATR}_{1d, t-1}=97.23$; 4h prior $H_{t-1}=2,520, L_{t-1}=2,485$, current $H_t=2,505, L_t=2,430, C_t=2,435$, $\text{ATR}_{4h, t}=38.25$, $\widetilde{+DM}_{t-1}=6.50, \widetilde{-DM}_{t-1}=11.20, \text{ADX}_{t-1}=24.10$.
- **Expected Outputs:**
  - $\text{VWAP}_{7d} = \mathbf{2,550.00\text{ USDT}}$
  - $TR_{1d, t} = \mathbf{130.00\text{ USDT}}, \quad \text{ATR}_{1d, t} = \mathbf{99.57\text{ USDT}}$
  - $\text{ATR}_{\text{weekly}} = \mathbf{263.44\text{ USDT}}, \quad \text{NATR}_w = \mathbf{0.1033} \; (\mathbf{10.33\%})$
  - $+DM_t = \mathbf{0}, \quad -DM_t = \mathbf{55.00}, \quad \widetilde{+DM}_t = \mathbf{6.04}, \quad \widetilde{-DM}_t = \mathbf{14.33}$
  - $+DI_t = \mathbf{15.79\%}, \quad -DI_t = \mathbf{37.46\%}, \quad DX_t = \mathbf{40.69}, \quad \text{ADX}_t = \mathbf{25.29}$
  - $D_{\text{ATR}, t} = \mathbf{-1.15\text{x}} \implies$ Transitions immediately to **STATE 2 (Lock Buying Mode)**.

### Benchmark Case 2 — Pyramid Allocation Verification (`1,000 USDT` Budget)
- **Inputs:** $C_{\text{total}} = 1,000\text{ USDT}$, $P_0 = P_{\text{mid}} = 2,500\text{ USDT}$, $X = 0.50$ ($0.200\text{ ETH} + 500.00\text{ USDT}$), $R_t = 0.08$ ($T_t = 2,717.39, D_t = 2,300.00$), $M_t = 0.016$, $K_{\text{buy}} = K_{\text{sell}} = 0.20$.
- **Expected Outputs:**
  - $N_{\text{buy}} = N_{\text{sell}} = \lfloor \ln(0.92)/\ln(0.984) \rfloor = \mathbf{5\text{ layers}}$
  - $\text{Base\_Qty}_{\text{sell}} = \mathbf{0.025\text{ ETH}} \implies Q_{\text{sell}}(1\dots5) = \mathbf{[0.030, \; 0.035, \; 0.040, \; 0.045, \; 0.050]\text{ ETH}}$ (Exact sum $= \mathbf{0.200\text{ ETH}}$)
  - Weighted buy denominator $= \mathbf{18,983.40} \implies \text{Base\_Qty}_{\text{buy}} = \mathbf{0.0263388\text{ ETH}}$
  - Buy schedule: Layer 1 ($2,460.00\text{ USDT}$) buys $0.03161\text{ ETH}$ ($77.75\text{ USDT}$) through Layer 5 ($2,306.30\text{ USDT}$) buying $0.05268\text{ ETH}$ ($121.49\text{ USDT}$ unrounded / $121.54\text{ USDT}$ rounded $\text{Base\_Qty}=0.02635$), exact cash sum $= \mathbf{500.00\text{ USDT}}$.

---

## Category 7: CEX Microstructure Fees, Queue Penetration & 3-Term Slippage

1. **Un-Discounted VIP 0 Fee Tiers:**
   - Spot: $f_{\text{maker}} = 0.0010$ ($0.10\%$), $f_{\text{taker}} = 0.0010$ ($0.10\%$).
   - USDⓈ-M Perpetual Futures (for Short Hedge): $f_{\text{maker}} = 0.0002$ ($0.02\%$), $f_{\text{taker}} = 0.0005$ ($0.05\%$).
2. **Queue Penetration Condition ($\delta = 0.0003\text{–}0.0005$):**
   $$\text{Maker Buy Fill: } L_t \le B_j \times (1 - \delta), \qquad \text{Maker Sell Fill: } H_t \ge S_i \times (1 + \delta)$$
3. **Spot Base-Asset Fee Deduction:**
   $$Q_{\text{received}} = Q_{\text{buy}} \times (1 - f_{\text{maker}})$$
4. **3-Component Dynamic Slippage for Post-Unlock Bulk Orders ($S_{\text{total}, t}$):**
   $$S_{\text{total}, t} = S_{\text{spread}} + \alpha \cdot \left(\frac{\text{ATR}_{1m, t}}{C_t}\right) + \eta \cdot \left(\frac{\text{ATR}_{1m, t}}{C_t}\right) \sqrt{\frac{Q_{\text{order}}}{V_{1m, t}}}$$
   - Defaults: $S_{\text{spread}} \in [0.0001, 0.0002]$ (BTC/ETH) or $[0.0003, 0.0005]$ (mid-caps), $\alpha = 0.10$, $\eta = 0.20$.
   - On `1h` data, approximate $\text{ATR}_{1m, t} = \text{ATR}_{1h, t} / \sqrt{60}$ and $V_{1m, t} = V_{\text{coin}, 1h, t} / 60$ (in **Base Coins**).
5. **All-In Net Execution Prices:**
   $$P_{\text{net\_buy}} = P_{\text{trigger}} \times (1 + S_{\text{total}, t}) \times (1 + f_{\text{taker}}), \qquad P_{\text{net\_sell}} = P_{\text{trigger}} \times (1 - S_{\text{total}, t}) \times (1 - f_{\text{taker}})$$
   *(Note: Gap opens after an outage/reset fill at actual next-bar Open price + $f_{\text{taker}}$; STATE 0 sliced base tranches use $f_{\text{maker}} + S_{\text{spread}}$.)*

---

## Category 8: Data Partitioning, Calibration Scope & Mandatory Hard Gates

All criteria below are **mandatory pass/fail gates** (never downgrade them to report-only):

### 8.1 Two-Tier Data Partitioning & Full Parameter Calibration
1. **Tier 1 — 60 / 20 / 20 Split + Isolated Crash Stress Set (May–Dec 2022):**
   - **60% In-Sample:** Calibrate **all tunable parameters**: envelope width $k$, short-term step scalar $c \in [0.50, 0.80]$, pyramid factor $K$, and ADX lock/unlock thresholds ($\theta_{\text{lock}}, \theta_{\text{unlock}}$). Do NOT hardcode $c$ or ADX to static defaults.
   - **20% Validation:** Select optimal Rolling VWAP window $W \in \{80, 168, 336, 720\}\text{h}$.
   - **20% True OOS Hold-out:** Untouched single-shot final verification.
2. **Tier 2 — Rolling Walk-Forward Analysis (6m IS $\to$ 2m OOS, stepped by 2m):**
   - Prepend **100-day indicator warm-up** before trade 1; insert **7-day (168h) embargo gap** with clean portfolio reset between IS and OOS.
   - **Mandatory WFE Hard Gate:**
     $$\text{WFE (\%)} = \frac{\text{Annualized Out-of-Sample Return}}{\text{Annualized In-Sample Return}} \times 100 \ge 50\%\text{–}60\%$$
3. **Mandatory OOS Regime Coverage Gate (by True Directional Price Regime + ADX):**
   - Sideways weeks ($\text{ADX}_{4h} < 25$): **$40\%\text{–}50\%$**
   - Bullish Trend weeks ($\text{ADX}_{4h} \ge 25 \land +DI > -DI$ / positive net return): **$20\%\text{–}25\%$**
   - Bearish Trend weeks ($\text{ADX}_{4h} \ge 25 \land -DI > +DI$ / negative net return): **$20\%\text{–}25\%$**

### 8.2 Core Evaluation Equations & Auto-Reject Hard Gates
1. **Weekly Cash-Flow Yield & Consistency (30% Rubric Weight):**
   $$\text{Weekly Cash-Flow Yield (\%)} = \frac{\frac{1}{K_{\text{weeks}}}\sum_{w=1}^{K_{\text{weeks}}} \text{Net Arbitrage Profit}_w}{C_{\text{initial}}} \times 100$$
   - Target: $\ge 70\%$ positive cash-flow weeks; **max 3 consecutive negative weeks**.
2. **Principal Safety & Drawdown Dichotomy Ratio (35% Rubric Weight):**
   $$\text{DDR} = \frac{\text{Equity MDD (Floating Unrealized \%)}}{\text{Balance MDD (Closed Realized \%)}}, \qquad \text{Calmar} = \frac{\text{Net CAGR}}{\text{Equity MDD}}$$
   - **Auto-Reject Hard Gate:** Reject immediately if **$\text{Equity MDD} > 30\%$** OR **$\text{DDR} > 3.5\text{x}$** (target Equity MDD $\le 20\%\text{–}25\%$, Balance MDD $\le 10\%$, DDR $\le 2.5\text{x}$, Calmar $\ge 1.50$).
3. **Risk-Adjusted Efficiency & Fee Drag (20% Rubric Weight):**
   $$\text{Sharpe} = \frac{\bar{r}_d}{\sigma_d}\sqrt{365}, \qquad \text{Sortino} = \frac{\bar{r}_d}{\sigma_{\text{down}, d}}\sqrt{365}, \qquad \text{PF} = \frac{\text{Gross Profit}}{\text{Gross Loss}}, \qquad \text{Fee Drag} = \frac{\text{Total Fees}}{\text{Gross Profit}}$$
   - **Auto-Reject Hard Gate:** Reject immediately if **$\text{PF} < 1.50$** OR **$\text{Fee Drag} > 30\%$** (target Sharpe $\ge 1.50$, Sortino $\ge 2.00$, PF $\ge 1.80$, Fee Drag $\le 20\%\text{–}25\%$).
4. **Parameter Stability Plateau Gate (15% Rubric Weight):**
   Perturb winning $W$ by $\pm 15\%$ (e.g., $144\text{h}$ and $192\text{h}$ around $168\text{h}$):
   $$\left|\frac{\text{Sharpe}(W \pm 15\%) - \text{Sharpe}(W)}{\text{Sharpe}(W)}\right| \le 0.15 \quad (\pm 15\% \text{ Hard Gate})$$
5. **Final 1.5x Cost Stress Test Gate:**
   Multiply $f_{\text{maker}}, f_{\text{taker}}$, and $S_{\text{total}, t}$ by **$1.5\times$** and re-run: must maintain **positive mean weekly cash flow** AND **$\text{Profit Factor} > 1.50$**.

---

## Summary Checklist of All 42 System Variables (Category 10 Quick Audit)

| Group | Variables (Count) | Critical Implementation Check |
|:---|:---|:---|
| **10.1 Raw Data & VWAP** | $H_t, L_t, C_t, TP_i, V_{\text{coin}, t}, V_{\text{USDT}, t}, W, \text{VWAP}_{7d, t}$ (8) | Use exact $V_{\text{USDT}, t} / V_{\text{coin}, t}$ sliding window; no UTC midnight resets. |
| **10.2 Volatility & Trend** | $TR_t, n, \text{ATR}_{1d, t}, \text{ATR}_{4h, t}, \overline{\text{ATR}}_{4h, 50}, \text{ATR}_{\text{weekly}, t}, \text{NATR}_{w, t}, +DM_t, -DM_t, +DI_t, -DI_t, DX_t, \text{ADX}_{4h, t}, D_{\text{ATR}, t}$ (14) | 100d warm-up; $\sqrt{7}$ weekly scaling; enforce $-2.2 \le D_{\text{ATR}, t} \le 0$ in STATE 0. |
| **10.3 Grid & Pyramid** | $P_{\text{mid}}, P_0, k, R_t, T_t, D_t, c, M_{\text{min\_fee}}, M_t, S_{\text{current}}, B_{\text{current}}, N_{\text{buy}}, N_{\text{sell}}, C_{\text{total}}, X, Q_{\text{inventory}}, C_{\text{cash}}, K_{\text{buy}}, K_{\text{sell}}, \text{Base\_Qty}_{\text{buy/sell}}, Q_{\text{buy}}(j), Q_{\text{sell}}(i)$ (12 row entries / 18 symbols) | Divide $R_t$ by 2; `floor` $N$ and $Q$; calibrate $c$; include STATE 4 Futures Short Hedge below $D_t$. |
| **10.4 Friction & Gates** | $f_{\text{maker}}, f_{\text{taker}}, \delta, Q_{\text{received}}, S_{\text{spread}}, \alpha, \eta, Q_{\text{order}}, V_{1m, t}, S_{\text{total}, t}, P_{\text{net\_buy/sell}}, \text{DDR}, \text{WFE}$ (8 row entries / 13 symbols) | Base coin units in $\sqrt{Q_{\text{order}}/V_{1m, t}}$; enforce WFE, DDR, MDD, Regime & Stability as hard gates. |
