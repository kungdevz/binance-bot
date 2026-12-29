*Note: the links and images in this document may point to external sources. Please review them before opening.*

# Next-Generation Cash-Flow Grid Trading Manual: Regime-Adaptive Concentrated LIFO & House-Money Alpha System (v3.0)
# คู่มือคณิตศาสตร์และการนำไปปฏิบัติ: ระบบ Grid Trading สร้างกระแสเงินสดยุคถัดไป (v3.0)

* **Part I:** Step-by-Step Mathematical & Engineering Implementation Manual (English)
* **Part II:** คู่มือการคำนวณทางคณิตศาสตร์และแผนผังการนำไปปฏิบัติจริงแบบเป็นขั้นตอน (ภาษาไทย)

---

# PART I: Mathematical & Engineering Implementation Manual (English)

This document synthesizes empirical findings from five completed backtest studies (`Pyramid v1 Hedged`, `Pyramid v1 Spot-Only`, `Harvester v2.0`, `Harvester v2.1`, and `Barbell Continuous B2`) into a self-contained mathematical and engineering specification. It builds directly upon the $454$ passing unit tests in our existing repository.

---

## Executive Baseline: Empirical Findings from the $5$ Prior Studies

In quantitative finance, a standard spot grid is payoff-equivalent to a ladder of **stacked cash-secured short put options**, exhibiting inherent negative convexity. Empirical verification across `2021–2025` established four structural facts:

1. **Boundary Short Hedges Destroy Expectancy (`Pyramid v1 Hedged`):** Opening a perpetual short at the lower grid boundary suffered severe stop-whipsaw and funding bleed around mean-reverting lows, turning `ETH` ($-0.6\%$) and `BNB` ($-3.9\%$) net negative.
2. **Ultra-Deep Passive Grids Dilute Active Capital (`Harvester v2.1`):** Spreading $22\text{--}25$ rungs down to $-60\% / -70\%$ alongside the sub-floor `Recycler` and `Sinking Fund` capped $\text{MDD}$ at $9.1\%\text{--}17.9\%$ and achieved $95\%\text{--}100\%$ positive inflow months, but diluted rung sizes to $\sim 100\text{ USDT}$, capping pure trading cash yield at $2.9\%\text{--}3.7\%$ per year.
3. **Unfiltered Continuous Operation Suffers Bear-Market Paralysis (`Barbell B2`):** Running `Pyramid Spot-Only` continuously over $4$ years without a macro kill-switch trapped capital from early `2022` onward, executing only $71$ sales in $4$ years ($\text{Cash Yield } 0.18\%$, $\text{MDD } 60.5\%$). Conversely, Walk-Forward `Variant C` achieved $+138.5\%$ on `BTC` ($\text{MDD } 24.2\%$) specifically because its non-positive train rule forced $100\%$ $\text{USDT}$ cash preservation during sustained bear regimes.
4. **Structural Resolution:** Instead of stretching spot capital across catastrophic $-70\%$ drops, the engine must **exit to yield-bearing cash (`USDT Earn`) during confirmed bear regimes**, concentrate grid liquidity by $4\times$ inside verified sideways regimes, apply inventory-aware quote skewing, and route **only realized profits** into an isolated trend-following futures pod.

---

## Step 1: Capital Partitioning, $4$-Vault Conservation Ledger & Analytical MDD Bound

This layer extends the segregated wallet accounting in `session.py` (`Harvester v2.1`) and hourly yield accrual in `barbell_report.py`.

### 1.1 Core Capital Partition ($C_0$) and Worst-Case Drawdown Proof

Given initial principal $C_0$ (e.g., $10,000\text{ USDT}$ per asset or $100,000\text{ USDT}$ portfolio), core capital is partitioned into two strict buckets:

$$
C_0 = B_{\text{safe}} + C_{\text{grid,max}}
$$

* **Permanent Safety Buffer ($B_{\text{safe}} = 0.55 \cdot C_0$):** $55\%$ of principal remains permanently parked in `USDT Flexible Earn` and can never be deployed into spot inventory.
* **Maximum Grid Deployment Ceiling ($C_{\text{grid,max}} = E_{\max} \cdot C_0 = 0.45 \cdot C_0$):** At most $45\%$ of principal may be drawn from the earn buffer into an active grid cycle when regime conditions permit.

**Analytical Worst-Case MDD Bound:**
Because geometric ladder purchases down to $-d_{\max} = -18\%$ always yield an average entry price below initial price $P_0$, if the macro kill-switch liquidates inventory at an average position loss of $\ell_{\text{exit}} = 25\%$, total portfolio drawdown is bounded by:

$$
\text{MDD}_{\text{portfolio}} \le E_{\max} \times \ell_{\text{exit}} = 0.45 \times 0.25 = 11.25\% \ll 25\%
$$

Even under an instantaneous $-55\%$ flash crash prior to liquidation, mark-to-market portfolio loss cannot exceed $0.45 \times 0.55 = 24.75\% \le 25\%$ without requiring any perpetual futures hedge.

### 1.2 $4$-Vault Conservation Ledger

At every hourly bar $t$, cash and coin conservation must hold within $10^{-9}$ precision across four segregated vaults:

1. **$C_{\text{op},t}$ (Operating Cash & Earn Buffer):** Unallocated cash and unexecuted buy reserves accruing hourly `USDT Earn` interest.
2. **$R_{\text{op},t}$ (Sinking-Fund Reserve):** Internal reserve retained to amortize top-rung unlocks and bear-regime exit deficits.
3. **$W_{\text{cf},t}$ (Segregated Cash-Flow Wallet):** Distributable cash-flow vault (**strictly one-way**: $\Delta W_{\text{cf},t} \ge 0$ always; never tapped for margin or losses).
4. **$V_{\text{alpha},t}$ (House-Money Alpha Vault):** Isolated futures sub-account funded exclusively from realized profit splits ($V_{\text{alpha},0} = 0$).

Core portfolio equity at bar $t$ (excluding upside optionality in $V_{\text{alpha},t}$) is:

$$
\text{Equity}_{\text{core},t} = C_{\text{op},t} + R_{\text{op},t} + W_{\text{cf},t} + Q_{\text{held},t} \cdot \text{Close}_t
$$

### 1.3 Principal-Protected Watermark Profit Split

Whenever a net realized profit $\pi_{\text{net}} > 0$ (after fees) is generated from a `LIFO` grid close or daily `Earn` payout, the engine evaluates the operating principal integrity ratio $I_{\text{op},t}$:

$$
I_{\text{op},t} = \frac{C_{\text{op},t} + R_{\text{op},t} + Q_{\text{held},t} \cdot \text{Close}_t}{C_0}
$$

* **Healthy Principal ($I_{\text{op},t} \ge 1.00$):** Apply a $70 / 15 / 15$ split:

  $$
  \Delta W_{\text{cf}} = 0.70 \cdot \pi_{\text{net}}, \quad \Delta R_{\text{op}} = 0.15 \cdot \pi_{\text{net}}, \quad \Delta V_{\text{alpha}} = 0.15 \cdot \pi_{\text{net}}
  $$

* **Principal Recovery Mode ($I_{\text{op},t} < 1.00$, e.g., following a bear-regime cash-out):** Apply a $40 / 60 / 0$ split until $C_0$ is fully restored:

  $$
  \Delta W_{\text{cf}} = 0.40 \cdot \pi_{\text{net}}, \quad \Delta R_{\text{op}} = 0.60 \cdot \pi_{\text{net}}, \quad \Delta V_{\text{alpha}} = 0
  $$

---

## Step 2: Structural Market Indicators & $3$-State Macro Regime Machine

All regime signals are evaluated at bar close $t$ and execute strictly at $\text{Open}_{t+1}$ to guarantee zero look-ahead bias.

### 2.1 Core Structural Indicators

1. **Quote-Turnover Weighted $7$-Day VWAP ($\text{VWAP}_{7\text{d},t}$ — existing in `harvester-v2-1`):**
   Computed over $L = 168$ hourly bars using quote USDT volume $V_{\text{quote},i}$ divided by base coin volume $V_{\text{base},i}$:

   $$
   \text{VWAP}_{7\text{d},t} = \frac{\sum_{i=0}^{167} V_{\text{quote},t-i}}{\sum_{i=0}^{167} V_{\text{base},t-i}}
   $$

