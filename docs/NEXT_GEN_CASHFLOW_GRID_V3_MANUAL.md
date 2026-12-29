# Next-Generation Cash-Flow Grid v3.0: Regime-Adaptive Concentrated LIFO & House-Money Alpha System

Mathematical and implementation specification (7 steps).

> **Status (2026-12-28): R1–R4 built (regime machine, concentrated ladder, skew, cycle, 4-vault ledger, Earn, session, gates, house-money alpha pod in `grid_bot/strategy/regime_v3/`, synthetic tests only); R5 (hold-outs) not run.** No backtest and no real-data run. The spec is `.kiro/specs/regime-cashflow-v3/` (sections R1–R5), on branch `regime-cashflow-v3`. Open points 1–3 were resolved by the user on 2026-12-28 (regime timing, hysteresis and freeze exit, gates); engineering decisions D1–D8 were resolved the same day (section "Engineering decisions D1–D8" at the end; also in the spec README). It follows the closed NO-GO lines in `docs/BACKTEST_RESULTS.md` §11 (Pyramid), §12 (Harvester v2.0 / v2.1) and §13 (Barbell). Bilingual source draft (English + Thai, user version): `docs/Next_Gen_Cashflow_Grid.md`. Backtest only; the dev Mac makes no Binance calls.

---

## Baseline: what the five prior studies showed

A spot grid has the payoff of a ladder of cash-secured short puts, so its convexity is negative. Tests on 2021–2025 data showed four things:

1. **A short hedge at the lower boundary loses money (Pyramid v1 hedged).** Stop-whipsaw and funding around mean-reverting lows made ETH (−0.6%) and BNB (−3.9%) net negative.
2. **Ultra-deep passive grids dilute capital (Harvester v2.1).** With 22–25 rungs down to −60% / −70%, plus the Recycler and the Sinking Fund, MDD stayed at 9.1–17.9% and 95–100% of months had inflow. Rungs were only ~100 USDT, so the cash yield was capped at 2.9–3.7% per year.
3. **A grid run continuously through a bear market gets stuck (Barbell B2).** Continuous Pyramid spot-only with no macro switch was trapped from early 2022: 71 sales in 4 years, yield 0.18%, MDD 60.5%. Walk-forward Variant C reached +138.5% on BTC (MDD 24.2%) because its non-positive-train rule held 100% USDT during the bear regime. B2 did not isolate the cause (window resets, USDT pauses and order size changed together).
4. **Design response.** Exit to yield-bearing cash (USDT Earn) in a confirmed bear regime. Concentrate grid liquidity 4× inside sideways regimes. Skew quotes by inventory. Send only realized profit to an isolated trend-following futures pod.

---

## Step 1: Capital partition, 4-vault conservation ledger, analytical MDD bound

Extends the segregated wallet accounting in `grid_bot/strategy/harvester/session.py` and the hourly Earn accrual in `grid_bot/tools/barbell_report.py`.

### 1.1 Core partition and worst-case drawdown

For initial principal $C_0$ (for example 10,000 USDT per coin, or a 100,000 USDT portfolio):

$$
C_0 = B_{\text{safe}} + C_{\text{grid,max}}
$$

- **Permanent safety buffer** $B_{\text{safe}} = 0.55 \cdot C_0$, always in USDT Flexible Earn and never used to buy coin.
- **Grid deployment ceiling** $C_{\text{grid,max}} = E_{\max} \cdot C_0 = 0.45 \cdot C_0$. The engine draws from the Earn buffer into a grid cycle only when the regime allows it.

**Analytical MDD bound.** Ladder buys down to $-d_{\max} = -18\%$ average below $P_0$. If the macro kill-switch liquidates at an average position loss $\ell_{\text{exit}} = 25\%$:

$$
\text{MDD}_{\text{portfolio}} \le E_{\max} \cdot \ell_{\text{exit}} = 0.45 \times 0.25 = 11.25\%
$$

For an instantaneous −55% crash before liquidation, the mark-to-market loss is at most $0.45 \times 0.55 = 24.75\%$, with no futures hedge. The hard core-MDD gate is therefore $\le 25.0\%$; $\le 20.0\%$ is an informational operating target (Step 7).

