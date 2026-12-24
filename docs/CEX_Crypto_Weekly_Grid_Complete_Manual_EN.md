# Complete Manual for Cryptocurrency CEX Markets: Weekly Cash-Flow Generation via Dynamic Pyramid Grid with Rolling VWAP + ATR + ADX

This manual filters and retains exclusively the mechanisms, mathematical equations, and experimental protocols that are 100% actionable on **Cryptocurrency Centralized Exchanges (CEX, such as Binance)**. All traditional equity market parameters and external On-Chain metrics unavailable from exchange APIs have been completely removed—preserving pure, in-depth mathematical formulas and step-by-step operational logic **without programming code (No Coding)** so you can model and run experiments immediately.

---

## Table of System & Experimental Categories (Pure CEX Crypto Edition)
- **Category 1:** CEX Asset Screening Criteria for Weekly Cash-Flow Generation (CEX Asset Screening)
- **Category 2:** The 3 Core Mathematical Pillars Derived Purely from Exchange Data (Rolling VWAP + ATR + ADX)
- **Category 3:** Computing Grid Parameters, Price Boundaries ($T, D$), Layer Counts ($N$), and Pyramid Order Sizing ($Q$)
- **Category 4:** Symmetric Dynamic Recursive Grid Order Execution Logic (Dynamic Recursive Grid Execution)
- **Category 5:** 5-Mode Operational State Machine, Risk Lock-Up, and Cash-Flow Wallet Segregation (5-State Machine & DGT Wallet)
- **Category 6:** Worked Line-by-Line Numerical Walkthrough on ETH/USDT (Worked Numerical Walkthrough)
- **Category 7:** Realistic Fee Modeling, Queue Penetration Rules, and Dynamic Slippage Based on CEX Order Book Microstructure
- **Category 8:** Data Splitting Protocols (Walk-Forward & Embargo), 4-Window Parameter Sweep, and the 100-Point Evaluation Rubric
- **Category 9:** Empirical Cryptocurrency & Market Microstructure Research Supporting This System
- **Category 10 (Quick Reference Appendix):** Complete Master Variable & Unit Checklist (All 42 System Variables)

---

## Category 1: CEX Asset Screening Criteria for Weekly Cash-Flow Generation (CEX Asset Screening)

Before admitting any CEX trading pair into the experimental pipeline, it must pass all 4 quantitative screening filters below to eliminate structural altcoin tail risks:

1. **365-Day Annualized Volatility Criterion ($\text{Annualized Volatility}_{365} \ge 20\%$):**
   * Computed as the standard deviation of historical daily log/percentage returns multiplied by $\sqrt{365}$ (reflecting 24/7 continuous cryptocurrency trading without market holidays).
   * *Objective:* Filters out Stablecoins and stagnant pairs, ensuring sufficient oscillation amplitude to trigger recurring buy-low/sell-high cycles every week.
2. **Market Capitalization & 24-Hour Order Book Liquidity Criterion (Market Cap & 24h Quote Volume):**
   * Market Capitalization must be at least **$70\text{–}100\text{ million USD}$**, accompanied by deep 24-hour actual traded dollar volume (**24h Quote Volume**) among major high-liquidity pairs (e.g., `BTC/USDT`, `ETH/USDT`, `BNB/USDT`, `SOL/USDT`).
   * *Objective:* Prevents Thin Order Book execution gaps, severe price slippage, and manipulative liquidity vacuums that blow past grid boundaries.
3. **Exchange Listing Age Criterion ($\text{Listing Age} \ge 3\text{ Years}$):**
   * Select only assets with at least 3 years of active candlestick history on major CEXs. This eliminates short-lived hype/meme tokens prone to permanent multi-year bleed-outs, while guaranteeing historical coverage across Bull, Bear, and Sideways regimes for Walk-Forward validation.
4. **Exchange Cost-Basis Positioning Criterion ($D_{\text{ATR}} \le 0$):**
   * Initiate Base Position accumulation *only* when the current market price sits at or below the exchange's 7-day rolling volume-weighted average execution cost ($\text{VWAP}_{7d}$), establishing a built-in Safety Margin against launching at local tops.

---

## Category 2: The 3 Core Mathematical Pillars Derived Purely from Exchange Data (Rolling VWAP + ATR + ADX)

The entire system runs on 100% standard CEX candlestick data, assigning three mathematically orthogonal roles without redundancy (No Collinearity):
* **Pillar 1 — Rolling VWAP Measures Exchange Cost-Basis Equilibrium (Location):** At what average price did real dollar volume transact on the exchange?
* **Pillar 2 — Wilder's ATR Measures Absolute Oscillation Amplitude (Scale):** How wide is price swinging in dollar/percentage terms regardless of direction?
* **Pillar 3 — ADX (+DI / -DI) Measures Trend Purity (Directionality Ratio):** Out of total ATR movement, what percentage is net one-way directional flow versus overlapping back-and-forth sideways oscillation?

Let each candlestick bar at time $t$ contain High $H_t$, Low $L_t$, Close $C_t$, base coin volume $V_{\text{coin}, t}$, and quote dollar notional volume (Quote Asset Volume) $V_{\text{USDT}, t}$.

### Step 2.1: Computing the Exchange Cost-Basis Center via Exact Notional Rolling VWAP
Strictly avoid standard Session VWAPs that reset at 00:00 UTC; because crypto markets never close, midnight resets create artificial discontinuities in the central price anchor. Instead, compute a continuously sliding window of $W$ hours on the 1-hour chart (`1h`, where the weekly baseline is $W = 168$ bars):

* **Exact CEX Notional Formula (Primary Recommended Formula):**
  CEX candlestick feeds (such as Binance `klines`) natively record the exact sum of USDT quote volume matched across every individual trade during that hour ($V_{\text{USDT}, i}$). Dividing cumulative USDT notional volume by cumulative base coin volume yields **100% tick-exact average execution cost**, free of intrabar approximation errors even during violent long-wick candles:
  $$\text{VWAP}_t(W) = \frac{\sum_{i=t-W+1}^{t} V_{\text{USDT}, i}}{\sum_{i=t-W+1}^{t} V_{\text{coin}, i}}$$
* **Fallback Formula When Only OHLC & Base Volume Are Available (Typical Price Method):**
  $$TP_i = \frac{H_i + L_i + C_i}{3}, \qquad \text{VWAP}_{\text{approx}, t}(W) = \frac{\sum_{i=t-W+1}^{t} \left( TP_i \times V_{\text{coin}, i} \right)}{\sum_{i=t-W+1}^{t} V_{\text{coin}, i}}$$

### Step 2.2: Computing Volatility Radius via Wilder's ATR and 7-Day (24/7) Time-Scaling
1. **Bar-by-Bar True Range ($TR_t$):**
   $$TR_t = \max\Big( H_t - L_t, \; |H_t - C_{t-1}|, \; |L_t - C_{t-1}| \Big)$$
