# TREND_CHANNEL_V1_SPEC: Regime-Gated Keltner Range-Bounce Strategy (`channel_v1`)
# เอกสารข้อมูลจำเพาะ: กลยุทธ์เก็บกรอบความผันผวนช่วงพักฐาน เสริมพอร์ต `trend_v1`

* **Document Status / สถานะเอกสาร:** Pre-Implementation Research Specification (Phase Next)
* **Strategy Identifier / รหัสกลยุทธ์:** `channel_v1` (Segregated orthogonal sleeve alongside `trend_v1` / ทำงานคู่ขนานแบบแยกบัญชีกับ `trend_v1`)
* **Target Package / แพ็กเกจเป้าหมาย:** `grid_bot/strategy/channel_v1/`
* **Target Exchange / กระดานเป้าหมาย:** Binance TH Spot (`https://api.binance.th`, pairs: `BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT`)
* **Strict Non-Regression Rule / กฎเหล็กความบริสุทธิ์ของการวิจัย:**
  * **EN:** Zero modifications to `grid_bot/strategy/trend_v1/`, zero impact on all 20 historical SHA-256 config hashes in `reports/trend-v1-study/runs.json`, and zero disruption to the active `trend_v1_paper.py` runner.
  * **TH:** ห้ามแก้ไขโค้ดหรือพารามิเตอร์ใดๆ ใน `grid_bot/strategy/trend_v1/` ห้ามกระทบค่า Config Hash ทั้ง 20 รายการใน `reports/trend-v1-study/runs.json` และห้ามรบกวนการทำงานของ `trend_v1_paper.py` ที่กำลังรันเก็บผลจริงโดยเด็ดขาด

---

## 0. Attempt History / ประวัติความพยายามวิจัย

* **Attempt 1** (PLAN commit `154169d`, run-set hash `9c77472a...8812`): spec constants of the first version of this document ($\text{KC}$ $2.0\,\text{ATR}$, $\text{RSI} < 35$, $\text{ER} < 0.25$, $\text{ADX} < 22$, $W_{\text{half}} \in [0.045, 0.150]$, R:R $\ge 1.80$ to the midline, stop $\text{KC}_{\text{lower}} - 1.0\,\text{ATR}$ with a $1.2\,\text{ATR}$ floor) opened **0 trades in all 12 runs** (verdict NO-GO). Files are archived as `reports/channel-v1-study/*_attempt1_deadlock.*`.
  * Algebra: with $\text{KC}_{\text{mid}} - \text{KC}_{\text{lower}} = 2\,\text{ATR}$, $x = P_{\text{entry}} - \text{KC}_{\text{lower}} > 0$ and $\Delta \ge x + \text{ATR}$, midline R:R $= (2\,\text{ATR} - x)/(x + \text{ATR}) \le 2$ and reaches $1.80$ only for $x \le 0.07\,\text{ATR}$.
  * Data (read after the run, daily table only, BTCUSDT and SOLUSDT 2021-2026): regime held on 193 of 1,835 days (BTC); the daily low reached $\text{KC}_{\text{lower}}$ on 2 of them; daily RSI(14) was below 35 on none.
* **Attempt 2** (this version): the unlocks in Sections 2.3, 3.2, 3.3, 4.1 and Gate C3 were chosen after that read, so they are **not out-of-sample** for those two symbols. No trade return was observed in Attempt 1. Gates C1, C2, C4, C5, C6, the position-level controls, fee and dust rules, the 70/30 coordinator and the mutex are unchanged. `trend_v1` is untouched.

---

## 1. Motivation & Quantitative Hypothesis / วัตถุประสงค์และสมมติฐานเชิงปริมาณ

### 1.1 Structural Opportunity: Idle Cash in `trend_v1` / ช่องว่างเชิงโครงสร้างของเงินสดว่างใน `trend_v1`

* **EN:** Empirical backtests of `trend_v1` across 2018--2026 (run suite hash `34686a63a890c4ab2966b7c585955ace616b124b279d25c0057de503d995489f`) demonstrated strong capital preservation (Core MDD of $5.2\%$--$7.5\%$) and positive expectancy across all 20 runs. However, its time-in-market is only $17\%$--$39\%$, leaving $61\%$--$83\%$ of operating capital ($C_{\text{op}}$) sitting in non-yielding USDT ($r_{\text{earn}} = 0.0$ on Binance TH).
* **TH:** จากผลการทดสอบเชิงประจักษ์ของ `trend_v1` ตลอดช่วงปี 2018--2026 ระบบมีจุดแข็งด้านการรักษาเงินต้นยอดเยี่ยม (Core MDD เพียง $5.2\%$--$7.5\%$) แต่มีเวลาถือครองเหรียญอยู่ในตลาดเพียง $17\%$--$39\%$ ของเวลาทั้งหมด ส่งผลให้เงินสดหมุนเวียน ($C_{\text{op}}$) ว่างเปล่าอยู่ราว $61\%$--$83\%$ ของเวลาโดยไม่ได้รับดอกเบี้ย ($r_{\text{earn}} = 0.0$ บน Binance TH)

### 1.2 Why Daily (`1D`) Keltner Channel Targeting $5\%$--$15\%$ Swings? / ทำไมต้องเป็น Keltner ระดับวัน เป้าหมายแกว่งตัว $5\%$--$15\%$?