### 1.2 Four-vault conservation ledger

At every hourly bar $t$, cash and coin are conserved to $10^{-9}$ across four segregated vaults:

1. $C_{\text{op},t}$, **operating cash and Earn buffer**: unallocated cash and unfilled buy reserves, accruing hourly Earn interest.
2. $R_{\text{op},t}$, **sinking-fund reserve**: pays for top-rung unlocks and bear-exit deficits.
3. $W_{\text{cf},t}$, **cash-flow wallet**: distributable cash, strictly one-way ($\Delta W_{\text{cf},t} \ge 0$). It is never used for margin or losses.
4. $V_{\text{alpha},t}$, **house-money alpha vault**: isolated futures sub-account funded only from realized profit splits ($V_{\text{alpha},0} = 0$).

Core equity, excluding $V_{\text{alpha}}$:

$$
\text{Equity}_{\text{core},t} = C_{\text{op},t} + R_{\text{op},t} + W_{\text{cf},t} + Q_{\text{held},t} \cdot \text{Close}_t
$$

### 1.3 Principal-protected watermark split

On each net realized profit $\pi_{\text{net}} > 0$ (after fees), from a LIFO close or an Earn payout, compute operating principal integrity:

$$
I_{\text{op},t} = \frac{C_{\text{op},t} + R_{\text{op},t} + Q_{\text{held},t} \cdot \text{Close}_t}{C_0}
$$

| condition | $\Delta W_{\text{cf}}$ | $\Delta R_{\text{op}}$ | $\Delta V_{\text{alpha}}$ |
|---|---|---|---|
| healthy, $I_{\text{op},t} \ge 1.00$ | $0.70\,\pi_{\text{net}}$ | $0.15\,\pi_{\text{net}}$ | $0.15\,\pi_{\text{net}}$ |
| recovery, $I_{\text{op},t} < 1.00$ (for example after a bear cash-out) | $0.40\,\pi_{\text{net}}$ | $0.60\,\pi_{\text{net}}$ | $0$ |

Recovery mode applies until $C_0$ is restored.

---

## Step 2: Structural indicators and 3-state macro regime machine (`regime.py`)

All signals are computed at bar close $t$ and executed at $\text{Open}_{t+1}$ (no look-ahead).

### 2.1 Indicators

1. **Quote-turnover weighted typical-price VWAP** (Harvester v2.1 formula, decision D4), over $L = 168$ (7d) and $L = 672$ (28d) hourly bars, with $\text{TP}_i = (H_i + L_i + C_i)/3$:
   $$
   \text{VWAP}_{L,t} = \frac{\sum_{i=0}^{L-1} \text{TP}_{t-i} \, V_{\text{quote},t-i}}{\sum_{i=0}^{L-1} V_{\text{quote},t-i}}
   $$
2. **Volatility-normalized distance** (exists). Daily true range $\text{TR}_d = \max(H_d - L_d, |H_d - C_{d-1}|, |L_d - C_{d-1}|)$, 14-day Wilder smoothing:
   $$
   \text{ATR}_{1\text{d},d} = \frac{13 \cdot \text{ATR}_{1\text{d},d-1} + \text{TR}_d}{14}, \qquad D_{\text{ATR},1\text{d},t} = \frac{\text{Close}_t - \text{VWAP}_{7\text{d},t}}{\text{ATR}_{1\text{d},t}}
   $$
   $D_{\text{ATR},1\text{w},t}$ uses $\text{VWAP}_{28\text{d},t}$ and $\text{ATR}_{1\text{w},t}$, the causal 14-period Wilder smoothing of the true range of completed 7-day bars (D4).
3. **Macro baseline and Mayer scaling** (exists):
   $$
   \text{SMA}_{120\text{d},t} = \frac{1}{120}\sum_{d=0}^{119} C_{t-d}, \qquad \mu_t = \begin{cases} 0.50, & \text{Close}_t > 1.50 \cdot \text{SMA}_{120\text{d},t} \\ 1.00, & \text{otherwise} \end{cases}
   $$
   With $\mu_t = 0.50$, maximum coin exposure halves to 22.5%.