2. **Wilder's Recursive Smoothing (Period $n = 14$):** Seeded with a 14-bar simple average at bar 14, then recursively updated with weight $\frac{13}{14}$ on prior ATR and $\frac{1}{14}$ on current True Range:
   $$\text{ATR}_{14} = \frac{1}{14}\sum_{i=1}^{14} TR_i, \qquad \text{ATR}_t = \frac{13 \cdot \text{ATR}_{t-1} + TR_t}{14}$$
   *(Computed across two timeframes: $\text{ATR}_{1d, t}(14)$ on the Daily chart to size the outer weekly envelope, and $\text{ATR}_{4h, t}(14)$ on the 4-Hour chart to adapt grid step spacing and detect intraday volatility shocks.)*
3. **Lag-Free Weekly Volatility Projection ($\text{ATR}_{\text{weekly}, t}$):**
   Using `ATR(14)` directly on a Weekly (`1w`) chart spans 14 weeks (~3.5 months), lagging current market conditions. Instead, scale Daily `ATR(14)` to a 7-day 24/7 crypto horizon via the square-root-of-time rule ($\sqrt{7} \approx 2.6458$), then express it as a percentage of central cost basis ($\text{NATR}_{w, t}$):
   $$\text{ATR}_{\text{weekly}, t} = \text{ATR}_{1d, t}(14) \times \sqrt{7}$$
   $$\text{NATR}_{w, t} = \frac{\text{ATR}_{\text{weekly}, t}}{\text{VWAP}_{7d, t}}$$

### Step 2.3: Computing Trend Direction & Strength via DMI and ADX on the 4-Hour Chart
Evaluated on the 4-hour (`4h`) chart with $n = 14$ (covering 56 hours or ~2.3 days—optimal for weekly cash-flow cycles):
1. **Raw Directional Expansion ($+DM_t$ and $-DM_t$):** Let $\Delta H_t = H_t - H_{t-1}$ and $\Delta L_t = L_{t-1} - L_t$:
   $$+DM_t = \begin{cases} \Delta H_t, & \text{if } \Delta H_t > \Delta L_t \text{ and } \Delta H_t > 0 \\ 0, & \text{otherwise} \end{cases}$$
   $$-DM_t = \begin{cases} \Delta L_t, & \text{if } \Delta L_t > \Delta H_t \text{ and } \Delta L_t > 0 \\ 0, & \text{otherwise} \end{cases}$$
2. **First-Stage Wilder's Smoothing ($n = 14$):**
   $$\widetilde{+DM}_t = \frac{13 \cdot \widetilde{+DM}_{t-1} + (+DM_t)}{14}, \qquad \widetilde{-DM}_t = \frac{13 \cdot \widetilde{-DM}_{t-1} + (-DM_t)}{14}$$
3. **Normalizing by $\text{ATR}_{4h, t}$ to Construct Directional Indicators ($+DI_t$ and $-DI_t$):** Directly couples ATR with ADX, quantifying net upward and downward expansion as percentages of total volatility:
   $$+DI_t = 100 \times \frac{\widetilde{+DM}_t}{\text{ATR}_{4h, t}}, \qquad -DI_t = 100 \times \frac{\widetilde{-DM}_t}{\text{ATR}_{4h, t}}$$
4. **Directional Index ($DX_t$) and Second-Stage Wilder's Smoothing ($\text{ADX}_t$):**
   $$DX_t = 100 \times \frac{|(+DI_t) - (-DI_t)|}{(+DI_t) + (-DI_t)}, \qquad \text{ADX}_t = \frac{13 \cdot \text{ADX}_{t-1} + DX_t}{14}$$
   *(Mathematical Rule: Because $\text{ADX}_t$ applies double Wilder smoothing, it always lags ATR during sudden Flash Crashes. Never trigger state changes on $+DI / -DI$ crossovers alone when $\text{ADX}_t < 20$; only validate $+DI / -DI$ directionality when $\text{ADX}_t \ge 25$.)*

### Step 2.4: Volatility-Normalized Exchange Cost Deviation ($D_{\text{ATR}, t}$)
Cryptocurrency return distributions exhibit extreme fat tails that distort standard deviation ($\sigma$). Using $\text{ATR}_{1d, t}(14)$ as the denominator robustly measures how many daily volatility units current price sits away from weekly exchange cost basis:
$$D_{\text{ATR}, t} = \frac{C_t - \text{VWAP}_{7d, t}}{\text{ATR}_{1d, t}(14)}$$
* **Equilibrium Zone ($-1.0 \le D_{\text{ATR}, t} \le +1.0$):** Normal oscillation around exchange cost basis; run two-way cash-flow grids at full capacity.
* **Advantageous Entry Zone ($-2.2 \le D_{\text{ATR}, t} \le 0$):** Price sits at or below average weekly trader cost basis; ideal zone to build the initial Base Position (provided no strong downtrend is active).
* **Dislocation Shock Zone ($|D_{\text{ATR}, t}| > 2.5$):** Flash Crash or vertical pump detected; engage emergency Lock-Up immediately without waiting for lagging ADX confirmation.

---

## Category 3: Computing Grid Parameters, Price Boundaries ($T, D$), Layer Counts ($N$), and Pyramid Order Sizing ($Q$)

### 3.1 Initialization Variables and Upper/Lower Grid Boundaries ($T_t, D_t$)
1. **Grid Central Anchor ($P_{\text{mid}}$):** Anchored to real market cost basis: $P_{\text{mid}} = \text{VWAP}_{7d, t}$.
2. **System Launch Price ($P_0$):** Live CEX market price at the moment initial grid orders are deployed.
3. **Initial Coin Holding Ratio ($X$):** Proportion of total capital allocated to base coins at launch (standard baseline $X = 0.50$, i.e., 50% coin inventory + 50% USDT reserve).
4. **Symmetric Grid Range Radius ($R_t$):** Because $\text{NATR}_{w, t}$ represents full peak-to-trough weekly amplitude while the upper and lower boundary formulas expand outward from $P_{\text{mid}}$ in both directions, **always divide by 2**:
   $$R_t = \frac{k}{2} \times \text{NATR}_{w, t}$$
   * **Top Grid Price Boundary ($T_t$):**
     $$T_t = \frac{P_{\text{mid}}}{1 - R_t}$$
   * **Bottom Grid Price Boundary ($D_t$):**
     $$D_t = P_{\text{mid}} \times (1 - R_t)$$

| CEX Market Regime / Weekly Target | Recommended Multiplier $k$ | Resulting Radius Equation $R_t$ | Capital Turnover Behavior |
|:---|:---|:---|:---|
| **Tight Sideways (Max Cash-Flow Velocity)** | $k = 1.5 \text{ – } 1.6$ | $R_t = 0.75 \text{ – } 0.80 \times \text{NATR}_{w, t}$ | Tighter layers, faster turnover, more frequent boundary resets |
| **Standard Baseline (Optimal Balance)** | $k = 2.0$ | $R_t = 1.00 \times \text{NATR}_{w, t}$ | Encompasses $\pm 1\text{ Weekly ATR}$ around weekly cost basis |
| **High Volatility / Macro Event Week** | $k = 2.5$ | $R_t = 1.25 \times \text{NATR}_{w, t}$ | Wider defensive buffer, prevents premature capital exhaustion |