1. **Overcoming Binance TH Spot Friction / เอาชนะกำแพงต้นทุนธุรกรรมบน Binance TH Spot:**
   * **EN:** Crypto/USDT pairs on Binance TH charge $0.10\%$ per leg for both Maker and Taker orders ($0.20\%$ round-trip, or $\approx 0.24\%$ including $2\text{ bps}$ slippage per leg). High-frequency scalping or tight grids suffer negative net expectancy due to fee drag, Adverse Selection, and Capital-Density Dilution. Targeting $5\%$--$15\%$ swing fluctuations yields a gross edge $20\times$--$60\times$ larger than round-trip friction without over-trading.
   * **TH:** คู่เทรด Crypto/USDT บน Binance TH คิดค่าธรรมเนียม $0.10\%$ ต่อขาเท่ากันทั้ง Maker และ Taker (ไป-กลับ $0.20\%$ รวม Slippage มาตรฐาน $2\text{ bps}$ ต่อขา เป็น $\approx 0.24\%$) การเทรดสั้นแบบ Scalping หรือกริดถี่ๆ จึงแพ้ค่าธรรมเนียมและเกิดปัญหาเงินทุนเจือจาง (Capital-Density Dilution) การตั้งเป้าเก็บกรอบแกว่งตัว $5\%$--$15\%$ ต่อไม้ทำให้ขนาดกำไรชนะต้นทุนธุรกรรมได้ถึง $20$--$60$ เท่าโดยไม่ต้องเทรดถี่

2. **Keltner Stability over Bollinger Bands under Fat Tails / ความเสถียรของ Keltner เหนือ Bollinger ในตลาดหางอ้วน:**
   * **EN:** Crypto returns exhibit heavy fat tails. Standard-deviation ($\text{SD}$) Bollinger Bands expand violently during shocks and suffer "band-walking" drawdowns. Keltner Channels anchored on Wilder's $\text{ATR}_{14\text{d}}$ produce smooth, volatility-normalized boundaries that align directly with ATR-based risk sizing.
   * **TH:** ตลาดคริปโตมีการแจกแจงผลตอบแทนแบบหางอ้วน การใช้ส่วนเบี่ยงเบนมาตรฐาน ($\text{SD}$) ใน Bollinger Bands มักถ่างกว้างฉับพลันและเกิดอาการราคาไต่ขอบล่างลงเหว ขณะที่ Keltner Channel อ้างอิงค่า $\text{ATR}_{14\text{d}}$ ของ Wilder ทำให้กรอบราคาเรียบเสถียรและเชื่อมโยงกับสมการคำนวณขนาดไม้และจุดตัดขาดทุนได้โดยตรง

3. **Regime-Gated Orthogonal Alpha / สร้างผลตอบแทนเสริมเฉพาะช่วงพักฐานเหนือแนวโน้มใหญ่:**
   * **EN:** Unfiltered mean-reversion buying fails during prolonged crypto bear markets. Restricting entries strictly to macro bull/neutral regimes ($C_d > \text{SMA}_{120\text{d}, d}$) when trend efficiency is low ($\text{ER}_{14\text{d}, d} < 0.25$ and $\text{ADX}_{14\text{d}, d} < 22.0$) harvests range-bound pullbacks while `trend_v1` rests in cash.
   * **TH:** การดักซื้อสวนจุดต่ำสุดแบบไร้ตัวกรองจะขาดทุนหนักในตลาดหมีลากยาว ระบบจึงจำกัดให้ทำงานเฉพาะเมื่อราคาอยู่เหนือแนวโน้มมหภาค ($C_d > \text{SMA}_{120\text{d}, d}$) และความแรงแนวโน้มอ่อนตัว ($\text{ER}_{14\text{d}, d} < 0.25$ ร่วมกับ $\text{ADX}_{14\text{d}, d} < 22.0$) เพื่อทำกำไรในจังหวะที่ `trend_v1` นั่งถือเงินสดรอเทรนด์

---

## 2. Timeframe, Resampling & Config Purity / ขอบเขตข้อมูล กฎเวลา และความบริสุทธิ์ของพารามิเตอร์

### 2.1 Strict Complete-Bar Resampling / กฎการรวมแท่งเทียนสมบูรณ์

* **EN:** Consume closed hourly bars (`klines_1h`) identical to `trend_v1`. Currently open hours MUST be excluded before resampling:
  * **Daily Bars (`1D` UTC):** Constructed strictly from UTC days containing all $24$ closed `1h` bars (closing at `23:00 UTC` / `06:00 ICT`). Incomplete UTC days ($< 24$ bars) are omitted, and rolling lookbacks bridge directly across valid complete days (Resolution T1-A2).
  * **4-Hour Bars (`4h` UTC for Hybrid Mode):** Constructed strictly from UTC 4-hour blocks (`00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC`) containing all $4$ closed `1h` bars.
* **TH:** ใช้ข้อมูลแท่งเทียนปิดรายชั่วโมง (`klines_1h`) ชุดเดียวกับ `trend_v1` โดยตัดแท่งชั่วโมงปัจจุบันที่ยังไม่ปิดออกเสมอ:
  * **ตารางรายวัน (`1D` UTC):** สร้างเฉพาะจากวัน UTC ที่มีแท่ง `1h` ครบ $24$ แท่งบริบูรณ์เท่านั้น หากวันใดแหว่งไม่ครบ $24$ แท่งจะข้ามการสร้างแถววันนั้นและเชื่อมหน้าต่างย้อนหลังเข้ากับวันสมบูรณ์ก่อนหน้าตามมติ T1-A2
  * **ตาราง 4 ชั่วโมง (`4h` UTC สำหรับโหมด Hybrid):** สร้างเฉพาะจากบล็อกเวลา 4 ชั่วโมงที่มีแท่ง `1h` ปิดครบ $4$ แท่งบริบูรณ์

### 2.2 Pre-Registered A/B Modes / โหมดวิจัยเปรียบเทียบที่ล็อกล่วงหน้า

