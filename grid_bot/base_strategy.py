# base_strategy.py
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np

from grid_bot.interface.io_interface import IGridIO
from grid_bot.database.grid_states import GridState
from grid_bot.database.ohlcv_data import OhlcvData
from grid_bot.database.spot_orders import SpotOrders
from grid_bot.database.future_orders import FuturesOrders
from grid_bot.database.account_balance import AccountBalance
from grid_bot.database.logger import Logger

from grid_bot.strategy.atr_calculator import ATRCalculator as atr_calc
from grid_bot.strategy.order_flow import OrderFlowGate
from grid_bot.datas.position import Position
from grid_bot.utils.util import Util


class BaseGridStrategy(IGridIO):
    """
    Base class : รวม logic ที่ใช้ร่วมกันสำหรับ Live และ Backtest
    ไม่ผูกกับ ccxt หรือ exchange ใด ๆ โดยตรง
    """

    def __init__(
        self,
        symbol: str,
        symbol_future: str,
        initial_capital: float,
        grid_levels: int,
        atr_multiplier: float,
        reserve_ratio: float,
        mode: str,
        logger: Optional[Logger] = None,
        order_size_usdt: float = 0.0,
        recenter_mode: str = "liquidate",
        of_gate: str = "off",
        hedge_enabled: bool = True,
        spacing_mode: str = "atr",
        tp_spacings: float = 1.0,
    ) -> None:
        self.symbol = symbol
        self.symbol_future = symbol_future
        self.mode = mode

        # Money
        self.initial_capital = float(initial_capital)
        self.reserve_ratio = float(reserve_ratio)
        self.total_capital = float(initial_capital)
        self.reserve_capital = self.total_capital * self.reserve_ratio
        # spot-only (hedge_enabled=False): no futures wallet, its share goes to the spot grid
        self.hedge_enabled = bool(hedge_enabled)
        self.futures_available_margin = self.total_capital * self.reserve_ratio if self.hedge_enabled else 0.0
        self.available_capital = self.total_capital - (self.reserve_capital + self.futures_available_margin)

        # grid geometry
        #   spacing_mode=atr – spacing = ATR14 × atr_multiplier (default), ATR regime adjusts it
        #   spacing_mode=vp  – levels inside the Volume Profile value area: spacing = (VAH − VAL) / grid_levels,
        #                      buy levels VAL + k·spacing below price; recenter when the value area moves
        #   tp_spacings      – take profit at entry + tp_spacings × spacing (default 1)
        if spacing_mode not in ("atr", "vp"):
            raise ValueError(f"spacing_mode must be atr|vp, got {spacing_mode!r}")
        if float(tp_spacings) <= 0:
            raise ValueError("tp_spacings must be > 0")
        self.spacing_mode = spacing_mode
        self.tp_spacings = float(tp_spacings)
        self._grid_va: Optional[Tuple[float, float]] = None  # (VAL, VAH) the current vp grid was built on

        # Option A: how a recenter treats losing spot positions
        #   liquidate – old behavior: full recenter sells all spot; downtrend recenter sells half
        #   carry     – full recenter sells only profitable spot, losing positions are carried with their targets
        #   carry_all – carry + downtrend recenter does not sell half (relies on the hedge)
        if recenter_mode not in ("liquidate", "carry", "carry_all"):
            raise ValueError(f"recenter_mode must be liquidate|carry|carry_all, got {recenter_mode!r}")
        self.recenter_mode = recenter_mode

        # Order-flow gate (candle Volume Profile + taker pressure, grid_bot/strategy/order_flow.py)
        #   off  – no gate (default, unchanged behavior)
        #   buy  – grid buys only while the market is "balanced" (price in value area, pressure balanced)
        #   exit – buy gate + sell all spot on a "breakdown" (price < VAL with selling pressure)
        #   fp_buy  – tick footprint (needs fp_* bar features): grid starts on bullish absorption near VAL,
        #             stops on stacked imbalances near the range edges or when price leaves the value area
        #   fp_exit – fp_buy + sell all spot on stacked SELL imbalances near/below VAL
        if of_gate not in ("off", "buy", "exit", "fp_buy", "fp_exit"):
            raise ValueError(f"of_gate must be off|buy|exit|fp_buy|fp_exit, got {of_gate!r}")
        self.of_gate = of_gate
        self._of = OrderFlowGate() if (of_gate != "off" or spacing_mode == "vp") else None
        self._of_reading = None
        self.of_blocked_bars = 0
        self.of_exits = 0
        # footprint gate state (fp_buy / fp_exit)
        self.fp_edge_frac: float = 0.25  # "near the edge" = within 25% of the value-area width
        self.fp_stack_min: int = 3  # stacked imbalance = ≥ 3 consecutive imbalanced levels
        self._fp_active: bool = False
        self._fp_breakdown: bool = False
        self.fp_activations = 0
        self.fp_deactivations = 0

        # D4: per-order cap on top of dynamic sizing (0 = no cap)
        self.order_size_usdt = float(order_size_usdt or 0.0)
        # live: latest exchange free balances (None = unknown → budget only)
        self._exchange_spot_free: Optional[float] = None
        self._exchange_futures_free: Optional[float] = None
        self._balances_dirty: bool = True
        self._current_bar_ts: Optional[int] = None

        # Grid config
        self.grid_levels = int(grid_levels)
        self.atr_multiplier = float(atr_multiplier)
        self.spot_fee_rate: float = 0.001
        self.grid_prices: List[float] = []
        self.grid_filled: Dict[float, bool] = {}  # grid_price -> bool
        self.grid_group_id: Optional[str] = None
        self.grid_spacing: float = 0.0  # ระยะห่าง grid ปัจจุบัน (ใช้ทั้ง init+recalc)

        # >>> NEW: flag สำหรับ recenter ที่รอ hedge ทำงานก่อน <<<
        self.pending_recenter: Optional[dict] = None

        # Recovery mode after hedge SL + heavy drawdown
        # Trigger when spot_unrealized ~ 15% of initial_capital
        # Exit when drawdown improves to ~5%
        self.recovery_drawdown_trigger_ratio: float = 0.15
        self.recovery_drawdown_exit_ratio: float = 0.05
        self.recovery_mode: bool = False

        # tuning parameter สำหรับ recalc
        self.vol_up_ratio: float = 1.5  # ATR14 > ATR28 * 1.5 → ถือว่าผันผวนสูง
        self.vol_down_ratio: float = 0.7  # ATR14 < ATR28 * 0.7 → ถือว่านิ่งลง
        self.drift_k: float = 2.5  # price เลยกรอบเดิม k ช่อง → recenter ใหม่

        # state runtime
        self.positions: List[Position] = []
        self.realized_grid_profit: float = 0.0
        self.prev_close: Optional[float] = None

        # ==== HEDGE CONFIG (เน้นรักษาเงินต้น) ====
        self.hedge_size_ratio: float = 0.5  # hedge 50% ของ net spot เป็นเป้า max
        self.hedge_leverage: int = 2  # leverage ฝั่ง futures (เอาไปใช้ใน I/O layer)
        self.hedge_open_k_atr: float = 0.5  # เปิด hedge เพิ่มเมื่อหลุด lowest - 0.5*ATR
        self.hedge_tp_ratio: float = 0.05  # TP hedge เมื่อกำไร hedge ~ 5% ของ spot unrealized loss
        self.hedge_sl_ratio: float = 0.1  # SL hedge เมื่อขาดทุน ~ 10% ของ spot unrealized loss
        self.min_hedge_notional: float = 5.0  # notional ขั้นต่ำของ hedge (กัน dust)
        self.hedge_max_loss_ratio: float = 1.0  # max hedge loss relative to |spot loss|
        self.hedge_min_hold_ms: int = 5 * 60 * 1000  # hold time before reversal cut

        # EMA ที่ใช้ filter
        self.ema_fast_period: int = 14
        self.ema_mid_period: int = 50
        self.ema_slow_period: int = 200

        # เก็บสถานะ hedge ปัจจุบัน (short futures)
        # {"qty": float, "entry": float, "timestamp": int}
        self.hedge_position: Optional[dict] = None

        # symbol ฝั่ง futures (ถ้าไม่เหมือน spot ค่อย override ใน subclass)
        self.futures_symbol: str = self.symbol_future

        # DB
        self.grid_db = GridState()
        self.ohlcv_db = OhlcvData()
        self.spot_orders_db = SpotOrders()
        self.futures_db = FuturesOrders()
        self.acc_balance_db = AccountBalance()

        self.logger = logger if logger is not None else Logger()
        self.util = Util()
        self.logger.log(
            f"[BaseGridStrategy] Init mode={mode}, symbol={symbol}, capital={self.total_capital}, reserve capital= {self.reserve_capital}, intial margin={self.futures_available_margin}, grid_levels={grid_levels}, atr_multiplier={atr_multiplier}, reserve_ratio={reserve_ratio}",
            level="INFO",
        )

    # ------------------------------------------------------------------
    # Common Logic
    # ------------------------------------------------------------------
    def _calc_atr_ema_from_df(self, df: pd.DataFrame, atr_periods: Tuple[int, ...] = (14, 28), ema_periods: Tuple[int, ...] = (14, 28, 50, 100, 200)) -> Dict[str, float]:
        """
        รับ df (ที่มี high, low, close ครบ และรวมแท่งปัจจุบันแล้ว)
        คืนค่าตัวชี้วัดล่าสุดของแท่งสุดท้าย:
        - tr
        - atr_<period>
        - ema_<period>
        """

        if df.empty:
            # ไม่มีข้อมูลเลย → คืน 0 ไปก่อน
            vals: Dict[str, float] = {"tr": 0.0}
            for p in atr_periods:
                vals[f"atr_{p}"] = 0.0
            for p in ema_periods:
                vals[f"ema_{p}"] = 0.0
            return vals

        # 1) TR series
        tr_series = atr_calc._calc_tr_series(df)
        tr_last = float(tr_series.iloc[-1])

        result: Dict[str, float] = {"tr": tr_last}

        # 2) ATR
        for p in atr_periods:
            if len(tr_series) >= p:
                atr_val = float(tr_series.rolling(p).mean().iloc[-1])
            else:
                atr_val = float(tr_series.mean())  # หรือ 0.0 แล้วแต่สไตล์คุณ
            result[f"atr_{p}"] = atr_val

        # 3) EMA (ใช้ pandas ewm จาก close ทั้งชุด)
        close = df["close"].astype(float)
        for p in ema_periods:
            ema_last = float(close.ewm(span=p, adjust=False).mean().iloc[-1])
            result[f"ema_{p}"] = ema_last

        return result

    def _calc_atr_ema(self, timestamp: float, open: float, close: float, high: float, low: float, volume: float, hist_df: Optional[pd.DataFrame] = None) -> int:
        """
        Common Engine:
        - TR
        - ATR(14, 28)
        - EMA(14, 28, 50, 100, 200)
        Insert into ohlcv_db

        แหล่งข้อมูล:
        - ถ้า hist_df ไม่ว่าง → ใช้ hist_df (จากไฟล์ backtest) + append แท่งปัจจุบัน
        - ถ้า hist_df ว่าง → ใช้ history จาก DB แล้วต่อท้ายแท่งปัจจุบัน
        """
        # ------------------------------------------------------------------
        # 1) Prepare DataFrame source
        # ------------------------------------------------------------------
        if hist_df is not None and not hist_df.empty:
            # add hist_df from backtest + append the current row with timestamp, open, high, low, close, volume
            hist = hist_df.rename(
                columns={
                    "Open": "open",
                    "High": "high",
                    "Low": "low",
                    "Close": "close",
                    "Volume": "volume",
                }
            ).copy()

            # ensure numeric
            for c in ["open", "high", "low", "close", "volume"]:
                if c in hist.columns:
                    hist[c] = hist[c].astype(float)

            current_row = pd.DataFrame([{"open": float(open), "high": float(high), "low": float(low), "close": float(close), "volume": float(volume)}], index=[timestamp])  # ใช้ timestamp เป็น index

            df_src = pd.concat([hist, current_row], axis=0)
        else:
            # เคส live หรือไม่มี hist_df → ใช้ DB แทน
            hist = self.ohlcv_db.get_recent_ohlcv(self.symbol, 200)

            current_row = pd.DataFrame([{"time": timestamp, "open": float(open), "high": float(high), "low": float(low), "close": float(close), "volume": float(volume)}]).set_index("time")

            if hist is not None and not hist.empty:
                # ensure numeric
                for c in ["open", "high", "low", "close", "volume"]:
                    if c in hist.columns:
                        hist[c] = hist[c].astype(float)

                # DB returns newest-first: sort oldest-first and drop a stored copy of the
                # current bar so TR/ATR/EMA run on a correctly ordered series
                if "timestamp" in hist.columns:
                    hist = hist[hist["timestamp"] != int(timestamp)].sort_values("timestamp").set_index("timestamp")

                df_src = pd.concat([hist[["open", "high", "low", "close", "volume"]], current_row], axis=0)
            else:
                df_src = current_row

        # ------------------------------------------------------------------
        # 2) คำนวณ TR / ATR / EMA จาก df_src
        # ------------------------------------------------------------------
        vals = self._calc_atr_ema_from_df(df_src)

        tr = float(vals["tr"])
        atr_14 = float(vals["atr_14"])
        atr_28 = float(vals["atr_28"])
        ema_14 = float(vals["ema_14"])
        ema_28 = float(vals["ema_28"])
        ema_50 = float(vals["ema_50"])
        ema_100 = float(vals["ema_100"])
        ema_200 = float(vals["ema_200"])

        # ------------------------------------------------------------------
        # 3) INSERT ลง DB (1 row ของแท่งปัจจุบัน)
        # ------------------------------------------------------------------
        rowcount = self.ohlcv_db.insert_ohlcv_data(
            symbol=self.symbol,
            timestamp=int(timestamp),
            open=float(open),
            high=float(high),
            low=float(low),
            close=float(close),
            volume=float(volume),
            tr=float(tr),
            atr_14=float(atr_14),
            atr_28=float(atr_28),
            ema_14=float(ema_14),
            ema_28=float(ema_28),
            ema_50=float(ema_50),
            ema_100=float(ema_100),
            ema_200=float(ema_200),
        )

        return rowcount

    def _maybe_recenter_grid(self, timestamp_ms: int, price: float, atr_14: float, atr_28: float) -> None:
        """
        Decision layer for hard recenter.
        - check grid existence
        - drift / fill ratio
        - hedge PnL guard (skip if hedge loss)
        """
        if not self.grid_prices:
            return

        # a downtrend recenter is already waiting for the hedge (see _manage_hedge_exit);
        # do not start another one (it would sell half of the remaining spot every bar)
        if self.pending_recenter is not None:
            return

        spacing = self.grid_spacing
        if spacing <= 0 and len(self.grid_prices) >= 2:
            spacing = float(self.grid_prices[1] - self.grid_prices[0])
        if spacing <= 0 and atr_14 > 0:
            spacing = atr_14 * self.atr_multiplier
        if spacing <= 0:
            return

        lowest = min(self.grid_prices)
        highest = max(self.grid_prices)

        # state of usage
        filled_levels = sum(1 for p in self.grid_prices if self.grid_filled.get(p, False))
        fill_ratio = filled_levels / len(self.grid_prices) if self.grid_prices else 0.0

        need_recenter = False
        if price > highest + spacing * self.drift_k or price < lowest - spacing * self.drift_k:
            need_recenter = True
        elif fill_ratio > 0.7:
            need_recenter = True
        elif getattr(self, "spacing_mode", "atr") == "vp" and self._vp_moved(spacing):
            need_recenter = True

        if not need_recenter:
            return

        # ดึง row + ตรวจ trend
        last = self.ohlcv_db.get_recent_ohlcv(self.symbol, 1)
        if last is None or last.empty:
            return

        row = last.iloc[-1].to_dict()
        trend = self._get_trend_direction(row, price)

        # ===============================
        # 1) DOWNTREND:
        #    - cancel buy ที่ยังไม่ fill
        #    - ขาย spot ครึ่งหนึ่ง + เปิด hedge ให้ cover loss
        #    - ทำ "pending recenter" ไว้ → ให้ hedge จัดการต่อ
        # ===============================
        if trend == "down":
            self._recenter_downtrend(timestamp_ms, price, atr_14, atr_28, row)

            if self.hedge_position is None:
                # F19(a), replaces D1 "keep current grid": no hedge could be opened (spot-only mode, no spot left,
                # no margin, notional too small) → nothing to wait for. Rebuild the grid at the current price
                # (remaining positions are kept); keeping the old grid would re-trigger this recenter on the next
                # bar and sell half of the remaining spot again.
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] recenter DOWN: no hedge open, rebuild grid at {price:.4f}",
                    level="INFO",
                )
                self._rebuild_grid(timestamp_ms, price, atr_14, atr_28, reason="RECENTER_DOWN_NO_HEDGE")
                return

            # mark ว่ามี recenter รออยู่ ให้ hedge เป็นคน trigger ทีหลัง
            self.pending_recenter = {
                "initiated_at": timestamp_ms,
                "reason": "DOWN_TREND",
            }
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] recenter DOWN pending (wait hedge PnL > 0)",
                level="INFO",
            )
            return

        # ===============================
        # 2) UPTREND:
        #    - ไม่ hedge ใหม่
        #    - ขายเฉพาะ spot ที่กำไร
        #    - ปิด grid เก่า + เปิด lower grid ใหม่ทันที
        # ===============================
        if trend == "up":
            self._recenter_uptrend(timestamp_ms, price, atr_14, atr_28)
            # path นี้ recenter เสร็จแล้วในตัวเอง ไม่ต้องเรียก _do_full_recenter
            return

        # ===============================
        # 3) SIDEWAYS / FALLBACK:
        #    ถ้าไม่ได้ชัดว่า up/down → ใช้ full recenter ปกติ
        #    พร้อม hedge guard: ถ้ามี hedge แล้วกำลังขาดทุนจะไม่ recenter
        # ===============================
        if self.hedge_position:
            h = self.hedge_position
            hedge_pnl = (float(h["entry"]) - self._hedge_price(price)) * float(h["qty"])
            if hedge_pnl < 0:
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] skip recenter due hedge loss (pnl={hedge_pnl:.4f})", level="INFO")
                return

        self._do_full_recenter(timestamp_ms=timestamp_ms, price=price, atr_14=atr_14, atr_28=atr_28)

    def _rebuild_grid(self, timestamp_ms: int, price: float, atr_14: float, atr_28: float, reason: str) -> None:
        """Deactivate the current grid group and build a new lower grid at `price`; positions are not touched."""
        old_group = self.grid_group_id
        if old_group:
            try:
                self.grid_db.deactivate_group(symbol=self.symbol, group_id=old_group, reason=reason)
            except Exception as e:
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] deactivate_group error: {e}", level="ERROR")
            try:
                self.spot_orders_db.close_open_orders_by_group(symbol=self.symbol, grid_id=old_group, reason=reason)
            except Exception as e:
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [SPOT] close_open_orders_by_group error: {e}", level="ERROR")
        prior = self.grid_spacing
        self.grid_prices, self.grid_filled, self.grid_group_id, self.grid_spacing = [], {}, None, 0.0
        spacing = self._compute_recenter_spacing(price=price, atr_14=atr_14, atr_28=atr_28, prior_spacing=prior)
        self._init_lower_grid(timestamp_ms=timestamp_ms, base_price=price, atr=atr_14, spacing_override=spacing)

    def _rebuild_after_dropped_pending(self, timestamp_ms: int, price: float, had_pending: bool, reason: str) -> None:
        """
        F19(b): a hedge exit (MAX_LOSS / TP / SL_REVERSAL / REVERSAL_CUT / NO_SPOT) cleared a pending downtrend
        recenter before it was fulfilled. Rebuild the grid at this bar's price so the old grid cannot re-trigger
        the downtrend half-sell on the next bar. Positions are kept; nothing is sold here.
        """
        if not had_pending or self.hedge_position is not None or self.pending_recenter is not None or not self.grid_prices:
            return
        atr_14 = atr_28 = 0.0
        atr_problem = ""
        try:
            last = self.ohlcv_db.get_recent_ohlcv(self.symbol, 1)
            if last is not None and not last.empty:
                row = last.iloc[-1].to_dict()
                atr_14 = float(row.get("atr_14", 0.0) or 0.0)
                atr_28 = float(row.get("atr_28", 0.0) or 0.0)
            else:
                atr_problem = "no ATR row stored"
        except Exception as e:
            atr_problem = f"ATR read error: {e}"
        if atr_14 <= 0 and not atr_problem:
            atr_problem = "ATR14 is 0"
        if atr_problem:
            # F23: the rebuild still happens, with the prior spacing (or 3% of price); make the fallback visible
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] rebuild after hedge exit: {atr_problem}; spacing falls back to prior={self.grid_spacing:.4f} or 3% of price",
                level="WARN",
            )
        self.logger.log(
            f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] recenter DOWN dropped by hedge {reason}: rebuild grid at {price:.4f}",
            level="INFO",
        )
        self._rebuild_grid(timestamp_ms, price, atr_14, atr_28, reason=f"RECENTER_DOWN_HEDGE_{reason}")

    def _vp_moved(self, spacing: float) -> bool:
        """vp grids recenter when VAL or VAH moved by more than one spacing since the grid was built."""
        r = getattr(self, "_of_reading", None)
        va = getattr(self, "_grid_va", None)
        if r is None or va is None or r.state == "warmup" or spacing <= 0:
            return False
        return abs(r.val - va[0]) > spacing or abs(r.vah - va[1]) > spacing

    def _recalc_spacing_if_needed(self, atr_14: float, atr_28: float, curr_spacing: float) -> float:
        """
        Soft adjust spacing logic using ATR regime.
        - ใช้ ATR14 เทียบกับ ATR28 เพื่อตัดสินใจว่าจะขยาย/หด grid หรือไม่
        - ถ้าไม่เปลี่ยนถือว่าใช้ spacing เดิม
        """
        if atr_14 <= 0 or atr_28 <= 0 or not self.grid_prices:
            return curr_spacing

        # old_spacing: ใช้อันที่เคยเซ็ตไว้ ถ้าไม่มีลองคำนวณจาก grid จริง
        old_spacing = curr_spacing
        if old_spacing <= 0 and len(self.grid_prices) >= 2:
            old_spacing = float(self.grid_prices[1] - self.grid_prices[0])

        if old_spacing <= 0:
            # fallback ถ้ายังไม่มีอะไรเลย
            old_spacing = atr_14 * self.atr_multiplier

        new_spacing = 0.0
        # volatility regime
        if atr_14 > atr_28 * self.vol_up_ratio:
            # ตลาดผันผวนมาก → ขยายระยะห่าง grid
            new_spacing = atr_14 * self.atr_multiplier * 2.0
        elif atr_14 < atr_28 * self.vol_down_ratio:
            # ตลาดสงบ → หด grid ลง
            new_spacing = atr_14 * self.atr_multiplier * 1.0

        if new_spacing <= 0:
            return old_spacing
        else:
            return new_spacing

    def _init_lower_grid(self, timestamp_ms: int, base_price: float, atr: float, spacing_override: Optional[float] = None) -> None:
        """
        Create LOWER-only grid (the requirement USDT-only buy low and sell high at the base price)
        """
        vp_levels = self._vp_grid_levels(base_price) if getattr(self, "spacing_mode", "atr") == "vp" else None
        if vp_levels is not None:
            spacing, levels = vp_levels
            self.grid_spacing = float(spacing)
            self.grid_prices = levels
        else:
            spacing = spacing_override if spacing_override and spacing_override > 0 else None
            if spacing is None:
                if atr <= 0:
                    spacing = base_price * 0.03  # fallback 3%, If the ATR value is less than 0
                else:
                    spacing = atr * self.atr_multiplier

            # เก็บ spacing ปัจจุบันไว้ใช้ตอน recalc
            self.grid_spacing = float(spacing)

            # คำนวณราคากริดด้านล่าง
            self.grid_prices = [round(base_price - spacing * (i + 1), 4) for i in range(self.grid_levels)]

        self.grid_prices = sorted(self.grid_prices)
        self.grid_group_id = self.util.generate_order_id(action="INIT")
        self.grid_filled = {p: False for p in self.grid_prices}

        # bar time (UTC), not wall clock, so backtest rows carry the simulated date
        bar_dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        now_date = bar_dt.strftime("%Y-%m-%d")
        now_time = bar_dt.strftime("%H:%M:%S")
        now_dt = bar_dt.strftime("%Y-%m-%d %H:%M:%S")
        for price in self.grid_prices:
            item = {
                "symbol": self.symbol,
                "grid_price": price,
                "use_status": "Y",
                "group_id": self.grid_group_id,
                "base_price": float(base_price),
                "spacing": float(spacing),
                "date": now_date,
                "time": now_time,
                "create_date": now_dt,
                "status": "open",
            }
            self.grid_db.save_state(item)

        self.logger.log(f"Date {self.util.timemstamp_ms_to_date(timestamp_ms)} - Grid initialized (LOWER only) base={base_price}, group={self.grid_group_id}, prices={self.grid_prices}", level="INFO")

    def _vp_grid_levels(self, price: float) -> Optional[Tuple[float, List[float]]]:
        """
        spacing_mode=vp: (spacing, buy levels) from the current value area; None while the profile warms up
        (the caller then falls back to ATR spacing). Levels are VAL + k·spacing strictly below price.
        """
        r = getattr(self, "_of_reading", None)
        if r is None or r.state == "warmup" or r.vah <= r.val:
            return None
        spacing = (r.vah - r.val) / max(1, self.grid_levels)
        levels = [round(r.val + k * spacing, 4) for k in range(self.grid_levels) if r.val + k * spacing < price]
        self._grid_va = (float(r.val), float(r.vah))
        return float(spacing), levels

    def _compute_recenter_spacing(self, price: float, atr_14: float, atr_28: float, prior_spacing: float = 0.0) -> float:
        """
        Hard recenter spacing logic using ATR regime.
        """
        spacing = 0.0
        if atr_14 > 0:
            base = atr_14 * self.atr_multiplier
            if atr_28 > 0:
                ratio = atr_14 / atr_28
                if ratio >= self.vol_up_ratio:
                    spacing = base * 1.3
                elif ratio <= self.vol_down_ratio:
                    spacing = base * 0.8
                else:
                    spacing = base
            else:
                spacing = base
        else:
            spacing = prior_spacing if prior_spacing and prior_spacing > 0 else 0.0

        if spacing <= 0:
            spacing = price * 0.03

        return float(spacing)

    def _recenter_downtrend(self, timestamp_ms: int, price: float, atr_14: float, atr_28: float, row: dict) -> None:
        """
        Downtrend recenter flow:

        1) ยกเลิก BUY orders ที่ยังไม่ถูก fill ทั้งหมดใน grid group ปัจจุบัน
        2) รวม spot ทั้งหมด แล้วขายออก "ครึ่งหนึ่ง" (reduce exposure)
           - ใช้ _io_place_spot_sell เดิม แต่สร้าง Position ชั่วคราวเพื่อ partial close
        3) หลังขายครึ่งหนึ่ง → คำนวณ hedge ให้ cover net spot ที่เหลือ (target_ratio ~ 1.0)
        4) ไม่ทำ full recenter ทันที แต่ set self.pending_recenter
           ให้รอ _manage_hedge_exit() เรียก _do_full_recenter เมื่อ hedge PnL >= 0
        """

        # 1) ปิด BUY orders ที่ยังไม่ถูก fill ทั้งหมดใน grid ปัจจุบัน
        if self.grid_group_id:
            try:
                closed = self.spot_orders_db.close_open_orders_by_group(symbol=self.symbol, grid_id=self.grid_group_id, reason="RECENTER_DOWN_TREND_CANCEL_BUYS")
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[GRID] recenter_downtrend: cancel open BUY orders count={closed}", level="INFO")
            except Exception as e:
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[GRID] recenter_downtrend: close_open_orders_by_group error: {e}", level="ERROR")

        # 2) รวม spot qty ทั้งหมด
        total_qty = sum(p.qty for p in self.positions)
        if total_qty <= 0:
            # ไม่มี spot ให้จัดการ → แค่ mark pending_recenter ไว้ให้ hedge ทำงานต่อ
            self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " "[GRID] recenter_downtrend: no spot positions, skip SL half.", level="INFO")
            return

        # carry_all: keep all spot (no realized loss); the hedge below covers 100% of it
        target_sl_qty = 0.0 if self.recenter_mode == "carry_all" else total_qty * 0.5
        qty_to_sl = target_sl_qty

        # ขายจาก position ที่ entry สูงก่อน (เสี่ยงสุด)
        positions_sorted = sorted(self.positions, key=lambda p: p.entry_price, reverse=True)
        new_positions: List[Position] = []
        is_paper = self.mode in ("backtest", "forward_test")

        for p in positions_sorted:
            if qty_to_sl <= 1e-12:  # float residue after subtracting sold quantities
                # ไม่ต้องขายเพิ่มแล้ว เก็บ position ไว้ทั้งก้อน
                new_positions.append(p)
                continue

            sell_qty = min(p.qty, qty_to_sl)

            # --- partial sell through the shared executor (keeps the position if the sell fails) ---
            result = self._execute_spot_sell(timestamp_ms, p, sell_qty, price, tag="RECENTER_DOWN")
            if result is None:
                # ถ้าขายไม่สำเร็จ ยังเก็บ position เดิมไว้
                new_positions.append(p)
                continue
            sold_qty, pnl = result

            if is_paper:
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - "
                    f"[RECENTER_DOWN][PAPER] partial SELL qty={sold_qty:.4f} @ {price:.4f}, "
                    f"entry={p.entry_price:.4f}, pnl={pnl:.4f}, "
                    f"total_realized={self.realized_grid_profit:.4f}",
                    level="INFO",
                )

            qty_to_sl -= sold_qty

            # ถ้าเหลือบางส่วนของ position เดิม → เก็บกลับเข้า new_positions
            leftover = self._remaining_after_sell(p, sold_qty, price)
            if leftover is not None:
                new_positions.append(leftover)

        self.positions = new_positions

        # 3) หลังจากขายครึ่งหนึ่ง → คำนวณ hedge size ให้ cover net spot ที่เหลือ
        remaining_qty = sum(p.qty for p in self.positions)
        if remaining_qty <= 0:
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " "[RECENTER_DOWN] no remaining spot after SL half, skip hedge scale-in.",
                level="INFO",
            )
            return

        try:
            self._ensure_hedge_ratio(
                timestamp_ms=timestamp_ms,
                target_ratio=1.0,  # hedge ประมาณ 100% ของ net spot ที่เหลือ
                price=price,
                net_spot_qty=remaining_qty,
                reason="SELL",
            )
        except Exception as e:
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[RECENTER_DOWN] ensure_hedge_ratio error: {e}",
                level="ERROR",
            )

    def _recenter_uptrend(self, timestamp_ms: int, price: float, atr_14: float, atr_28: float) -> None:
        """
        UPTREND recenter flow:

        0) ไม่เปิด hedge ใหม่
        1) ถ้ามี hedge เดิมและกำไร/ไม่ขาดทุน → ปิดก่อน
        2) ขาย spot ที่มีกำไรทั้งหมด (lock profit)
        3) deactivate grid เก่า + cancel open orders ทั้งหมดของ group เดิม
        4) reset in-memory grid แล้วสร้าง lower-only grid ใหม่ตาม ATR
        """

        # 0) ไม่เปิด hedge ใหม่ใน path นี้

        # ถ้ามี hedge position ค้างอยู่ และกำไร/ไม่ขาดทุน -> ปิดทิ้งไปก่อน
        if self.hedge_position:
            h = self.hedge_position
            hedge_pnl = (float(h["entry"]) - self._hedge_price(price)) * float(h["qty"])
            if hedge_pnl >= 0:
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[RECENTER_UP] close existing hedge with pnl={hedge_pnl:.4f}",
                    level="INFO",
                )
                self._close_hedge(
                    timestamp_ms=timestamp_ms,
                    price=price,
                    reason="UPTREND_RECENTER_CLOSE_HEDGE",
                )

        # 1) ขาย spot ที่มีกำไรทั้งหมด
        is_paper = self.mode in ("backtest", "forward_test")
        new_positions: List[Position] = []

        for p in self.positions:
            unreal = (price - p.entry_price) * p.qty
            if unreal > 0:
                # ขายเอากำไร
                result = self._execute_spot_sell(timestamp_ms, p, p.qty, price, tag="RECENTER_UP")
                if result is None:
                    # ถ้าขายไม่สำเร็จ → ยังเก็บ position ไว้
                    new_positions.append(p)
                    continue
                sold_qty, pnl = result
                leftover = self._remaining_after_sell(p, sold_qty, price)
                if leftover is not None:
                    new_positions.append(leftover)
                if is_paper:
                    self.logger.log(
                        f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - "
                        f"[RECENTER_UP][PAPER] SELL profitable pos entry={p.entry_price:.4f}, "
                        f"qty={p.qty:.4f}, pnl={pnl:.4f}, total_realized={self.realized_grid_profit:.4f}",
                        level="INFO",
                    )
            else:
                new_positions.append(p)

        self.positions = new_positions

        # 2) Deactivate grid เก่า + close open orders ทั้งหมดของ group เดิม
        old_group = self.grid_group_id
        if old_group:
            try:
                deact = self.grid_db.deactivate_group(
                    symbol=self.symbol,
                    group_id=old_group,
                    reason="RECENTER_UP",
                )
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[GRID] recenter_uptrend: deactivate_group group={old_group}, rows={deact}",
                    level="INFO",
                )
            except Exception as e:
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[GRID] recenter_uptrend deactivate_group error: {e}",
                    level="ERROR",
                )

            try:
                closed_spot = self.spot_orders_db.close_open_orders_by_group(
                    symbol=self.symbol,
                    grid_id=old_group,
                    reason="RECENTER_UP",
                )
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[SPOT] recenter_uptrend: cancel open orders group={old_group}, count={closed_spot}",
                    level="INFO",
                )
            except Exception as e:
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[SPOT] recenter_uptrend close_open_orders_by_group error: {e}",
                    level="ERROR",
                )

            try:
                closed_fut = self.futures_db.close_open_orders_by_group(
                    symbol=self.symbol_future,
                    reason="RECENTER_UP",
                )
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[FUTURES] recenter_uptrend: close_open_orders_by_group symbol={self.symbol_future}, count={closed_fut}",
                    level="INFO",
                )
            except Exception as e:
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[FUTURES] recenter_uptrend close_open_orders_by_group error: {e}",
                    level="ERROR",
                )

        # 3) Reset in-memory grid แต่ไม่ยุ่งกับ spot ขาดทุนที่เหลือ
        self.grid_prices = []
        self.grid_filled = {}
        self.grid_group_id = None
        self.grid_spacing = 0.0
        # self.hedge_position น่าจะถูกปิดไปแล้วด้านบน ถ้า pnl >= 0

        # 4) สร้าง lower-only grid ใหม่ตาม ATR เหมือนเดิม
        new_spacing = self._compute_recenter_spacing(
            price=price,
            atr_14=atr_14,
            atr_28=atr_28,
            prior_spacing=self.grid_spacing,
        )
        self._init_lower_grid(
            timestamp_ms=timestamp_ms,
            base_price=price,
            atr=atr_14,
            spacing_override=new_spacing,
        )

    def _do_full_recenter(self, timestamp_ms: int, price: float, atr_14: float, atr_28: float) -> None:
        """
        Execute full recenter pipeline:
        - close hedge if non-negative PnL
        - rebalance spot using hedge profit
        - liquidate remaining spot to free USDT
        - deactivate old grid and open orders
        - build new lower-only grid using ATR regime spacing
        """
        old_group = self.grid_group_id
        prior_spacing = self.grid_spacing

        # -------- Hedge management --------
        if self.hedge_position:
            h = self.hedge_position
            hedge_qty = float(h["qty"])
            hedge_entry = float(h["entry"])
            hedge_pnl = (hedge_entry - self._hedge_price(price)) * hedge_qty  # short

            if hedge_pnl < 0:
                # safety guard already checked, but double-check
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE] skip recenter due hedge loss: pnl={hedge_pnl:.4f}", level="INFO")
                return

            self._close_hedge(timestamp_ms=timestamp_ms, price=price, reason="RECENTER")
            if self.hedge_position is not None:
                # close failed on the exchange (live) → do not liquidate spot / reset the grid this bar
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [RECENTER] abort: hedge close failed", level="ERROR")
                return

            # use hedge profit to rebalance spot
            try:
                self._rebalance_spot_after_hedge(timestamp_ms=timestamp_ms, hedge_pnl=hedge_pnl, price=price)
            except Exception as e:
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE] rebalance spot error: {e}", level="ERROR")

        # -------- Force close remaining spot --------
        remaining_positions: List[Position] = []
        carry = self.recenter_mode in ("carry", "carry_all")
        for pos in self.positions:
            if carry and price <= pos.entry_price:
                # Option A: never realize a spot loss on recenter; the position keeps its own target
                remaining_positions.append(pos)
                continue
            result = self._execute_spot_sell(timestamp_ms, pos, pos.qty, price, tag="RECENTER")
            if result is None:
                remaining_positions.append(pos)
                continue
            leftover = self._remaining_after_sell(pos, result[0], price)
            if leftover is not None:
                remaining_positions.append(leftover)

        self.positions = remaining_positions

        # -------- Deactivate old grid + orders --------
        if old_group:
            try:
                self.grid_db.deactivate_group(symbol=self.symbol, group_id=old_group, reason="RECENTER")
            except Exception as e:
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] deactivate_group error: {e}", level="ERROR")
            try:
                self.spot_orders_db.close_open_orders_by_group(symbol=self.symbol, grid_id=old_group, reason="RECENTER")
            except Exception as e:
                self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [SPOT] close_open_orders_by_group error: {e}", level="ERROR")

        try:
            self.futures_db.close_open_orders_by_group(symbol=self.symbol_future, reason="RECENTER")
        except Exception as e:
            self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [FUTURES] close_open_orders_by_group error: {e}", level="ERROR")

        # reset in-memory grid/hedge
        self.grid_prices = []
        self.grid_filled = {}
        self.grid_group_id = None
        self.grid_spacing = 0.0
        self.hedge_position = None

        # -------- Build new grid --------
        new_spacing = self._compute_recenter_spacing(price=price, atr_14=atr_14, atr_28=atr_28, prior_spacing=prior_spacing)
        self._init_lower_grid(timestamp_ms=timestamp_ms, base_price=price, atr=atr_14, spacing_override=new_spacing)

        self.logger.log(
            f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] recentered → new group={self.grid_group_id}, spacing={new_spacing:.6f}, prices={self.grid_prices}",
            level="INFO",
        )

    def on_candle(self, timestamp_ms: int, open_price: float, high: float, low: float, close: float, volume: float, hist_df: Optional[pd.DataFrame] = None) -> Optional[dict]:
        """
        Thin wrapper for candle ingestion to match tests/helpers; delegates to on_bar and
        returns the latest indicator row if available.
        """
        self.on_bar(timestamp_ms, open_price, high, low, close, volume, hist_df=hist_df)
        if not hasattr(self, "ohlcv_db") or self.ohlcv_db is None:
            return None
        last = self.ohlcv_db.get_recent_ohlcv(self.symbol, 1)
        if last is None or last.empty:
            return None
        return last.iloc[-1].to_dict()

    def on_bar(self, timestamp_ms: int, open_price: float, high: float, low: float, close: float, volume: float, hist_df: Optional[pd.DataFrame] = None, taker_buy_volume: Optional[float] = None, bar_features: Optional[dict] = None) -> None:
        self._current_bar_ts = int(timestamp_ms)
        try:
            self._on_bar(timestamp_ms, open_price, high, low, close, volume, hist_df, taker_buy_volume, bar_features)
        finally:
            self._persist_state()

    def _on_bar(self, timestamp_ms: int, open_price: float, high: float, low: float, close: float, volume: float, hist_df: Optional[pd.DataFrame] = None, taker_buy_volume: Optional[float] = None, bar_features: Optional[dict] = None) -> None:

        # ===============================================================
        # 1) Update OHLCV + ATR/EMA → INSERT into DB
        # ===============================================================
        self._calc_atr_ema(
            timestamp=timestamp_ms,
            open=open_price,
            close=close,
            high=high,
            low=low,
            volume=volume,
            hist_df=hist_df,
        )

        price = float(close)

        # order-flow gate reading for this bar (no-op when of_gate == "off")
        of = getattr(self, "_of", None)
        if of is not None:
            of.update(high, low, volume, taker_buy_volume)
            self._of_reading = of.read(price)
            if self.of_gate in ("fp_buy", "fp_exit"):
                self._fp_update(timestamp_ms, price, bar_features or {})

        # ===============================================================
        # 2) Load latest indicator row
        # ===============================================================
        last = self.ohlcv_db.get_recent_ohlcv(self.symbol, 1)
        if last is None or last.empty:
            return

        row = last.iloc[-1].to_dict()

        atr_14 = float(row.get("atr_14", 0.0) or 0.0)
        atr_28 = float(row.get("atr_28", 0.0) or 0.0)

        # Check if we can exit recovery mode when drawdown has improved
        self._maybe_exit_recovery_mode(timestamp_ms, price)

        # ===============================================================
        # 3) Load grid state (from DB → memory)
        # ===============================================================
        if not self.grid_prices:
            rows = self.grid_db.load_state_with_use_flgs(self.symbol, "Y")
            if rows:
                self.grid_prices = [float(r["grid_price"]) for r in rows]
                self.grid_group_id = rows[0]["group_id"]

                # grid_state has no per-level filled flag: a level is filled while an open position
                # of the same group holds it (positions are restored from strategy_state in live)
                held = {float(p.grid_price) for p in self.positions if p.group_id == self.grid_group_id}
                self.grid_filled = {float(r["grid_price"]): float(r["grid_price"]) in held for r in rows}

                if len(self.grid_prices) >= 2:
                    self.grid_spacing = float(self.grid_prices[1] - self.grid_prices[0])

        # ===============================================================
        # 4) Init grid (first run) OR Recalc grid
        # ===============================================================
        if not self.grid_prices:
            self._init_lower_grid(timestamp_ms=timestamp_ms, base_price=price, atr=atr_14)
        else:

            old_spacing = self.grid_spacing
            # vp spacing comes from the value area, not from the ATR regime
            new_spacing = old_spacing if getattr(self, "spacing_mode", "atr") == "vp" else self._recalc_spacing_if_needed(atr_14=atr_14, atr_28=atr_28, curr_spacing=old_spacing)

            # ต้องต่างกันมากกว่า 20% ถึงจะปรับ น้อยกว่านั้นจะไม่ปรับ เพื่อลด churn
            if old_spacing > 0 and abs(new_spacing - old_spacing) / old_spacing > 0.2:
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [GRID] spacing adjusted from {old_spacing:.4f} to {new_spacing:.4f} " f"(ATR14={atr_14:.4f}, ATR28={atr_28:.4f})",
                    level="INFO",
                )
                self.grid_spacing = new_spacing

            # ตรวจสอบ drift/fill → recenter แบบเต็มรูปแบบ
            self._maybe_recenter_grid(timestamp_ms=timestamp_ms, price=price, atr_14=atr_14, atr_28=atr_28)

        # order-flow exit: price fell out of the value area with selling pressure → leave the grid
        if getattr(self, "of_gate", "off") == "exit" and self._of_reading is not None and self._of_reading.state == "breakdown" and self.positions:
            self._of_exit(timestamp_ms, price)
        if getattr(self, "of_gate", "off") == "fp_exit" and getattr(self, "_fp_breakdown", False) and self.positions:
            self._of_exit(timestamp_ms, price)

        # ===============================================================
        # 5) Process BUY / SELL
        # ===============================================================
        self._process_buy_grid(timestamp_ms, price)
        self._process_sell_grid(timestamp_ms, price)

        # ===============================================================
        # 6) Hedge now requires ATR/EMA row → pass row dict
        # ===============================================================
        self._process_hedge(timestamp_ms, price, row)

    # ------------------------------------------------------------------
    # BUY logic
    # ------------------------------------------------------------------
    def _process_buy_grid(self, timestamp_ms: int, price: float) -> None:
        """
        ถ้าราคาลงมาชน grid และมีทุน → เปิด position
        """
        # order-flow gate: buy only while the market is balanced
        gate = getattr(self, "of_gate", "off")
        if gate in ("buy", "exit"):
            reading = getattr(self, "_of_reading", None)
            if reading is None or reading.state != "balanced":
                self.of_blocked_bars += 1
                return
        elif gate in ("fp_buy", "fp_exit"):
            if not getattr(self, "_fp_active", False):
                self.of_blocked_bars += 1
                return

        # If we are in recovery_mode, do not open new BUYs
        if getattr(self, "recovery_mode", False):
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " "[RECOVERY] skip grid BUY due to recovery_mode",
                level="INFO",
            )
            return

        # refresh available from DB (spot)
        try:
            self._io_refresh_balances()
        except Exception as e:
            self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [BAL] refresh spot available error: {e}", level="ERROR")

        # นับจำนวน grid ที่ยังไม่ถูกซื้อ
        remaining_slots = sum(1 for p in self.grid_prices if not self.grid_filled.get(p, False))
        if remaining_slots <= 0:
            return

        # calculate us order_size_usdt แบบ dynamic จาก remaining_slots
        order_size_usdt = self._compute_dynamic_order_size(remaining_slots)

        for level_price in self.grid_prices:
            filled = self.grid_filled.get(level_price, False)
            if price <= level_price and not filled:
                qty = round(order_size_usdt / level_price, 6)
                notional = level_price * qty
                fee = notional * self.spot_fee_rate
                total_cost = notional + fee

                spendable = self._spendable_spot()
                if spendable < total_cost:
                    self.logger.log(
                        f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - Skip BUY grid@{level_price}: insufficient capital "
                        f"(available={spendable:.4f}, required={total_cost:.4f})",
                        level="INFO",
                    )
                    continue

                try:
                    order_info = self._io_place_spot_buy(timestamp_ms=timestamp_ms, price=level_price, qty=qty, grid_id=self.grid_group_id)
                except Exception as e:
                    self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [BUY] grid@{level_price} order error: {e}", level="ERROR")
                    continue

                fill = self._spot_fill(order_info, qty, level_price)
                if fill is None:
                    self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [BUY] grid@{level_price} not filled", level="WARN")
                    continue

                if self._is_paper():
                    # paper fee model: spot_fee_rate on the notional, paid in quote
                    entry_price, qty = level_price, fill["qty"]
                else:
                    # live: real average price and fees; a base-asset fee reduces the held quantity
                    entry_price = fill["price"]
                    qty = fill["qty"] - fill["fee_base"]
                    notional = fill["quote"]
                    fee = fill["fee_quote"] + fill["fee_base"] * fill["price"]
                    total_cost = notional + fill["fee_quote"]
                    self._balances_dirty = True
                self.available_capital = max(0.0, self.available_capital - total_cost)

                # --- คำนวณ target ตาม ATR-based spacing ---
                # 1) ใช้ spacing ปัจจุบันที่มาจาก ATR * atr_multiplier
                spacing = getattr(self, "grid_spacing", 0.0)

                # 2) ถ้า spacing ยังไม่ถูกเซ็ต (เช่น เพิ่ง start) ให้ลองเดาจากระยะห่าง grid จริง
                if (not spacing) and len(self.grid_prices) >= 2:
                    spacing = abs(self.grid_prices[1] - self.grid_prices[0])

                # 3) ถ้ายังไม่มีข้อมูลเลย ค่อย fallback เป็น 2% (กันเคสฉุกเฉิน)
                if not spacing:
                    spacing = level_price * 0.02

                # target = entry + tp_spacings × spacing (ATR- or value-area-based)
                target = round(entry_price + spacing * float(getattr(self, "tp_spacings", 1.0)), 4)

                pos = Position(
                    symbol=self.symbol,
                    side="LONG",
                    entry_price=entry_price,
                    qty=qty,
                    grid_price=level_price,
                    target_price=target,
                    opened_at=timestamp_ms,
                    group_id=self.grid_group_id,
                    meta={"order": order_info},
                )

                self.positions.append(pos)
                self.grid_filled[level_price] = True
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - Grid BUY filled @ {entry_price} (level {level_price}) qty={qty}, target={target}, notional={notional}, fee={fee}, remaining_cap={self.available_capital}",
                    level="INFO",
                )
                self._persist_state()

                # Snapshot account_balance (It's support only in the backtest/forward_test mode.)
                self._snapshot_account_balance(timestamp_ms=timestamp_ms, current_price=price, side="BUY", notes=f"BUY @ {level_price}")

    # ------------------------------------------------------------------
    # SELL logic
    # ------------------------------------------------------------------
    def _process_sell_grid(self, timestamp_ms: int, price: float) -> None:
        """
        ถ้าราคาขึ้นถึง target ของ position → ขายออก

        - ใช้ target_price ที่ถูกตั้งตอน BUY จาก ATR-based spacing
        - backtest / forward_test:
            * สมมติว่า SELL fill ทันทีที่ราคา `price`
            * อัปเดต available_capital และ realized_grid_profit
            * snapshot account_balance ไว้ใช้วิเคราะห์ภายหลัง
        - live:
            * เรียก _io_place_spot_sell ให้ subclass ไปยิงคำสั่งจริง
            * ไม่อัปเดต available_capital / realized_grid_profit ตรง ๆ
              (ให้ไปดึงจาก exchange/DB ภายหลังเพื่อความตรง)
        """
        remaining_positions: List[Position] = []
        mode_tag = "PAPER" if self._is_paper() else "LIVE"

        for pos in self.positions:
            # ยังไม่ถึง target → ถือไว้ต่อ
            if price < pos.target_price:
                remaining_positions.append(pos)
                continue

            # ----- Trigger SELL ผ่าน I/O layer; settle from the fill (paper: spot_fee_rate on sells) -----
            result = self._execute_spot_sell(timestamp_ms, pos, pos.qty, price, tag="SELL")
            if result is None:
                # sell failed → keep the position, try again next bar
                remaining_positions.append(pos)
                continue
            sold_qty, pnl = result

            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [{mode_tag}] Grid SELL: entry={pos.entry_price}, "
                f"target={pos.target_price}, sell={price}, "
                f"qty={sold_qty}, pnl={pnl}, "
                f"total_realized={self.realized_grid_profit}",
                level="INFO",
            )

            leftover = self._remaining_after_sell(pos, sold_qty, price)
            if leftover is not None:
                # partial fill → keep the rest at the same target
                remaining_positions.append(leftover)
            else:
                # ----- ปลดล็อก grid level นี้ ให้เปิด BUY ใหม่ได้ -----
                self.grid_filled[pos.grid_price] = False

            # ----- snapshot account_balance (จะทำงานเฉพาะ backtest/forward_test) -----
            self._snapshot_account_balance(timestamp_ms=timestamp_ms, current_price=price, side="SELL", notes=f"SELL @ {price}")

        # เก็บเฉพาะ positions ที่ยังไม่ถึงเป้าหมาย
        changed = len(remaining_positions) != len(self.positions)
        self.positions = remaining_positions
        if changed:
            self._persist_state()

    def _is_paper(self) -> bool:
        return self.mode in ("backtest", "forward_test")

    def _settle_sell(self, entry_price: float, qty: float, price: float, fee: float = 0.0) -> float:
        """
        Budget accounting for any spot sell (grid TP, recenter, rebalance, emergency cut), all modes.
        cash += notional - fee, realized += pnl. In live, `price`/`qty`/`fee` come from the real fill and
        the budget is clamped to the exchange free balance at use time (see _spendable_spot).
        Returns the pnl of the sold quantity.
        """
        pnl = (float(price) - float(entry_price)) * float(qty) - float(fee)
        self.available_capital += float(price) * float(qty) - float(fee)
        self.realized_grid_profit += pnl
        return pnl

    # ------------------------------------------------------------------
    # Fill handling (paper and live share one contract, see design §3.0)
    # ------------------------------------------------------------------
    def _spot_fill(self, order: Optional[dict], req_qty: float, req_price: float) -> Optional[dict]:
        """
        Normalize the record returned by _io_place_spot_* into
        {"qty", "price", "quote", "fee_quote", "fee_base"}; None when nothing was filled.
        Paper modes without fill fields are treated as filled at the requested qty/price.
        """
        order = order or {}
        if "executed_qty" not in order:
            if not self._is_paper():
                return None
            return {"qty": float(req_qty), "price": float(req_price), "quote": float(req_qty) * float(req_price), "fee_quote": 0.0, "fee_base": 0.0}

        # a CANCELED/EXPIRED order can still be partially filled; only the executed quantity counts
        executed = Util._num(order.get("executed_qty"))
        if executed <= 0:
            return None
        quote = Util._num(order.get("cummulative_quote_qty"))
        price = quote / executed if quote > 0 else Util._num(order.get("price"), req_price)
        return {
            "qty": executed,
            "price": price,
            "quote": quote if quote > 0 else executed * price,
            "fee_quote": Util._num(order.get("fee_quote")),
            "fee_base": Util._num(order.get("fee_base")),
        }

    def _spot_dust_notional(self) -> float:
        """Remainders below this notional cannot be sold on the exchange and are dropped. 0 in paper modes."""
        return 0.0

    def _execute_spot_sell(self, timestamp_ms: int, position: Position, qty: float, price: float, tag: str) -> Optional[Tuple[float, float]]:
        """
        Sell `qty` of `position` through the I/O layer and settle the budget from the fill.
        Returns (sold_qty, pnl) or None when the sell failed / did not fill (caller keeps the position).
        """
        sell_pos = position if abs(qty - position.qty) < 1e-12 else Position(
            symbol=position.symbol,
            side=position.side,
            entry_price=position.entry_price,
            qty=qty,
            grid_price=position.grid_price,
            target_price=position.target_price,
            opened_at=position.opened_at,
            group_id=position.group_id,
            hedged=position.hedged,
            meta=position.meta,
        )
        try:
            order = self._io_place_spot_sell(timestamp_ms=timestamp_ms, position=sell_pos, sell_price=price)
        except Exception as e:
            self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [{tag}] spot sell error entry={position.entry_price}: {e}", level="ERROR")
            return None

        fill = self._spot_fill(order, qty, price)
        if fill is None:
            self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [{tag}] spot sell not filled entry={position.entry_price} qty={qty}", level="WARN")
            return None

        if self._is_paper():
            # paper fee model: spot_fee_rate on the sell notional, paid in quote (same rate as buys)
            fee = fill["qty"] * fill["price"] * float(self.spot_fee_rate)
        else:
            fee = fill["fee_quote"] + fill["fee_base"] * fill["price"]
        pnl = self._settle_sell(position.entry_price, fill["qty"], fill["price"], fee=fee)
        self._balances_dirty = True
        return fill["qty"], pnl

    def _remaining_after_sell(self, position: Position, sold_qty: float, price: float) -> Optional[Position]:
        """Position left after selling `sold_qty`; None if nothing (or only unsellable dust) remains."""
        remaining = float(position.qty) - float(sold_qty)
        if remaining <= 1e-12 or remaining * float(price) < self._spot_dust_notional():
            return None
        return Position(
            symbol=position.symbol,
            side=position.side,
            entry_price=position.entry_price,
            qty=remaining,
            grid_price=position.grid_price,
            target_price=position.target_price,
            opened_at=position.opened_at,
            group_id=position.group_id,
            hedged=position.hedged,
            meta=position.meta,
        )

    def _spendable_spot(self) -> float:
        """Spot budget cash, clamped to the exchange free balance when one is known (live)."""
        free = getattr(self, "_exchange_spot_free", None)
        return float(self.available_capital) if free is None else max(0.0, min(float(self.available_capital), float(free)))

    def _spendable_futures(self) -> float:
        """Futures budget margin, clamped to the exchange available margin when one is known (live)."""
        free = getattr(self, "_exchange_futures_free", None)
        return float(self.futures_available_margin) if free is None else max(0.0, min(float(self.futures_available_margin), float(free)))

    @staticmethod
    def _normalize_hedge_fill(result, req_qty: float) -> Optional[Tuple[float, float]]:
        """_io_open_hedge_short returns a price or {"price", "qty"}; return (price, qty) or None."""
        if result is None:
            return None
        if isinstance(result, dict):
            price = Util._num(result.get("price"))
            qty = Util._num(result.get("qty"), req_qty)
        else:
            price, qty = Util._num(result), float(req_qty)
        if price <= 0 or qty <= 0:
            return None
        return price, qty

    # ------------------------------------------------------------------
    # State persistence (live) – no-op hook in the base class
    # ------------------------------------------------------------------
    def _persist_state(self) -> None:
        return None

    def _state_snapshot(self) -> dict:
        return {
            "version": 1,
            "positions": [
                {
                    "symbol": p.symbol,
                    "side": p.side,
                    "entry_price": float(p.entry_price),
                    "qty": float(p.qty),
                    "grid_price": float(p.grid_price),
                    "target_price": float(p.target_price),
                    "opened_at": int(p.opened_at),
                    "group_id": p.group_id,
                    "hedged": bool(p.hedged),
                }
                for p in self.positions
            ],
            "hedge_position": self.hedge_position,
            "pending_recenter": self.pending_recenter,
            "recovery_mode": bool(self.recovery_mode),
            "available_capital": float(self.available_capital),
            "futures_available_margin": float(self.futures_available_margin),
            "realized_grid_profit": float(self.realized_grid_profit),
            "grid_group_id": self.grid_group_id,
            "grid_spacing": float(self.grid_spacing),
        }

    def _restore_state(self, state: dict) -> None:
        self.positions = [Position(**p) for p in state.get("positions", [])]
        self.hedge_position = state.get("hedge_position")
        self.pending_recenter = state.get("pending_recenter")
        self.recovery_mode = bool(state.get("recovery_mode", False))
        self.available_capital = float(state.get("available_capital", self.available_capital))
        self.futures_available_margin = float(state.get("futures_available_margin", self.futures_available_margin))
        self.realized_grid_profit = float(state.get("realized_grid_profit", 0.0))
        if state.get("grid_group_id"):
            self.grid_group_id = state["grid_group_id"]
        self.grid_spacing = float(state.get("grid_spacing", self.grid_spacing) or 0.0)

    def warmup_bar(self, timestamp_ms: int, open_price: float, high: float, low: float, close: float, volume: float) -> None:
        """Store a historical candle with indicators, without any trading (live backfill)."""
        self._calc_atr_ema(timestamp=timestamp_ms, open=open_price, close=close, high=high, low=low, volume=volume, hist_df=None)

    def _fp_update(self, timestamp_ms: int, price: float, f: dict) -> None:
        """
        Footprint state machine (docs/Grid-Order-Flow.md §2–3, fixed rules):
        - activate: bullish absorption on this bar while price is within edge_frac × width of VAL
        - deactivate: stacked BUY imbalances near VAH (breakout warning), stacked SELL imbalances near VAL
          (breakdown warning, also sets _fp_breakdown), or price more than edge_frac × width outside [VAL, VAH]
        """
        self._fp_breakdown = False
        r = self._of_reading
        if r is None or r.state == "warmup" or r.vah <= r.val:
            self._fp_active = False
            return

        def num(k):
            v = f.get(k)
            try:
                return float(v) if v is not None and v == v else 0.0
            except (TypeError, ValueError):
                return 0.0

        width = r.vah - r.val
        edge = self.fp_edge_frac * width
        near_low = abs(price - r.val) <= edge
        near_high = abs(price - r.vah) <= edge
        breakdown = num("fp_stack_sell") >= self.fp_stack_min and (near_low or price < r.val)
        breakout = num("fp_stack_buy") >= self.fp_stack_min and (near_high or price > r.vah)
        left_range = price < r.val - edge or price > r.vah + edge

        if self._fp_active and (breakdown or breakout or left_range):
            self._fp_active = False
            self._fp_breakdown = breakdown
            self.fp_deactivations += 1
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [FP] grid OFF ({'breakdown' if breakdown else 'breakout' if breakout else 'left range'}) price={price:.4f} VAL={r.val:.4f} VAH={r.vah:.4f}",
                level="INFO",
            )
        elif not self._fp_active and num("fp_bull_absorb") >= 1 and near_low and not breakdown:
            self._fp_active = True
            self.fp_activations += 1
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [FP] grid ON (bullish absorption near VAL) price={price:.4f} VAL={r.val:.4f} VAH={r.vah:.4f}",
                level="INFO",
            )
        elif not self._fp_active and breakdown:
            # breakdown while already off: still exit any positions left over (fp_exit)
            self._fp_breakdown = True

    def _of_exit(self, timestamp_ms: int, price: float) -> None:
        """Sell all spot positions on an order-flow breakdown (of_gate=exit). Failed sells keep the position."""
        r = self._of_reading
        kept: List[Position] = []
        for p in self.positions:
            result = self._execute_spot_sell(timestamp_ms, p, p.qty, price, tag="OF_EXIT")
            if result is None:
                kept.append(p)
                continue
            leftover = self._remaining_after_sell(p, result[0], price)
            if leftover is not None:
                kept.append(leftover)
            else:
                self.grid_filled[p.grid_price] = False
        sold = len(self.positions) - len(kept)
        self.positions = kept
        self.of_exits += 1
        self.logger.log(
            f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [OF_EXIT] breakdown price={price:.4f} < VAL={r.val:.4f}, pressure={r.pressure:+.3f}; sold {sold} position(s)",
            level="INFO",
        )
        self._persist_state()

    def _calc_unrealized_pnl(self, current_price: float) -> float:
        """
        รวม unrealized PnL ของ spot positions ทั้งหมด ณ ราคา current_price
        """
        pnl = 0.0
        for p in self.positions:
            pnl += (current_price - p.entry_price) * p.qty
        return float(pnl)

    def _calc_equity(self, current_price: float) -> float:
        """
        Equity = เงินสด (available + reserve) + มูลค่าตลาดของ position ทั้งหมด + futures wallet
        """
        cash = float(self.available_capital + self.reserve_capital)
        pos_value = 0.0
        for p in self.positions:
            pos_value += p.qty * current_price
        return cash + pos_value + self._calc_futures_wallet(current_price)

    def _hedge_locked_margin(self) -> float:
        if not self.hedge_position:
            return 0.0
        h = self.hedge_position
        return float(h["entry"]) * float(h["qty"]) / max(self.hedge_leverage, 1)

    def _hedge_price(self, spot_price: float) -> float:
        """
        Price used for the futures hedge (orders, PnL, equity). Base: the spot price.
        Backtests with futures data return the perpetual close of the current bar.
        """
        return float(spot_price)

    def _hedge_unrealized(self, current_price: float) -> float:
        if not self.hedge_position:
            return 0.0
        h = self.hedge_position
        return (float(h["entry"]) - self._hedge_price(current_price)) * float(h["qty"])

    def _calc_futures_wallet(self, current_price: float) -> float:
        """
        Futures wallet value = free margin + margin locked in the hedge + unrealized hedge PnL
        """
        return float(self.futures_available_margin) + self._hedge_locked_margin() + self._hedge_unrealized(current_price)

    # ==================================================================
    #   HEDGE LOGIC (EMA + ZONE)
    # ==================================================================
    def _spot_confirmed_empty(self, price: float) -> bool:
        """
        F22: True when there is really no spot left to protect. The backtest has no other source of truth than its
        in-memory positions; LiveGridStrategy asks the exchange balance (and answers False when it cannot).
        """
        return True

    def _process_hedge(self, timestamp_ms: int, price: float, row: dict) -> None:
        """
        จัดการ hedge:
        - เริ่ม hedge ตั้งแต่ราคาเข้า Danger Zone (ระหว่าง L2 กับ L1) ถ้า EMA ยืนยัน downtrend
        - เพิ่ม hedge เมื่อหลุด lowest grid - k*ATR
        - ปิด hedge ตาม PnL + EMA reversal
        - ใช้กำไร hedge มาช่วยลด spot (รักษาเงินต้น)
        """

        # spot-only mode: no futures hedge at all
        if not getattr(self, "hedge_enabled", True):
            return

        # F18: a hedge with no spot left protects nothing; the early returns below would skip every exit rule
        # (naked short) and freeze a pending recenter. Close it before anything else.
        if self.hedge_position is not None and sum(p.qty for p in self.positions) <= 0:
            # F22: empty in-memory positions are not proof (live: lost/unloaded state) → ask the source of truth
            if not self._spot_confirmed_empty(price):
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE] no tracked spot but not confirmed empty, keep hedge qty={float(self.hedge_position['qty']):.4f}",
                    level="WARN",
                )
                return
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE] no spot left, close hedge qty={float(self.hedge_position['qty']):.4f}",
                level="INFO",
            )
            had_pending = self.pending_recenter is not None
            self._close_hedge(timestamp_ms, price, reason="NO_SPOT")
            if self.hedge_position is not None:
                return  # F21: close failed (live) → hedge kept; change nothing else, retry next bar
            self._rebuild_after_dropped_pending(timestamp_ms, price, had_pending, "NO_SPOT")
            return

        # ถ้ายังไม่มีกลยุทธ์ grid / ไม่มี position spot → ไม่ hedge
        if not self.grid_prices or not self.positions:
            return

        # ATR & EMA จาก row ล่าสุด
        atr = float(row.get("atr_14", 0.0) or 0.0)
        ema_fast = float(row.get(f"ema_{self.ema_fast_period}", 0.0) or 0.0)
        ema_mid = float(row.get(f"ema_{self.ema_mid_period}", 0.0) or 0.0)
        ema_slow = float(row.get(f"ema_{self.ema_slow_period}", 0.0) or 0.0)

        if atr <= 0 or ema_fast == 0 or ema_mid == 0 or ema_slow == 0:
            return

        # net spot
        net_spot_qty = sum(p.qty for p in self.positions)
        if net_spot_qty <= 0:
            return

        avg_spot_cost = sum(p.entry_price * p.qty for p in self.positions) / net_spot_qty
        spot_unrealized = (price - avg_spot_cost) * net_spot_qty  # มักเป็นลบถ้าติดดอย

        grid_sorted = sorted(self.grid_prices)
        lowest = grid_sorted[0]
        second = grid_sorted[1] if len(grid_sorted) > 1 else lowest

        danger_start = second  # L2
        danger_end = lowest  # L1

        in_danger_zone = danger_end <= price <= danger_start

        # EMA filter
        downtrend_light = price < ema_fast < ema_mid
        downtrend_strong = price < ema_fast < ema_mid < ema_slow

        # ----------------- 1) เปิด / เพิ่ม hedge ใน Danger Zone -----------------
        if in_danger_zone and downtrend_light:
            # พยายามให้ hedge คิดเป็น 30% ของ net spot
            self._ensure_hedge_ratio(
                timestamp_ms=timestamp_ms,
                target_ratio=0.3,
                price=price,
                net_spot_qty=net_spot_qty,
                reason="DANGER_ZONE",
            )

        # ----------------- 2) เพิ่ม hedge เมื่อหลุด lowest grid - k*ATR -----------------
        price_break = price < (lowest - self.hedge_open_k_atr * atr)

        if price_break and downtrend_strong:
            # scale hedge ให้ขึ้นไปถึง 60% ของ net spot
            self._ensure_hedge_ratio(
                timestamp_ms=timestamp_ms,
                target_ratio=self.hedge_size_ratio,  # ใช้ 0.5–0.6 ตาม config
                price=price,
                net_spot_qty=net_spot_qty,
                reason="BREAK_LOWEST",
            )

        # ----------------- 3) จัดการปิด hedge (TP / SL / reversal) -----------------
        self._manage_hedge_exit(timestamp_ms, price, spot_unrealized, ema_fast, ema_mid)

    # ------------------------------------------------------------------
    def _ensure_hedge_ratio(self, timestamp_ms: Optional[int] = None, target_ratio: float = 0.0, price: float = 0.0, net_spot_qty: float = 0.0, reason: str = "") -> None:
        """
        ทำให้ขนาด hedge ปัจจุบันเข้าใกล้ target_ratio ของ net_spot_qty
        เช่น:
            - มี hedge เดิม 20% แต่ target 30% → เปิดเพิ่มอีก 10%
            - มี hedge อยู่แล้วเกิน target → ไม่ทำอะไร (ง่าย ๆ ก่อน)
        """
        if not getattr(self, "hedge_enabled", True):
            return
        ts = timestamp_ms if timestamp_ms is not None else int(datetime.now(timezone.utc).timestamp() * 1000)
        current_qty = self.hedge_position["qty"] if self.hedge_position else 0.0
        current_ratio = current_qty / net_spot_qty if net_spot_qty > 0 else 0.0

        if current_ratio >= target_ratio - 1e-6:
            # มี hedge พอแล้ว
            return

        add_ratio = target_ratio - current_ratio
        add_qty = net_spot_qty * add_ratio
        hedge_px = self._hedge_price(price)
        notional = add_qty * hedge_px
        required_margin = notional / max(self.hedge_leverage, 1)

        try:
            self._io_refresh_balances()
        except Exception as e:
            self.logger.log(f"[BAL] refresh futures available error: {e}", level="ERROR")

        spendable_margin = self._spendable_futures()
        if not spendable_margin:
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(ts)} - [HEDGE] skip add hedge (no futures balance snapshot)",
                level="INFO",
            )
            return

        if notional < self.min_hedge_notional:
            # notional เล็กเกินไป ไม่คุ้มเปิด
            return

        # margin guard
        if spendable_margin <= 0:
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(ts)} - [HEDGE] skip add hedge (available futures margin <= 0)",
                level="INFO",
            )
            return
        if required_margin > spendable_margin:
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(ts)} - [HEDGE] skip add hedge (req_margin={required_margin:.4f}, available={spendable_margin:.4f}, "
                f"target_ratio={target_ratio:.2f}, net_spot={net_spot_qty:.4f})",
                level="INFO",
            )
            return

        # I/O layer: ให้ subclass ไป implement จริง
        fill = self._normalize_hedge_fill(self._io_open_hedge_short(timestamp_ms=ts, qty=add_qty, price=hedge_px, reason=reason), add_qty)
        if fill is None:
            # เปิด hedge ไม่สำเร็จ
            return
        # use the real fill (a live market order may differ from the request)
        hedge_entry_price, add_qty = fill
        required_margin = add_qty * hedge_entry_price / max(self.hedge_leverage, 1)
        self._balances_dirty = True

        # persist this leg once (the _io_* layer does not write futures_orders)
        leg_order_id = self._record_hedge_open(qty=add_qty, price=hedge_entry_price)

        if self.hedge_position is None:
            self.hedge_position = {"qty": add_qty, "entry": hedge_entry_price, "timestamp": ts, "order_ids": []}
        else:
            # ถ้าเดิมมี hedge อยู่ → เฉลี่ยต้นทุน
            old = self.hedge_position
            new_qty = old["qty"] + add_qty
            new_entry = (old["entry"] * old["qty"] + hedge_entry_price * add_qty) / new_qty
            self.hedge_position["qty"] = new_qty
            self.hedge_position["entry"] = new_entry
        legs = self.hedge_position.setdefault("order_ids", [])
        if leg_order_id is not None:
            legs.append({"order_id": leg_order_id, "qty": add_qty, "entry": hedge_entry_price})
        self.hedge_position["order_id"] = leg_order_id
        # consume margin for backtest/paper tracking
        self.futures_available_margin = max(0.0, self.futures_available_margin - required_margin)

        self.logger.log(
            f"Date: {self.util.timemstamp_ms_to_date(ts)} - [HEDGE] scale-in {reason}: add_qty={add_qty:.4f}, "
            f"target_ratio={target_ratio:.2f}, "
            f"new_qty={self.hedge_position['qty']:.4f}, "
            f"entry={self.hedge_position['entry']:.4f}, "
            f"req_margin={required_margin:.4f}, avail_margin={self.futures_available_margin:.4f}",
            level="INFO",
        )
        # snapshot combined balance for hedge open
        try:
            self.record_hedge_balance(timestamp_ms=ts, current_price=price, notes="hedge_open")
        except Exception as e:
            self.logger.log(f"[HEDGE] record_hedge_balance open error: {e}", level="ERROR")
        self._persist_state()

    # ------------------------------------------------------------------
    def _manage_hedge_exit(self, timestamp_ms: int, price: float, spot_unrealized: float, ema_fast: float, ema_mid: float) -> None:
        """
        Decide when to close hedge:

        - If pending_recenter and hedge PnL >= 0 → trigger full recenter here.
        - TP: hedge profit covers spot loss * hedge_tp_ratio.
        - SL: price reversal + hedge loss beyond hedge_sl_ratio.
        - MAX_LOSS / REVERSAL_CUT: close hedge and possibly enter recovery mode on heavy drawdown.
        """
        if self.hedge_position is None:
            return

        h = self.hedge_position
        hedge_qty = h["qty"]
        hedge_entry = h["entry"]

        # short: profit = (entry - price) * qty, at the hedge (futures) price
        hedge_pnl = (hedge_entry - self._hedge_price(price)) * hedge_qty

        # ----------------------------------------------------------
        # A) pending_recenter: use positive hedge PnL to run full recenter
        #    only on a later bar than the one that opened it, and only with real profit
        #    (on the opening bar hedge_pnl is exactly 0)
        # ----------------------------------------------------------
        if self.pending_recenter is not None and timestamp_ms > int(self.pending_recenter.get("initiated_at", 0)) and hedge_pnl > 0:
            try:
                last = self.ohlcv_db.get_recent_ohlcv(self.symbol, 1)
                if last is not None and not last.empty:
                    row = last.iloc[-1].to_dict()
                    atr_14 = float(row.get("atr_14", 0.0) or 0.0)
                    atr_28 = float(row.get("atr_28", 0.0) or 0.0)
                else:
                    atr_14 = 0.0
                    atr_28 = 0.0
            except Exception:
                atr_14 = 0.0
                atr_28 = 0.0

            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[HEDGE] pending_recenter fulfilled, hedge_pnl={hedge_pnl:.4f} → run full recenter.",
                level="INFO",
            )

            self._do_full_recenter(
                timestamp_ms=timestamp_ms,
                price=price,
                atr_14=atr_14,
                atr_28=atr_28,
            )

            self.pending_recenter = None
            return

        # ----------------------------------------------------------
        # B) Regular hedge management: MAX_LOSS / TP / SL / REVERSAL
        #    F19(b): an exit here drops a pending recenter → rebuild the grid afterwards
        # ----------------------------------------------------------
        had_pending = self.pending_recenter is not None
        loss_to_cover = max(0.0, -spot_unrealized)
        max_loss_threshold = loss_to_cover * self.hedge_max_loss_ratio

        # MAX_LOSS: hedge loss beyond spot loss * hedge_max_loss_ratio
        if max_loss_threshold > 0 and hedge_pnl <= -max_loss_threshold:
            self._close_hedge(timestamp_ms, price, reason="MAX_LOSS")
            if self.hedge_position is not None:
                return  # F21: close failed (live) → hedge kept; change nothing else, retry next bar
            self._handle_post_hedge_stop_loss(timestamp_ms, price, spot_unrealized)
            self.pending_recenter = None
            self._rebuild_after_dropped_pending(timestamp_ms, price, had_pending, "MAX_LOSS")
            return

        # Take profit: hedge profit covers part of spot loss
        tp_threshold = loss_to_cover * self.hedge_tp_ratio

        if tp_threshold > 0 and hedge_pnl >= tp_threshold:
            self._close_hedge(timestamp_ms, price, reason="TP")
            if self.hedge_position is not None:
                return  # F21: close failed (live) → hedge kept; change nothing else, retry next bar
            self._rebalance_spot_after_hedge(
                timestamp_ms=timestamp_ms,
                hedge_pnl=hedge_pnl,
                price=price,
            )
            # F19(b): reachable on the bar that opened the hedge (path A waits for a later bar) when a scale-in
            # from _process_hedge already shows a profit; a pending recenter dropped here needs the rebuild
            self._rebuild_after_dropped_pending(timestamp_ms, price, had_pending, "TP")
            return

        # SL on reversal: price > ema_fast > ema_mid and hedge PnL below threshold
        reversal = price > ema_fast and ema_fast > ema_mid
        sl_threshold = abs(spot_unrealized) * self.hedge_sl_ratio

        if reversal and hedge_pnl <= -sl_threshold < 0:
            self._close_hedge(timestamp_ms, price, reason="SL_REVERSAL")
            if self.hedge_position is not None:
                return  # F21: close failed (live) → hedge kept; change nothing else, retry next bar
            self._handle_post_hedge_stop_loss(timestamp_ms, price, spot_unrealized)
            self.pending_recenter = None
            self._rebuild_after_dropped_pending(timestamp_ms, price, had_pending, "SL_REVERSAL")
            return

        # Reversal cut after minimal hold if still losing
        hold_ms = 0
        try:
            if self.hedge_position and self.hedge_position.get("timestamp"):
                hold_ms = max(0, timestamp_ms - int(self.hedge_position["timestamp"]))
        except Exception:
            hold_ms = 0

        if reversal and hedge_pnl < 0 and hold_ms >= self.hedge_min_hold_ms:
            self._close_hedge(timestamp_ms, price, reason="REVERSAL_CUT")
            if self.hedge_position is not None:
                return  # F21: close failed (live) → hedge kept; change nothing else, retry next bar
            self._handle_post_hedge_stop_loss(timestamp_ms, price, spot_unrealized)
            self.pending_recenter = None
            self._rebuild_after_dropped_pending(timestamp_ms, price, had_pending, "REVERSAL_CUT")
            return

    def _handle_post_hedge_stop_loss(self, timestamp_ms: int, price: float, spot_unrealized: float) -> None:
        """
        Called after hedge is closed due to MAX_LOSS / SL_REVERSAL / REVERSAL_CUT.

        Decide whether to enter recovery_mode and optionally perform an emergency partial cut
        when drawdown is very deep.
        """
        if self.initial_capital <= 0:
            return

        dd_ratio = abs(float(spot_unrealized)) / float(self.initial_capital)

        # If drawdown is still moderate -> do nothing
        if dd_ratio < self.recovery_drawdown_trigger_ratio:
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[RECOVERY] hedge SL, dd_ratio={dd_ratio:.3f} < trigger=" f"{self.recovery_drawdown_trigger_ratio:.3f}, no recovery_mode.",
                level="INFO",
            )
            return

        # Enter recovery_mode if not already
        if not self.recovery_mode:
            self.recovery_mode = True
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[RECOVERY] ENTER recovery_mode, spot_unreal={spot_unrealized:.4f}, " f"dd_ratio={dd_ratio:.3f}",
                level="WARN",
            )

        # If drawdown is extremely deep (> 2x trigger, e.g. > 30%) -> emergency cut
        if dd_ratio > self.recovery_drawdown_trigger_ratio * 2.0:
            self._emergency_partial_cut(timestamp_ms, price)

    def _maybe_exit_recovery_mode(self, timestamp_ms: int, current_price: float) -> None:
        """
        If in recovery_mode, check whether drawdown has improved enough to exit.
        """
        if not getattr(self, "recovery_mode", False):
            return

        if self.initial_capital <= 0:
            return

        spot_unreal = self._calc_unrealized_pnl(current_price)
        dd_ratio = abs(float(spot_unreal)) / float(self.initial_capital)

        if dd_ratio <= self.recovery_drawdown_exit_ratio:
            self.recovery_mode = False
            self.logger.log(
                f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[RECOVERY] EXIT recovery_mode, spot_unreal={spot_unreal:.4f}, " f"dd_ratio={dd_ratio:.3f}",
                level="INFO",
            )

    def _emergency_partial_cut(self, timestamp_ms: int, price: float) -> None:
        """
        Reduce spot exposure further in case of very deep drawdown.

        Strategy:
        - Sell ~30% of remaining spot positions, starting from highest entry price.
        """
        total_qty = sum(p.qty for p in self.positions)
        if total_qty <= 0:
            return

        cut_ratio = 0.3  # sell 30% of remaining qty
        target_cut_qty = total_qty * cut_ratio
        qty_to_cut = target_cut_qty

        positions_sorted = sorted(self.positions, key=lambda p: p.entry_price, reverse=True)
        new_positions: List[Position] = []
        is_paper = self.mode in ("backtest", "forward_test")

        for p in positions_sorted:
            if qty_to_cut <= 1e-12:  # float residue after subtracting sold quantities
                new_positions.append(p)
                continue

            sell_qty = min(p.qty, qty_to_cut)
            if sell_qty <= 0:
                new_positions.append(p)
                continue

            result = self._execute_spot_sell(timestamp_ms, p, sell_qty, price, tag="RECOVERY")
            if result is None:
                # sell failed → keep the whole position
                new_positions.append(p)
                continue
            sold_qty, pnl = result

            if is_paper:
                self.logger.log(
                    f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - "
                    f"[RECOVERY][PAPER] emergency SELL qty={sold_qty:.4f} @ {price:.4f}, "
                    f"entry={p.entry_price:.4f}, pnl={pnl:.4f}, "
                    f"total_realized={self.realized_grid_profit:.4f}",
                    level="INFO",
                )

            qty_to_cut -= sold_qty

            leftover = self._remaining_after_sell(p, sold_qty, price)
            if leftover is not None:
                new_positions.append(leftover)

        self.positions = new_positions

        # Snapshot only for backtest/forward_test
        self._snapshot_account_balance(
            timestamp_ms=timestamp_ms,
            current_price=price,
            side="SELL",
            notes="RECOVERY_EMERGENCY_CUT",
        )
        self._persist_state()

        self.logger.log(
            f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - " f"[RECOVERY] emergency partial cut qty={target_cut_qty:.4f} @ {price:.4f}",
            level="WARN",
        )

    # ------------------------------------------------------------------
    def _close_hedge(self, timestamp_ms: int, price: float, reason: str) -> None:
        """
        ปิด hedge ทั้งก้อน ผ่าน I/O layer แล้ว reset self.hedge_position
        """
        if self.hedge_position is None:
            return

        h = self.hedge_position
        qty = h["qty"]
        entry = h["entry"]

        hedge_notional = entry * qty
        locked_margin = hedge_notional / max(self.hedge_leverage, 1)

        spot_price = float(price)
        # I/O returns the close fill price, or None when the close failed
        close_result = self._io_close_hedge(
            timestamp_ms=timestamp_ms,
            qty=qty,
            price=self._hedge_price(spot_price),
            reason=reason,
        )
        close_price = Util._num(close_result) if close_result is not None else 0.0
        if close_price <= 0:
            # keep the hedge: clearing it would leave an untracked short on the exchange
            self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE] CLOSE failed reason={reason}, keep hedge qty={qty:.4f}", level="ERROR")
            return
        price = close_price
        pnl = (entry - price) * qty

        # spot and futures are separate wallets: hedge PnL stays in the futures wallet (live: budget tracking)
        self.futures_available_margin = max(0.0, self.futures_available_margin + locked_margin + pnl)
        self._balances_dirty = True

        # persist the close while the leg order ids are still known, then clear state
        try:
            self._record_hedge_close(close_price=price, realized_pnl=pnl, hedge=h)
        except Exception as e:
            self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE] record close error: {e}", level="ERROR")

        self.hedge_position = None
        # a pending downtrend recenter can only be fulfilled by an open hedge
        self.pending_recenter = None

        try:
            self.record_hedge_balance(timestamp_ms=timestamp_ms, current_price=spot_price, notes="hedge_close")
        except Exception as e:
            self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE] close error: {e}", level="ERROR")

        self.logger.log(
            f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE] CLOSE reason={reason}, qty={qty:.4f}, entry={entry:.4f}, " f"close={price:.4f}, pnl={pnl:.4f}",
            level="INFO",
        )
        self._persist_state()

    # ------------------------------------------------------------------
    def _rebalance_spot_after_hedge(self, timestamp_ms: int, hedge_pnl: float, price: float) -> None:
        """
        ใช้กำไร hedge_pnl เป็น buffer ในการขาย spot ที่ขาดทุนแพง ๆ
        เป้าหมาย: ลด risk / ดึง equity กลับใกล้เงินต้น
        แนวคิด:
        - sort positions จาก entry สูง -> ต่ำ
        - ขายทิ้งทีละ position โดยเอากำไร hedge มารับ loss
        """
        if hedge_pnl <= 0 or not self.positions:
            return

        positions_sorted = sorted(self.positions, key=lambda p: p.entry_price, reverse=True)
        buffer = hedge_pnl
        new_positions = []

        for p in positions_sorted:
            pos_unreal = (price - p.entry_price) * p.qty  # มักจะติดลบ
            if pos_unreal >= 0:
                # position ที่ไม่ขาดทุน → ยังเก็บไว้
                new_positions.append(p)
                continue

            loss_if_sell = abs(pos_unreal)
            if loss_if_sell > buffer:
                # buffer ไม่พอรับ loss ของ position นี้ทั้งก้อน → เก็บไว้
                new_positions.append(p)
                continue

            # ขาย position นี้ทิ้ง ใช้ buffer รับ loss
            result = self._execute_spot_sell(timestamp_ms, p, p.qty, price, tag="REBAL")
            if result is None:
                new_positions.append(p)
                continue
            leftover = self._remaining_after_sell(p, result[0], price)
            if leftover is not None:
                new_positions.append(leftover)
            buffer -= loss_if_sell
            self.logger.log(
                f"Date {self.util.timemstamp_ms_to_date(timestamp_ms)} - [REBAL] cut spot entry={p.entry_price:.4f}, qty={p.qty:.4f}, " f"loss={pos_unreal:.4f}, buffer_left={buffer:.4f}",
                level="INFO",
            )

        self.positions = new_positions
        self._persist_state()

    # ------------------------------------------------------------------
    # Hedge persistence + balance helpers
    # ------------------------------------------------------------------
    def _record_hedge_open(self, qty: float, price: float) -> Optional[int]:
        """
        Persist hedge open into FuturesOrders. Returns row id if created.
        """
        if not hasattr(self, "futures_db") or self.futures_db is None:
            return None
        try:
            return self.futures_db.create_hedge_open(
                symbol=self.symbol_future or self.symbol,
                qty=qty,
                price=price,
                leverage=self.hedge_leverage,
            )
        except Exception as e:
            self.logger.log(f"[HEDGE] create_hedge_open error: {e}", level="ERROR")
            return None

    def _record_hedge_close(self, close_price: float, realized_pnl: float, hedge: Optional[dict] = None) -> None:
        """
        Mark every leg of the hedge as CLOSED with its own realized PnL.
        Falls back to the single `order_id`, then to a symbol-wide close.
        """
        if not hasattr(self, "futures_db") or self.futures_db is None:
            return
        h = hedge if hedge is not None else self.hedge_position
        legs = list((h or {}).get("order_ids") or [])

        if legs:
            failed = False
            for leg in legs:
                leg_pnl = (float(leg["entry"]) - float(close_price)) * float(leg["qty"])
                try:
                    self.futures_db.close_hedge_order(order_id=leg["order_id"], close_price=close_price, realized_pnl=leg_pnl)
                except Exception as e:
                    failed = True
                    self.logger.log(f"[HEDGE] close_hedge_order error order_id={leg['order_id']}: {e}", level="ERROR")
            if not failed:
                return

        order_id = (h or {}).get("order_id")
        if order_id and not legs:
            try:
                self.futures_db.close_hedge_order(order_id=order_id, close_price=close_price, realized_pnl=realized_pnl)
                return
            except Exception as e:
                self.logger.log(f"[HEDGE] close_hedge_order error: {e}", level="ERROR")
        # fallback: close by symbol
        try:
            self.futures_db.close_open_orders_by_group(symbol=self.symbol_future or self.symbol, reason="HEDGE_CLOSE")
        except Exception as e:
            self.logger.log(f"[HEDGE] close_open_orders_by_group error: {e}", level="ERROR")

    def _refresh_balances_from_db_snapshot(self) -> None:
        """
        Refresh spot/futures available from AccountBalance latest rows.
        """
        if not hasattr(self, "acc_balance_db") or self.acc_balance_db is None:
            return

        try:
            spot_row = self.acc_balance_db.get_latest_balance_by_type("SPOT", symbol=self.symbol)
            if spot_row:
                self.available_capital = float(spot_row.get("end_balance_usdt"))
            fut_row = self.acc_balance_db.get_latest_balance_by_type("FUTURES", symbol=self.symbol_future)
            if fut_row:
                self.futures_available_margin = float(fut_row.get("end_balance_usdt"))
        except Exception as e:
            self.logger.log(f"[BAL] refresh db error: {e}", level="ERROR")

    def _snapshot_account_balance(self, timestamp_ms: int, current_price: float, side: str, notes: str = "") -> None:
        """
        สร้าง snapshot ลง table account_balance
        - ใช้เฉพาะ backtest/forward_test (กันไม่ให้ spam ตอน live)
        """
        if self.mode not in ("backtest", "forward_test"):
            return

        if not hasattr(self, "acc_balance_db") or self.acc_balance_db is None:
            return

        dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        record_date = dt.strftime("%Y-%m-%d")
        record_time = dt.strftime("%H:%M:%S")

        equity = self._calc_equity(current_price)
        unrealized = self._calc_unrealized_pnl(current_price)
        realized_pnl = float(self.realized_grid_profit)
        # backtest: net_flow_usdt = 0 (ไม่มีฝากถอน), fees_usdt = 0 (ถ้ายังไม่ได้คิด fee)
        data = {
            "account_type": "COMBINED",
            "symbol": self.symbol,
            "side": side,
            "record_date": record_date,
            "record_time": record_time,
            "start_balance_usdt": round(equity, 6),
            "net_flow_usdt": round(realized_pnl, 6) - round(unrealized, 6),
            "realized_pnl_usdt": round(realized_pnl, 6),
            "unrealized_pnl_usdt": round(unrealized, 6),
            "fees_usdt": 0.0,
            "end_balance_usdt": round(equity, 6),
            "notes": notes,
        }

        try:
            self.acc_balance_db.insert_balance(data)
        except Exception as e:
            self.logger.log(f"[AccountBalance] insert_balance error: {e}", level="ERROR")

    def record_hedge_balance(self, timestamp_ms: int, current_price: float, notes: str) -> None:
        """
        Record combined balance (spot + hedge unrealized) when hedge events occur.
        Live strategies may override to fetch real balances; default uses in-memory figures.
        """
        if not hasattr(self, "acc_balance_db") or self.acc_balance_db is None:
            return

        dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        spot_unreal = self._calc_unrealized_pnl(current_price)
        hedge_unreal = self._hedge_unrealized(current_price)  # 0 when no hedge is open

        combined_equity = float(self._calc_equity(current_price))
        try:
            # combined snapshot
            self.acc_balance_db.insert_balance(
                {
                    "account_type": "COMBINED",
                    "symbol": self.symbol,
                    "record_date": dt.strftime("%Y-%m-%d"),
                    "record_time": dt.strftime("%H:%M:%S"),
                    "start_balance_usdt": round(combined_equity, 6),
                    "net_flow_usdt": round(float(self.realized_grid_profit), 6) - round(spot_unreal + hedge_unreal, 6),
                    "realized_pnl_usdt": round(float(self.realized_grid_profit), 6),
                    "unrealized_pnl_usdt": round(spot_unreal + hedge_unreal, 6),
                    "fees_usdt": 0.0,
                    "end_balance_usdt": round(combined_equity, 6),
                    "notes": notes,
                }
            )
            # futures snapshot uses available margin
            self.acc_balance_db.insert_balance(
                {
                    "account_type": "FUTURES",
                    "symbol": self.symbol_future,
                    "record_date": dt.strftime("%Y-%m-%d"),
                    "record_time": dt.strftime("%H:%M:%S"),
                    "start_balance_usdt": round(self.futures_available_margin, 6),
                    "net_flow_usdt": 0.0,
                    "realized_pnl_usdt": 0.0,
                    "unrealized_pnl_usdt": round(hedge_unreal, 6),
                    "fees_usdt": 0.0,
                    "end_balance_usdt": round(self.futures_available_margin, 6),
                    "notes": notes,
                }
            )
        except Exception as e:
            self.logger.log(f"[AccountBalance] record_hedge_balance error: {e}", level="ERROR")

    def _get_trend_direction(self, row: dict, price: float) -> str:
        ema_fast = float(row.get(f"ema_{self.ema_fast_period}", 0.0) or 0.0)
        ema_mid = float(row.get(f"ema_{self.ema_mid_period}", 0.0) or 0.0)
        ema_slow = float(row.get(f"ema_{self.ema_slow_period}", 0.0) or 0.0)

        # downtrend: price < fast < mid < slow)
        if price < ema_fast < ema_mid < ema_slow:
            return "down"

        # uptrend: price > fast > mid
        if price > ema_fast > ema_mid:
            return "up"

        return "sideways"

    def _compute_dynamic_order_size(self, remaining_slots: int) -> float:

        if remaining_slots <= 0:
            return 0.0

        safety_buffer_ratio = 0.1  # keep 10% of free cash as buffer
        min_order_usdt = 5.0  # don't place too tiny orders

        tradable_capital = self._spendable_spot() * (1.0 - safety_buffer_ratio)
        if tradable_capital <= 0:
            return 0.0

        raw_size = tradable_capital / remaining_slots
        order_size_usdt = max(min_order_usdt, raw_size)

        # D4: ORDER_SIZE_USDT caps each order (0 = no cap)
        cap = float(getattr(self, "order_size_usdt", 0.0) or 0.0)
        if cap > 0:
            order_size_usdt = min(order_size_usdt, cap)

        return order_size_usdt