### 3.2 Adaptive Grid Spacing ($M_t$) and Logarithmic Layer Counts ($N_{\text{buy}}, N_{\text{sell}}$)
1. **Grid Spacing Equation Clearing the CEX Fee Floor ($M_t$):**
   Enforce a minimum fee floor $M_{\text{min\_fee}}$ set at **4x–6x round-trip Maker fees** (e.g., on Binance Spot with $0.20\%$ round-trip fees, set $M_{\text{min\_fee}} = 0.80\% \text{ – } 1.00\%$ and short-term volatility scalar $c \in [0.5, 0.8]$):
   $$M_t = \max\left( M_{\text{min\_fee}}, \; c \times \frac{\text{ATR}_{4h, t}(14)}{P_{\text{mid}}} \right)$$
2. **Maximum Buy and Sell Layer Counts from Launch Price $P_0$:**
   $$N_{\text{buy}} = \left\lfloor \frac{\ln\left(\frac{D_t}{P_0}\right)}{\ln(1 - M_t)} \right\rfloor, \qquad N_{\text{sell}} = \left\lfloor \frac{\ln\left(\frac{P_0}{T_t}\right)}{\ln(1 - M_t)} \right\rfloor$$
   *(Launching below market cost basis where $P_0 < P_{\text{mid}}$ automatically yields $N_{\text{sell}} > N_{\text{buy}}$, giving the portfolio more upside profit-taking layers than downside buy layers.)*

### 3.3 Solving for Base Quantity ($\text{Base\_Qty}$) and Pyramid Order Sizes ($Q$) Without Capital Exhaustion
To overcome the low capital efficiency of flat-sized grids, order sizes scale progressively via Linear Soft Martingale coefficients $K_{\text{buy}}, K_{\text{sell}}$ (e.g., $K = 0.15 \text{ – } 0.25$, or $K = 0$ to test uniform Average Allocation).

Given total capital $C_{\text{total}}$ (USDT), initial coin inventory is $Q_{\text{inventory}} = \frac{C_{\text{total}} \times X}{P_0}$ and cash reserve is $C_{\text{cash}} = C_{\text{total}} \times (1 - X)$. Compute exact base quantities separately for each side:

1. **Sell Side (Distributing Coin Inventory $Q_{\text{inventory}}$ Exactly Across $N_{\text{sell}}$ Layers):**
   $$\text{Base\_Qty}_{\text{sell}} = \frac{Q_{\text{inventory}}}{N_{\text{sell}} + K_{\text{sell}} \frac{N_{\text{sell}}(N_{\text{sell}} + 1)}{2}}$$
   Sell order size at layer $i = 1, 2, \dots, N_{\text{sell}}$ (sells larger tranches as price climbs higher):
   $$Q_{\text{sell}}(i) = \text{Base\_Qty}_{\text{sell}} \times (1 + K_{\text{sell}} \cdot i)$$
2. **Buy Side (Distributing Cash Reserve $C_{\text{cash}}$ Exactly Across $N_{\text{buy}}$ Layers at Buy Prices $B_j = P_0(1 - M_t)^j$):**
   $$\text{Base\_Qty}_{\text{buy}} = \frac{C_{\text{cash}}}{\sum_{j=1}^{N_{\text{buy}}} \Big[ (1 + K_{\text{buy}} \cdot j) \times P_0 (1 - M_t)^j \Big]}$$
   Buy order size at layer $j = 1, 2, \dots, N_{\text{buy}}$ (buys larger tranches at deeper discounts to pull average cost down rapidly):
   $$Q_{\text{buy}}(j) = \text{Base\_Qty}_{\text{buy}} \times (1 + K_{\text{buy}} \cdot j)$$
   *(Optional Variant: For Exponential Martingale testing, substitute $Q(j) = \text{Base\_Qty} \times \text{Multiplier}^j$ and divide by the corresponding geometric series sum.)*

### 3.4 Mandatory CEX Exchange Precision & Notional Rules
* **Minimum Order Notional (`MIN_NOTIONAL`):** Layer 1 ($i=1, j=1$) is the smallest order and must satisfy $Q_{\text{buy}}(1) \times B_1 \ge 5\text{–}10\text{ USDT}$. If small capital violates this threshold, widen $M_t$ to reduce layer count $N$.
* **Quantity & Price Rounding (`LOT_SIZE stepSize` & `PRICE_FILTER tickSize`):** Always round coin quantities **down (`floor`)** to the trading pair's `stepSize` (never round up, which triggers `Insufficient Balance` on the final layer), and round order prices to the pair's `tickSize`.

---

## Category 4: Symmetric Dynamic Recursive Grid Order Execution Logic (Dynamic Recursive Grid Execution)

Rather than leaving static grid lines idle, the engine dynamically trails active buy and sell triggers symmetrically around the most recently filled execution price to capture micro-oscillations continuously:

1. **Initial Resting Limit Maker Pair at Launch:**
   * **Initial Sell Trigger ($S_1$):** $S_1 = \frac{P_0}{1 - M_t}$
   * **Initial Buy Trigger ($B_1$):** $B_1 = P_0 \times (1 - M_t)$
2. **When Market Price Rises to Hit Current Sell Trigger ($S_{\text{current}}$):**
   * Execute sell order for the current pyramid layer quantity and immediately transfer net spread profit into the segregated Cash-Flow Wallet.
   * **Step Next Sell Trigger Upward:** $S_{\text{next}} = \frac{S_{\text{current}}}{1 - M_t}$
   * **Trail Next Buy Trigger Upward Immediately:** $B_{\text{next}} = S_{\text{current}} \times (1 - M_t)$
3. **When Market Price Drops to Hit Current Buy Trigger ($B_{\text{current}}$):**
   * Execute buy order for the current pyramid layer quantity to accumulate discounted inventory.
   * **Step Next Buy Trigger Downward:** $B_{\text{next}} = B_{\text{current}} \times (1 - M_t)$
   * **Pull Next Sell Trigger Downward Symmetrically:** $S_{\text{next}} = \frac{B_{\text{current}}}{1 - M_t}$

*(Symmetry Verification: If $P_0 = 2,500\text{ USDT}$ and $M_t = 2\%$, then $S_1 = 2,551.02$ and $B_1 = 2,450.00$. If price drops to $2,450.00$, the system buys, steps the next buy down to $2,401.00$, and pulls the next sell target down from $2,551.02$ to $\frac{2,450.00}{0.98} = 2,500.00\text{ USDT}$—capturing realized cash flow as soon as price rebounds back to the initial launch price.)*

---

## Category 5: 5-Mode Operational State Machine, Risk Lock-Up, and Cash-Flow Wallet Segregation (5-State Machine & DGT Wallet)