4. **Kaufman efficiency ratio** (new), over $n = 14$ daily closes:
   $$
   \text{ER}_{14\text{d},d} = \frac{|C_d - C_{d-14}|}{\sum_{j=0}^{13} |C_{d-j} - C_{d-j-1}|} \in [0, 1]
   $$
   ER near 0 means two-way noise (good for a grid). ER near 1 means a one-way move (bad for a passive grid, good for breakout trading).

### 2.2 Regime rules (resolved 2026-12-28)

**Timing.** All daily indicators (SMA120d, ER14d, D_ATR 1d / 1w, Donchian 20d) are evaluated at the close of the 23:00 UTC hourly bar, which completes UTC day $d$. Taker actions queued then execute at the 00:00 UTC open of day $d+1$.

**Priority** at the 23:00 UTC close: `BEAR_CASH_OUT` > `DEFENSIVE_FREEZE` > `SIDEWAYS_HARVEST`.

| current state | target | trigger at the 23:00 UTC close | action at the 00:00 UTC open |
|---|---|---|---|
| any | `BEAR_CASH_OUT` | $C_d < 0.92 \cdot \text{SMA}_{120\text{d},d} \land D_{\text{ATR},1\text{w},d} < -1.20$ on 2 consecutive daily closes | Liquidate all held lots, cover the deficit from $R_{\text{op}}$, return the cycle to `WAIT`, park 100% of cash in USDT Earn. |
| `WAIT` (including after `BEAR_CASH_OUT`) | `SIDEWAYS_HARVEST` | $(C_d \ge \text{SMA}_{120\text{d},d} \lor D_{\text{ATR},1\text{w},d} \ge -0.80) \land \text{ER}_{14\text{d},d} \le 0.30 \land -2.0 \le D_{\text{ATR},1\text{d},d} \le 0$ | Start a new `ACTIVE` cycle and quote the full 9-rung ladder. |
| `SIDEWAYS_HARVEST` (`ACTIVE`) | `DEFENSIVE_FREEZE` | $(\text{ER}_{14\text{d},d} > 0.45 \lor D_{\text{ATR},1\text{d},d} < -2.20)$ and the bear rule is false | Cancel all `ARMED_BUY` orders. Keep LIFO `LIMIT_SELL` orders. |
| `DEFENSIVE_FREEZE` (`ACTIVE`) | `SIDEWAYS_HARVEST` | $\text{ER}_{14\text{d},d} \le 0.35 \land D_{\text{ATR},1\text{d},d} \ge -1.80$ and the bear rule is false | Unfreeze and re-arm the unfilled downside `LIMIT_BUY` rungs. |

**Neutral band** $0.30 < \text{ER}_{14\text{d},d} \le 0.45$ (hysteresis hold): in `WAIT`, stay in `WAIT`; already `ACTIVE` in `SIDEWAYS_HARVEST`, stay there and keep quoting normally.

**Sell-out while frozen.** If every held lot sells organically during `DEFENSIVE_FREEZE`, the cycle closes to `WAIT` as usual.

---

## Step 3: Concentrated geometric ladder and inventory skew (`skew.py`)

With bear tail risk cut by `BEAR_CASH_OUT`, `ladder.py` and `engine.py` concentrate liquidity in a narrow band.

### 3.1 Ladder

Cycle allocation $C_{\text{alloc}} = \mu_t \cdot E_{\max} \cdot C_{\text{op,cycle}}$ (4,500 USDT per 10,000 USDT unit at $\mu_t = 1$).

