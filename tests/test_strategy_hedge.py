# tests/test_base_strategy_hedge.py

import unittest
from datetime import datetime, timezone

from grid_bot.database.logger import LoggerRepo as Logger
from grid_bot.database.account_balance import AccountBalanceRepo
from grid_bot.database.future_orders import FuturesOrdersRepo
from grid_bot.database.ohlcv_data import OhlcvDataRepo
from grid_bot.database.grid_states import GridStateRepo
from grid_bot.backtest_strategy import BacktestGridStrategy
from grid_bot.dataclass.position import Position
from grid_bot.dataclass.hedge_position import HedgePosition


class BaseHedgeDBTestCase(unittest.TestCase):
    """
    Base class สำหรับ hedge tests:
    - ใช้ DB จริง (AccountBalance, FuturesOrders, Ohlcv, GridState)
    - ล้างข้อมูลที่สร้างในแต่ละรอบเท่าที่ interface อนุญาต
    """

    SYMBOL = "BTCUSDT"

    @classmethod
    def setUpClass(cls):
        cls.logger = Logger()
        cls.acc_repo = AccountBalanceRepo()
        cls.futures_repo = FuturesOrdersRepo()
        cls.ohlcv_repo = OhlcvDataRepo()
        cls.grid_repo = GridStateRepo()

        # กลยุทธ์ backtest (paper mode + mock order ผ่าน Util)
        cls.strategy = BacktestGridStrategy(
            symbol=cls.SYMBOL,
            symbol_future=cls.SYMBOL,
            initial_capital=10_000.0,
            grid_levels=5,
            atr_multiplier=1.0,
            reserve_ratio=0.3,
            logger=cls.logger,
        )

        # เคลียร์ state DB สำหรับ symbol นี้เท่าที่ method มีให้ใช้
        cls._cleanup_db_global()

    @classmethod
    def tearDownClass(cls):
        cls._cleanup_db_global()

    @classmethod
    def _cleanup_db_global(cls):
        # ล้าง balance ทั้งหมด (test DB เท่านั้น)
        try:
            cls.acc_repo.delete_all_balances()
        except Exception:
            pass

        # futures_orders: ใช้ list_orders + delete_order
        try:
            orders = cls.futures_repo.list_orders(symbol=cls.SYMBOL)
            for o in orders:
                cls.futures_repo.delete_order(o["order_id"])
        except Exception:
            pass

        # OHLCV + grid states (helper จาก repo)
        try:
            cls.ohlcv_repo.delete_ohlcv_by_symbol(cls.SYMBOL)
        except Exception:
            pass
        try:
            cls.grid_repo.delete_all_states()
        except Exception:
            pass

        # hedge_positions DB ถ้า repo มี method ล้าง (optional)
        try:
            hedge_repo = getattr(cls.strategy, "hedge_postions_db", None)
            if hedge_repo is not None and hasattr(hedge_repo, "delete_all"):
                hedge_repo.delete_all()
        except Exception:
            pass

    def tearDown(self):
        """
        หลังจากแต่ละ test:
        - reset in-memory state ของ strategy
        """
        self.strategy.positions = []
        self.strategy.hedge_position = None
        self.strategy.pending_recenter = None
        self.strategy.recovery_mode = False
        self.strategy.available_capital = self.strategy.total_capital * (1 - self.strategy.reserve_ratio)
        self.strategy.reserve_capital = self.strategy.total_capital * self.strategy.reserve_ratio
        self.strategy.futures_available_margin = self.strategy.total_capital * (1 - self.strategy.reserve_ratio)


# ----------------------------------------------------------------------
#   1) Helper tests สำหรับ hedge
# ----------------------------------------------------------------------


class HedgeHelperTests(BaseHedgeDBTestCase):
    def test_calc_hedge_pnl_for_short_profit(self):
        """
        ตรวจ PnL ของ short hedge: entry=100, price=90, qty=2 → PnL = (100-90)*2 = 20
        """
        pnl = self.strategy._calc_hedge_pnl_for_short(entry_price=100.0, qty=2.0, current_price=90.0)
        self.assertAlmostEqual(pnl, 20.0, places=6)

    def test_calc_hedge_pnl_for_short_loss(self):
        """
        entry=100, price=110, qty=1 → PnL = (100-110)*1 = -10
        """
        pnl = self.strategy._calc_hedge_pnl_for_short(entry_price=100.0, qty=1.0, current_price=110.0)
        self.assertAlmostEqual(pnl, -10.0, places=6)

    def test_calc_drawdown_ratio_zero_initial_capital(self):
        """
        ถ้า initial_capital <= 0 → drawdown ratio = 0.0 (กัน division by zero)
        """
        self.strategy.initial_capital = 0.0
        dd = self.strategy._calc_drawdown_ratio(spot_unrealized=-100.0)
        self.assertEqual(dd, 0.0)

    def test_calc_drawdown_ratio_normal(self):
        """
        initial_capital = 10_000, spot_unrealized = -2_000 → dd = 0.2
        """
        self.strategy.initial_capital = 10_000.0
        dd = self.strategy._calc_drawdown_ratio(spot_unrealized=-2_000.0)
        self.assertAlmostEqual(dd, 0.2, places=6)