To eliminate the fatal flaw of pyramid grids (averaging down into a one-way bear crash or selling out too early in a bull breakout), execution is governed by a **5-Mode Finite State Machine** equipped with a **Hysteresis Band** (locking activates at $\text{ADX}_{4h} \ge 25$, while unlocking requires $\text{ADX}_{4h} < 22$ or 2 consecutive declining ADX bars):

```
                    ┌──────────────────────────────────────────┐
                    │       STATE 0: INIT & BASE POSITION      │
                    │ Wait for P <= VWAP_7d & No Strong Bear   │
                    └────────────────────┬─────────────────────┘
                                         │ Base Position Built
                                         ▼
┌───────────────────┐       ┌──────────────────────────┐       ┌───────────────────┐
│ STATE 2: LOCK_BUY │◄──────┤   STATE 1: ACTIVE_GRID   ├──────►│ STATE 3: LOCK_SELL│
│ Suspend Buy Side  │ Bear  │  Run Dynamic Pyramid Grid│ Bull  │ Suspend Sell Side │
│ Log Skipped Grids │──────►│  + Segregate Cash Profit │◄──────│ Log Skipped Grids │
└───────────────────┘ Unlock└────────────┬─────────────┘Unlock └───────────────────┘
                                         │
                              Price Crosses T or D
                                         ▼
                    ┌──────────────────────────────────────────┐
                    │      STATE 4: DGT BOUNDARY RESET         │
                    │  Harvest Cash Wallet + Recenter P_mid    │
                    └──────────────────────────────────────────┘
```

### Detailed State Transition & CEX Execution Rules

| System State | Mathematical Entry Condition | Operational Action on CEX |
|:---|:---|:---|
| **STATE 0: Base Initialization** | $D_{\text{ATR}} \le 0$ **AND** No Strong Bear Trend $\neg(\text{ADX}_{4h} \ge 25 \text{ rising} \land -DI > +DI)$ | Accumulate initial coin ratio $X$ via Limit Maker tranches; compute $P_{\text{mid}}, R_t, T_t, D_t, M_t, N, \text{Base\_Qty}$; enter STATE 1 |
| **STATE 1: Active Cash-Flow Grid** | Price inside ($D_t < C_t < T_t$), $-2.5 \le D_{\text{ATR}} \le +2.5$, and $\text{ADX}_{4h} < 25$ | Execute symmetric Dynamic Recursive Grid; immediately sweep realized spread profits from every sell fill into the **Weekly Cash-Flow Wallet** |
| **STATE 2: Lock Buying Mode** | $D_{\text{ATR}} < -2.5$ (Flash Crash) **OR** ($\text{ADX}_{4h} \ge 25$ rising $\land -DI > +DI$) | Cancel all open buy orders immediately; suspend new buying while price falls, logging crossed grid quantities into `Skipped_Buy_Queue` |
| **STATE 3: Lock Selling Mode** | $D_{\text{ATR}} > +2.5$ (Vertical Pump) **OR** ($\text{ADX}_{4h} \ge 25$ rising $\land +DI > -DI$) | Cancel all open sell orders immediately to prevent premature inventory depletion; log crossed sell quantities into `Skipped_Sell_Queue` |
| **Unlocking STATE 2/3 Back to STATE 1** | $\text{ATR}_{4h} \le 1.15 \times \overline{\text{ATR}}_{4h, 50}$ **AND** ($\text{ADX}_{4h} < 22$ **OR** $\text{ADX}_t < \text{ADX}_{t-1} < \text{ADX}_{t-2}$) | Once short-term volatility cools and trend momentum exhausts (ADX turns down for 2 consecutive bars from peak), unlock and bulk-execute queued skipped grids upon next trigger |
| **STATE 4: DGT Boundary Reset** | Close breaches Top ($C_t \ge T_t$) or Bottom ($C_t \le D_t$) | **Above $T_t$:** Reclaim principal, finalize cash-flow profit sweep, recenter $P_{\text{mid}} = \text{VWAP}_{7d}$. **Below $D_t$:** Do not panic-liquidate coin inventory at the bottom; deploy accumulated Cash-Flow Wallet USDT to run a sub-grid at lower levels (or apply a partial Perpetual Futures Short Hedge) until a new base forms |

---

## Category 6: Worked Line-by-Line Numerical Walkthrough on ETH/USDT (Worked Numerical Walkthrough)

### Case 1: 3-Dimensional Indicator Calculation Preventing a Bear-Trend Value Trap
1. **Weekly Exchange Cost Basis ($\text{VWAP}_{7d}$):**
   * Summing 168 hourly bars on Binance gives $\sum V_{\text{USDT}} = 4,080,000,000\text{ USDT}$ and $\sum V_{\text{coin}} = 1,600,000\text{ ETH}$:
     $$\text{VWAP}_{7d} = \frac{4,080,000,000}{1,600,000} = \mathbf{2,550.00\text{ USDT}}$$
2. **Volatility Radius ($\text{ATR}$):**
   * Daily chart prior close $C_{t-1} = 2,560$, today $H_t = 2,540, L_t = 2,430\text{ USDT}$. Max of $(110, 20, 130)$ gives $TR_{1d, t} = \mathbf{130.00\text{ USDT}}$.
   * From $\text{ATR}_{1d, t-1} = 97.23$, Wilder smoothing gives $\text{ATR}_{1d, t} = \frac{(13 \times 97.23) + 130.00}{14} = \mathbf{99.57\text{ USDT}}$.
   * Weekly projection: $\text{ATR}_{\text{weekly}} = 99.57 \times \sqrt{7} = \mathbf{263.44\text{ USDT}} \implies \text{NATR}_w = \frac{263.44}{2,550.00} = \mathbf{10.33\%}$ (4h chart gives $\text{ATR}_{4h, t} = \mathbf{38.25\text{ USDT}}$).
3. **Trend Strength & Direction ($+DI, -DI, \text{ADX}$) on the 4-Hour Chart:**
   * Prior 4h bar $H_{t-1} = 2,520, L_{t-1} = 2,485$; current bar drops to $H_t = 2,505, L_t = 2,430$, closing at $C_t = 2,435\text{ USDT}$.
   * $\Delta H_t = -15, \; \Delta L_t = +55 \implies +DM_t = \mathbf{0}, \; -DM_t = \mathbf{55.00}$.
   * From $\widetilde{+DM}_{t-1} = 6.50, \widetilde{-DM}_{t-1} = 11.20$, first smoothing gives $\widetilde{+DM}_t = \mathbf{6.04}$ and $\widetilde{-DM}_t = \mathbf{14.33}$.
   * Dividing by $\text{ATR}_{4h, t} = 38.25$ yields $+DI_t = \mathbf{15.79\%}$ and $-DI_t = \mathbf{37.46\%}$.
   * $DX_t = 100 \times \frac{|15.79 - 37.46|}{15.79 + 37.46} = \mathbf{40.69}$. Second smoothing (from $\text{ADX}_{t-1} = 24.10$) yields $\text{ADX}_t = \frac{(13 \times 24.10) + 40.69}{14} = \mathbf{25.29}$.