* **EN:** To prevent parameter snooping, only **two pre-registered execution modes** may be evaluated after committing `PLAN.md`:
  1. **`mode = "1D_PURE"` (Baseline Simplicity):** Both Keltner Channel boundaries and reclaim entry candles are evaluated on `1D` close (`23:00 UTC`), executing at next bar open `00:00 UTC` ($Open_{t+1}$).
  2. **`mode = "HYBRID_1D_4H"` (Low-Lag Execution):** Keltner levels, $\text{SMA}_{120\text{d}}$, $\text{ER}_{14\text{d}}$, and $\text{ADX}_{14\text{d}}$ are frozen from the most recently completed `1D` bar $d$ (zero intraday repainting), while reclaim entry triggers are evaluated at each completed `4h` bar close, executing at the next `1h` open ($Open_{t+1}$).
* **TH:** เพื่อป้องกันการจูนพารามิเตอร์ย้อนหลัง (Overfitting) อนุญาตให้เปรียบเทียบเฉพาะ **2 โหมดที่ล็อกค่าไว้ล่วงหน้า** ใน `PLAN.md`:
  1. **`mode = "1D_PURE"`:** ประเมินทั้งเส้นกรอบ Keltner และแท่งกลับตัวบนกราฟ `1D` ณ เวลา `23:00 UTC` ส่งคำสั่งที่ราคาเปิด `00:00 UTC` ถัดไป ($Open_{t+1}$)
  2. **`mode = "HYBRID_1D_4H"`:** ล็อกค่าเส้นกรอบ Keltner และตัวกรองระดับวันจากแท่ง `1D` ล่าสุดที่ปิดสมบูรณ์แล้ว (ค่าคงที่ตลอดวัน ไม่มีการขยับหลอกหรือ Repaint) และตรวจจังหวะปิดแท่งดึงกลับเข้ากรอบบนกราฟ `4h` ส่งคำสั่งที่ราคาเปิดชั่วโมงถัดไป ($Open_{t+1}$)

### 2.3 `ChannelV1Config` Schema (Frozen & SHA-256 Hashed)

`ChannelV1Config` MUST be an immutable `@dataclass(frozen=True)` computing a deterministic SHA-256 digest across all fields and transaction cost constants ($f_{\text{taker}} = 0.0010 \times \text{cost\_mult}$, $s = 0.0002 \times \text{cost\_mult}$, $r_{\text{earn}} = 0.0$):

| Parameter / พารามิเตอร์ | Locked Default | Engineering Description (EN / TH) |
| :--- | :--- | :--- |
| `symbols` | `("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT")` | Top-4 liquid spot pairs on Binance TH / ตะกร้า 4 เหรียญสภาพคล่องสูงสุด |
| `mode` | `"1D_PURE"` or `"HYBRID_1D_4H"` | Signal evaluation cadence / โหมดเวลาประเมินสัญญาณเข้าซื้อ |
| `sma_macro_days` | `120` | Macro bull/bear regime filter ($\approx 4$ months) / เส้นกรองแนวโน้มมหภาค 120 วันสมบูรณ์ |
| `er_period_days` | `14` | Kaufman Efficiency Ratio lookback / หน้าต่างคำนวณ Kaufman ER |
| `er_max_threshold` | `0.30` | Max $\text{ER}_{14\text{d}}$ ceiling, `ER <= 0.30` (Attempt 2; closes the deadband with `trend_v1`, which needs `ER > 0.30`) / เพดานความเรียบเทรนด์สูงสุด |
| `adx_period_days` | `14` | Wilder ADX lookback / หน้าต่างคำนวณ Wilder ADX |
| `adx_max_threshold` | `28.0` | Max $\text{ADX}_{14\text{d}}$, `ADX < 28.0` (Attempt 2; was 22.0) / เพดานความแรงแนวโน้ม |
| `kc_ema_days` | `20` | Keltner midline EMA lookback / เส้นกลาง EMA 20 วันของกรอบ Keltner |
| `kc_atr_days` | `14` | Wilder ATR lookback (shared with `trend_v1`) / หน้าต่างความผันผวน Wilder ATR |
| `kc_mult_lower` | `1.75` | Lower band multiplier ($\text{EMA}_{20\text{d}} - 1.75 \times \text{ATR}_{14\text{d}}$; Attempt 2, was 2.0) / ตัวคูณขอบล่าง Keltner |
| `kc_mult_tp2` | `1.5` | Upper swing target multiplier ($\text{EMA}_{20\text{d}} + 1.5 \times \text{ATR}_{14\text{d}}$) / ตัวคูณเป้าขายไม้สอง |
| `rsi_period` | `14` | Wilder RSI lookback on trigger timeframe / หน้าต่างคำนวณ Wilder RSI บนแท่งจังหวะเข้า |
| `rsi_oversold_max` | `42.0` | Oversold threshold prior to reclaim (Attempt 2, was 35.0; bull-regime RSI rarely falls below 35) / เกณฑ์ขายมากเกินไปก่อนดึงกลับ |
| `min_half_width_pct` | `0.035` | Min expected half-channel width (Attempt 2, was 0.045) / ความกว้างครึ่งกรอบขั้นต่ำ |
| `max_half_width_pct` | `0.180` | Max half-channel width (Attempt 2, was 0.150) / ความกว้างครึ่งกรอบสูงสุด |
| `min_rr_ratio` | `1.40` | Minimum reward-to-risk to the 50/50 blended target $0.5\,\text{TP}_1 + 0.5\,\text{TP}_2$ at entry open (Attempt 2; was 1.80 to the midline) / อัตราส่วนกำไรต่อความเสี่ยงขั้นต่ำ |
| `min_mid_return_pct` | `0.025` | Minimum $(\text{TP}_1 - P_{\text{entry}})/P_{\text{entry}}$ (Attempt 2; was 0.040) / ผลตอบแทนขั้นต่ำถึงเส้นกลาง |
| `risk_per_trade` | `0.01` | Per-trade risk budget ($1.0\%$ of $E_{\text{op, ch}}$) / งบความเสี่ยงต่อไม้ ($1.0\%$) |
| `w_max` | `0.25` | Max notional cap per coin ($25\%$ of $E_{\text{op, ch}}$) / เพดานเงินลงทุนสูงสุดต่อเหรียญ |
| `max_open_positions` | `2` | Portfolio correlation cap (max 2 concurrent coins) / จำนวนเหรียญสูงสุดที่ถือพร้อมกันได้ |
| `max_hold_hours` | `240` | Hard Time-Stop ($240$ hours = $10$ complete days) / ตัดออกด้วยเวลาเมื่อถือครบ 240 ชั่วโมง |