2. **Normalized Volatility Distance ($D_{\text{ATR},1\text{d},t}$ and $D_{\text{ATR},1\text{w},t}$ — existing):**
   With daily True Range $\text{TR}_d = \max\left(H_d - L_d,\; |H_d - C_{d-1}|,\; |L_d - C_{d-1}|\right)$ and $14$-day Wilder smoothing:

   $$
   \text{ATR}_{1\text{d},d} = \frac{13 \cdot \text{ATR}_{1\text{d},d-1} + \text{TR}_d}{14}, \qquad D_{\text{ATR},1\text{d},t} = \frac{\text{Close}_t - \text{VWAP}_{7\text{d},t}}{\text{ATR}_{1\text{d},t}}
   $$

   *(Weekly $D_{\text{ATR},1\text{w},t}$ measures distance from $\text{VWAP}_{28\text{d},t}$ normalized by $\text{ATR}_{1\text{w},t}$.)*

3. **Macro Trend Baseline & Mayer Overextension Multiplier ($\text{SMA}_{120\text{d},t}$ & $\mu_t$ — existing):**

   $$
   \text{SMA}_{120\text{d},t} = \frac{1}{120} \sum_{d=0}^{119} C_{t-d}, \qquad \mu_t = \begin{cases} 0.50, & \text{if } \text{Close}_t > 1.50 \times \text{SMA}_{120\text{d},t} \\ 1.00, & \text{otherwise} \end{cases}
   $$

   When $\mu_t = 0.50$ during parabolic extensions, maximum coin exposure halves automatically to $22.5\%$.

4. **Kaufman Efficiency Ratio ($\text{ER}_{14\text{d},d}$ — new module `regime.py`):**
   Measures directional trend efficiency over $n = 14$ daily closes:

   $$
   \text{ER}_{14\text{d},d} = \frac{|C_d - C_{d-14}|}{\sum_{j=0}^{13} |C_{d-j} - C_{d-j-1}|} \in [0, 1]
   $$

   * $\text{ER}_{14\text{d}} \to 0$: High two-way noise relative to net displacement (**optimal mean-reverting grid environment**).
   * $\text{ER}_{14\text{d}} \to 1$: Persistent one-way directional impulse (**hazardous for passive grids; optimal for breakout trading**).

### 2.2 $3$-State Macro Regime Transition Rules

Evaluated daily at `00:00 UTC` using hysteresis bands ($0.30$ entry vs. $0.45$ freeze) to prevent regime thrashing:

| Macro State | Mathematical Entry Condition | Grid & Treasury Action |
| :--- | :--- | :--- |
| **`1. SIDEWAYS_HARVEST`** | $\left(C_d \ge \text{SMA}_{120\text{d},d} \;\lor\; D_{\text{ATR},1\text{w},d} \ge -0.8\right)$ $\land$ $\left(\text{ER}_{14\text{d},d} \le 0.30\right)$ $\land$ $\left(-2.0 \le D_{\text{ATR},1\text{d},d} \le 0\right)$ | Permit new `ACTIVE` cycle entry and quote full concentrated buy/sell ladder. |
| **`2. DEFENSIVE_FREEZE`** | While `ACTIVE`, $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\lor\; \left(D_{\text{ATR},1\text{d},d} < -2.2\right)$ without full bear breakdown | **Cancel all `ARMED_BUY` orders immediately.** Maintain `LIFO` `LIMIT_SELL` orders only; arm `House-Money Alpha` pod for breakout signals. |
| **`3. BEAR_CASH_OUT`** | $\left(C_d < 0.92 \times \text{SMA}_{120\text{d},d}\right) \;\land\; \left(D_{\text{ATR},1\text{w},d} < -1.20\right)$ for $2$ consecutive daily closes | Liquidate remaining spot lots at $\text{Open}_{t+1}$, offset any deficit via $R_{\text{op},t}$, and park $100\%$ of cash in `USDT Earn` until State 1 recurs. |

---

## Step 3: Concentrated Geometric Grid & Avellaneda-Stoikov Inventory Skew

With bear-market tail risk truncated by State 3, `ladder.py` and `engine.py` concentrate liquidity into a high-density band.

### 3.1 Concentrated Geometric Ladder Construction

For cycle allocation $C_{\text{alloc}} = \mu_t \cdot E_{\max} \cdot C_{\text{op,cycle}}$ ($4,500\text{ USDT}$ per $10,000\text{ USDT}$ unit when $\mu_t = 1$):