4. **System Execution Verdict:**
   * Cost distance $D_{\text{ATR}} = \frac{2,435 - 2,550}{99.57} = \mathbf{-1.15\text{x}}$. Although price sits below weekly cost basis, $\text{ADX}_t = 25.29 \ge 25$ (rising) with $-DI > +DI$ confirms an active Bearish Trend—transitioning the engine immediately into **STATE 2 (Lock Buying Mode)** and protecting cash reserves.

### Case 2: Exact Pyramid Schedule Allocation Under a 1,000 USDT Budget
Assume sideways conditions ($\text{ADX} < 20$) at $P_0 = P_{\text{mid}} = 2,500\text{ USDT}$, $X = 50\%$ ($0.200\text{ ETH}$ + $500.00\text{ USDT}$ cash), $k = 1.6 \implies R = 8.0\%$ ($T = 2,717.39$, $D = 2,300.00\text{ USDT}$), $M = 1.6\%$, and $K_{\text{buy}} = K_{\text{sell}} = 0.20$:
1. **Layer Count:** $N_{\text{buy}} = N_{\text{sell}} = \left\lfloor \frac{\ln(0.92)}{\ln(0.984)} \right\rfloor = \lfloor 5.17 \rfloor = \mathbf{5\text{ layers per side}}$.
2. **Sell Pyramid Schedule:** $\text{Base\_Qty}_{\text{sell}} = \frac{0.200}{5 + 0.20(15)} = \frac{0.200}{8} = \mathbf{0.025\text{ ETH}}$.
   * Layers 1 to 5 sell $0.030, \; 0.035, \; 0.040, \; 0.045, \; 0.050\text{ ETH}$ (**exact total = $0.200\text{ ETH}$**).
3. **Buy Pyramid Schedule:** Weighted denominator sum $\sum_{j=1}^{5} (1 + 0.2j) \cdot 2,500(0.984)^j = 18,983.40 \implies \text{Base\_Qty}_{\text{buy}} = \frac{500}{18,983.40} = \mathbf{0.02634\text{ ETH}}$.
   * Layer 1 ($2,460.00\text{ USDT}$) buys $0.0316\text{ ETH}$ ($77.74\text{ USDT}$) down to Layer 5 ($2,306.30\text{ USDT}$) buying $0.0527\text{ ETH}$ ($121.54\text{ USDT}$) (**exact cash used = $500.00\text{ USDT}$, accumulating $0.2107\text{ ETH}$**).

---

## Category 7: Realistic Fee Modeling, Queue Penetration Rules, and Dynamic Slippage Based on CEX Order Book Microstructure

To ensure backtest metrics match live CEX portfolio performance, simulate execution friction using order-book microstructure rules:

### 7.1 Limit Maker Fee & Queue Penetration Rules
1. **Use Standard Un-Discounted VIP 0 Fee Tiers:**
   * **Spot Market (VIP 0):** $f_{\text{maker}} = 0.10\%$ and $f_{\text{taker}} = 0.10\%$ per leg (**USDⓈ-M Futures:** $f_{\text{maker}} = 0.02\%$ and $f_{\text{taker}} = 0.05\%$). Reserve exchange-token discounts (e.g., 25% BNB discount) strictly as an unmodeled live Safety Margin.
2. **Minimum Queue Penetration Buffer ($\delta$):**
   * If candle Low $L_t$ merely touches limit buy $B_j$ without trading through, resting orders at the back of the queue rarely fill. Require a penetration buffer $\delta = 0.03\%\text{–}0.05\%$ (for BTC/ETH):
     $$\text{Maker Buy Fill: } L_t \le B_j \times (1 - \delta), \qquad \text{Maker Sell Fill: } H_t \ge S_i \times (1 + \delta)$$
3. **Spot Base-Asset Fee Deduction Rule:**
   * When buying $Q_{\text{buy}}$ coins on Spot without native-token fee payment, the exchange deducts the fee from the received coin balance:
     $$Q_{\text{received}} = Q_{\text{buy}} \times (1 - f_{\text{maker}})$$
   * Track this exact net quantity in inventory to avoid $0.10\%$ shortfall errors on subsequent sell orders.

### 7.2 3-Component Dynamic Slippage Equation (For Post-Unlock Bulk Execution)
When executing immediate orders—such as bulk-clearing `Skipped_Grids_Queue` tranches upon unlocking—compute total slippage ($S_{\text{total}, t}$) via the Square-Root Market Impact Law:

$$S_{\text{total}, t} = S_{\text{spread}} + \alpha \cdot \left(\frac{\text{ATR}_{1m, t}}{C_t}\right) + \eta \cdot \left(\frac{\text{ATR}_{1m, t}}{C_t}\right) \sqrt{\frac{Q_{\text{order}}}{V_{1m, t}}}$$

* **Term 1 — Half Bid-Ask Spread ($S_{\text{spread}}$):** $0.01\%\text{–}0.02\%$ for BTC/ETH ($0.03\%\text{–}0.05\%$ for mid-cap pairs).
* **Term 2 — Network Latency Drift ($\alpha \cdot \frac{\text{ATR}_{1m, t}}{C_t}$):** Set $\alpha = 0.10$ (if using 1h data, approximate $\text{ATR}_{1m} \approx \text{ATR}_{1h} \div \sqrt{60}$).
* **Term 3 — Order Book Depth Impact ($\eta \cdot \frac{\text{ATR}_{1m, t}}{C_t} \sqrt{\frac{Q_{\text{order}}}{V_{1m, t}}}$):** Scales with bulk order size ($Q_{\text{order}}$) relative to 1-minute market volume ($V_{1m, t}$); set $\eta = 0.20$.
* **Net All-In Buy and Sell Execution Prices:**
  $$P_{\text{net\_buy}} = P_{\text{trigger}} \times (1 + S_{\text{total}, t}) \times (1 + f_{\text{taker}}), \qquad P_{\text{net\_sell}} = P_{\text{trigger}} \times (1 - S_{\text{total}, t}) \times (1 - f_{\text{taker}})$$

| State Machine Order Event | CEX Order Type | Simulated Fee Rate | Simulated Slippage |
|:---|:---|:---|:---|
| **1. Normal Grid Fill (STATE 1)** | Limit Maker (Post-Only) | $f_{\text{maker}}$ | **$0\%$** (Must pass penetration buffer $\delta = 0.03\%$) |
| **2. Base Position Tranches (STATE 0)** | Limit / Sliced Orders | $f_{\text{maker}}$ | $S_{\text{spread}}$ ($0.01\%\text{–}0.02\%$) |
| **3. Post-Unlock Bulk Execution** | Market / Aggressive Limit | **$f_{\text{taker}}$** | **Full 3-term $S_{\text{total}, t}$ impact equation** |
| **4. Gap Open After Outage/Reset** | Market Open Fill | $f_{\text{taker}}$ | Executed at actual next-bar Open price, not grid line |

---

## Category 8: Data Splitting Protocols (Walk-Forward & Embargo), 4-Window Parameter Sweep, and the 100-Point Evaluation Rubric

