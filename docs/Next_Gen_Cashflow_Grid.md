*Note: the links and images in this document may point to external sources. Please review them before opening.*

# Next-Generation Cash-Flow Grid Trading Manual: Regime-Adaptive Concentrated LIFO & House-Money Alpha System (v3.0)

# คู่มือคณิตศาสตร์และการนำไปปฏิบัติ: ระบบ Grid Trading สร้างกระแสเงินสดยุคถัดไป (v3.0)

* **Part I:** Step-by-Step Mathematical & Engineering Implementation Manual (English — Updated post-`5f7bbed` review)
* **Part II:** คู่มือการคำนวณทางคณิตศาสตร์และแผนผังการนำไปปฏิบัติจริงแบบเป็นขั้นตอน (ภาษาไทย — อัปเดตปิดจุดเปิดจากคอมมิต `5f7bbed`)

---

# PART I: Mathematical & Engineering Implementation Manual (English)

This document synthesizes empirical findings from five completed backtest studies (`Pyramid v1 Hedged`, `Pyramid v1 Spot-Only`, `Harvester v2.0`, `Harvester v2.1`, and `Barbell Continuous B2`) into a self-contained mathematical and engineering specification, building directly upon the $454$ passing unit tests in our existing repository.

---

## Executive Baseline: Empirical Findings from the $5$ Prior Studies

In quantitative finance, a standard spot grid is payoff-equivalent to a ladder of **stacked cash-secured short put options**, exhibiting inherent negative convexity. Empirical verification across `2021–2025` established four structural facts:

1. **Boundary Short Hedges Destroy Expectancy (`Pyramid v1 Hedged`):** Opening a perpetual short at the lower grid boundary suffered severe stop-whipsaw and funding bleed around mean-reverting lows, turning `ETH` ($-0.6\%$) and `BNB` ($-3.9\%$) net negative.
2. **Ultra-Deep Passive Grids Dilute Active Capital (`Harvester v2.1`):** Spreading $22\text{--}25$ rungs down to $-60\% / -70\%$ alongside the sub-floor `Recycler` and `Sinking Fund` capped $\text{MDD}$ at $9.1\%\text{--}17.9\%$ and achieved $95\%\text{--}100\%$ positive inflow months, but diluted rung sizes to $\sim 100\text{ USDT}$, capping pure trading cash yield at $2.9\%\text{--}3.7\%$ per year ($5.1\%\text{--}5.6\%$ with `USDT Earn`).
3. **Unfiltered Continuous Operation Suffers Bear-Market Paralysis (`Barbell B2`):** Running `Pyramid Spot-Only` continuously over $4$ years without a macro kill-switch (verified clean with $100$-day warm-up from `2021-08-14`) trapped capital from early `2022` onward, executing only $71$ sales in $4$ years ($\text{Cash Yield } 0.18\%$, $\text{MDD } 60.5\%$). Conversely, Walk-Forward `Variant C` achieved $+138.5\%$ on `BTC` ($\text{MDD } 24.2\%$) specifically because its non-positive train rule forced $100\%$ $\text{USDT}$ cash preservation during sustained bear regimes.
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

**Analytical Worst-Case MDD Bound vs. Hard Gate:**
Because geometric ladder purchases down to $-d_{\max} = -18\%$ always yield an average entry price below initial price $P_0$, if the macro kill-switch liquidates inventory at an average position loss of $\ell_{\text{exit}} = 25\%$, expected portfolio drawdown at bear exit is:

$$
\text{MDD}_{\text{expected\_exit}} \le E_{\max} \cdot \ell_{\text{exit}} = 0.45 \cdot 0.25 = 11.25\%
$$

Under an instantaneous $-55\%$ flash crash prior to liquidation, mark-to-market portfolio loss is bounded by $0.45 \cdot 0.55 = 24.75\% \le 25.0\%$. Accordingly, the **Hard Core MDD Gate is set at $\le 25.0\%$** (matching the flash-crash bound), while $\le 20.0\%$ serves as an informational operational target.

### 1.2 $4$-Vault Conservation Ledger

At every hourly bar $t$, cash and coin conservation must hold within $10^{-9}$ precision across four segregated vaults:

1. $C_{\text{op},t}$ **(Operating Cash & Earn Buffer):** Unallocated cash and unexecuted buy reserves accruing hourly `USDT Earn` interest.
2. $R_{\text{op},t}$ **(Sinking-Fund Reserve):** Internal reserve retained to amortize top-rung unlocks and bear-regime exit deficits.
3. $W_{\text{cf},t}$ **(Segregated Cash-Flow Wallet):** Distributable cash-flow vault (**strictly one-way**: $\Delta W_{\text{cf},t} \ge 0$ always; never tapped for margin or losses).
4. $V_{\text{alpha},t}$ **(House-Money Alpha Vault):** Isolated futures sub-account funded exclusively from realized profit splits ($V_{\text{alpha},0} = 0$).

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

## Step 2: Structural Market Indicators & Complete $3$-State Macro Regime Machine

All daily regime signals are evaluated strictly at the **close of the `23:00 UTC` hourly bar** (completing UTC day $d$) and execute at the **`00:00 UTC` open** of day $d+1$ to guarantee zero look-ahead bias.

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
\text{SMA}_{120\text{d},t} = \frac{1}{120} \sum_{d=0}^{119} C_{t-d}, \qquad \mu_t = \begin{cases} 0.50, & \text{if } \text{Close}_t > 1.50 \cdot \text{SMA}_{120\text{d},t} \\ 1.00, & \text{otherwise} \end{cases}
$$

4. **Kaufman Efficiency Ratio ($\text{ER}_{14\text{d},d}$ — new module `regime.py`):**
   Measures directional trend efficiency over $n = 14$ daily closes:

$$
\text{ER}_{14\text{d},d} = \frac{|C_d - C_{d-14}|}{\sum_{j=0}^{13} |C_{d-j} - C_{d-j-1}|} \in [0, 1]
$$

### 2.2 Complete $3$-State Transition & Hysteresis Matrix (Evaluated at `23:00 UTC` Close, Acted at `00:00 UTC` Open)

To eliminate ambiguity inside the neutral band $0.30 < \text{ER}_{14\text{d},d} \le 0.45$ and specify exact exit paths out of `DEFENSIVE_FREEZE`, transitions follow strict priority (`BEAR_CASH_OUT` $>$ `DEFENSIVE_FREEZE` $>$ `SIDEWAYS_HARVEST`):

| Current State | Transition Target | Exact Mathematical Trigger at `23:00 UTC` Close | Action at `00:00 UTC` Open |
| :--- | :--- | :--- | :--- |
| **Any State** | **`3. BEAR_CASH_OUT`** | $\left(C_d < 0.92 \cdot \text{SMA}_{120\text{d},d}\right) \;\land\; \left(D_{\text{ATR},1\text{w},d} < -1.20\right)$ for $2$ consecutive daily closes | Liquidate all held spot lots, offset deficit via $R_{\text{op},t}$, return cycle to `WAIT`, park $100\%$ cash in `USDT Earn`. |
| **`3. BEAR_CASH_OUT` (or `WAIT`)** | **`1. SIDEWAYS_HARVEST`** | $\left(C_d \ge \text{SMA}_{120\text{d},d} \;\lor\; D_{\text{ATR},1\text{w},d} \ge -0.80\right) \;\land\; \left(\text{ER}_{14\text{d},d} \le 0.30\right) \;\land\; \left(-2.0 \le D_{\text{ATR},1\text{d},d} \le 0\right)$ | Enter new `ACTIVE` cycle at `00:00 UTC` open and quote full $9$-rung ladder. *(If $0.30 < \text{ER}_{14\text{d},d} \le 0.45$ while in `WAIT`, remain in `WAIT`.)* |
| **`1. SIDEWAYS_HARVEST` (`ACTIVE`)** | **`2. DEFENSIVE_FREEZE`** | $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\lor\; \left(D_{\text{ATR},1\text{d},d} < -2.20\right)$ (and `BEAR_CASH_OUT` is false) | Cancel all `ARMED_BUY` orders; keep `LIFO` `LIMIT_SELL` orders active. *(If $0.30 < \text{ER}_{14\text{d},d} \le 0.45$ while already `ACTIVE`, **Hysteresis Hold**: stay in `SIDEWAYS_HARVEST` and keep quoting.)* |
| **`2. DEFENSIVE_FREEZE` (`ACTIVE`)** | **`1. SIDEWAYS_HARVEST`** | $\left(\text{ER}_{14\text{d},d} \le 0.35\right) \;\land\; \left(D_{\text{ATR},1\text{d},d} \ge -1.80\right)$ (and `BEAR_CASH_OUT` is false) | Unfreeze cycle and re-arm unfilled downside `LIMIT_BUY` rungs. *(If all held lots sell out organically during freeze, cycle returns to `WAIT` automatically.)* |