1. **Initial base position:** buy $x_{\text{init}} = 20\%$ of $C_{\text{alloc}}$ (900 USDT, 9% of capital) from $C_{\text{op}}$ as a taker order at $\text{Open}_{t+1}$, split into 3 equal-quantity static `LIMIT_SELL` lots at $\lceil P_{\text{entry},0}(1 + \delta_{\text{base},0})^k / \text{tickSize} \rceil \cdot \text{tickSize}$, $k \in \{1, 2, 3\}$, with $\delta_{\text{base},0}$ locked at entry (D2). They are never re-bought in the cycle and count toward $\text{Cost}_{\text{held}}$ in $q_t$. Here $C_{\text{alloc}} = \mu_d \cdot 0.45 \cdot C_{\text{op,start}}$.
2. **Downside rungs:** the other 80% (3,600 USDT) over $M = 9$ geometric rungs to $d_{\max} = 0.18$:
   $$
   r = (1 - d_{\max})^{1/M} = 0.82^{1/9} \approx 0.9782 \;(\approx 2.18\%\text{ spacing}), \qquad P^{\text{raw}}_{\text{buy},m} = P_0 \cdot r^m
   $$
   Linear pyramid slope $K = 0.5$, $m \in \{1,\dots,M\}$:
   $$
   w_m = \frac{1 + K\frac{m-1}{M-1}}{\sum_{j=1}^{M}\left(1 + K\frac{j-1}{M-1}\right)}, \qquad u_m = w_m \cdot 0.80 \cdot C_{\text{alloc}}
   $$
   Mean rung ≈ 400 USDT, 4× the ~100 USDT rungs of v2.1.

### 3.2 ATR-adaptive profit step and exchange rounding

Profit target at buy-fill time $t$, sized to stay profitable at 1.5× fees (0.30% round-trip maker stress):

$$
\delta_{\text{base},t} = \max\left(0.022,\; 0.60 \cdot \frac{\text{ATR}_{1\text{d},t}}{\text{Close}_t}\right)
$$

Prices and quantities follow Binance `exchangeInfo` filters:

$$
P_{\text{buy},m} = \left\lfloor \frac{P^{\text{raw}}_{\text{buy},m}}{\text{tickSize}} \right\rfloor \text{tickSize}, \quad Q_m = \left\lfloor \frac{u_m / P_{\text{buy},m}}{\text{stepSize}} \right\rfloor \text{stepSize}, \quad P_{\text{buy},m} Q_m \ge \text{minNotional}
$$

### 3.3 Asymmetric inventory skew

Inventory saturation at bar close: $q_t = \text{Cost}_{\text{held},t} / C_{\text{alloc}} \in [0, 1]$ (the 3 upside base lots count, D2). When $q_t > 0.50$:

1. **Widen unfilled buys** ($\gamma_{\text{buy}} = 0.25$):
   $$
   P^{\text{skewed}}_{\text{buy},m} = P_{\text{buy},m}\left(1 - \gamma_{\text{buy}} \max(0, q_t - 0.50) \frac{\text{ATR}_{1\text{d},t}}{P_0}\right)
   $$
2. **Compress LIFO sell targets** of downside rungs only (the 3 upside base lots are exempt, D2), floored at $\delta_{\text{floor}} = 0.010$:
   $$
   \delta_{\text{eff},t}(q_t) = \max\left(\delta_{\text{floor}},\; \delta_{\text{base},t}\left[1 - 0.80 \max(0, q_t - 0.50)\right]\right), \qquad P^{\text{skewed}}_{\text{sell},\ell} = \left\lceil \frac{P_{\text{fill},\ell}(1 + \delta_{\text{eff},t})}{\text{tickSize}} \right\rceil \text{tickSize}
   $$

Implementation notes (R2): $q_t$ includes every held coin's cost (upside lots, downside lots, dust), clamped to $[0, 1]$; at $q_t = 0.50$ exactly nothing is skewed. The skew is recomputed from the unskewed prices at each close (not cumulative); skewed buys keep their USDT budget $u_m$ and stay strictly decreasing. $\delta_{\text{base}}$ in the compression is each lot's own fill-time value; with $\delta_{\text{base}} \ge 0.022$ and $q_t \le 1$ the compressed step is at least 1.32%, so the 1.0% floor does not bind with these constants. Orders created in bar $t$ fill from bar $t+1$.

---

## Step 4: Sinking-fund unlock and hourly Earn overlay

### 4.1 Sinking-fund unlock (`sinkfund.py`)

When price reclaims the 7-day mean while 1–3 high-cost lots remain, the estimated liquidation loss (taker fee $f_t$, slippage $s$) is:

$$
L_{\text{rem},t} = \sum_{\ell \in \text{held}} \text{Cost}_\ell - \Big(\sum_{\ell \in \text{held}} Q_\ell\Big) \text{Close}_t (1 - f_t - s)
$$

Trigger:

$$
D_{\text{ATR},1\text{d},t} > 0 \;\land\; 1 \le N_{\text{down},t} \le 3 \;\land\; L_{\text{rem},t} > 0 \;\land\; R_{\text{op},t} \ge 1.10 \cdot L_{\text{rem},t}
$$

$N_{\text{down},t}$ counts held downside rungs only; the 3 upside base lots and dust are excluded, so a cycle with no downside lot never unlocks (O1, user 2026-12-28). $L_{\text{rem},t}$ and the liquidation cover all held lots (downside and upside, dust excluded), so $R_{\text{op}}$ must cover 110% of their combined deficit.

On firing, all remaining lots close at $\text{Open}_{t+1}(1 - s)$.

**Settlement (D1, same for the sinking-fund unlock and `BEAR_CASH_OUT`).** Let $C_{\text{op,start}}$ be the operating cash entering the cycle. All held lots sell at $P_{\text{exit}} = \text{Open}_{t+1}(1 - s)$ for net proceeds $S_{\text{exit}} = Q_{\text{held}} P_{\text{exit}} (1 - f_t)$; realized loss $L_{\text{actual}} = \text{Cost}_{\text{held}} - S_{\text{exit}}$. Unfilled buys cancel, $S_{\text{exit}}$ credits $C_{\text{op}}$ and $R_{\text{op}}$ merges into $C_{\text{op}}$ ($R_{\text{op,next}} = 0$):

$$
C_{\text{op,next}} = C_{\text{op},t} + S_{\text{exit}} + R_{\text{op},t} = C_{\text{op,start}} + R_{\text{op,retained}} - L_{\text{actual}}
$$

$W_{\text{cf}}$ and $V_{\text{alpha}}$ are never touched. If $L_{\text{actual}} > R_{\text{op},t}$, the excess increments `unamortized_deficit` and $I_{\text{op}} < 1.00$ puts the split into recovery mode (40/60/0) until $C_0$ is restored.

Implementation notes (R3): the trigger is checked at every hourly close of an `ACTIVE` cycle with the hourly $D_{\text{ATR},1\text{d},t}$ (Close and VWAP7d of bar $t$, ATR1d of the latest complete day); $N_{\text{down}}$ counts downside rungs only (O1); $L_{\text{rem}}$ uses the cost and coin of all held lots; no check while a `BEAR_CASH_OUT` liquidation is queued. Organic sell-out also rolls $R_{\text{op}}$ into $C_{\text{op}}$. O1 (resolved 2026-12-28): counting the upside lots had let fresh cycles unlock at small losses (7 of 9 synthetic cycles) and blocked unlocks with 1–3 stranded rungs next to the 3 upside lots.

### 4.2 Hourly Earn accrual

In every state (`WAIT`, the unallocated buffer in `ACTIVE`, and 100% cash in `BEAR_CASH_OUT`), idle cash $B_{\text{idle},t}$ accrues at annual rate $r_{\text{earn}}$:

$$
I_t = B_{\text{idle},t} \cdot \frac{r_{\text{earn}}}{8760}
$$

Rate (D3): deterministic constant $r_{\text{earn}} = 0.035$ (3.5% APR) is the gate baseline. It accrues hourly on unencumbered $C_{\text{op}}$ cash (excluding notional locked in open `ARMED_BUY` orders) and settles through the watermark split (Step 1.3) on the final hour of each UTC calendar month. Every run is also reported with $r_{\text{earn}} = 0.00$ side by side as the pure-trading diagnostic. Earn gives positive monthly wallet inflow even when the grid is flat.

---

## Step 5: House-money alpha futures pod (`alpha_pod.py`)

Runs in a segregated sub-account funded only by $V_{\text{alpha}}$. Trades breakouts when $\text{ER}_{14\text{d}} > 0.45$.

### 5.1 Donchian 20-day signals

$H_{20\text{d},d-1} = \max_{1 \le j \le 20} \text{High}_{d-j}$, $L_{20\text{d},d-1} = \min_{1 \le j \le 20} \text{Low}_{d-j}$. Entry needs $V_{\text{alpha},t} \ge 100$ USDT and no open futures position.