### 8.1 Crypto Data Partitioning Protocols to Prevent Overfitting
Never randomly shuffle time-series bars (No Random Shuffle). Validate parameters using a two-tier protocol:
1. **Initial Screening via 3-Way Split + Isolated Crash Stress Set (60 / 20 / 20 + Crash Stress Test):**
   * *Isolated Crash Stress Set (e.g., May–Dec 2022):* Dedicated survival test for Lock-Up mechanics during severe bear cascades.
   * *In-Sample Training (60%):* Calibrate ATR multipliers ($k, c$), pyramid factor $K$, and ADX thresholds.
   * *Validation Tuning (20%):* Select the winning Rolling VWAP window among the 4 candidates ($W = 80, 168, 336, 720$ hours).
   * *True Out-of-Sample Holdout (Final 20%):* Execute once without retuning to measure unbiased live-equivalent performance.
2. **Research-Grade Verification via Rolling Walk-Forward Analysis:**
   * Slide a **6-Month Training $\rightarrow$ 2-Month Out-of-Sample (OOS)** window forward in 2-month increments across 4 years of data, stitching all OOS segments together. Require **Walk-Forward Efficiency ($\text{WFE}$) $\ge 50\%\text{–}60\%$**:
     $$\text{WFE (\%)} = \frac{\text{Annualized Out-of-Sample Return}}{\text{Annualized In-Sample Return}} \times 100$$
3. **Boundary Hygiene & Regime Balance Checks:**
   * **Indicator Warm-up Buffer:** Pre-load at least **100 days** of historical bars prior to evaluation start so Wilder's infinite-memory smoothing in ATR and ADX stabilizes before trade 1.
   * **Embargo Gap:** Insert a **7-day (168-hour)** gap and reset portfolio balances cleanly between In-Sample and Out-of-Sample partitions to eliminate inventory carryover and $\text{VWAP}_{7d}$ window leakage.
   * **Regime Coverage:** Confirm OOS data spans at least 40%–50% Sideways weeks ($\text{ADX}_{4h} < 25$), 20%–25% Bullish Trend weeks, and 20%–25% Bearish Trend weeks.

### 8.2 Master Experimental Evaluation Matrix Across All 4 Rolling VWAP Windows (1-Hour Bars)

| Evaluation Category & Core Metric | $W = 80$h (3.3d) | $W = 168$h (7d) | $W = 336$h (14d) | $W = 720$h (30d) | Target Benchmark Standard |
|:---|:---|:---|:---|:---|:---|
| **1. Net Cash-Flow & Profitability** | | | | | |
| Mean Net Weekly Cash-Flow Yield (%) | [Record] | [Record] | [Record] | [Record] | Steady target yield, low weekly variance |
| Percentage of Positive Cash-Flow Weeks (%) | [Record] | [Record] | [Record] | [Record] | $\ge 70\%$ of total tested weeks |
| Profit Factor (Gross Profit / Gross Loss) | [Record] | [Record] | [Record] | [Record] | $\ge 1.80$ (Excellent $\ge 2.20$) |
| Net Compound Annual Growth Rate (Net CAGR %) | [Record] | [Record] | [Record] | [Record] | Outperforms passive Buy & Hold |
| Fee Drag Ratio (Total Fees / Gross Profit %) | [Record] | [Record] | [Record] | [Record] | $\le 20\%\text{–}25\%$ of gross profit |
| **2. Risk & Floating Inventory Drawdown** | | | | | |
| Max Equity Drawdown - Floating Unrealized (%) | [Record] | [Record] | [Record] | [Record] | $\le 20\%\text{–}25\%$ (Primary safety metric) |
| Max Balance Drawdown - Closed Realized (%) | [Record] | [Record] | [Record] | [Record] | $\le 10\%$ of initial capital |
| Drawdown Dichotomy Ratio ($\text{DDR} = \text{Equity MDD} \div \text{Balance MDD}$) | [Record] | [Record] | [Record] | [Record] | $\le 2.5\text{x}$ (Lower = less trapped inventory) |
| Sharpe Ratio (Crypto Scale $\times \sqrt{365}$) | [Record] | [Record] | [Record] | [Record] | $\ge 1.50$ (Excellent $\ge 2.00$) |
| Sortino Ratio (Downside Risk $\times \sqrt{365}$) | [Record] | [Record] | [Record] | [Record] | $\ge 2.00$ |
| Calmar Ratio ($\text{Net CAGR} \div \text{Max Equity Drawdown}$) | [Record] | [Record] | [Record] | [Record] | $\ge 1.50$ |
| Maximum Underwater Recovery Duration (Days) | [Record] | [Record] | [Record] | [Record] | $\le 14\text{–}21\text{ days}$ |
| **3. System Mechanics & Parameter Stability** | | | | | |
| Mean Completed Grid Cycles per Week (Rounds) | [Record] | [Record] | [Record] | [Record] | Balanced turnover, avoids fee churn |
| Total Lock-Up Activations (Count) | [Record] | [Record] | [Record] | [Record] | Matches true trends, minimal false triggers |
| Percentage of Time in Active Grid Mode (%) | [Record] | [Record] | [Record] | [Record] | $65\%\text{–}85\%$ of total time |
| Boundary Resets ($T_t, D_t$) per Month (Count) | [Record] | [Record] | [Record] | [Record] | Average $2\text{–}5\text{ resets/month}$ |
| Stability Under $W \pm 15\%$ Perturbation (%) | [Record] | [Record] | [Record] | [Record] | Sharpe changes by no more than $\pm 15\%$ |

### 8.3 100-Point Weighted Scoring Rubric & Final Cost Stress Test
1. **Out-of-Sample Weighted Selection Rubric:**
   * *Principal Safety (35%):* Highest Calmar Ratio and lowest $\text{DDR}$ (auto-reject if Equity MDD $> 30\%$ or $\text{DDR} > 3.5$).
   * *Weekly Cash-Flow Quality (30%):* $\text{Weekly Cash-Flow Yield (\%)} = \left(\frac{1}{K}\sum_{w=1}^{K}\text{Net Arbitrage Profit}_w\right) \div C_{\text{initial}} \times 100$ consistency, with no more than 3 consecutive negative weeks.
   * *Risk-Adjusted Efficiency (20%):* Sortino Ratio and Profit Factor strength (auto-reject if Profit Factor $< 1.50$ or Fee Drag $> 30\%$).
   * *Parameter Stability Plateau (15%):* Shifting $W$ by $\pm 15\%$ (e.g., testing 144h and 192h around 168h) maintains stable performance without cliff-edge degradation.
2. **Final 1.5x Cost Stress Test:**
   * Re-run the winning configuration with **all Maker/Taker fees and Slippage multiplied by 1.5x**. Positive weekly cash flow and a Profit Factor $> 1.50$ confirm production readiness on live CEX order books.

---

## Category 9: Empirical Cryptocurrency & Market Microstructure Research Supporting This System