---

## Step 3: Concentrated Geometric Grid & Avellaneda-Stoikov Inventory Skew

### 3.1 Concentrated Geometric Ladder Construction

For cycle allocation $C_{\text{alloc}} = \mu_t \cdot E_{\max} \cdot C_{\text{op,cycle}}$ ($4,500\text{ USDT}$ per $10,000\text{ USDT}$ unit when $\mu_t = 1$):

1. **Initial Base Position:** Buy $x_{\text{init}} = 20\%$ of $C_{\text{alloc}}$ ($900\text{ USDT}$) as a Taker order at $\text{Open}_{t+1}$, scaled into $3$ static upside sell lots above $P_0$.
2. **Concentrated Downside Rungs:** Deploy the remaining $80\%$ of $C_{\text{alloc}}$ ($3,600\text{ USDT}$) across $M = 9$ **geometric rungs** spanning $d_{\max} = 0.18$ ($-18\%$ below $P_0$):

$$
r = (1 - d_{\max})^{1/M} = (0.82)^{1/9} \approx 0.9782 \quad (\approx 2.18\% \text{ spacing}), \qquad P_{\text{buy},m}^{\text{raw}} = P_0 \cdot r^m
$$

With linear pyramid slope $K = 0.5$ ($m \in \{1, \dots, M\}$):

$$
w_m = \frac{1 + K \cdot \frac{m - 1}{M - 1}}{\sum_{j=1}^{M} \left(1 + K \cdot \frac{j - 1}{M - 1}\right)}, \qquad u_m = w_m \cdot (0.80 \cdot C_{\text{alloc}})
$$