- **Long:** $\text{ER}_{14\text{d},d} > 0.45 \land C_d > H_{20\text{d},d-1} \land C_d > \text{SMA}_{120\text{d},d}$
- **Short:** $\text{ER}_{14\text{d},d} > 0.45 \land C_d < L_{20\text{d},d-1} \land \text{Regime}_d = \texttt{BEAR\_CASH\_OUT}$

### 5.2 Sizing and leverage cap

Risk $r_{\text{risk}} = 0.08$ of $V_{\text{alpha}}$ per trade, initial stop $2.0 \cdot \text{ATR}_{4\text{h}}$, isolated leverage cap $L_{\max} = 3$:

$$
Q_{\text{raw}} = \frac{r_{\text{risk}} V_{\text{alpha},t}}{2.0\,\text{ATR}_{4\text{h},t}}, \quad Q_{\text{max\_lev}} = \frac{L_{\max} V_{\text{alpha},t}}{P_{\text{entry}}}, \quad Q_{\text{perp}} = \left\lfloor \frac{\min(Q_{\text{raw}}, Q_{\text{max\_lev}})}{\text{stepSize}_{\text{perp}}} \right\rfloor \text{stepSize}_{\text{perp}}
$$

A full stop-out loses 8% of house money and 0% of core principal $C_0$.

### 5.3 Chandelier trailing stop and +3R sweep

On each 4h bar the stop ratchets monotonically:

$$
P_{\text{trail,long},t} = \max\left(P_{\text{trail,long},t-1},\; P_{\text{peak},t} - 3.0\,\text{ATR}_{4\text{h},t}\right), \qquad P_{\text{trail,short},t} = \min\left(P_{\text{trail,short},t-1},\; P_{\text{trough},t} + 3.0\,\text{ATR}_{4\text{h},t}\right)
$$

When a closed trade nets $\Pi \ge 3\, r_{\text{risk}} V_{\text{alpha,entry}}$ (≥ +3R), 50% of the profit goes to $W_{\text{cf}}$ at once and 50% stays in $V_{\text{alpha}}$.