1. **Dynamic Grid-based Trading (DGT) on Binance Spot Data (National Taiwan University, 2025 — `arXiv:2506.11921`):** Tested on 1-minute `BTC/USDT` and `ETH/USDT` Binance data (2021–2024, 0.08% Maker fee), proving static grids have zero mathematical expectation while dynamic boundary resets + segregated cash-flow wallets achieve 60%–70% IRR and cut bear-market MDD from ~80% to ~50%.
2. **Short-Horizon Mean Reversion Across 183 Binance Trading Pairs (2026 — `arXiv:2608.21888v1`):** Confirms statistically significant short-term mean reversion in 90% of Binance pairs following aggressive Taker order flow bursts, provided grid spacing clears round-trip exchange fees.
3. **ATR-Scaled Grid Spacing with Hysteresis Regime Filtering & Soft Martingale (MDPI *Algorithms*, 2026 — `19(6), 442`):** Out-of-sample test across 38 million ticks using 14-period ATR grid spacing, Hysteresis Bands, and Soft Martingale sizing achieved a 65.77% win rate, 2.85 Profit Factor (+90%–138% over unfiltered grids), and quantified unfiltered counter-trend floating risk at $\text{DDR} = 5.72\text{x}$.
4. **Grid Trading Combined with Downside Risk Controls on Binance (Stevens Institute of Technology, 2024):** Second-level and Level-2 Order Book experiments on Binance (2017–2024) demonstrating that grid market-making paired with downside risk protection outperforms both standalone ML price prediction and passive holding.
5. **Structural Covariance Among ATR, VWAP, and ADX (Zuofei Fu, 2025 & MDPI *JRFM*, 2026 — `19(8), 554`):** Establishes inverse covariance between ATR expansion and price positioning relative to VWAP, and proves across 36 ATR multiplier configurations that ATR-adaptive rules improve return-to-risk ratios by 1.0x–1.5x in 96.3% of positive cases specifically when gated within mean-reverting regimes (filtering strong trends via ADX).


---

## Category 10 (Quick Reference Appendix): Complete Master Variable & Unit Checklist (All 42 System Variables)

This master checklist catalogs all 42 variables in the **Pure CEX Crypto Dynamic Pyramid Grid** system in exact computational order—specifying measurement units and required mathematical formats (decimal vs. percentage) to prevent unit mismatches and disambiguate similar-looking symbols (such as Bottom Grid Price $D_t$ in USDT versus ATR-Normalized Cost Deviation $D_{\text{ATR}}$ in dimensionless multiples).

> **Iron Rule for Equation Formats:** Every proportional variable added to or subtracted from $1$ inside formulas—specifically **$R_t, M_t, X, f_{\text{maker}}, f_{\text{taker}}, \delta, S_{\text{total}}$**—**must always be converted into decimal form** during calculation (e.g., $8\% = 0.08$, $0.10\% = 0.001$). Never plug raw percentage numbers directly into algebraic equations.

### 10.1 Raw CEX Market Data & Rolling VWAP Anchor Variables

| Symbol | Variable Definition | Unit | Default / Critical Implementation Note |
|:---|:---|:---|:---|
| $H_t, L_t, C_t$ | High, Low, and Close prices at bar $t$ | USDT | Pulled across `1h`, `4h`, and `1d` timeframes |
| $TP_i$ | Candlestick Typical Price ($\frac{H_i+L_i+C_i}{3}$) | USDT | Fallback only when Quote Asset Volume is unavailable |
| $V_{\text{coin}, t}$ | Traded base coin volume during bar $t$ | Base Coin (e.g., ETH) | Exchange API Base Asset Volume field |
| $V_{\text{USDT}, t}$ | Total matched dollar volume across all ticks in bar $t$ | USDT | Exchange API Quote Asset Volume (100% tick-exact) |
| $W$ | Lookback window length for Rolling VWAP | Hours (1h bars) | Primary baseline $168$h (swept against $80, 336, 720$h) |
| $\text{VWAP}_{7d, t}$ | 168-hour rolling volume-weighted average price on CEX | USDT | Weekly market cost-basis equilibrium anchor |

### 10.2 Volatility, Trend Strength & Market Regime Filter Variables (ATR & ADX)

| Symbol | Variable Definition | Unit | Default / Critical Implementation Note |
|:---|:---|:---|:---|
| $TR_t$ | Bar-level True Range including interbar price gaps | USDT | Maximum of 3 range comparisons against prior Close |
| $n$ | Wilder's recursive smoothing lookback period | Bars | Standard $14$ bars (requires 100-day warm-up buffer) |
| $\text{ATR}_{1d, t}$ | Daily Average True Range (`1d` timeframe) | USDT | Denominator of $D_{\text{ATR}}$ and seed for weekly scaling |
| $\text{ATR}_{4h, t}$ | Short-term Average True Range (`4h` timeframe) | USDT | Drives adaptive step $M_t$ and post-lock cooldown check |
| $\overline{\text{ATR}}_{4h, 50}$ | 50-bar Simple Moving Average of $\text{ATR}_{4h}$ | USDT | Unlock requires $\text{ATR}_{4h} \le 1.15 \times \overline{\text{ATR}}_{4h, 50}$ |
| $\text{ATR}_{\text{weekly}, t}$ | Projected 7-day oscillation range ($\text{ATR}_{1d} \times \sqrt{7}$) | USDT | Scales daily range to 24/7 continuous crypto weeks |
| $\text{NATR}_{w, t}$ | Weekly Normalized ATR relative to central VWAP | Decimal (or %) | Computed as $\text{ATR}_{\text{weekly}, t} \div \text{VWAP}_{7d, t}$ |
| $+DM_t, -DM_t$ | Raw upward and downward directional range expansion | USDT | Computed on `4h` bars prior to Wilder smoothing |
| $+DI_t, -DI_t$ | Upward and downward directional indicators normalized by $\text{ATR}_{4h}$ | Percentage ($0\text{–}100$) | Only trust DI directionality when $\text{ADX}_{4h} \ge 25$ |
| $DX_t$ | Single-bar Directional Movement Index (trend purity) | Score ($0\text{–}100$) | Approaches $0$ during overlapping sideways chop |
| $\text{ADX}_{4h, t}$ | Average Directional Index (double Wilder-smoothed) | Score ($0\text{–}100$) | Lock at $\ge 25$ rising; unlock at $< 22$ or 2-bar peak decline |
| $D_{\text{ATR}, t}$ | Price deviation from $\text{VWAP}_{7d}$ divided by $\text{ATR}_{1d}$ | **Multiples (Dimensionless)** | **Distinct from $D_t$!** Normal active grid band is $-2.5 \le D_{\text{ATR}, t} \le +2.5$ |

### 10.3 Grid Structure & Pyramid Position Sizing Variables