*(Mean order size is $\approx 400\text{ USDT}$ per rung — $4\times$ higher capital density than `v2.1`'s $100\text{ USDT}$ rungs.)*

### 3.2 ATR-Normalized Profit Step & Exchange Filter Rounding

$$
\delta_{\text{base},t} = \max\left(0.022,\; 0.60 \cdot \frac{\text{ATR}_{1\text{d},t}}{\text{Close}_t}\right)
$$

$$
P_{\text{buy},m} = \left\lfloor \frac{P_{\text{buy},m}^{\text{raw}}}{\text{tickSize}} \right\rfloor \cdot \text{tickSize}, \qquad Q_m = \left\lfloor \frac{u_m / P_{\text{buy},m}}{\text{stepSize}} \right\rfloor \cdot \text{stepSize}, \qquad P_{\text{buy},m} \cdot Q_m \ge \text{minNotional}
$$

### 3.3 Asymmetric Inventory Skew (`skew.py`)

Define real-time inventory saturation at bar close $t$:

$$
q_t = \frac{\text{Cost}_{\text{held},t}}{C_{\text{alloc}}} \in [0, 1]
$$

Whenever $q_t > 0.50$, quotes skew asymmetrically:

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

$$
L_{\text{rem},t} = \sum_{\ell \in \text{held}} \text{Cost}_{\ell} - \left(\sum_{\ell \in \text{held}} Q_{\ell}\right) \cdot \text{Close}_t \cdot (1 - f_t - s)
$$

**Unlock Trigger Condition:**

$$
\left(D_{\text{ATR},1\text{d},t} > 0\right) \;\land\; \left(1 \le N_{\text{held},t} \le 3\right) \;\land\; \left(L_{\text{rem},t} > 0\right) \;\land\; \left(R_{\text{op},t} \ge 1.10 \cdot L_{\text{rem},t}\right)
$$

Upon firing, all remaining lots close at $\text{Open}_{t+1} \cdot (1 - s)$, next-cycle capital updates as $C_{\text{op,next}} = C_{\text{op,prev}} + R_{\text{op},t} - L_{\text{actual}}$, and $W_{\text{cf},t}$ remains untouched.

### 4.2 Hourly Idle Cash Yield Accrual (`USDT Earn`)

$$
I_t = B_{\text{idle},t} \cdot \frac{r_{\text{earn}}}{8760}
$$

Monthly accrued interest flows through the Watermark Split (Step 1.3).

---

## Step 5: House-Money Alpha Futures Pod (`alpha_pod.py`)

### 5.1 Donchian $20$-Day Breakout Signals (Evaluated at `23:00 UTC` Close)

Let $H_{20\text{d},d-1} = \max_{1 \le j \le 20} \text{High}_{d-j}$ and $L_{20\text{d},d-1} = \min_{1 \le j \le 20} \text{Low}_{d-j}$. Entry is permitted when $V_{\text{alpha},t} \ge 100\text{ USDT}$ with zero open futures exposure:

* **Long Breakout Signal:** $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\land\; \left(C_d > H_{20\text{d},d-1}\right) \;\land\; \left(C_d > \text{SMA}_{120\text{d},d}\right)$
* **Short Breakdown Signal:** $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\land\; \left(C_d < L_{20\text{d},d-1}\right) \;\land\; \left(\text{Regime}_d = \text{BEAR\_CASH\_OUT}\right)$

### 5.2 Volatility-Normalized Position Sizing & Isolated Leverage Cap

Risking $r_{\text{risk}} = 0.08$ ($8\%$ of $V_{\text{alpha},t}$) with initial stop distance $2.0 \cdot \text{ATR}_{4\text{h},t}$ and hard isolated leverage cap $L_{\max} = 3.0$:

$$
Q_{\text{raw}} = \frac{r_{\text{risk}} \cdot V_{\text{alpha},t}}{2.0 \cdot \text{ATR}_{4\text{h},t}}, \qquad Q_{\text{max\_lev}} = \frac{L_{\max} \cdot V_{\text{alpha},t}}{P_{\text{entry}}}, \qquad Q_{\text{perp}} = \left\lfloor \frac{\min\left(Q_{\text{raw}},\; Q_{\text{max\_lev}}\right)}{\text{stepSize}_{\text{perp}}} \right\rfloor \cdot \text{stepSize}_{\text{perp}}
$$

### 5.3 Chandelier Trailing Stop & $+3R$ Bonus Sweep

$$
P_{\text{trail,long},t} = \max\left(P_{\text{trail,long},t-1},\; P_{\text{peak},t} - 3.0 \cdot \text{ATR}_{4\text{h},t}\right)
$$

$$
P_{\text{trail,short},t} = \min\left(P_{\text{trail,short},t-1},\; P_{\text{trough},t} + 3.0 \cdot \text{ATR}_{4\text{h},t}\right)
$$

Whenever a closed trade achieves net profit $\Pi_{\text{alpha,trade}} \ge 3 \cdot r_{\text{risk}} \cdot V_{\text{alpha,entry}}$ ($\ge +3R$), $50\%$ of realized profit is swept immediately into $W_{\text{cf}}$, while $50\%$ compounds inside $V_{\text{alpha}}$.

---

## Step 6: Codebase Continuation Architecture & Execution Pipeline

### 6.1 Mapping Existing Modules ($454$ Passing Tests) to v3.0 Upgrades

| Existing Repository Module | $100\%$ Reusable Functionality | Required v3.0 Parameter / Module Extension |
| :--- | :--- | :--- |
| **`harvester/r01` & `cex_grid_math.py`** | Quote-weighted $\text{VWAP}_{7\text{d}}$, $\text{ATR}_{1\text{d}}$, $\text{ATR}_{4\text{h}}$, $D_{\text{ATR}}$, and $\text{SMA}_{120\text{d}}$ Mayer Guard | Add `regime.py` implementing `kaufman_er(close_1d, n=14)` and `MacroRegimeController` with full hysteresis matrix. |
| **`harvester/ladder.py`** | Geometric rung math, linear pyramid slope $K$, and Binance `exchangeInfo` rounding | Set $M = 9$ rungs ($d_{\max} = 0.18$) and pass dynamic $\delta_{\text{base},t}$ from $\text{ATR}_{1\text{d}}$. |
| **`harvester/engine.py`** | `LIFO` lot state machine, no-same-bar round-trip guard, `held_lots()`, `liquidate_all(fill)` | Hook `skew.py` quote adjustments when $q_t > 0.50$. |
| **`harvester/sinkfund.py`** | `l_rem` valuation and $1.10\times$ reserve coverage check | Adjust lot cap from $4$ to $3$ lots and connect `BEAR_CASH_OUT` exit path. |
| **`harvester/session.py`** | `WAIT` $\leftrightarrow$ `ACTIVE` loop, inter-cycle compounding, segregated `Cash-Flow Wallet` | Add `alpha_vault` accounting, Watermark Split ($70/15/15 \leftrightarrow 40/60/0$), and `23:00 UTC` regime hook. |
| **`tools/barbell_report.py` & `metrics.py`** | Hourly `USDT Earn` accrual, stitched equity aggregation, and `Gates` evaluator | Add `alpha_pod.py` Donchian simulator and aggregate $+3R$ bonus sweeps into $W_{\text{cf}}$. |

### 6.2 Strict Intra-Bar Causal Execution Pipeline (`on_bar(bar_t)`)

1. **At $\text{Open}_t$ (`00:00 UTC` for daily regime actions):** Execute pending Taker actions queued at $\text{Close}_{t-1}$ (initial cycle entry, `Sinking-Fund` unlock, `BEAR_CASH_OUT` liquidation, or `alpha_pod` entry/stop) at $\text{Open}_t \cdot (1 \pm s)$.
2. **Intra-bar ($\text{High}_t / \text{Low}_t$):** Fill `LIFO` `LIMIT_BUY` / `LIMIT_SELL` orders (no same-bar round-trip), apply Watermark Split to net profits, and accrue hourly `USDT Earn` interest $I_t$.
3. **At $\text{Close}_t$:** Update indicators; at the **`23:00 UTC` bar close** evaluate `MacroRegimeController` and `alpha_pod` Donchian signals to queue actions for the `00:00 UTC` open.

---

## Step 7: Unified Cash-Flow Acceptance Gates (Aligned with Analytical Bounds)

1. **Core Total Equity MDD (Hard Gate):** $\le 25.0\%$ *(matching the $24.75\%$ flash-crash analytical bound; $\le 20.0\%$ informational target)*
2. **Operating Principal Integrity:** $\ge 0.80$ at every hourly bar throughout the run, and $\ge 1.00$ at run completion (net of all `Cash-Flow Wallet` withdrawals)
3. **Realized Cash-Flow Wallet Yield:** $\ge 6.5\%$ annualized on initial capital $C_0$ *(requiring $+1.0\text{--}1.5\text{ pp}$ over the $5.1\%\text{--}5.6\%$ `v2.1 + Earn` baseline via $4\times$ concentrated rungs and $+3R$ alpha sweeps; $\ge 8.0\%$ stretch target)*
4. **Monthly Cash-Flow Consistency:** $\ge 90\%$ of calendar months record positive net `Cash-Flow Wallet` inflows
5. **$1.5\times$ Fee & Slippage Stress:** Under $1.5\times$ trading costs, Cash-Flow Wallet Yield remains $\ge 5.0\%$ annualized with $\text{MDD} \le 25.0\%$

---

---

# PART II: คู่มือคณิตศาสตร์และการนำไปปฏิบัติ (ฉบับภาษาไทย — อัปเดตสมบูรณ์)

เอกสารส่วนนี้รวบรวมบทเรียนเชิงประจักษ์จากการทดลองทั้ง $5$ การศึกษาของโครงการ มาจัดทำเป็นคู่มือการคำนวณทางคณิตศาสตร์และการนำไปปฏิบัติจริงแบบเป็นขั้นตอน โดยอัปเดตปิดจุดเปิดทางคณิตศาสตร์ทั้ง $3$ ข้อจากการตรวจทานในคอมมิต `5f7bbed` เรียบร้อยแล้ว

---

## ขั้นตอนที่ 1: การแบ่งสัดส่วนเงินทุน สมการบัญชี $4$ กระเป๋า และเพดานความเสี่ยง

### 1.1 การแบ่งส่วนเงินต้นหลัก ($C_0$) และความสอดคล้องของเกณฑ์ MDD

$$
C_0 = B_{\text{safe}} + C_{\text{grid,max}} = 0.55 \cdot C_0 + 0.45 \cdot C_0
$$

* **กันชนนิรภัยถาวร ($B_{\text{safe}} = 0.55 \cdot C_0$):** ฝากใน `USDT Flexible Earn` ตลอดเวลา
* **เพดานงบประมาณซื้อเหรียญสูงสุด ($C_{\text{grid,max}} = 0.45 \cdot C_0$):** ดึงมาวางกริดเฉพาะเมื่อสภาวะตลาดเข้าโหมดไซด์เวย์
* **ความสอดคล้องของเพดานความเสี่ยงและเกณฑ์ตัดสิน:** ในการตัดจบขาลงปกติที่ขาดทุนเฉลี่ย $\ell_{\text{exit}} = 25\%$ พอร์ตรวมจะยุบเพียง $0.45 \cdot 0.25 = 11.25\%$ และในกรณีเกิด Flash Crash ร่วงรุนแรง $-55\%$ ทันที พอร์ตรวมจะขาดทุนไม่เกิน $0.45 \cdot 0.55 = 24.75\% \le 25.0\%$ ดังนั้นจึงกำหนด **เกณฑ์ตัดสินหลัก (Hard MDD Gate) ที่ $\le 25.0\%$** ให้ตรงกับขอบเขตทางคณิตศาสตร์เป๊ะ (โดยใช้ $\le 20.0\%$ เป็นเป้าหมายเชิงปฏิบัติการ)

### 1.2 บัญชีแยก $4$ กระเป๋าและกฎแบ่งกำไรคุ้มครองเงินต้น (Watermark Split)

$$
\text{Equity}_{\text{core},t} = C_{\text{op},t} + R_{\text{op},t} + W_{\text{cf},t} + Q_{\text{held},t} \cdot \text{Close}_t, \qquad I_{\text{op},t} = \frac{C_{\text{op},t} + R_{\text{op},t} + Q_{\text{held},t} \cdot \text{Close}_t}{C_0}
$$

* เมื่อ $I_{\text{op},t} \ge 1.00$: แบ่งกำไรสุทธิ $70\%$ เข้า $W_{\text{cf}}$, $15\%$ เข้า $R_{\text{op}}$, และ $15\%$ เข้าพอร์ตลูก $V_{\text{alpha}}$
* เมื่อ $I_{\text{op},t} < 1.00$: สลับเป็นโหมดฟื้นฟูเงินต้น แบ่งกำไรสุทธิ $40\%$ เข้า $W_{\text{cf}}$, $60\%$ เข้า $R_{\text{op}}$, และ $0\%$ เข้า $V_{\text{alpha}}$ จนกว่าเงินต้นทำงานจะกลับมายืนเหนือ $C_0$

---

## ขั้นตอนที่ 2: สวิตช์มหภาค $3$ สถานะฉบับสมบูรณ์ (ประเมินที่ราคาปิด `23:00 UTC` สั่งงานที่ราคาเปิด `00:00 UTC`)

คำนวณตัวชี้วัดรายวัน ณ **ราคาปิดของแท่งชั่วโมง `23:00 UTC`** (สิ้นวัน $d$) และส่งคำสั่งซื้อขายที่ **ราคาเปิดของแท่ง `00:00 UTC`** (ต้นวัน $d+1$) พร้อมกำหนดกฎช่วงรอยต่อ (Hysteresis) และการออกจากโหมดแช่แข็งอย่างครบถ้วน:

$$
\text{ER}_{14\text{d},d} = \frac{|C_d - C_{d-14}|}{\sum_{j=0}^{13} |C_{d-j} - C_{d-j-1}|} \in [0, 1]
$$

| สถานะปัจจุบัน | สถานะปลายทาง | เงื่อนไขทางคณิตศาสตร์ ณ ราคาปิดแท่ง `23:00 UTC` | การกระทำ ณ ราคาเปิดแท่ง `00:00 UTC` |
| :--- | :--- | :--- | :--- |
| **ทุกสถานะ** | **`3. BEAR_CASH_OUT`** | $\left(C_d < 0.92 \cdot \text{SMA}_{120\text{d},d}\right) \;\land\; \left(D_{\text{ATR},1\text{w},d} < -1.20\right)$ ติดต่อกันครบ $2$ วัน | ขายล้างเหรียญที่ถือทั้งหมด หักกลบขาดทุนด้วย $R_{\text{op},t}$ กลับสู่ `WAIT` และนำเงินสด $100\%$ ฝาก `USDT Earn` |
| **`3. BEAR_CASH_OUT` (หรือ `WAIT`)** | **`1. SIDEWAYS_HARVEST`** | $\left(C_d \ge \text{SMA}_{120\text{d},d} \;\lor\; D_{\text{ATR},1\text{w},d} \ge -0.80\right) \;\land\; \left(\text{ER}_{14\text{d},d} \le 0.30\right) \;\land\; \left(-2.0 \le D_{\text{ATR},1\text{d},d} \le 0\right)$ | เปิดรอบ `ACTIVE` ใหม่และวางตารางกริด $9$ ขั้น *(หากอยู่ใน `WAIT` แล้ว $0.30 < \text{ER}_{14\text{d},d} \le 0.45$ ให้คงสถานะ `WAIT` ต่อไป)* |
| **`1. SIDEWAYS_HARVEST` (`ACTIVE`)** | **`2. DEFENSIVE_FREEZE`** | $\left(\text{ER}_{14\text{d},d} > 0.45\right) \;\lor\; \left(D_{\text{ATR},1\text{d},d} < -2.20\right)$ (และยังไม่เข้า `BEAR_CASH_OUT`) | ยกเลิกใบสั่งรอซื้อ `ARMED_BUY` ทั้งหมด คงเฉพาะใบสั่งขาย `LIFO` *(หาก `ACTIVE` อยู่แล้วและ $0.30 < \text{ER}_{14\text{d},d} \le 0.45$ ให้ **คงโหมด `SIDEWAYS_HARVEST`** เทรดต่อตามปกติ)* |
| **`2. DEFENSIVE_FREEZE` (`ACTIVE`)** | **`1. SIDEWAYS_HARVEST`** | $\left(\text{ER}_{14\text{d},d} \le 0.35\right) \;\land\; \left(D_{\text{ATR},1\text{d},d} \ge -1.80\right)$ (และยังไม่เข้า `BEAR_CASH_OUT`) | **ปลดล็อกโหมดแช่แข็ง** และนำใบสั่งรอซื้อ `LIMIT_BUY` ที่ยังไม่จับคู่กลับมาวางใหม่ *(หรือหากขายไม้ค้างหมดเองระหว่างแช่แข็ง จะจบรอบกลับสู่ `WAIT` อัตโนมัติ)* |

---

## ขั้นตอนที่ 3–6: กริดความหนาแน่นสูง, Inventory Skew, Sinking Fund และพอร์ตลูก Alpha

* **ตารางกริด $9$ ขั้น ($d_{\max} = 0.18$):** ไม้ตั้งต้น $x_{\text{init}} = 20\%$ ($3$ ไม้ขายด้านบน) และกริดรับด้านล่าง $M = 9$ ขั้น ($r = (0.82)^{1/9} \approx 0.9782$, $K = 0.5$, ไม้ละ $\approx 400\text{ USDT}$) พร้อมระยะทำกำไร $\delta_{\text{base},t} = \max\left(0.022,\; 0.60 \cdot \text{ATR}_{1\text{d},t} / \text{Close}_t\right)$
* **Inventory Skew (`skew.py`):** เมื่อ $q_t = \text{Cost}_{\text{held},t} / C_{\text{alloc}} > 0.50$ ถ่างไม้ซื้อด้วย $\gamma_{\text{buy}} = 0.25$ และบีบเป้าขายลงโดยล็อกพื้นกำไรขั้นต่ำที่ $\delta_{\text{floor}} = 0.010$
* **Sinking Fund & Earn (`sinkfund.py`):** ปลดล็อกเมื่อค้าง $1\text{--}3$ ไม้, $D_{\text{ATR},1\text{d},t} > 0$, และ $R_{\text{op},t} \ge 1.10 \cdot L_{\text{rem},t}$ คู่กับการคิดดอกเบี้ยรายชั่วโมง $I_t = B_{\text{idle},t} \cdot r_{\text{earn}} / 8760$
* **House-Money Alpha (`alpha_pod.py`):** เทรดด้วยกำไรสะสมใน $V_{\text{alpha},t}$ เท่านั้น เปิดสถานะเมื่อเบรกกรอบ Donchian $20$ วันร่วมกับ $\text{ER}_{14\text{d},d} > 0.45$ เสี่ยงไม้ละ $8\%$ ของ $V_{\text{alpha},t}$ (เพดาน Isolated $3\times$), เลื่อน `Chandelier Stop` ที่ $3.0 \cdot \text{ATR}_{4\text{h},t}$ และเมื่อกำไรปิดไม้ $\ge +3R$ โอนล็อก $50\%$ เข้า `Cash-Flow Wallet` ทันที

---

## ขั้นตอนที่ 7: เกณฑ์ตรวจรับมาตรฐานกระแสเงินสด (ปรับสมดุลตามหลักฐานจริง)

1. **ความเสี่ยงพอร์ตหลัก ($\text{Core Total Equity MDD}$):** $\le 25.0\%$ *(สอดคล้องกับขอบเขต Flash Crash $24.75\%$ โดยใช้ $\le 20.0\%$ เป็นเป้าหมายรอง)*
2. **ความมั่นคงของฐานเงินต้น ($\text{Operating Principal Integrity}$):** ระหว่างทาง $\ge 0.80$ ทุกจุดเวลา และเมื่อจบรอบ $\ge 1.00$
3. **อัตราผลตอบแทนกระแสเงินสดถอนใช้จริง ($\text{Realized Cash-Flow Wallet Yield}$):** $\ge 6.5\%$ ต่อปี *(ต้องการส่วนเพิ่มเพียง $+1.0\%\text{--}1.5\%$ เหนือฐาน `v2.1 + Earn` ที่ทำได้ $5.1\%\text{--}5.6\%$ อยู่แล้ว โดยมี $\ge 8.0\%$ เป็นเป้าหมายท้าทาย)*
4. **ความสม่ำเสมอรายเดือน ($\text{Positive Inflow Months}$):** $\ge 90\%$ ของจำนวนเดือนทั้งหมดมีเงินไหลเข้าสุทธิเป็นบวก
5. **ความทนทานต่อต้นทุนเสียดทาน ($1.5\times \text{Stress}$):** ผลตอบแทนเงินสด $\ge 5.0\%$ ต่อปี และ $\text{MDD} \le 25.0\%$

---

## Sources / แหล่งอ้างอิง

* [Reducing Excessive Loss Risk with Grid Trading and Target Based Position Closure via Trading Bots | Maejo Information Technology and Innovation Journal (MITIJ)](https://ojs.mju.ac.th/ojs-system/en/article/view/381)
* [Delta Neutral คืออะไร: ตัวอย่างและวิธีปรับสมดุลในคริปโต | Bitsgap](https://bitsgap.com/th/akhademi/konlayut-kan-trade/delta-neutral)
* [กลยุทธ์กริดเทรดดิ้ง หลักการทำงาน และคู่มือการตั้งค่า - INFINOX](https://infinox.com/global/th/what-is-grid-trading-strategy)
* [กลยุทธ์ Grid Trading: ตั้งช่วงราคา จำนวนกริด และ Stop Loss - Bitsgap](https://bitsgap.com/th/blog/konlayut-grid-trading-chuang-rakha-stop-loss)