---

## 3. Mathematical Indicators & Signal Logic / สมการตัวชี้วัดและตรรกะสัญญาณ (`indicators.py`)

Let $d$ denote the index of the latest completed UTC day (`23:00 UTC` close):

### 3.1 Daily Structural Indicators / ตัวชี้วัดโครงสร้างระดับวัน (`1D`)

1. **Shared Baseline Indicators ($\text{SMA}_{120\text{d}, d}$, $\text{ER}_{14\text{d}, d}$, $\text{ATR}_{14\text{d}, d}$, $H_{20\text{d}, d-1}$):**
   * **EN/TH:** Computed identically to `grid_bot/strategy/trend_v1/indicators.py` so shared columns in `signal_snapshots` remain bit-for-bit consistent / ใช้สมการเดียวกับ `trend_v1` ทุกประการเพื่อให้ค่าในฐานข้อมูลตรงกัน $100\%$

2. **Keltner Channel & Swing Targets / กรอบราคา Keltner และเป้าหมายทำกำไร:**
   Initialize $\text{EMA}_{20\text{d}}$ on complete day $20$ using the simple mean of the first $20$ complete closes, then update with $\alpha = \frac{2}{20 + 1} = \frac{2}{21}$:

   $$
   \text{EMA}_{20\text{d}, d} = \alpha C_d + (1 - \alpha)\text{EMA}_{20\text{d}, d-1}
   $$

   $$
   \text{KC}_{\text{mid}, d} = \text{EMA}_{20\text{d}, d}
   $$

   $$
   \text{KC}_{\text{lower}, d} = \text{EMA}_{20\text{d}, d} - 1.75 \times \text{ATR}_{14\text{d}, d}
   $$

   $$
   \text{KC}_{\text{upper}, d} = \text{EMA}_{20\text{d}, d} + 1.75 \times \text{ATR}_{14\text{d}, d}
   $$

   $$
   \text{TP}_{2, d} = \text{EMA}_{20\text{d}, d} + 1.5 \times \text{ATR}_{14\text{d}, d}
   $$

3. **Wilder's Average Directional Index ($\text{ADX}_{14\text{d}, d}$) / ดัชนีความแรงแนวโน้ม:**
   Compute daily directional movement on complete days:

   $$
   +\text{DM}_d = \begin{cases} H_d - H_{d-1}, & \text{if } (H_d - H_{d-1}) > (L_{d-1} - L_d) \land (H_d - H_{d-1}) > 0 \\ 0, & \text{otherwise} \end{cases}
   $$

   $$
   -\text{DM}_d = \begin{cases} L_{d-1} - L_d, & \text{if } (L_{d-1} - L_d) > (H_d - H_{d-1}) \land (L_{d-1} - L_d) > 0 \\ 0, & \text{otherwise} \end{cases}
   $$

   Smooth $\text{TR}_{14, d}$, $+\text{DM}_{14, d}$, $-\text{DM}_{14, d}$, and $\text{DX}_d$ via Wilder's $14$-period smoothing. (Warmup completes well inside the mandatory $120$-complete-day $\text{SMA}_{120\text{d}}$ warmup.)

4. **Normalized Half-Channel Width ($W_{\text{half}, d}$) / ความกว้างครึ่งกรอบคาดหวัง:**

   $$
   W_{\text{half}, d} = \frac{\text{KC}_{\text{mid}, d} - \text{KC}_{\text{lower}, d}}{\text{KC}_{\text{lower}, d}}
   $$

### 3.2 Regime Gate ($\text{regime\_ok}_d$) / สวิตช์กรองสภาวะตลาดพักฐานปลอดภัย

New entries are permitted ONLY when all five macro/volatility conditions hold simultaneously on completed day $d$:

$$
\text{regime\_ok}_d \iff (C_d > \text{SMA}_{120\text{d}, d}) \land (C_d \le H_{20\text{d}, d-1}) \land (\text{ER}_{14\text{d}, d} \le 0.30) \land (\text{ADX}_{14\text{d}, d} < 28.0) \land (0.035 \le W_{\text{half}, d} \le 0.180)
$$

* **Squeeze Protection / ป้องกันช่วงบีบอัดก่อนระเบิดเทรนด์:** When $W_{\text{half}, d} < 0.045$, volatility is compressed into a tight squeeze; `channel_v1` stands aside so `trend_v1` can capture the subsequent breakout.
* **Deadband Buffer / โซนกันชนไร้การทับซ้อน:** Attempt 2: there is no ER deadband. `channel_v1` takes $\text{ER} \le 0.30$ and $C_d \le H_{20\text{d}, d-1}$; `trend_v1` needs $\text{ER} > 0.30$ and a close above $H_{20\text{d}, d-1}$, so the two never both want a new entry on the same day (the mutex still covers held positions).