| Symbol | Variable Definition | Unit | Default / Critical Implementation Note |
|:---|:---|:---|:---|
| $P_{\text{mid}}$ | Central pivot price of the grid envelope | USDT | Set equal to $\text{VWAP}_{7d, t}$ |
| $P_0$ | Live CEX market price at grid deployment | USDT | Launch when $P_0 \le P_{\text{mid}}$ ($D_{\text{ATR}} \le 0$) |
| $k$ | Volatility envelope width multiplier | Multiplier (Dimensionless) | Baseline $2.0$ (tight sideways $1.6$ / high vol $2.5$) |
| $R_t$ | Half-width grid range radius ($\frac{k}{2} \times \text{NATR}_w$) | **Decimal** (e.g., $0.08$) | **Always divide by 2** since boundaries expand both up & down |
| $T_t$ | Top price ceiling of the grid ($\frac{P_{\text{mid}}}{1 - R_t}$) | **USDT** | Close $\ge T_t$ triggers STATE 4 DGT Boundary Reset |
| $D_t$ | Bottom price floor of the grid ($P_{\text{mid}} \times (1 - R_t)$) | **USDT** | **Measured in USDT!** Close $\le D_t$ triggers STATE 4 Reset |
| $c$ | Short-term $\text{ATR}_{4h}$ grid step scaling coefficient | Multiplier (Dimensionless) | Recommended range $0.50 \text{ – } 0.80$ |
| $M_{\text{min\_fee}}$ | Minimum grid spacing floor protecting against fee drag | **Decimal** (e.g., $0.008$) | Set to $4\text{x–}6\text{x}$ round-trip Maker fees ($0.80\%\text{–}1.00\%$) |
| $M_t$ | Active percentage interval between adjacent grid layers | **Decimal** (e.g., $0.012$) | $\max(M_{\text{min\_fee}}, \; c \times \text{ATR}_{4h} / P_{\text{mid}})$ |
| $S_{\text{current}}, B_{\text{current}}$ | Active resting sell offer and buy bid trigger prices | USDT | Must be rounded to exact exchange **tickSize** |
| $N_{\text{buy}}, N_{\text{sell}}$ | Maximum buy and sell grid layer counts | Layers (Integer) | Always rounded down via floor function ($\lfloor \cdot \rfloor$) |
| $C_{\text{total}}$ | Total operating capital allocated to the grid | USDT | Segregated from the Weekly Cash-Flow Profit Wallet |
| $X$ | Initial base coin holding allocation ratio | **Decimal** ($0\text{–}1$) | Baseline $0.50$ ($50\%$ coin inventory : $50\%$ USDT cash) |
| $Q_{\text{inventory}}$ | Starting base coin balance reserved for sell layers | Base Coin (e.g., ETH) | Computed as $(C_{\text{total}} \times X) \div P_0$ |
| $C_{\text{cash}}$ | Starting USDT cash balance reserved for buy layers | USDT | Computed as $C_{\text{total}} \times (1 - X)$ |
| $K_{\text{buy}}, K_{\text{sell}}$ | Linear pyramid scaling increment per grid layer | Decimal per layer | Recommended $0.15 \text{ – } 0.25$ ($0$ = flat equal sizing) |
| $\text{Base\_Qty}_{\text{buy/sell}}$ | Backward-solved base unit quantity for buy/sell sides | Base Coin (e.g., ETH) | Guarantees zero cash/coin exhaustion prior to $D_t$ or $T_t$ |
| $Q_{\text{buy}}(j), Q_{\text{sell}}(i)$ | Order quantity at downward layer $j$ and upward layer $i$ | Base Coin (e.g., ETH) | **Floor** to **stepSize** and verify **MIN_NOTIONAL** ($\ge 5\text{–}10\text{ USDT}$) |

### 10.4 CEX Microstructure Friction & Evaluation Metric Variables

| Symbol | Variable Definition | Unit | Default / Critical Implementation Note |
|:---|:---|:---|:---|
| $f_{\text{maker}}, f_{\text{taker}}$ | Per-leg Limit Maker and Market Taker fee rates | **Decimal** (e.g., $0.001$) | Spot VIP 0 = $0.0010$ ($0.10\%$); exclude token discounts |
| $\delta$ | Minimum price penetration buffer required for Maker fill | **Decimal** (e.g., $0.0003$) | $0.03\%\text{–}0.05\%$ for major liquid pairs |
| $Q_{\text{received}}$ | Net base coins credited after Spot fee deduction | Base Coin (e.g., ETH) | $= Q_{\text{buy}} \times (1 - f_{\text{maker}})$; prevents sell balance deficits |
| $S_{\text{spread}}$ | Half Bid-Ask spread crossing baseline cost | **Decimal** | $0.01\%\text{–}0.02\%$ ($0.0001\text{–}0.0002$) for BTC/ETH |
| $\alpha, \eta$ | API latency drift and Square-Root book impact constants | Constants (Dimensionless) | Recommended $\alpha = 0.10$ and $\eta = 0.20$ |
| $Q_{\text{order}}, V_{1m, t}$ | Bulk order quantity and 1-minute market base volume | Base Coin (e.g., ETH) | Both numerator & denominator in $\sqrt{Q_{\text{order}}/V_{1m, t}}$ must use Base Coin units |
| $S_{\text{total}, t}$ | 3-term Dynamic Slippage rate (post-unlock bulk orders) | **Decimal** | Applied alongside $f_{\text{taker}}$ on immediate executions |
| $P_{\text{net\_buy/sell}}$ | All-in net buy cost and net sell proceeds per coin | USDT per Coin | Exact accounting price recorded in backtest ledger |
| $\text{DDR}$ | Drawdown Dichotomy Ratio ($\text{Equity MDD} \div \text{Balance MDD}$) | Ratio (x) | Target $\le 2.5\text{x}$ (auto-reject if $> 3.5\text{x}$) |
| $\text{WFE}$ | Walk-Forward Efficiency (OOS return $\div$ IS return) | Percentage (%) | Target $\ge 50\%\text{–}60\%$ confirming zero overfitting |

### 10.5 4-Point Pre-Flight Unit Verification Checklist Before Running Experiments
1. **Never Confuse $D_t$ with $D_{\text{ATR}}$:** Boundary breach checks compare price against $D_t$ (in **USDT**, e.g., $2,300\text{ USDT}$), whereas emergency volatility shock checks evaluate $D_{\text{ATR}}$ (in **dimensionless ATR multiples**, e.g., $-2.5\text{x}$).
2. **Convert Coin Quantity to Dollar Notional for Exchange Filters:** $Q_{\text{buy}}(1)$ is output in **coins**; multiply by limit price ($Q_{\text{buy}}(1) \times B_1$) to verify compliance with CEX `MIN_NOTIONAL` ($5\text{–}10\text{ USDT}$).
3. **Match Volume Units Inside the Square-Root Slippage Term:** In $\sqrt{Q_{\text{order}} \div V_{1m, t}}$, since $Q_{\text{order}}$ is in base coins, $V_{1m, t}$ must pull **Base Asset Volume** (coins)—never Quote Asset Volume (USDT).
4. **Enforce 24/7 Crypto Calendar Scaling Everywhere:** Weekly ATR projection must multiply by $\sqrt{7}$ (not $\sqrt{5}$), and annualized Sharpe/Sortino ratios must multiply by $\sqrt{365}$ (not $\sqrt{252}$).