Implementation notes (R4, `alpha_pod.py`): signals use the spot daily frame at the 23:00 UTC close (regime after that close's evaluation) and enter at the next perp open; prices, stops and valuation use perp klines. $Q_{\text{max\_lev}} = 3 V / (P (1 + 3 f))$ so isolated margin $M = Q P / 3$ plus the entry fee never exceeds $V_{\text{alpha,entry}}$; $f$ = 0.05% taker × cost multiplier; $s$ = Harvester 3-term slippage on perp data. ATR4h is Wilder 14 on completed 4h perp bars; the initial stop is active from the entry bar; the Chandelier ratchets only at completed 4h closes. Funding settles at its timestamps on positions held through them (rate > 0: longs pay). Gaps through the stop fill at the open, gaps through the liquidation price lose $M$. Every fee, funding payment and PnL moves $V_{\text{alpha}}$ only, floored at 0; $\Pi = $ gross − fees + funding; $\Pi \ge 3 R$ sweeps $0.5\,\Pi$ to $W_{\text{cf}}$. Core MDD excludes $V_{\text{alpha}}$; combined equity is reported separately.

---

## Step 6: Module reuse map and causal pipeline

### 6.1 Reuse map

| existing module | reused as is | v3.0 change |
|---|---|---|
| Harvester v2.1 `indicators21.vwap_typ_quote`, Pyramid `indicators` (Wilder, resampling) | typical-price quote-weighted VWAP7d / VWAP28d, ATR1d, ATR4h, D_ATR | new `regime_v3/regime.py`: ATR1w, SMA120d Mayer guard, `kaufman_er(close_1d, n=14)`, `MacroRegimeController` (3 states + WAIT) |
| `harvester/ladder.py` | geometric rungs, pyramid slope K, `exchangeInfo` rounding | M = 9, d_max = 0.18; dynamic δ_base from ATR1d |
| `harvester/engine.py` | LIFO lot state machine, no same-bar round trip, `held_lots()`, `liquidate_all(fill)` | hook `skew.py` when q_t > 0.50 |
| `harvester/sinkfund.py` | L_rem valuation, 1.10× reserve check | lot cap 4 → 3; connect the `BEAR_CASH_OUT` exit |
| `harvester/session.py` | `WAIT` ↔ `ACTIVE` loop, inter-cycle compounding, segregated wallet | `alpha_vault` accounting, watermark split (70/15/15 ↔ 40/60/0), daily regime hook |
| `tools/barbell_report.py`, `metrics.py` | hourly Earn accrual, synchronized equity aggregation, gate evaluator | `alpha_pod.py` Donchian simulator; +3R sweeps into W_cf |

Code location (D8): all v3.0 code lives in `grid_bot/strategy/regime_v3/`. It imports the existing primitives; `harvester` and `pyramid` modules are not modified. The rows above name the primitive reused, not a file to edit.

### 6.2 Intra-bar order in `on_bar(bar_t)`

1. **At $\text{Open}_t$:** run taker actions queued at $\text{Close}_{t-1}$ (cycle entry, sinking-fund unlock, `BEAR_CASH_OUT` liquidation, alpha entry or stop) at $\text{Open}_t (1 \pm s)$.
2. **Intra-bar ($\text{High}_t$ / $\text{Low}_t$):** fill LIFO `LIMIT_BUY` / `LIMIT_SELL` (no same-bar buy-then-sell), apply the watermark split to net profit, accrue Earn interest $I_t$.
3. **At $\text{Close}_t$:** update indicators. On the 23:00 UTC bar, evaluate `MacroRegimeController`. Priority: organic sell-out → `BEAR_CASH_OUT` → sinking-fund unlock → skew re-quote (or cancel buys in `DEFENSIVE_FREEZE`). Then evaluate alpha Donchian / Chandelier triggers for $\text{Open}_{t+1}$.

### 6.3 Deployment tracks (both need user approval first)

- **Track A, semi-manual live, no new code:** Binance main account (USDT Flexible Earn), sub-account 1 (spot grid only), sub-account 2 (isolated 2–3× perpetual futures, seeded only with 15% of realized profit). Check BTCUSDT daily SMA(120) and ER(14) twice a week to switch between concentrated grid and 100% Earn. This is real money: it falls under the safety rules in `.kiro/steering/product.md` (testnet first, explicit approval).
- **Track B, automated hold-out check:** implement the fixed equations with zero parameter sweeps and run once on the untouched hold-outs: 2017-08 → 2021-10 (2018 crash, −84% / −94%), 2025-12-22 → 2026-12-22, and the 8 unseen Tier B coins (SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI). Each hold-out is spent once it has been used. Universe, scale and perp fallback: D6. The seen 2021-11-22 → 2025-12-15 span may be run once after `PLAN.md` as an informational reference row only (D5).

---

## Step 7: Acceptance gates (resolved 2026-12-28)

Hard gates (all must pass):

1. Core total equity MDD ≤ 25.0% (matches the 24.75% flash-crash bound of Step 1.1).
2. Operating principal integrity ≥ 0.80 at every hourly bar, and ≥ 1.00 at the end (net of all wallet withdrawals).
3. Cash-flow wallet yield ≥ 6.5% per year on $C_0$ at 1.0× costs.
4. ≥ 90% of calendar months with positive net wallet inflow. Denominator (D7): all full scored UTC calendar months (≥ 672 scored hours), including `WAIT` and `BEAR_CASH_OUT` months; the active-month inflow share is reported alongside as information.
5. At 1.5× fees and slippage: wallet yield ≥ 5.0% per year and MDD ≤ 25.0%.

Informational targets (reported, not gates): core MDD ≤ 20.0%; wallet yield ≥ 8.0% per year.

---

## Open points and engineering decisions D1–D8

Resolved by the user on 2026-12-28: regime timing (Step 2.2), the neutral band and the exit from `DEFENSIVE_FREEZE` (Step 2.2), `BEAR_CASH_OUT` from any state (Step 2.2), and the MDD and yield gates (Step 7).

Engineering decisions D1–D8 resolved by the user on 2026-12-28 (exact wording, also in `.kiro/specs/regime-cashflow-v3/README.md`):

- **D1 (Sinking-Fund & Cash-Out Settlement — R3):** Let `C_op_start` be operating cash entering a cycle. At any Taker liquidation (`Sinking-Fund Unlock` or `BEAR_CASH_OUT`), all held lots sell at `Open_{t+1} * (1 - s)` for net proceeds `S_exit = Q_held * P_exit * (1 - f_t)` (realizing loss `L_actual = Cost_held - S_exit`). Unfilled buys cancel, `S_exit` credits `C_op`, and `R_op` merges into `C_op` (`R_op_next = 0`): `C_op_next = C_op_t + S_exit + R_op_t = C_op_start + R_op_retained - L_actual`. `W_cf` and `V_alpha` are never touched. Any excess loss where `L_actual > R_op_t` increments `unamortized_deficit` and naturally triggers Principal Recovery Mode (`I_op < 1.00` -> `40/60/0` split) until `C_0` is restored.
- **D2 (3 Upside Base Lots — R2):** Funded from `C_op` within `C_alloc = mu_d * 0.45 * C_op_start` (`x_init = 0.20 * C_alloc`). Split into 3 equal-quantity static `LIMIT_SELL` lots at `ceil(P_entry_0 * (1 + delta_base_0)^k / tickSize) * tickSize` for `k in {1, 2, 3}`, using `delta_base_0` locked at entry. They are never re-bought in-cycle, DO count toward `Cost_held` in inventory ratio `q_t = Cost_held / C_alloc`, and are EXEMPT from `skew.py` sell-target compression (only downside LIFO rungs compress).
- **D3 (Earn Rate & Settlement — R3):** Deterministic constant rate `r_earn = 0.035` (`3.5%` APR) is the primary gate baseline, accrued hourly on unencumbered `C_op` cash (excluding notional locked in open `ARMED_BUY` orders) and settled through the Watermark Split on the final hour of each UTC calendar month. Always run and report `r_earn = 0.00` (`0.0%` APR) side-by-side as the pure-trading diagnostic.
- **D4 (`VWAP_7d` & `VWAP_28d` Formula — R1):** Use Harvester `v2.1`'s exact quote-turnover weighted typical-price formula `sum(TP_i * V_quote_i) / sum(V_quote_i)` (over `168` and `672` hourly bars) for 100% continuity with tested primitives; compute `ATR_1w` via causal 14-period Wilder smoothing on completed 7-day bars.
- **D5 (Seen `2021–2025` Reference Run — R5):** Zero real-data runs during `R1–R4`. In `R5`, after `PLAN.md` is committed, the seen `2021-11-22` to `2025-12-15` span may be run once strictly as an informational reference row with zero parameter changes permitted; the `GO / NO-GO` verdict depends solely on the untouched hold-out cohorts.
- **D6 (`R5` Universe, Scale & Perp Availability Fallback — R5):** Run per-coin at `C_0 = 10,000 USDT` across all 3 untouched hold-out cohorts (`2017-08` to `2021-10` on `BTC/ETH/BNB` with `BNB tickSize = 0.0001`; `2025-12-22` to `2026-12-22` on `BTC/ETH/BNB`; and the 8 unseen XS coins `SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI`), plus an equal-weight `BTC+ETH+BNB` portfolio rollup on shared temporal spans. Where historical perpetual/funding CSVs exist (e.g., `2025–2026` hold-out), `alpha_enabled = True` (`70/15/15` split); on spans/files without perp data (`2017–2019` and spot-only `*_harv_xs.csv`), `alpha_enabled = False` cleanly (`70% W_cf / 30% R_op / 0% V_alpha`).
- **D7 (`>= 90%` Positive-Months Gate Denominator — R3):** Denominator is **all full scored UTC calendar months** (`>= 672` scored hours in the month, including `WAIT` and `BEAR_CASH_OUT` months). Also report active-month inflow share alongside as informational.
- **D8 (Code Location — R1):** Approved — place all new v3.0 code in `grid_bot/strategy/regime_v3/`, importing existing primitives without modifying `harvester` or `pyramid` modules.

Still open (informational):

- Yield baseline: the draft quotes v2.1 + Earn as 5.1–5.6%; §13.4 of `docs/BACKTEST_RESULTS.md` shows ≈ 5.1% (BTC), 5.8% (ETH), 5.5% (BNB). The 6.5% gate needs about +1 pp from concentration and the alpha pod.