### 3.3 Failure-Test Reclaim Entry ($\text{entry\_signal}_\tau$) / เงื่อนไขจุดยิงเข้าซื้อเมื่อดึงกลับเข้ากรอบ

To avoid catching falling knives during structural breakdowns, the bot NEVER places blind resting limit bids at the lower band. Instead, on trigger bar $\tau$ (`1D` bar $d$ in `1D_PURE`, or completed `4h` bar $\tau$ in `HYBRID_1D_4H`), all four conditions must hold:

1. **Band Sweep / ทดสอบหรือแฉลบหลุดขอบล่าง:** $\min(L_\tau, L_{\tau-1}) \le \text{KC}_{\text{lower}, d}$
2. **Bullish Reclaim Close / ดึงราคาปิดกลับมายืนในโซนล่างของกรอบสำเร็จ:** $\text{KC}_{\text{lower}, d} < C_\tau < \text{KC}_{\text{mid}, d}$
3. **Short-Term Oversold Exhaustion / เกิดภาวะขายมากเกินไประยะสั้น:** $\min(\text{RSI}_{14, \tau}, \text{RSI}_{14, \tau-1}) < 42.0$
4. **No Breakout Collision / ไม่ชนจุดเบรกเอาต์ของ `trend_v1`:** $C_\tau \le H_{20\text{d}, d-1}$

---

## 4. 5-Layer Per-Trade Risk Controls & Position Lifecycle / ระบบคุมความเสี่ยง 5 ชั้น (`sizing.py` & `position.py`)

### 4.1 Layer 1: Volatility Sizing, $R:R \ge 1.80$ Hurdle & Base-Asset Fee Accounting / การคำนวณขนาดไม้และกฎหักฟีเหรียญขาซื้อ

Evaluated at next bar open $Open_{t+1}$. If multiple symbols trigger simultaneously and `max_open_positions = 2` is binding, rank candidates descending by normalized discount $\frac{\text{KC}_{\text{mid}, d} - C_\tau}{\text{ATR}_{14\text{d}, d}}$ (tie-breaker: config symbol tuple order):

$$
P_{\text{entry}} = Open_{t+1} \times (1 + s)
$$

$$
\text{raw\_stop} = \min(L_\tau, L_{\tau-1}) - 0.50 \times \text{ATR}_{14\text{d}, d}
$$

$$
\Delta_{\text{stop}, 0} = \min\left(\max\left(P_{\text{entry}} - \text{raw\_stop},\ 0.80 \times \text{ATR}_{14\text{d}, d}\right),\ 1.50 \times \text{ATR}_{14\text{d}, d}\right), \qquad P_{\text{stop}, 0} = P_{\text{entry}} - \Delta_{\text{stop}, 0}
$$

* **Minimum Reward-to-Risk & Net Edge Gate / เกณฑ์ความคุ้มค่าขั้นต่ำก่อนยิงคำสั่ง:**
  If an opening gap pushes $P_{\text{entry}}$ too close to the midline, skip the trade cleanly:

  $$
  \frac{\text{TP}_{\text{blend}} - P_{\text{entry}}}{\Delta_{\text{stop}, 0}} < 1.40 \quad \lor \quad \frac{\text{TP}_1 - P_{\text{entry}}}{P_{\text{entry}}} < 0.025 \quad \lor \quad \text{TP}_2 \le \text{TP}_1 \implies \text{Skip Entry}, \qquad \text{TP}_{\text{blend}} = 0.5\,\text{TP}_1 + 0.5\,\text{TP}_2
  $$

* **Position Sizing & Binance TH Base-Coin Fee Deduction / สมการขนาดไม้และการหักค่าธรรมเนียมจากเหรียญขาซื้อ:**

  $$
  R_{\text{unit}} = f_{\text{risk}} \times E_{\text{op, ch}, t}
  $$

  $$
  \text{max\_cash\_budget} = \min\left(E_{\text{op, ch}, t} \times w_{\max},\ C_{\text{free, ch}, t}\right)
  $$

  $$
  Q_{\text{gross}} = \text{floor\_step}\left(\min\left(\frac{\text{max\_cash\_budget}}{P_{\text{entry}}},\ \frac{R_{\text{unit}}}{\Delta_{\text{stop}, 0}}\right),\ \text{stepSize}\right)
  $$

  * **EN:** Reject cleanly if $Q_{\text{gross}} < \text{minQty}$ or $Q_{\text{gross}} \times P_{\text{entry}} < \text{minNotional}$. On Binance TH Spot, buying $Q_{\text{gross}}$ deducts $0.10\%$ fee from the received base asset ($Q_{\text{net}} = Q_{\text{gross}} \times (1 - f_{\text{taker}})$), matching `trend_v1_paper.py` base-coin fee and dust accounting rules.
  * **TH:** หากขนาดที่ปัดเศษลงตาม `stepSize` ไม่ผ่านเกณฑ์ขั้นต่ำ `minQty` หรือ `minNotional` ให้ข้ามไม้นั้นอย่างปลอดภัย และใช้กฎหักค่าธรรมเนียมขาซื้อ $0.10\%$ ออกจากตัวเหรียญ ($Q_{\text{net}} = Q_{\text{gross}} \times (1 - f_{\text{taker}})$) พร้อมติดตามเศษเหรียญปัดเศษ (Dust) ตามมาตรฐานเดียวกับ `trend_v1_paper.py`

### 4.2 Layer 2: Dual-Target $5\%$--$15\%$ Exit / การแบ่งขายทำกำไร 2 ระดับ

Lock target prices upon entry: $\text{TP}_1 = \text{KC}_{\text{mid}, d}$ and $\text{TP}_2 = \min(\text{TP}_{2, d},\ 0.995 \times H_{20\text{d}, d-1})$ (front-running the `trend_v1` breakout boundary):