# ----------------------------------------------------------------------
#   2) Flow tests: _ensure_hedge_ratio, _manage_hedge_exit, recovery mode
# ----------------------------------------------------------------------


class HedgeFlowTests(BaseHedgeDBTestCase):
    def _make_simple_spot_position(self, entry_price: float, qty: float, group_id: str = "TEST") -> Position:
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        return Position(
            symbol=self.SYMBOL,
            side="LONG",
            entry_price=entry_price,
            qty=qty,
            grid_price=entry_price - 5.0,
            target_price=entry_price + 5.0,
            opened_at=now_ms,
            group_id=group_id,
        )

    # ---------- _ensure_hedge_ratio ----------

    def test_ensure_hedge_ratio_no_action_when_already_over_target(self):
        """
        เคส: net_spot_qty=1, hedge qty=0.6, target_ratio=0.5 → current_ratio >= target → ไม่เปิด hedge เพิ่ม
        """
        self.strategy.positions = [self._make_simple_spot_position(entry_price=100.0, qty=1.0)]
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

        # มี hedge อยู่แล้วเกินเป้า
        self.strategy.hedge_position = HedgePosition(
            symbol=self.SYMBOL,
            side="SHORT",
            entry_price=100.0,
            qty=0.6,
            leverage=self.strategy.hedge_leverage,
            opened_at=now_ms,
            group_id="TEST",
            env="backtest",
        )

        self.strategy.futures_available_margin = 1_000.0

        self.strategy._ensure_hedge_ratio(
            timestamp_ms=now_ms,
            target_ratio=0.5,
            price=100.0,
            net_spot_qty=1.0,
            reason="UNITTEST",
        )

        # qty ต้องไม่เปลี่ยน
        self.assertIsNotNone(self.strategy.hedge_position)
        self.assertAlmostEqual(self.strategy.hedge_position.qty, 0.6, places=6)

    def test_ensure_hedge_ratio_open_new_hedge_when_under_target(self):
        """
        เคส: net_spot_qty=1, hedge qty=0, target_ratio=0.5 → เปิด hedge 0.5
        และ futures_available_margin ต้องลดลงตาม required_margin
        """
        self.strategy.positions = [self._make_simple_spot_position(entry_price=100.0, qty=1.0)]
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

        self.strategy.hedge_position = None
        self.strategy.futures_available_margin = 1_000.0

        self.strategy._ensure_hedge_ratio(
            timestamp_ms=now_ms,
            target_ratio=0.5,
            price=100.0,
            net_spot_qty=1.0,
            reason="UNITTEST_NEW",
        )

        h = self.strategy.hedge_position
        self.assertIsNotNone(h)
        # target qty = 0.5 * 1 = 0.5
        self.assertAlmostEqual(h.qty, 0.5, places=6)

        # margin ถูกใช้ไปบางส่วน
        self.assertLess(self.strategy.futures_available_margin, 1_000.0)

    def test_ensure_hedge_ratio_skip_when_no_margin(self):
        """
        futures_available_margin = 0 → ไม่เปิด hedge แม้ target_ratio > current_ratio
        """
        self.strategy.positions = [self._make_simple_spot_position(entry_price=100.0, qty=1.0)]
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        self.strategy.hedge_position = None
        self.strategy.futures_available_margin = 0.0

        self.strategy._ensure_hedge_ratio(
            timestamp_ms=now_ms,
            target_ratio=0.5,
            price=100.0,
            net_spot_qty=1.0,
            reason="NO_MARGIN",
        )

        self.assertIsNone(self.strategy.hedge_position)

    # ---------- _manage_hedge_exit (TP / SL) ----------

    def test_manage_hedge_exit_take_profit_closes_hedge(self):
        """
        สถานการณ์ TP:
        - spot ขาดทุน (unrealized negative)
        - hedge มีกำไรมากพอ (>= |spot_unreal| * hedge_tp_ratio)
        → ต้องปิด hedge และ hedge_position = None
        """
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        # spot: entry=100, price=80 → unrealized = (80-100)*1 = -20
        self.strategy.positions = [self._make_simple_spot_position(entry_price=100.0, qty=1.0)]

        # hedge: short entry=100, qty=0.5, price=80 → pnl = (100-80)*0.5 = 10
        self.strategy.hedge_position = HedgePosition(
            symbol=self.SYMBOL,
            side="SHORT",
            entry_price=100.0,
            qty=0.5,
            leverage=self.strategy.hedge_leverage,
            opened_at=now_ms,
            group_id="TEST",
            env="backtest",
        )

        price = 80.0
        spot_unreal = (price - 100.0) * 1.0  # -20
        ema_fast = 90.0
        ema_mid = 95.0

        self.strategy._manage_hedge_exit(
            timestamp_ms=now_ms,
            price=price,
            spot_unrealized=spot_unreal,
            ema_fast=ema_fast,
            ema_mid=ema_mid,
        )

        # คาดหวังว่าปิด hedge แล้ว
        self.assertIsNone(self.strategy.hedge_position)

    def test_manage_hedge_exit_reversal_stop_loss_closes_hedge(self):
        """
        สถานการณ์ SL + reversal:
        - price > ema_fast > ema_mid (reversal ขึ้น)
        - hedge ขาดทุนมากกว่า sl_threshold
        → close hedge และเข้า _handle_post_hedge_stop_loss
        """
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

        # spot: entry=100, price=120 → unrealized = +20
        self.strategy.positions = [self._make_simple_spot_position(entry_price=100.0, qty=1.0)]

        # hedge: short entry=100, qty=0.5, price=120 → pnl = (100-120)*0.5 = -10
        self.strategy.hedge_position = HedgePosition(
            symbol=self.SYMBOL,
            side="SHORT",
            entry_price=100.0,
            qty=0.5,
            leverage=self.strategy.hedge_leverage,
            opened_at=now_ms,
            group_id="TEST",
            env="backtest",
        )

        price = 120.0
        spot_unreal = (price - 100.0) * 1.0  # +20
        ema_fast = 110.0
        ema_mid = 100.0

        self.strategy.initial_capital = 10_000.0  # สำหรับ drawdown ใน _handle_post_hedge_stop_loss

        self.strategy._manage_hedge_exit(
            timestamp_ms=now_ms,
            price=price,
            spot_unrealized=spot_unreal,
            ema_fast=ema_fast,
            ema_mid=ema_mid,
        )

        # hedge ต้องถูกปิด
        self.assertIsNone(self.strategy.hedge_position)
        # drawdown จาก spot_unreal ยังเล็ก (~0.002) ไม่ควร trigger recovery_mode
        self.assertFalse(self.strategy.recovery_mode)

    # ---------- Recovery mode & emergency cut ----------

    def test_handle_post_hedge_stop_loss_no_recovery_when_dd_small(self):
        """
        dd_ratio < recovery_drawdown_trigger_ratio → ไม่เข้า recovery_mode
        """
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        self.strategy.initial_capital = 10_000.0
        # spot unrealized = -1_000 → dd=0.1 < trigger 0.15
        spot_unreal = -1_000.0
        price = 90.0

        self.strategy.positions = [self._make_simple_spot_position(entry_price=100.0, qty=1.0)]
        self.strategy.recovery_mode = False

        self.strategy._handle_post_hedge_stop_loss(timestamp_ms=now_ms, price=price, spot_unrealized=spot_unreal)
        self.assertFalse(self.strategy.recovery_mode)

    def test_handle_post_hedge_stop_loss_enter_recovery_and_emergency_cut(self):
        """
        dd_ratio > 2 * trigger → เข้า recovery_mode และทำ emergency_partial_cut
        - trigger = 0.15 → 2*trigger = 0.30
        - dd > 0.30 → จะขาย ~30% ของ spot positions (ตาม _emergency_partial_cut)
        """
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        self.strategy.initial_capital = 10_000.0
        # spot unrealized = -4_000 → dd = 0.4 > 0.3
        spot_unreal = -4_000.0
        price = 80.0

        # สร้าง positions หลายไม้
        self.strategy.positions = [
            self._make_simple_spot_position(entry_price=100.0, qty=1.0),
            self._make_simple_spot_position(entry_price=95.0, qty=1.0),
        ]
        total_before = sum(p.qty for p in self.strategy.positions)

        self.strategy.recovery_mode = False

        self.strategy._handle_post_hedge_stop_loss(timestamp_ms=now_ms, price=price, spot_unrealized=spot_unreal)

        # recovery_mode ต้อง True
        self.assertTrue(self.strategy.recovery_mode)

        # qty ต้องลดลงบางส่วน (ขาย ~30% ของจำนวนรวม)
        total_after = sum(p.qty for p in self.strategy.positions)
        self.assertLess(total_after, total_before)

    def test_maybe_exit_recovery_mode_when_dd_improves(self):
        """
        recovery_mode=True และ dd_ratio <= recovery_drawdown_exit_ratio → ออก recovery_mode
        """
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        self.strategy.initial_capital = 10_000.0
        # spot unrealized ลบเล็ก ๆ → dd ~ 0.01 < exit_ratio 0.05
        price = 99.0
        self.strategy.positions = [self._make_simple_spot_position(entry_price=100.0, qty=1.0)]
        self.strategy.recovery_mode = True

        self.strategy._maybe_exit_recovery_mode(timestamp_ms=now_ms, current_price=price)
        self.assertFalse(self.strategy.recovery_mode)