1. **Initial Base Position:** Buy $x_{\text{init}} = 20\%$ of $C_{\text{alloc}}$ ($9\%$ of total capital, or $900\text{ USDT}$) as a Taker order at $\text{Open}_{t+1}$, scaled into $3$ static upside sell lots above $P_0$.
2. **Concentrated Downside Rungs:** Deploy the remaining $80\%$ of $C_{\text{alloc}}$ ($3,600\text{ USDT}$) across **$M = 9$ geometric rungs** spanning a maximum depth of $d_{\max} = 0.18$ ($-18\%$ below $P_0$):

   $$
   r = (1 - d_{\max})^{1/M} = (0.82)^{1/9} \approx 0.9782 \quad (\approx 2.18\% \text{ spacing}), \qquad P_{\text{buy},m}^{\text{raw}} = P_0 \cdot r^m
   $$

   With linear pyramid slope $K = 0.5$ ($m \in \{1, \dots, M\}$):

   $$
   w_m = \frac{1 + K \cdot \frac{m - 1}{M - 1}}{\sum_{j=1}^{M} \left(1 + K \cdot \frac{j - 1}{M - 1}\right)}, \qquad u_m = w_m \cdot (0.80 \cdot C_{\text{alloc}})
   $$

   *(Mean order size is $\approx 400\text{ USDT}$ per rung — **$4\times$ higher capital density** than `v2.1`'s $100\text{ USDT}$ rungs.)*

### 3.2 ATR-Normalized Profit Step & Exchange Filter Rounding

To remain profitable under $1.5\times$ fee stress ($0.30\%$ round-trip maker stress fee), the baseline profit target at buy fill time $t$ adapts to daily volatility:

$$
\delta_{\text{base},t} = \max\left(0.022,\; 0.60 \times \frac{\text{ATR}_{1\text{d},t}}{\text{Close}_t}\right)
$$

All order prices and quantities conform strictly to Binance `exchangeInfo` filters:

$$
P_{\text{buy},m} = \left\lfloor \frac{P_{\text{buy},m}^{\text{raw}}}{\text{tickSize}} \right\rfloor \cdot \text{tickSize}, \qquad Q_m = \left\lfloor \frac{u_m / P_{\text{buy},m}}{\text{stepSize}} \right\rfloor \cdot \text{stepSize}, \qquad P_{\text{buy},m} \cdot Q_m \ge \text{minNotional}
$$

### 3.3 Asymmetric Inventory Skew (`skew.py`)

Define real-time inventory saturation at bar close $t$:

$$
q_t = \frac{\text{Cost}_{\text{held},t}}{C_{\text{alloc}}} \in [0, 1]
$$

Whenever $q_t > 0.50$, the engine skews quotes asymmetrically to accelerate inventory turnover into cash:

1. **Unfilled Buy Widening ($\gamma_{\text{buy}} = 0.25$):**

   $$
   P_{\text{buy},m}^{\text{skewed}} = P_{\text{buy},m} \cdot \left(1 - \gamma_{\text{buy}} \cdot \max(0, q_t - 0.50) \cdot \frac{\text{ATR}_{1\text{d},t}}{P_0}\right)
   $$

2. **LIFO Sell-Target Compression (with strict net-positive floor $\delta_{\text{floor}} = 0.010$):**

   $$
   \delta_{\text{eff},t}(q_t) = \max\left(\delta_{\text{floor}},\; \delta_{\text{base},t} \cdot \left[1 - 0.80 \cdot \max(0, q_t - 0.50)\right]\right)
   $$

   $$
   P_{\text{sell},\ell}^{\text{skewed}} = \left\lceil \frac{P_{\text{fill},\ell} \cdot \left(1 + \delta_{\text{eff},t}(q_t)\right)}{\text{tickSize}} \right\rceil \cdot \text{tickSize}
   $$

---

## Step 4: Sinking-Fund Cycle Unlock & USDT Flexible Earn Overlay

### 4.1 Sinking-Fund Top-Bag Amortization (`sinkfund.py`)

When price reclaims the $7$-day mean ($D_{\text{ATR},1\text{d},t} > 0$) while $1 \le N_{\text{held},t} \le 3$ high-cost lots remain stranded, estimated liquidation loss (including taker fee $f_t$ and slippage $s$) is:

$$
L_{\text{rem},t} = \sum_{\ell \in \text{held}} \text{Cost}_{\ell} - \left(\sum_{\ell \in \text{held}} Q_{\ell}\right) \cdot \text{Close}_t \cdot (1 - f_t - s)
$$

**Unlock Trigger Condition:**

$$
\left(D_{\text{ATR},1\text{d},t} > 0\right) \;\land\; \left(1 \le N_{\text{held},t} \le 3\right) \;\land\; \left(L_{\text{rem},t} > 0\right) \;\land\; \left(R_{\text{op},t} \ge 1.10 \times L_{\text{rem},t}\right)
$$

Upon firing, all remaining lots close at $\text{Open}_{t+1} \cdot (1 - s)$, next-cycle capital updates as $C_{\text{op,next}} = C_{\text{op,prev}} + R_{\text{op},t} - L_{\text{actual}}$, and $W_{\text{cf},t}$ remains completely untouched.

### 4.2 Hourly Idle Cash Yield Accrual (`USDT Earn`)

Across all states (`WAIT`, `ACTIVE` unallocated buffer, and $100\%$ cash during `BEAR_CASH_OUT`), unencumbered cash $B_{\text{idle},t}$ accrues hourly interest at annual rate $r_{\text{earn}}$:

$$
I_t = B_{\text{idle},t} \cdot \frac{r_{\text{earn}}}{8760}
$$

Monthly accrued interest flows through the Watermark Split (Step 1.3), guaranteeing positive monthly `Cash-Flow Wallet` inflows even when the spot grid sits completely flat throughout a crypto winter.

---

## Step 5: House-Money Alpha Futures Pod (`alpha_pod.py`)

Operating inside a segregated sub-account funded solely by $V_{\text{alpha},t}$, this module monetizes high-momentum breakouts when $\text{ER}_{14\text{d}} > 0.45$.

### 5.1 Donchian $20$-Day Breakout Signals

Let $H_{20\text{d},d-1} = \max_{1 \le j \le 20} \text{High}_{d-j}$ and $L_{20\text{d},d-1} = \min_{1 \le j \le 20} \text{Low}_{d-j}$. Entry is permitted when $V_{\text{alpha},t} \ge 100\text{ USDT}$ with zero open futures exposure:

* **Long Breakout Signal:** $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\land\; \left(C_d > H_{20\text{d},d-1}\right) \;\land\; \left(C_d > \text{SMA}_{120\text{d},d}\right)$
* **Short Breakdown Signal:** $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\land\; \left(C_d < L_{20\text{d},d-1}\right) \;\land\; \left(\text{Regime}_d = \text{BEAR\_CASH\_OUT}\right)$

### 5.2 Volatility-Normalized Position Sizing & Isolated Leverage Cap

Risking $r_{\text{risk}} = 0.08$ ($8\%$ of $V_{\text{alpha},t}$ per trade) with initial stop distance $2.0 \times \text{ATR}_{4\text{h},t}$ and hard isolated leverage cap $L_{\max} = 3.0\times$:

$$
Q_{\text{raw}} = \frac{r_{\text{risk}} \cdot V_{\text{alpha},t}}{2.0 \times \text{ATR}_{4\text{h},t}}, \qquad Q_{\text{max\_lev}} = \frac{L_{\max} \cdot V_{\text{alpha},t}}{P_{\text{entry}}}, \qquad Q_{\text{perp}} = \left\lfloor \frac{\min\left(Q_{\text{raw}},\; Q_{\text{max\_lev}}\right)}{\text{stepSize}_{\text{perp}}} \right\rfloor \cdot \text{stepSize}_{\text{perp}}
$$

**Zero Core Principal Risk:** A full stop-out loses $8\%$ of accumulated house-money profits ($0.00\%$ drawdown on core principal $C_0$).

### 5.3 Chandelier Trailing Stop & $+3R$ Bonus Sweep

Across subsequent $4\text{h}$ bars, the stop ratchets monotonically via a $3.0 \times \text{ATR}_{4\text{h},t}$ Chandelier exit:

$$
P_{\text{trail,long},t} = \max\left(P_{\text{trail,long},t-1},\; P_{\text{peak},t} - 3.0 \times \text{ATR}_{4\text{h},t}\right)
$$

$$
P_{\text{trail,short},t} = \min\left(P_{\text{trail,short},t-1},\; P_{\text{trough},t} + 3.0 \times \text{ATR}_{4\text{h},t}\right)
$$

Whenever a closed trade achieves net profit $\Pi_{\text{alpha,trade}} \ge 3 \cdot r_{\text{risk}} \cdot V_{\text{alpha,entry}}$ ($\ge +3R$), **$50\%$ of the realized profit is swept immediately into $W_{\text{cf}}$**, while $50\%$ compounds inside $V_{\text{alpha}}$.

---

## Step 6: Codebase Continuation Architecture & Execution Pipeline

### 6.1 Mapping Existing Modules ($454$ Passing Tests) to v3.0 Upgrades

| Existing Repository Module | $100\%$ Reusable Functionality | Required v3.0 Parameter / Module Extension |
| :--- | :--- | :--- |
| **`harvester/r01` & `cex_grid_math.py`** | Quote-weighted $\text{VWAP}_{7\text{d}}$, $\text{ATR}_{1\text{d}}$, $\text{ATR}_{4\text{h}}$, $D_{\text{ATR}}$, and $\text{SMA}_{120\text{d}}$ Mayer Guard | Add `regime.py` implementing `kaufman_er(close_1d, n=14)` and `MacroRegimeController` ($3$ states). |
| **`harvester/ladder.py`** | Geometric rung math, linear pyramid slope $K$, and Binance `exchangeInfo` rounding | Set $M = 9$ rungs ($d_{\max} = 0.18$) and pass dynamic $\delta_{\text{base},t}$ from $\text{ATR}_{1\text{d}}$. |
| **`harvester/engine.py`** | `LIFO` lot state machine, no-same-bar round-trip guard, `held_lots()`, `liquidate_all(fill)` | Hook `skew.py` quote adjustments when $q_t > 0.50$. |
| **`harvester/sinkfund.py`** | `l_rem` valuation and $1.10\times$ reserve coverage check | Adjust lot cap from $4 \to 3$ lots and connect `BEAR_CASH_OUT` exit path. |
| **`harvester/session.py`** | `WAIT` $\leftrightarrow$ `ACTIVE` loop, inter-cycle compounding, segregated `Cash-Flow Wallet` | Add `alpha_vault` accounting, Watermark Split ($70/15/15 \leftrightarrow 40/60/0$), and daily regime hook. |
| **`tools/barbell_report.py` & `metrics.py`** | Hourly `USDT Earn` accrual, stitched equity aggregation, and `Gates` evaluator | Add `alpha_pod.py` Donchian simulator and aggregate $+3R$ bonus sweeps into $W_{\text{cf}}$. |

### 6.2 Strict Intra-Bar Causal Execution Pipeline (`on_bar(bar_t)`)

1. **At $\text{Open}_t$:** Execute pending Taker actions queued at $\text{Close}_{t-1}$ (initial cycle entry, `Sinking-Fund` unlock, `BEAR_CASH_OUT` liquidation, or `alpha_pod` entry/stop) at $\text{Open}_t \cdot (1 \pm s)$.
2. **Intra-bar ($\text{High}_t / \text{Low}_t$):** Fill `LIFO` `LIMIT_BUY` / `LIMIT_SELL` orders (enforcing no same-bar buy-to-sell round-trip), apply Watermark Split to net profits, and accrue hourly `USDT Earn` interest $I_t$.
3. **At $\text{Close}_t$:** Update indicators; at `23:00 UTC` evaluate `MacroRegimeController`. Priority order: `Organic Sell-Out` $\to$ `BEAR_CASH_OUT` $\to$ `Sinking-Fund Unlock` $\to$ `Inventory Skew` re-quoting (or cancel buys on `DEFENSIVE_FREEZE`), then evaluate `alpha_pod` Donchian / Chandelier triggers for $\text{Open}_{t+1}$.

### 6.3 Practical Deployment Tracks

* **Track A — Semi-Automated Live Execution (Zero New Code Required):** Partition Binance into **Main Account (`USDT Flexible Earn`)**, **Sub-Account 1 (`Spot Grid` only)**, and **Sub-Account 2 (`Isolated 2x–3x Perpetual Futures`, seeded exclusively with $15\%$ of realized profits)**. Check `BTCUSDT` daily `SMA(120)` and `ER(14)` twice weekly to toggle between concentrated spot harvesting and $100\%$ `Earn` cash preservation.
* **Track B — Automated Clean Hold-Out Verification:** Implement the fixed equations above with **zero parameter sweeps** and run a single-shot evaluation strictly on the untouched hold-out datasets: `2017-08` to `2021-10` (testing the $-84\% / -94\%$ `2018` crash), `2025-12-22` to `2026-12-22`, and the $8$ unseen Tier B coins (`SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI`).

---

## Step 7: Unified Cash-Flow Acceptance Gates

1. **Core Total Equity MDD:** $\le 20.0\%$
2. **Operating Principal Integrity:** $\ge 0.80$ at every hourly bar throughout the run, and $\ge 1.00$ at run completion (net of all `Cash-Flow Wallet` withdrawals)
3. **Realized Cash-Flow Wallet Yield:** $\ge 8.0\%$ annualized on initial capital $C_0$
4. **Monthly Cash-Flow Consistency:** $\ge 90\%$ of calendar months record positive net `Cash-Flow Wallet` inflows
5. **$1.5\times$ Fee & Slippage Stress:** Under $1.5\times$ trading costs, Cash-Flow Wallet Yield remains $\ge 6.5\%$ annualized with $\text{MDD} \le 22.0\%$

---
---

# PART II: คู่มือคณิตศาสตร์และการนำไปปฏิบัติ (ฉบับภาษาไทย)

เอกสารส่วนนี้รวบรวมบทเรียนเชิงประจักษ์จากการทดลองทั้ง $5$ การศึกษาของโครงการ (`Pyramid v1 Hedged`, `Pyramid v1 Spot-Only`, `Harvester v2.0`, `Harvester v2.1` และ `Barbell Continuous B2`) มาจัดทำเป็น **คู่มือการคำนวณทางคณิตศาสตร์และแผนผังการนำไปปฏิบัติจริงแบบเป็นขั้นตอน** โดยต่อยอดโดยตรงจากสถาปัตยกรรมโค้ดที่ผ่านชุดทดสอบแล้ว $454$ รายการในคลังโค้ดของเรา

---

## บทสรุปตั้งต้น: โจทย์ทางคณิตศาสตร์ที่ต้องแก้จากผลการทดลองทั้ง $5$ รอบ

ในเชิงวิศวกรรมการเงิน การรัน Spot Grid ทั่วไปมีโครงสร้างผลตอบแทนเทียบเท่าการขายพุตออปชันที่มีเงินสดค้ำประกันซ้อนกันเป็นขั้นบันได (Stacked Cash-Secured Short Puts) ซึ่งมีความเบ้เชิงลบ (Negative Convexity) จากหลักฐานการทดสอบจริงบนข้อมูลปี `2021–2025` เราพบข้อเท็จจริงสำคัญ $4$ ประการ:

1. **ขา Short Hedge ที่ขอบล่างใช้ไม่ได้ผลจริง (`v1 Hedged`):** การเปิด Short Perpetual ทันทีที่ราคาหลุดขอบล่างของกริดทำให้โดนตลาดสะบัดกินจุดตัดขาดทุนซ้ำซาก (Stop-Whipsaw) และเสียค่า Funding Rate จนกำไรสุทธิของ `ETH` ($-0.6\%$) และ `BNB` ($-3.9\%$) ติดลบ
2. **การกางกริดลึกพิเศษปลอดภัยแต่ผลตอบแทนเจือจาง (`Harvester v2.1`):** การซอยไม้ $22\text{--}25$ ขั้นรับราคาลงลึกถึง $-60\% / -70\%$ ร่วมกับ `Recycler` และ `Sinking Fund` กด $\text{MDD}$ ลงเหลือเพียง $9.1\%\text{--}17.9\%$ และสร้างเงินสดเข้ากระเป๋าได้ $95\%\text{--}100\%$ ของเดือนทั้งหมด แต่ขนาดไม้ที่เล็กลงเหลือ $\sim 100\text{ USDT}$ ทำให้ผลตอบแทนจากการเทรดติดเพดานอยู่ที่ $2.9\%\text{--}3.7\%$ ต่อปี
3. **การเปิดกริดแช่ยาวข้ามตลาดหมีทำให้เงินจม (`Barbell B2`):** เมื่อนำ `Pyramid Spot-Only` มารันต่อเนื่อง $4$ ปีโดยไม่มีตัวตัดสภาวะตลาด พอร์ตติดดอยตั้งแต่ต้นปี `2022` ขายทำกำไรได้เพียง $71$ ครั้งใน $4$ ปี ($\text{Cash Yield } 0.18\%$, $\text{MDD } 60.5\%$) ในขณะที่รอบ Walk-Forward (`Variant C`) ทำกำไร `BTC` ได้ถึง $+138.5\%$ ($\text{MDD } 24.2\%$) เพราะมีกฎสั่งพักพอร์ตถือเงินสด $\text{USDT}$ เต็ม $100\%$ ในช่วงที่ตลาดเป็นขาลงต่อเนื่อง
4. **ทางออกเชิงโครงสร้าง:** ระบบต้อง **ไม่กางกริดรับมีดในตลาดขาลง** แต่ใช้สวิตช์มหภาคสั่งพักเงินในคลังดอกเบี้ย (`USDT Earn`) เพื่อให้ในยามตลาดไซด์เวย์สามารถรวบเม็ดเงินมาวางกริดกรอบแคบที่หนาแน่นขึ้น $4$ เท่า และแยกเฉพาะ **เงินกำไรสุทธิ** ออกไปดักทำกำไรก้อนโต (Alpha) ในตลาด Futures ยามเกิดเทรนด์รุนแรง

---

## ขั้นตอนที่ 1: การแบ่งสัดส่วนเงินทุน สมการบัญชี $4$ กระเป๋า และการรับประกันเพดานความเสี่ยง

ขั้นแรกคือการล็อกโครงสร้างเงินต้นให้ปลอดภัยระดับคณิตศาสตร์ โดยต่อยอดจากระบบบัญชีแยกกระเป๋าใน `session.py` (`Harvester v2.1`) และตัวคำนวณดอกเบี้ยใน `barbell_report.py`

### 1.1 การแบ่งส่วนเงินต้นหลัก ($C_0$) และสมการเพดาน Drawdown

กำหนดเงินต้นตั้งต้น $C_0$ (เช่น $10,000\text{ USDT}$ ต่อเหรียญ หรือพอร์ตรวม $100,000\text{ USDT}$) แบ่งออกเป็น $2$ ส่วนคงที่ในฝั่งพอร์ตหลัก:

$$
C_0 = B_{\text{safe}} + C_{\text{grid,max}}
$$

* **กันชนนิรภัยถาวร ($B_{\text{safe}} = 0.55 \cdot C_0$):** สัดส่วน $55\%$ ของเงินต้นถูกฝากไว้ในคลังดอกเบี้ยยืดหยุ่น (`USDT Flexible Earn`) ตลอดเวลา ห้ามนำไปซื้อเหรียญเด็ดขาด
* **เพดานงบประมาณซื้อเหรียญสูงสุด ($C_{\text{grid,max}} = E_{\max} \cdot C_0 = 0.45 \cdot C_0$):** สัดส่วนสูงสุดไม่เกิน $45\%$ ของเงินต้นที่จะถูกดึงออกจากคลังดอกเบี้ยมาวางในตารางกริดเฉพาะเมื่อสภาวะตลาดเป็นใจ

**ข้อพิสูจน์เพดานการขาดทุนสูงสุด (Analytical Worst-Case MDD Bound):**
เนื่องจากราคาเฉลี่ยของการทยอยซื้อแบบขั้นบันไดลงไปที่ความลึกสูงสุด $-d_{\max} = -18\%$ มีต้นทุนเฉลี่ยต่ำกว่าราคาตั้งต้น $P_0$ เสมอ หากสวิตช์มหภาคสั่งปิดสถานะที่ระดับขาดทุนเฉลี่ย $\ell_{\text{exit}} = 25\%$ ของมูลค่าเหรียญที่ถือ ผลขาดทุนสูงสุดต่อพอร์ตรวมจะถูกจำกัดไว้ที่:

$$
\text{MDD}_{\text{portfolio}} \le E_{\max} \times \ell_{\text{exit}} = 0.45 \times 0.25 = 11.25\% \ll 25\%
$$

และแม้ในกรณีวิกฤตสุดขีดที่เหรียญร่วงลง $-55\%$ โดยยังไม่ทันขายเลย ผลขาดทุนทางบัญชีสูงสุดก็ยังไม่เกิน $0.45 \times 0.55 = 24.75\% \le 25\%$ โดยไม่ต้องพึ่งสัญญา Futures Hedge แม้แต่สัญญาเดียว

### 1.2 สมการอนุรักษ์เงินสด-เหรียญ และบัญชีแยก $4$ กระเป๋า (4-Vault Conservation Ledger)

ในทุกแท่งเทียนรายชั่วโมง $t$ ระบบต้องรักษาสมการอนุรักษ์มูลค่าความละเอียดระดับ $10^{-9}$ แยกเป็น $4$ กระเป๋าที่ไม่ปะปนกัน:

1. **$C_{\text{op},t}$ (Operating Cash & Earn Buffer):** เงินสดหมุนเวียนและเงินกันชนที่ฝากกินดอกเบี้ย
2. **$R_{\text{op},t}$ (Sinking-Fund Reserve):** กองทุนสำรองสำหรับชดเชยการปลดล็อกไม้ดอยและซับแรงกระแทกขาออก
3. **$W_{\text{cf},t}$ (Segregated Cash-Flow Wallet):** กระเป๋ากระแสเงินสดสำหรับถอนไปใช้จ่ายจริง (**ห้ามดึงกลับเข้าพอร์ตเทรดเด็ดขาด**: $\Delta W_{\text{cf},t} \ge 0$ เสมอ)
4. **$V_{\text{alpha},t}$ (House-Money Alpha Vault):** กระเป๋าย่อยแยกขาดในตลาด Futures ที่รับเงินทุนจากส่วนแบ่งกำไรเท่านั้น ($V_{\text{alpha},0} = 0$)

มูลค่ารวมของพอร์ตหลัก (ไม่รวมโบนัสจากพอร์ตลูก Alpha) ณ เวลา $t$ คือ:

$$
\text{Equity}_{\text{core},t} = C_{\text{op},t} + R_{\text{op},t} + W_{\text{cf},t} + Q_{\text{held},t} \cdot \text{Close}_t
$$

### 1.3 กฎการจัดสรรกำไรแบบคุ้มครองเงินต้น (Principal-Protected Watermark Split)

เมื่อเกิดการขายทำกำไรสุทธิรายไม้ $\pi_{\text{net}} > 0$ (หักค่าธรรมเนียมแล้ว) หรือรับดอกเบี้ย $\text{Earn}$ รายวัน ระบบจะตรวจสอบอัตราส่วนความสมบูรณ์ของฐานเงินต้นทำงาน ($I_{\text{op},t}$) ก่อนแบ่งกำไร:

$$
I_{\text{op},t} = \frac{C_{\text{op},t} + R_{\text{op},t} + Q_{\text{held},t} \cdot \text{Close}_t}{C_0}
$$

* **กรณีฐานเงินต้นแข็งแรง ($I_{\text{op},t} \ge 1.00$):** แบ่งกำไรแบบ $70 / 15 / 15$

  $$
  \Delta W_{\text{cf}} = 0.70 \cdot \pi_{\text{net}}, \quad \Delta R_{\text{op}} = 0.15 \cdot \pi_{\text{net}}, \quad \Delta V_{\text{alpha}} = 0.15 \cdot \pi_{\text{net}}
  $$

* **กรณีโหมดฟื้นฟูฐานเงินต้น ($I_{\text{op},t} < 1.00$ เช่น หลังเพิ่งตัดจบตลาดหมี):** แบ่งกำไรแบบ $40 / 60 / 0$ เพื่อเร่งเติมเงินต้นให้เต็ม $C_0$ ก่อนส่งเงินเข้าพอร์ตเสี่ยง

  $$
  \Delta W_{\text{cf}} = 0.40 \cdot \pi_{\text{net}}, \quad \Delta R_{\text{op}} = 0.60 \cdot \pi_{\text{net}}, \quad \Delta V_{\text{alpha}} = 0
  $$

---

## ขั้นตอนที่ 2: คณิตศาสตร์ตัวชี้วัดโครงสร้างตลาดและสวิตช์มหภาค $3$ สถานะ

คำนวณสัญญาณทั้งหมด ณ ราคาปิดแท่งเทียน $t$ และมีผลสั่งงานที่ราคาเปิด $\text{Open}_{t+1}$ เท่านั้น (ป้องกัน Look-Ahead Bias $100\%$)

### 2.1 สมการตัวชี้วัดหลักทั้ง $4$ ตัว (ต่อยอดจาก `r01` และ `cex_grid_math.py`)

1. **ราคาเฉลี่ยถ่วงน้ำหนักมูลค่าซื้อขาย $7$ วัน ($\text{VWAP}_{7\text{d},t}$ — มีอยู่แล้วใน `harvester-v2-1`):**
   คำนวณบนแท่งเทียนรายชั่วโมงย้อนหลัง $L = 168$ ชั่วโมง โดยใช้มูลค่าซื้อขายสกุลเงินอ้างอิง ($V_{\text{quote},i}$) หารด้วยปริมาณเหรียญฐาน ($V_{\text{base},i}$):

   $$
   \text{VWAP}_{7\text{d},t} = \frac{\sum_{i=0}^{167} V_{\text{quote},t-i}}{\sum_{i=0}^{167} V_{\text{base},t-i}}
   $$

2. **ระยะห่างมาตรฐานเทียบความผันผวน ($D_{\text{ATR},1\text{d},t}$ และ $D_{\text{ATR},1\text{w},t}$ — มีอยู่แล้ว):**
   กำหนดช่วงการแกว่งตัวจริงรายวัน $\text{TR}_d = \max\left(H_d - L_d,\; |H_d - C_{d-1}|,\; |L_d - C_{d-1}|\right)$ และค่าเฉลี่ย Wilder คาบ $14$ วัน ($\text{ATR}_{1\text{d},t}$):

   $$
   \text{ATR}_{1\text{d},d} = \frac{13 \cdot \text{ATR}_{1\text{d},d-1} + \text{TR}_d}{14}, \qquad D_{\text{ATR},1\text{d},t} = \frac{\text{Close}_t - \text{VWAP}_{7\text{d},t}}{\text{ATR}_{1\text{d},t}}
   $$

   *(สำหรับรายสัปดาห์ $D_{\text{ATR},1\text{w},t}$ ใช้ระยะห่างจาก $\text{VWAP}_{28\text{d},t}$ หารด้วย $\text{ATR}_{1\text{w},t}$)*

3. **เส้นโครงสร้างมหภาคและตัวคูณลดความร้อนแรง ($\text{SMA}_{120\text{d},t}$ & Mayer Scaling — มีอยู่แล้ว):**

   $$
   \text{SMA}_{120\text{d},t} = \frac{1}{120} \sum_{d=0}^{119} C_{t-d}, \qquad \mu_t = \begin{cases} 0.50, & \text{ถ้า } \text{Close}_t > 1.50 \times \text{SMA}_{120\text{d},t} \\ 1.00, & \text{กรณีอื่นๆ} \end{cases}
   $$

   เมื่องบประมาณกริดถูกคูณด้วย $\mu_t = 0.50$ ในช่วงฟองสบู่ เพดานการถือเหรียญจะลดลงครึ่งหนึ่งเหลือเพียง $22.5\%$ โดยอัตโนมัติ

4. **อัตราส่วนประสิทธิภาพการเคลื่อนที่ของ Kaufman ($\text{ER}_{14\text{d},d}$ — เขียนเพิ่มใหม่ใน `regime.py`):**
   วัดความเป็นเส้นตรงของการเคลื่อนที่ของราคาปิดรายวันในคาบ $n = 14$ วัน:

   $$
   \text{ER}_{14\text{d},d} = \frac{|C_d - C_{d-14}|}{\sum_{j=0}^{13} |C_{d-j} - C_{d-j-1}|} \in [0, 1]
   $$

   * $\text{ER}_{14\text{d}} \to 0$: ตลาดแกว่งขึ้นลงสลับฟันปลาอยู่ที่เดิม (**สภาวะ Sideways เหมาะกับ Grid ที่สุด**)
   * $\text{ER}_{14\text{d}} \to 1$: ราคาวิ่งพุ่งหรือทุบลงทางเดียวติดต่อกัน (**สภาวะ Trending รุนแรง**)

### 2.2 ตารางตรรกะการเปลี่ยนสถานะมหภาค $3$ โหมด (3-State Macro Regime Machine)

ประเมินผลทุกสิ้นวัน (`00:00 UTC`) โดยใช้ระยะกันชน (Hysteresis: เข้าที่ $0.30$ ออกที่ $0.45$) เพื่อป้องกันการสลับโหมดถี่เกินไป:

| สถานะมหภาค | เงื่อนไขทางคณิตศาสตร์เพื่อเข้าสู่สถานะ | คำสั่งควบคุมตารางกริดและคลังเงินสด |
| :--- | :--- | :--- |
| **`1. SIDEWAYS_HARVEST`** *(เปิดเครื่องเก็บเกี่ยว)* | $\left(C_d \ge \text{SMA}_{120\text{d},d} \;\lor\; D_{\text{ATR},1\text{w},d} \ge -0.8\right)$ $\land$ $\left(\text{ER}_{14\text{d},d} \le 0.30\right)$ $\land$ $\left(-2.0 \le D_{\text{ATR},1\text{d},d} \le 0\right)$ | อนุญาตให้เริ่มรอบ `ACTIVE` ใหม่และวางใบสั่งซื้อ-ขายครบทุกขั้นของกริดความหนาแน่นสูง |
| **`2. DEFENSIVE_FREEZE`** *(ระงับการรับมีดเพิ่ม)* | เมื่ออยู่ในโหมด `ACTIVE` แล้ว $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\lor\; \left(D_{\text{ATR},1\text{d},d} < -2.2\right)$ (แต่ยังไม่เข้าเกณฑ์ตลาดหมีเต็มตัว) | **ยกเลิกใบสั่งรอซื้อ (`ARMED_BUY`) ทั้งหมดทันที** คงไว้เฉพาะใบสั่งขายทำกำไร (`LIMIT_SELL`) ตามลำดับ `LIFO` และเตรียมเปิดทางให้พอร์ตลูก `Alpha Futures` |
| **`3. BEAR_CASH_OUT`** *(ถอนทัพเข้าคลังดอกเบี้ย)* | $\left(C_d < 0.92 \times \text{SMA}_{120\text{d},d}\right) \;\land\; \left(D_{\text{ATR},1\text{w},d} < -1.20\right)$ ติดต่อกันครบ $2$ วันทำการ | สั่งปิดล้างรอบที่ราคาเปิดวันถัดไป ($\text{Open}_{t+1}$) นำกองสำรอง $R_{\text{op},t}$ มาหักกลบผลขาดทุน โอนเงินสด $100\%$ กลับไปฝากกินดอกเบี้ยใน `USDT Earn` จนกว่าจะเกิดสัญญาณข้อ 1 ใหม่ |

---

## ขั้นตอนที่ 3: คณิตศาสตร์ตารางกริดความหนาแน่นสูงและระบบปรับเอียง (Inventory Skew)

### 3.1 การวางระดับราคาแบบเรขาคณิตและน้ำหนักพีระมิด (Concentrated Geometric Ladder)

เมื่องบประมาณรอบปัจจุบันคือ $C_{\text{alloc}} = \mu_t \cdot E_{\max} \cdot C_{\text{op,cycle}}$ (ปกติคือ $45\%$ ของทุนทำงาน หรือ $4,500\text{ USDT}$ ต่อพอร์ต $10,000\text{ USDT}$):

1. **ไม้ตั้งต้น (`Initial Base Position`):** ซื้อแบบ Taker ที่ $\text{Open}_{t+1}$ ในสัดส่วน $x_{\text{init}} = 20\%$ ของ $C_{\text{alloc}}$ ($900\text{ USDT}$) แบ่งตั้งขายด้านบนเป็น $3$ ไม้ย่อยเหนือราคาเข้าซื้อ $P_0$
2. **ตารางซื้อรับด้านล่าง (`Concentrated Downside Rungs`):** นำงบที่เหลือ $80\%$ ของ $C_{\text{alloc}}$ ($3,600\text{ USDT}$) แบ่งเป็น **$M = 9$ ขั้น** ครอบคลุมความลึกสูงสุดเพียง $d_{\max} = 0.18$ ($-18\%$ จาก $P_0$):

   $$
   r = (1 - d_{\max})^{1/M} = (0.82)^{1/9} \approx 0.9782 \quad (\text{ห่างขั้นละ } \approx 2.18\%), \qquad P_{\text{buy},m}^{\text{raw}} = P_0 \cdot r^m
   $$

   พร้อมน้ำหนักเม็ดเงินแบบพีระมิดเชิงเส้น ($K = 0.5$, $m \in \{1, \dots, M\}$):

   $$
   w_m = \frac{1 + K \cdot \frac{m - 1}{M - 1}}{\sum_{j=1}^{M} \left(1 + K \cdot \frac{j - 1}{M - 1}\right)}, \qquad u_m = w_m \cdot (0.80 \cdot C_{\text{alloc}})
   $$

   *(ขนาดเงินเฉลี่ยต่อไม้อยู่ที่ $\approx 400\text{ USDT}$ **ใหญ่กว่าไม้ละ $100\text{ USDT}$ ของ `v2.1` ถึง $4$ เท่าตัว**)*

### 3.2 ระยะทำกำไรแปรผันตาม ATR และการปัดเศษตามกฎกระดานเทรด

กำหนดระยะทำกำไรพื้นฐาน ณ เวลาจับคู่ซื้อ ($\delta_{\text{base},t}$) เพื่อให้ชนะค่าธรรมเนียมในโหมดทดสอบ $1.5\times$:

$$
\delta_{\text{base},t} = \max\left(0.022,\; 0.60 \times \frac{\text{ATR}_{1\text{d},t}}{\text{Close}_t}\right)
$$

และปัดเศษราคาซื้อ-ขายและจำนวนเหรียญตามฟิลเตอร์จริงของ Binance (`tickSize`, `stepSize`, `minNotional` ใน `ladder.py`):

$$
P_{\text{buy},m} = \left\lfloor \frac{P_{\text{buy},m}^{\text{raw}}}{\text{tickSize}} \right\rfloor \cdot \text{tickSize}, \qquad Q_m = \left\lfloor \frac{u_m / P_{\text{buy},m}}{\text{stepSize}} \right\rfloor \cdot \text{stepSize}, \qquad P_{\text{buy},m} \cdot Q_m \ge \text{minNotional}
$$

### 3.3 สมการปรับเอียงตามสัดส่วนเหรียญในมือ (Avellaneda-Stoikov Inventory Skew)

กำหนดอัตราส่วนความอิ่มตัวของเหรียญในมือ ณ สิ้นแท่งชั่วโมง $t$:

$$
q_t = \frac{\text{Cost}_{\text{held},t}}{C_{\text{alloc}}} \in [0, 1]
$$

เมื่อ $q_t > 0.50$ ระบบจะปรับพารามิเตอร์สองขาแบบอสมมาตรในโมดูลใหม่ `skew.py`:

1. **ถ่างระยะรับซื้อไม้ถัดไปให้ลึกขึ้น ($\gamma_{\text{buy}} = 0.25$):**

   $$
   P_{\text{buy},m}^{\text{skewed}} = P_{\text{buy},m} \cdot \left(1 - \gamma_{\text{buy}} \cdot \max(0, q_t - 0.50) \cdot \frac{\text{ATR}_{1\text{d},t}}{P_0}\right)
   $$

2. **ลดเป้าขายทำกำไรของไม้ล่างสุดเพื่อเร่งระบายของเป็นเงินสด (ล็อกพื้นขั้นต่ำ $\delta_{\text{floor}} = 0.010$):**

   $$
   \delta_{\text{eff},t}(q_t) = \max\left(\delta_{\text{floor}},\; \delta_{\text{base},t} \cdot \left[1 - 0.80 \cdot \max(0, q_t - 0.50)\right]\right)
   $$

   $$
   P_{\text{sell},\ell}^{\text{skewed}} = \left\lceil \frac{P_{\text{fill},\ell} \cdot \left(1 + \delta_{\text{eff},t}(q_t)\right)}{\text{tickSize}} \right\rceil \cdot \text{tickSize}
   $$

---

## ขั้นตอนที่ 4: คณิตศาสตร์กองทุนสำรองปลดล็อกดอยและดอกเบี้ยคลังเงินสด

### 4.1 สมการปลดล็อกไม้ดอยค้างยอด (`sinkfund.py`)

เมื่อตลาดฟื้นตัวกลับมายืนเหนือค่าเฉลี่ย ($D_{\text{ATR},1\text{d},t} > 0$) แต่ยังมีไม้ต้นทุนสูงค้างอยู่เพียง $1 \le N_{\text{held},t} \le 3$ ไม้ ผลขาดทุนประเมินรวมค่าธรรมเนียม Taker $f_t$ และ Slippage $s$ คือ:

$$
L_{\text{rem},t} = \sum_{\ell \in \text{held}} \text{Cost}_{\ell} - \left(\sum_{\ell \in \text{held}} Q_{\ell}\right) \cdot \text{Close}_t \cdot (1 - f_t - s)
$$

**เงื่อนไขยิงคำสั่งปลดล็อก (`fires`):**

$$
\left(D_{\text{ATR},1\text{d},t} > 0\right) \;\land\; \left(1 \le N_{\text{held},t} \le 3\right) \;\land\; \left(L_{\text{rem},t} > 0\right) \;\land\; \left(R_{\text{op},t} \ge 1.10 \times L_{\text{rem},t}\right)
$$

เมื่อเป็นจริง ระบบจะขายล้างไม้ค้างที่ $\text{Open}_{t+1} \cdot (1 - s)$ คำนวณทุนรอบใหม่ $C_{\text{op,next}} = C_{\text{op,prev}} + R_{\text{op},t} - L_{\text{actual}}$ โดยไม่แตะต้อง `Cash-Flow Wallet`

### 4.2 สมการดอกเบี้ยทบต้นรายชั่วโมงบนเงินสดว่าง (`USDT Flexible Earn`)

ยอดเงินสดว่าง $B_{\text{idle},t}$ ในทุกสถานะ (`WAIT`, `ACTIVE` ส่วนกันชน, และ `BEAR_CASH_OUT` เต็ม $100\%$) จะได้รับดอกเบี้ยรายชั่วโมงที่อัตรา $r_{\text{earn}}$ ต่อปี:

$$
I_t = B_{\text{idle},t} \cdot \frac{r_{\text{earn}}}{8760}
$$

สิ้นเดือนจะรวบรวมดอกเบี้ยสะสมผ่านสมการแบ่งกำไรในข้อ 1.3 ทำให้พอร์ตมีเงินสดไหลเข้าทุกเดือนแม้ในเดือนที่บอทกริดปิดพักเครื่องตลอดตลาดหมี

---

## ขั้นตอนที่ 5: คณิตศาสตร์พอร์ตลูก House-Money Alpha Futures (`alpha_pod.py`)

### 5.1 เงื่อนไขเปิดสถานะตามเทรนด์ (Donchian $20\text{d}$ Breakout + Efficiency Filter)

กำหนด $H_{20\text{d},d-1} = \max_{1 \le j \le 20} \text{High}_{d-j}$ และ $L_{20\text{d},d-1} = \min_{1 \le j \le 20} \text{Low}_{d-j}$ เปิดสถานะเมื่อ $V_{\text{alpha},t} \ge 100\text{ USDT}$ และไม่มีสถานะค้าง:

* **สัญญาณเปิด `LONG Perpetual`:** $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\land\; \left(C_d > H_{20\text{d},d-1}\right) \;\land\; \left(C_d > \text{SMA}_{120\text{d},d}\right)$
* **สัญญาณเปิด `SHORT Perpetual`:** $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\land\; \left(C_d < L_{20\text{d},d-1}\right) \;\land\; \left(\text{Regime}_d = \text{BEAR\_CASH\_OUT}\right)$

### 5.2 การคำนวณขนาดสัญญาตามความผันผวนและเพดาน Leverage

กำหนดงบความเสี่ยงต่อไม้ $r_{\text{risk}} = 0.08$ ($8\%$ ของ $V_{\text{alpha},t}$) ระยะตัดขาดทุนเริ่มต้น $2.0 \times \text{ATR}_{4\text{h},t}$ และเพดาน Isolated Leverage $L_{\max} = 3.0\times$:

$$
Q_{\text{raw}} = \frac{r_{\text{risk}} \cdot V_{\text{alpha},t}}{2.0 \times \text{ATR}_{4\text{h},t}}, \qquad Q_{\text{max\_lev}} = \frac{L_{\max} \cdot V_{\text{alpha},t}}{P_{\text{entry}}}, \qquad Q_{\text{perp}} = \left\lfloor \frac{\min\left(Q_{\text{raw}},\; Q_{\text{max\_lev}}\right)}{\text{stepSize}_{\text{perp}}} \right\rfloor \cdot \text{stepSize}_{\text{perp}}
$$

แม้โดนตัดขาดทุนเต็มระยะจะเสียเพียง $8\%$ ของเงินกำไรสะสมในพอร์ตลูก **ผลกระทบต่อเงินต้นหลัก $C_0$ เท่ากับ $0.00\%$ เสมอ**

### 5.3 จุดเลื่อนล็อกกำไร (Chandelier Trailing Stop) และการเก็บเกี่ยวโบนัส $+3R$

ในแท่ง `4h` ถัดไป จุดตัดขาดทุนจะเลื่อนตามราคาที่ดีที่สุดโดยห้ามถอยหลังกลับ:

$$
P_{\text{trail,long},t} = \max\left(P_{\text{trail,long},t-1},\; P_{\text{peak},t} - 3.0 \times \text{ATR}_{4\text{h},t}\right)
$$

$$
P_{\text{trail,short},t} = \min\left(P_{\text{trail,short},t-1},\; P_{\text{trough},t} + 3.0 \times \text{ATR}_{4\text{h},t}\right)
$$

เมื่อปิดสถานะได้กำไรสุทธิ $\Pi_{\text{alpha,trade}} \ge 3 \cdot r_{\text{risk}} \cdot V_{\text{alpha,entry}}$ ($\ge +3R$) ระบบจะ **โอนล็อกกำไร $50\%$ ส่งเข้ากระเป๋า `Cash-Flow Wallet` ($W_{\text{cf}}$) ทันที** และเก็บอีก $50\%$ ไว้ทบต้นใน $V_{\text{alpha}}$

---

## ขั้นตอนที่ 6: แผนผังการนำโค้ดที่พัฒนาไว้แล้วมาต่อยอดสู่การปฏิบัติจริง

### 6.1 ตารางจับคู่โมดูลโค้ดเดิม ($454$ Tests) สู่การอัปเกรดเป็น v3.0

| โมดูล / ไฟล์ที่มีอยู่แล้วในโปรเจกต์ | สิ่งที่นำมาใช้ต่อได้ทันที $100\%$ | จุดที่ต้องปรับพารามิเตอร์หรือต่อยอดเพิ่ม |
| :--- | :--- | :--- |
| **`harvester/r01` & `cex_grid_math.py`** | $\text{VWAP}_{7\text{d}}$ ถ่วงน้ำหนักมูลค่าซื้อขาย, $\text{ATR}_{1\text{d}}$, $\text{ATR}_{4\text{h}}$, $D_{\text{ATR}}$, และ $\text{SMA}_{120\text{d}}$ Mayer Guard | สร้างไฟล์ `regime.py` เพิ่มฟังก์ชัน `kaufman_er(close_1d, n=14)` และ `MacroRegimeController` ($3$ สถานะ) |
| **`harvester/ladder.py`** | ระบบคำนวณระดับราคาเรขาคณิต, น้ำหนักพีระมิด $K$, และการปัดเศษตาม `exchangeInfo` | เปลี่ยนค่าคอนฟิกจาก $25$ ขั้น ($-60\%$) เป็น **$9$ ขั้น ($-18\%$)** และใช้ระยะขาย $\delta_{\text{base},t}$ ที่อิงกับ $\text{ATR}_{1\text{d}}$ |
| **`harvester/engine.py`** | เครื่องยนต์จับคู่ไม้แบบ `LIFO`, กฎห้ามซื้อขายจบในแท่งเดียวกัน, `held_lots()`, `liquidate_all(fill)` | เพิ่ม Hook เรียกใช้ฟังก์ชันปรับเอียงราคาจาก `skew.py` เมื่อ $q_t > 0.50$ |
| **`harvester/sinkfund.py`** | สมการประเมินขาดทุนไม้ค้าง `l_rem` และเกณฑ์สำรอง $R_{\text{op}} \ge 1.10 \times L_{\text{rem}}$ | ปรับเพดานไม้ที่ปลดล็อกจาก $4 \to 3$ ไม้ และเชื่อมเข้ากับคำสั่งปิดรอบโหมด `BEAR_CASH_OUT` |
| **`harvester/session.py`** | ลูปควบคุมสถานะ `WAIT` $\leftrightarrow$ `ACTIVE`, สมการทบต้นระหว่างรอบ และ `Cash-Flow Wallet` | เพิ่ม `alpha_vault` ใน Ledger พร้อมกฎแบ่งกำไรแบบ Watermark ($70/15/15 \leftrightarrow 40/60/0$) |
| **`tools/barbell_report.py` & `metrics.py`** | ระบบดอกเบี้ย `USDT Earn` รายชั่วโมง, การรวมเส้น Equity รายชั่วโมง และคลาส `Gates` | เพิ่มไฟล์ `alpha_pod.py` และนำโบนัส $+3R$ ที่โอนเข้ากระเป๋ามารวมใน `barbell_report.py` |

### 6.2 ลำดับการทำงานภายใน $1$ แท่งเทียนรายชั่วโมง (Strict Causal Execution Pipeline)

1. **ต้นชั่วโมง (`At Open_t`):** ประมวลผลคำสั่ง Taker ที่สั่งค้างไว้ตั้งแต่สิ้นชั่วโมง $t-1$ (เข้าซื้อไม้ตั้งต้น, ขายปลดล็อก `Sinking Fund`, ขายถอนทัพ `BEAR_CASH_OUT`, หรือเปิด/ปิดสัญญา `alpha_pod`) ที่ราคา $\text{Open}_t \cdot (1 \pm s)$
2. **ระหว่างชั่วโมง (`Intra-bar High_t / Low_t`):** ตรวจจับการจับคู่ `LIMIT_BUY` / `LIMIT_SELL` แบบ `LIFO` (ห้ามซื้อและขายจบในแท่งเดียวกัน) แบ่งกำไรสุทธิผ่านสมการ Watermark Split และคิดดอกเบี้ย `USDT Earn` รายชั่วโมง $I_t$
3. **สิ้นชั่วโมง (`At Close_t`):** อัปเดตตัวชี้วัด และเมื่อถึงแท่งปิดวัน (`23:00 UTC`) ให้อัปเดต `MacroRegimeController` เรียงลำดับตัดสินใจ: `Organic Sell-Out` $\to$ `BEAR_CASH_OUT` $\to$ `Sinking-Fund Unlock` $\to$ ปรับราคา `Inventory Skew` (หรือยกเลิกใบสั่งรอซื้อหากเข้า `DEFENSIVE_FREEZE`) และตรวจสัญญาณ `alpha_pod` สำหรับ $\text{Open}_{t+1}$

### 6.3 แนวทางการนำไปใช้งานจริง $2$ รูปแบบ

* **รูปแบบ ก — ปฏิบัติจริงแบบกึ่งอัตโนมัติทันที (ไม่ต้องเขียนโค้ดใหม่):** แยก $3$ บัญชีย่อยบน Binance ได้แก่ **Main Account (`USDT Simple Earn`)**, **Sub-Account 1 (`Spot Grid` ล้วน)** และ **Sub-Account 2 (`Isolated 2x–3x Futures` รับเฉพาะส่วนแบ่งกำไร $15\%$)** เช็กกราฟรายวัน `SMA(120)` คู่กับ `ER(14)` สัปดาห์ละ $1\text{--}2$ ครั้งเพื่อสลับโหมดเปิดกริดกรอบแคบกับโหมดพักเงินรับดอกเบี้ย
* **รูปแบบ ข — พัฒนาโค้ดอัตโนมัติเพื่อสอบตัดสินครั้งเดียวจบ (Clean One-Shot Hold-Out Verification):** ล็อกค่าคงที่ตามสมการข้างต้นแบบ **ห้ามจูนพารามิเตอร์ซ้ำ (Zero Parameter Sweep)** แล้วรันทดสอบตัดสินนัดเดียวจบบนชุดข้อมูล Hold-Out ที่ยังบริสุทธิ์ $100\%$ (`2017-08` ถึง `2021-10`, `2025-12-22` ถึง `2026-12-22`, และเหรียญกลุ่ม Tier B ทั้ง $8$ เหรียญ)

---

## ขั้นตอนที่ 7: เกณฑ์ตรวจรับมาตรฐานกระแสเงินสด (Unified Acceptance Gates)

1. **ความเสี่ยงพอร์ตหลัก ($\text{Core Total Equity MDD}$):** $\le 20.0\%$
2. **ความมั่นคงของฐานเงินต้น ($\text{Operating Principal Integrity}$):** ระหว่างทางต้อง $\ge 0.80$ ทุกจุดเวลา และเมื่อจบรอบการทดสอบต้อง $\ge 1.00$ (หลังหักเงินสดที่โอนเข้า `Cash-Flow Wallet` ออกไปแล้ว)
3. **อัตราผลตอบแทนกระแสเงินสดถอนใช้จริง ($\text{Realized Cash-Flow Wallet Yield}$):** $\ge 8.0\%$ ต่อปีบนเงินต้นรวม $C_0$
4. **ความสม่ำเสมอของกระแสเงินสด ($\text{Positive Inflow Months}$):** $\ge 90\%$ ของจำนวนเดือนทั้งหมดต้องมียอดเงินไหลเข้าสุทธิใน `Cash-Flow Wallet` เป็นบวก
5. **ความทนทานต่อต้นทุนเสียดทาน ($1.5\times \text{Fee & Slippage Stress}$):** เมื่อเพิ่มค่าธรรมเนียมและ Slippage ขึ้น $1.5$ เท่า ผลตอบแทนเงินสดต้องยัง $\ge 6.5\%$ ต่อปี และ $\text{MDD} \le 22.0\%$

---

## Sources / แหล่งอ้างอิง

* [Reducing Excessive Loss Risk with Grid Trading and Target Based Position Closure via Trading Bots | Maejo Information Technology and Innovation Journal (MITIJ)](https://ojs.mju.ac.th/ojs-system/en/article/view/381)
* [Delta Neutral คืออะไร: ตัวอย่างและวิธีปรับสมดุลในคริปโต | Bitsgap](https://bitsgap.com/th/akhademi/konlayut-kan-trade/delta-neutral)
* [กลยุทธ์กริดเทรดดิ้ง หลักการทำงาน และคู่มือการตั้งค่า - INFINOX](https://infinox.com/global/th/what-is-grid-trading-strategy)
* [กลยุทธ์ Grid Trading: ตั้งช่วงราคา จำนวนกริด และ Stop Loss - Bitsgap](https://bitsgap.com/th/blog/konlayut-grid-trading-chuang-rakha-stop-loss)