1. **First Target ($\text{TP}_1$ -- Half-Channel Mean Reversion $\approx 5\%$--$8\%$):**
   When $\text{High}_t \ge \text{TP}_1$ and $\text{TP}_1$ has not yet triggered, sell $50\%$ of net holdings:

   $$
   Q_{\text{sell}, 1} = \text{floor\_step}(0.50 \times Q_{\text{net}},\ \text{stepSize})
   $$

   If remaining coins $Q_{\text{rem}} = Q_{\text{net}} - Q_{\text{sell}, 1}$ would violate exchange filters ($Q_{\text{rem}} < \text{minQty}$ or $Q_{\text{rem}} \times \text{TP}_1 < \text{minNotional}$), liquidate $100\%$ ($\text{floor\_step}(Q_{\text{net}}, \text{stepSize})$) at $\text{TP}_1$ in a single fill to prevent unmarketable dust.

2. **Second Target ($\text{TP}_2$ -- Upper Range Expansion $\approx 10\%$--$15\%$):**
   For the remaining tranche $Q_{\text{rem}}$, when $\text{High}_t \ge \text{TP}_2$, exit $\text{floor\_step}(Q_{\text{rem}}, \text{stepSize})$ at $\max(Open_t, \text{TP}_2) \times (1 - s)$ less $f_{\text{taker}}$.

### 4.3 Layer 3: Monotonic Breakeven Ratchet & Worst-Case Intrabar Ordering / เลื่อนจุดบังทุนทางเดียวและลำดับตรวจแท่งเทียนแบบระมัดระวัง

* **Monotonic Ratchet / เลื่อนจุดคัทบังทุนห้ามถอยลง:** Immediately after $\text{TP}_1$ fills OR once $\text{High}_t \ge P_{\text{entry}} + 1.0 \times \text{ATR}_{14\text{d}, d}$, ratchet the stop-loss above round-trip fee breakeven:

  $$
  P_{\text{stop}, t} = \max\left(P_{\text{stop}, t-1},\ P_{\text{entry}} \times 1.0030\right)
  $$

* **Worst-Case Intrabar Ordering / กฎประเมินจุดขาดทุนก่อนกำไรเสมอ:** On every `1h` bar, evaluate `gap_stop` ($Open_t \le P_{\text{stop}}$) and `intrabar_stop` ($\text{Low}_t \le P_{\text{stop}}$) **before** checking $\text{TP}_1$ or $\text{TP}_2$. If both stop and target are touched inside the same `1h` bar, record the stop-loss exit to eliminate optimistic backtest bias.

### 4.4 Layer 4: Time-Stop & Macro Breakdown Exit / ตัดออกตามเวลาและเมื่อแนวโน้มใหญ่พังทลาย

* **Time-Stop (`max_hold_hours = 240`):** If `bars_held >= 240` ($10$ complete days) without reaching full exit, close remaining holdings at next bar open $Open_{t+1} \times (1 - s)$ with `exit_reason = "time_stop"`.
* **Macro Breakdown Exit:** If at any `23:00 UTC` daily close $C_d < 0.97 \times \text{SMA}_{120\text{d}, d}$, force-exit at `00:00 UTC` open (`exit_reason = "macro_breakdown"`) to prevent holding bags into a structural bear market.

### 4.5 Layer 5: Portfolio Correlation Cap / เพดานจำกัดความเสี่ยงสหสัมพันธ์แฝง

* **EN/TH:** Enforce `open_positions_count <= 2` at all times across the 4-coin universe, capping worst-case correlated flash-crash exposure of the `channel_v1` sleeve at $-2\text{R}$ ($-2.0\%$ of sleeve equity) / จำกัดการถือครองสูงสุดไม่เกิน $2$ เหรียญพร้อมกันตลอดเวลา เพื่อป้องกันความเสี่ยงกรณีตลาดคริปโตทุบลงพร้อมกันทั้งกระดาน

---

## 5. Zero-Conflict Capital & Signal Isolation Architecture / สถาปัตยกรรมแยกเงินทุนและสัญญาณ (`portfolio_coordinator.py`)

To guarantee that `trend_v1` and `channel_v1` never compete for cash, overwrite positions, or corrupt base-coin dust balances, enforce the **3-Dimensional Isolation Protocol**:

### 5.1 Hard Sub-Ledger Vault Isolation / แยกกระเป๋าเงินทุนขาดจากกันในฐานข้อมูล

* **EN:** Every table in `grid_bot/db/trend_store.py` (`vault_snapshots`, `positions`, `signal_snapshots`, `orders_log`, `paper_state`) is partitioned by `strategy_id`. Capital is segregated at `init` with zero cross-borrowing:
  * Recommended $40,000\text{ USDT}$ split:
    * `strategy_id = "trend_v1_r20"` (or `"trend_v1_r10"`): $C_{0, \text{trend}} = 28,000\text{ USDT}$ ($70\%$)
    * `strategy_id = "channel_v1"`: $C_{0, \text{channel}} = 12,000\text{ USDT}$ ($30\%$)
* **TH:** แยกก้อนเงินทุนตั้งต้นคนละ `strategy_id` ตั้งแต่วัน `init` (เช่น แบ่งสัดส่วน $70\% : 30\%$ คือ `trend_v1` $28,000\text{ USDT}$ และ `channel_v1` $12,000\text{ USDT}$) ไม่มีการดึงเงินสดข้ามกระเป๋ากันเด็ดขาด และตรวจสมการอนุรักษ์เงินสดรายชั่วโมงแยกอิสระต่อกัน:

$$
\left|(C_{\text{op}, k, t} + W_{\text{cf}, k, t}) - \left(C_{0, k} + \sum \text{net\_proceeds}_k - \sum \text{total\_entry\_cost}_k\right)\right| \le 10^{-9}, \quad \forall k \in \{\text{trend}, \text{channel}\}
$$

* **Profit Sweep ($W_{\text{cf, ch}}$):** Sweep $50\%$ of net realized trade profit from $C_{\text{op, ch}}$ into $W_{\text{cf, ch}}$ whenever a closed position achieves $\Pi_{\text{net}} \ge 2.5 \times R_{\text{unit}}$ and $E_{\text{op, ch}, t} > C_{0, \text{channel}}$.

### 5.2 Symbol Mutex & Trend Preemption Handoff / กฎห้ามถือเหรียญซ้ำและการส่งไม้ต่อให้เทรนด์ใหญ่

At every hourly step $t$, `portfolio_coordinator.py` executes in strict deterministic order:

1. **Phase 1 -- Master Priority (`trend_v1` First):** Evaluate `trend_v1` exits and entry signals first, because convex $+3\text{R}$ to $+20\text{R}+$ trend rides always take precedence over capped range bounces.
2. **Phase 2 -- Preemption Handoff / ส่งไม้ต่ออัตโนมัติ:** If `trend_v1` queues an `"ENTER_LONG"` on symbol $i$ while `channel_v1` holds an open `"LONG_CHANNEL"` position on symbol $i$:
   * Force-close `channel_v1`'s position on symbol $i$ first at $Open_t \times (1 - s)$ with `exit_reason = "trend_preempt_handoff"`, crediting proceeds strictly to `channel_v1`'s own $C_{\text{op, ch}}$.
   * Immediately open `trend_v1`'s position on symbol $i$ funded strictly from $C_{\text{op, trend}}$.
3. **Phase 3 -- Active Symbol Mutex / ล็อกเหรียญห้ามเข้าซ้ำ:** When evaluating `channel_v1` entries, if `trend_v1` currently holds `"LONG_TREND"` on symbol $i$, reject `channel_v1` entry on symbol $i$ (`queued_action = "BLOCKED_BY_TREND_MUTEX"`).
4. **Idempotent Order Tagging:** Use `<strategy_id>-<symbol>-<YYYYMMDDHH>-<B|TP1|TP2|S>` as the `client_order_id` primary key in `orders_log`.

### 5.3 Live Exchange-Level Isolation on Binance TH / การแยกบัญชีย่อยจริงเมื่อขึ้นระบบ Live

* **Primary Live Architecture (Virtual Sub-Account Isolation -- Recommended):**
  * **EN:** Log into the Binance TH web portal (`https://www.binance.th` -> Profile -> Sub Accounts -> Create Sub Account using Virtual Email, available up to 5 sub-accounts for KYC + 2FA users; ensure all open spot orders on the main account are canceled before initial creation). Create dedicated Spot-only IP-whitelisted API keys for **Sub-Account #1 (`bot_trend_v1`, 70% capital)** and **Sub-Account #2 (`bot_channel_v1`, 30% capital)**. This guarantees $100\%$ server-side isolation of USDT cash, coins, and dust.
  * **TH:** เมื่อผ่านเกณฑ์ทดสอบและจะขึ้นเงินจริง แนะนำให้สร้าง **บัญชีย่อยด้วยอีเมลเสมือน (Virtual Sub-Account)** บนหน้าเว็บไซต์ Binance TH แยกคนละพอร์ตระหว่าง `trend_v1` และ `channel_v1` พร้อมสร้าง API Key เฉพาะสิทธิ์ Spot ผูก IP แยกกัน เพื่อให้เงินสด USDT และเศษเหรียญแยกขาดจากกัน $100\%$ ในระดับเซิร์ฟเวอร์กระดานเทรด
* **Fallback Single-Wallet Safety:** Even if operated inside a single Spot wallet, the **Symbol Mutex** in Section 5.2 mathematically guarantees at most one strategy owns any coin $i$ at any timestamp.

---

## 6. Database Schema Compatibility / ความเข้ากันได้กับฐานข้อมูล (`trend_store.py`)

`grid_bot/db/trend_store.py` (Schema Version 2 from commit `cf9da7b`) already includes `channel_high`, `channel_low`, and `efficiency_ratio` on `signal_snapshots`. Map `channel_v1` telemetry directly without breaking existing tables:

* `channel_high` $\leftarrow \text{KC}_{\text{upper}, d}$
* `channel_low` $\leftarrow \text{KC}_{\text{lower}, d}$
* `sma_filter` $\leftarrow \text{SMA}_{120\text{d}, d}$
* `efficiency_ratio` $\leftarrow \text{ER}_{14\text{d}, d}$
* `momentum_score` $\leftarrow \text{ADX}_{14\text{d}, d}$ (Optional Schema v3 migration may add nullable `rsi_14` and `partial_proceeds_usdt` columns via backward-compatible `ALTER TABLE` if needed.)

---

## 7. Research Acceptance Gates (C1--C6) / เกณฑ์ตัดสินผลการวิจัยก่อนอนุมัติทำ Paper Trade

Evaluate across historical periods P1 (2018--2021), P2 (2021--2026), and P3 (2025--2026) under both baseline friction ($1.0\times$) and stress friction ($1.5\times$, `cost_mult = 1.5`). All $6$ gates MUST pass:

1. **Gate C1 (Standalone Expectancy / กำไรคาดหวังเดี่ยวเป็นบวก):** Standalone 4-coin `channel_v1` achieves $\text{Profit Factor}_{1.0\times} \ge 1.35$ and $\text{Profit Factor}_{1.5\times} \ge 1.20$ in BOTH P1 and P2.
2. **Gate C2 (Standalone Drawdown & Principal Integrity / คุมความเสี่ยงเดี่ยว):** Standalone $\text{Core MDD}_{1.0\times} \le 12.0\%$ and $I_{\text{op, min}} \ge 0.88$ across all windows including bear-market P3.
3. **Gate C3 (Swing Magnitude Verification / ขนาดคำตรงเป้าหมาย):** Median gross winning trade return $\ge +3.5\%$ (Attempt 2; was $+4.5\%$), proving returns come from $5\%$--$15\%$ channel swings rather than fee-sensitive micro-scalping.
4. **Gate C4 (Combined Portfolio Uplift / เพิ่มประสิทธิภาพพอร์ตรวม):** Combined `70% trend_v1 + 30% channel_v1` portfolio (with Symbol Mutex active) improves **Calmar Ratio** OR lifts annualized **CAGR by at least $+1.5\%$ to $+3.0\%$** vs standalone `trend_v1` at matched portfolio MDD ($\text{Core MDD} \le 20.0\%$).
5. **Gate C5 (Zero Mutex Violation & Conservation / บัญชีแม่นยำและไม่ทับซ้อน):** Automated test verifies `concurrent_same_symbol_bars == 0` across the entire 2018--2026 timeline, with `max_book_gap` $\le 10^{-9}$ and `max_coin_gap` $\le 10^{-9}$ (`0 errors`).
6. **Gate C6 (Zero Regression on `trend_v1` / ไม่กระทบระบบเดิม):** All 20 config hashes in `reports/trend-v1-study/runs.json` and all $275+$ existing `pytest` unit tests pass $100\%$ unchanged.

---

## 8. Next-Session Kiro IDE Kickoff Prompt / ชุดคำสั่งตั้งต้นสำหรับสั่งวิจัยใน Kiro IDE

> **Operational Sequence / ลำดับปฏิบัติการที่แนะนำ:**
> First merge `feature/binance-th-paper` (`cf9da7b`) to `main` and start the hourly read-only `trend_v1_paper` shadow runner on your host. Then branch `feature/channel-v1-study` cleanly from `main` for this offline study.
> (แนะนำให้ Merge สาขา `feature/binance-th-paper` เข้า `main` และรัน Paper Trade ของ `trend_v1` บนเซิร์ฟเวอร์ให้เดินระบบก่อน จากนั้นค่อยแตกสาขาวิจัยใหม่ `feature/channel-v1-study` แยกต่างหากตามคำสั่งด้านล่างนี้ครับ)

```text
Starting a new isolated research branch `feature/channel-v1-study` from clean `main` (repo-local git identity `kungdevz` / `kungdevz@users.noreply.github.com`).

Goal: Design, implement, and run the pre-registered offline research study for `channel_v1` as specified in `docs/TREND_CHANNEL_V1_SPEC.md` — a Regime-Gated Keltner Range-Bounce sleeve (`BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT`) engineered to harvest 5%–15% swings when `trend_v1` sits in idle USDT, with strict capital and symbol isolation.

Hard Constraints:
- ZERO edits to `grid_bot/strategy/trend_v1/`, `grid_bot/tools/trend_v1_paper.py`, or `reports/trend-v1-study/runs.json` (all 20 SHA-256 config hashes and all 275 existing pytest tests must remain 100% untouched and passing).
- Pre-register and commit `PLAN.md` + `.kiro/specs/channel-v1-study/` (`requirements.md`, `design.md`, `tasks.md`) BEFORE loading any historical `.csv` market data for evaluation.
- Always run `pytest` as a standalone command redirected to a temporary log file before reading the tail (Windows shell rule; never wrap hashes or JSON/CSV reads with `rtk`).

Scope:
1. Spec & Pre-Registration (`.kiro/specs/channel-v1-study/` & `PLAN.md`):
   - Lock the two A/B modes (`1D_PURE` vs `HYBRID_1D_4H`) and acceptance gates C1–C6 from `docs/TREND_CHANNEL_V1_SPEC.md` before running data.
2. Strategy Package (`grid_bot/strategy/channel_v1/`):
   - Implement frozen SHA-256 `ChannelV1Config`, complete-bar `1D`/`4h` resampling, Wilder `ADX(14d)`, `RSI(14)`, Keltner Channels (`EMA20d +/- 2.0*ATR14d`), failure-test reclaim entry, 5-layer per-trade risk controls (volatility sizing, R:R >= 1.80 hurdle, base-coin 0.10% fee & dust accounting, dual-target TP1/TP2, monotonic breakeven ratchet with worst-case intrabar stop-before-TP ordering, 240h time-stop, max 2 open positions).
3. Portfolio Coordinator (`grid_bot/strategy/channel_v1/coordinator.py`):
   - Implement segregated sub-ledger accounting (`70% trend_v1 + 30% channel_v1`, zero cash cross-borrowing) and strict Symbol Mutex + Trend Preemption Handoff (`trend_v1` always evaluates first and preempts `channel_v1` cleanly on Donchian breakout).
4. Offline Unit Tests & Study Report (`tests/test_channel_v1.py`, `grid_bot/tools/channel_v1_report.py`, `docs/BACKTEST_RESULTS.md`):
   - Verify indicator math, worst-case intrabar ordering, base-coin fee/dust conservation <= 1e-9, zero symbol overlap bars, and unchanged `trend_v1` hashes.
   - Execute the single locked evaluation across P1 (2018–2021), P2 (2021–2026), and P3 (2025–2026) at 1.0x and 1.5x cost_mult, and report pass/fail on Gates C1–C6 honestly (GO / NO-GO).
```