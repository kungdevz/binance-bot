# live_strategy.py
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional, Union

from grid_bot.database.logger import Logger
from grid_bot.database.strategy_state import StrategyState
from grid_bot.exchange import ExchangeSync

from .base_strategy import BaseGridStrategy, Position


class LiveGridStrategy(BaseGridStrategy):
    """
    Strategy สำหรับ live trading (Binance testnet / mainnet)
    - MARKET orders via ExchangeSync (ccxt); positions come from confirmed fills
    - state (positions, hedge, budgets) persisted to DynamoDB and reconciled with the exchange on start
    """

    def __init__(
        self,
        symbol_spot: str,
        symbol_future: str,
        initial_capital: float,
        grid_levels: int,
        atr_multiplier: float,
        order_size_usdt: float,
        reserve_ratio: float,
        logger: Optional[Logger] = None,
        exchange: Optional[ExchangeSync] = None,
        state_repo: Optional[StrategyState] = None,
        binance_env: Optional[str] = None,
        recenter_mode: str = "liquidate",
        of_gate: str = "off",
        hedge_enabled: bool = True,
        spacing_mode: str = "atr",
        tp_spacings: float = 1.0,
    ) -> None:
        if str(of_gate).startswith("fp_"):
            raise ValueError("of_gate fp_buy/fp_exit needs tick footprint features (aggTrade stream); backtest only for now")
        if float(initial_capital or 0) <= 0:
            raise ValueError("INITIAL_CAPITAL must be > 0 in live mode (it is the bot's trading budget)")

        super().__init__(
            symbol=symbol_spot,
            symbol_future=symbol_future,
            initial_capital=initial_capital,
            grid_levels=grid_levels,
            atr_multiplier=atr_multiplier,
            reserve_ratio=reserve_ratio,
            mode="live",
            logger=logger,
            order_size_usdt=order_size_usdt,
            recenter_mode=recenter_mode,
            of_gate=of_gate,
            hedge_enabled=hedge_enabled,
            spacing_mode=spacing_mode,
            tp_spacings=tp_spacings,
        )

        self.exchange = exchange or ExchangeSync(symbol_spot=symbol_spot, symbol_future=symbol_future, binance_env=binance_env)
        # futures orders/positions use the ccxt unified symbol (e.g. BNB/USDT:USDT)
        self.symbol_future_exchange = getattr(self.exchange, "symbol_futures", symbol_future)
        self.state_repo = state_repo or StrategyState()

        self.load_and_reconcile_state()
        self.logger.log(f"[LiveGridStrategy] initialized env={getattr(self.exchange, 'binance_env', '?')}", level="INFO")

    # ------------------------------------------------------------------
    # state persistence + reconcile
    # ------------------------------------------------------------------
    def _persist_state(self) -> None:
        repo = getattr(self, "state_repo", None)
        if repo is None:
            return
        try:
            repo.save(self.symbol, self._state_snapshot())
        except Exception as e:
            self.logger.log(f"[STATE] save error: {e}", level="ERROR")

    def load_and_reconcile_state(self) -> None:
        try:
            state = self.state_repo.load(self.symbol)
        except Exception as e:
            self.logger.log(f"[STATE] load error: {e}", level="ERROR")
            state = None
        if state:
            self._restore_state(state)
            self.logger.log(f"[STATE] restored positions={len(self.positions)} hedge={'yes' if self.hedge_position else 'no'}", level="INFO")
        self._reconcile_with_exchange()

    def _reconcile_with_exchange(self) -> None:
        """
        Make in-memory state match the exchange after a restart:
        - spot: if the account holds less base asset than tracked positions, scale positions down
        - futures: adopt / resize / drop the hedge to match the exchange short position
        """
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        # spot
        try:
            tracked = sum(p.qty for p in self.positions)
            if tracked > 0:
                bal = self.exchange.fetch_spot_balance()
                base = self.exchange.base_asset(self.symbol)
                held = float((bal.get(base) or {}).get("total") or 0.0)
                if held + 1e-12 < tracked:
                    factor = max(0.0, held / tracked)
                    for p in self.positions:
                        p.qty = p.qty * factor
                    self.positions = [p for p in self.positions if p.qty > 0]
                    self.logger.log(f"[RECONCILE] spot {base} held={held} < tracked={tracked}; scaled positions by {factor:.6f}", level="WARN")
        except Exception as e:
            self.logger.log(f"[RECONCILE] spot error: {e}", level="ERROR")

        # futures
        try:
            short_qty, short_entry = self.exchange.fetch_futures_short(self.symbol_future_exchange)
            h = self.hedge_position
            if short_qty <= 0 and h:
                self.logger.log(f"[RECONCILE] no short on exchange; drop tracked hedge qty={h['qty']}", level="WARN")
                self.hedge_position = None
                self.pending_recenter = None
            elif short_qty > 0 and not h:
                self.hedge_position = {"qty": short_qty, "entry": short_entry, "timestamp": now_ms, "order_ids": [], "order_id": None}
                self.logger.log(f"[RECONCILE] adopt exchange short qty={short_qty} entry={short_entry}", level="WARN")
            elif short_qty > 0 and h and abs(float(h["qty"]) - short_qty) > 1e-9:
                self.logger.log(f"[RECONCILE] hedge qty {h['qty']} → exchange {short_qty}", level="WARN")
                h["qty"], h["entry"] = short_qty, short_entry or h["entry"]
        except Exception as e:
            self.logger.log(f"[RECONCILE] futures error: {e}", level="ERROR")

        self._persist_state()

    # ------------------------------------------------------------------
    # implement abstract I/O (MARKET orders, design D10)
    # ------------------------------------------------------------------
    def _spot_dust_notional(self) -> float:
        try:
            return float(self.exchange.spot_min_notional(self.symbol))
        except Exception:
            return 0.0

    def _spot_confirmed_empty(self, price: float) -> bool:
        """F22: the exchange base-asset balance must be dust (below min notional); any error → not confirmed."""
        try:
            bal = self.exchange.fetch_spot_balance()
            base = self.exchange.base_asset(self.symbol)
            held = float((bal.get(base) or {}).get("total") or 0.0)
            return held * float(price) <= self._spot_dust_notional()
        except Exception as e:
            self.logger.log(f"[HEDGE] spot balance check failed, treating spot as present: {e}", level="WARN")
            return False

    def _io_place_spot_buy(self, timestamp_ms: int, price: float, qty: float, grid_id: str) -> Dict[str, Any]:
        """
        Market BUY spending price*qty USDT. Returns the order record (with executed qty / fees),
        or {} when nothing was sent (below min notional).
        """
        cost = float(price) * float(qty)
        resp = self.exchange.market_buy_cost(self.symbol, cost)
        if not resp:
            self.logger.log(f"[Live] BUY skipped: cost {cost:.4f} below min notional", level="WARN")
            return {}
        order_data = self.util._build_spot_order_data(resp, grid_id)
        try:
            self.spot_orders_db.create_order(order_data)
        except Exception as e:
            self.logger.log(f"[Live] create_order error: {e}", level="ERROR")
        return order_data

    def _io_place_spot_sell(self, timestamp_ms: int, position: Position, sell_price: float) -> Dict[str, Any]:
        resp = self.exchange.market_sell(self.symbol, position.qty)
        if not resp:
            self.logger.log(f"[Live] SELL skipped: qty {position.qty} below exchange minimum", level="WARN")
            return {}
        order_data = self.util._build_spot_order_data(resp, position.group_id)
        try:
            self.spot_orders_db.create_order(order_data)
        except Exception as e:
            self.logger.log(f"[Live] create_order error: {e}", level="ERROR")
        return order_data

    @staticmethod
    def _fill_from_ccxt(resp: Any, req_qty: float) -> Optional[Dict[str, float]]:
        if not isinstance(resp, dict):
            return None
        info = resp.get("info") or {}
        filled = float(resp.get("filled") or info.get("executedQty") or 0.0)
        avg = float(resp.get("average") or info.get("avgPrice") or 0.0)
        if filled <= 0 or avg <= 0:
            return None
        return {"price": avg, "qty": filled}

    def _io_open_hedge_short(self, timestamp_ms: int, qty: float, price: float, reason: str) -> Optional[Union[float, Dict[str, float]]]:
        self.logger.log(f"[HEDGE_IO] open short live qty={qty:.6f} ref={price:.4f}, reason={reason}", level="INFO")
        try:
            resp = self.exchange.futures_market_short(self.symbol_future_exchange, qty, leverage=self.hedge_leverage)
            if not resp:
                self.logger.log("[Live] open hedge skipped: below futures minimum", level="WARN")
                return None
            return self._fill_from_ccxt(resp, qty)
        except Exception as e:
            self.logger.log(f"[Live] open hedge error: {e}", level="ERROR")
            return None

    def _io_close_hedge(self, timestamp_ms: int, qty: float, price: float, reason: str) -> Optional[float]:
        try:
            resp = self.exchange.futures_market_close_short(self.symbol_future_exchange, qty)
            fill = self._fill_from_ccxt(resp, qty)
            return fill["price"] if fill else None
        except Exception as e:
            self.logger.log(f"[Live] close hedge error: {e}", level="ERROR")
            return None

    def _run(self, *args, **kwargs) -> None:
        """The live loop is driven by grid_bot.live_runner (WebSocket candles)."""
        self.logger.log("[Live] use grid_bot.live_runner.run_live to drive the strategy", level="INFO")

    # ------------------------------------------------------------------
    # balances (L7: at most one exchange refresh per bar unless a fill happened)
    # ------------------------------------------------------------------
    def _io_refresh_balances(self) -> None:
        bar = getattr(self, "_current_bar_ts", None)
        if not getattr(self, "_balances_dirty", True) and bar is not None and getattr(self, "_balances_bar_ts", None) == bar:
            return
        self.sync_balances_to_db()
        self._balances_bar_ts = bar
        self._balances_dirty = False

    @staticmethod
    def _parse_spot_usdt(spot_bal: Any) -> tuple:
        usdt_spot = spot_bal.get("USDT", {}) if isinstance(spot_bal, dict) else {}
        spot_total = float(usdt_spot.get("total") or 0.0)
        spot_free = float(usdt_spot.get("free") if usdt_spot.get("free") is not None else spot_total)
        return spot_total, spot_free

    @staticmethod
    def _parse_futures_usdt(fut_bal: Any) -> tuple:
        info = fut_bal.get("info", {}) if isinstance(fut_bal, dict) else {}
        usdt = fut_bal.get("USDT", {}) if isinstance(fut_bal, dict) else {}
        total = float(info.get("totalWalletBalance") or usdt.get("total") or 0.0)
        avail = float(info.get("availableBalance") or usdt.get("free") or 0.0)
        return total, avail

    def sync_balances_to_db(self) -> None:
        """Fetch exchange balances; store them as the clamp for the bot budget (not as the budget itself)."""
        try:
            spot_total, spot_free = self._parse_spot_usdt(self.exchange.fetch_spot_balance())
            self._exchange_spot_free = spot_free
            self.acc_balance_db.insert_balance_with_type("SPOT", symbol=self.symbol, side="N/A", balance_usdt=spot_total, available_usdt=spot_free, notes="LIVE")
        except Exception as e:
            self.logger.log(f"[BAL] sync spot error: {e}", level="ERROR")

        try:
            total_wallet, available = self._parse_futures_usdt(self.exchange.fetch_futures_balance())
            self._exchange_futures_free = available
            self.acc_balance_db.insert_balance_with_type("FUTURES", symbol=self.symbol_future, side="N/A", balance_usdt=total_wallet, available_usdt=available, notes="LIVE")
        except Exception as e:
            self.logger.log(f"[BAL] sync futures error: {e}", level="ERROR")

    def record_hedge_balance(self, timestamp_ms: int, current_price: float, notes: str) -> None:
        """
        Fetch live balances and persist combined snapshot during hedge events.
        """
        if not hasattr(self, "acc_balance_db") or self.acc_balance_db is None:
            return

        dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        spot_total = futures_total = spot_free = futures_avail = 0.0
        try:
            spot_total, spot_free = self._parse_spot_usdt(self.exchange.fetch_spot_balance())
            self._exchange_spot_free = spot_free
        except Exception as e:
            self.logger.log(f"[HEDGE] fetch spot balance error: {e}", level="ERROR")
        try:
            futures_total, futures_avail = self._parse_futures_usdt(self.exchange.fetch_futures_balance())
            self._exchange_futures_free = futures_avail
        except Exception as e:
            self.logger.log(f"[HEDGE] fetch futures balance error: {e}", level="ERROR")

        equity = spot_total + futures_total
        try:
            self.acc_balance_db.insert_balance_with_type("SPOT", symbol=self.symbol, side="N/A", balance_usdt=spot_total, available_usdt=spot_free, notes=notes)
            self.acc_balance_db.insert_balance_with_type("FUTURES", symbol=self.symbol_future, side="N/A", balance_usdt=futures_total, available_usdt=futures_avail, notes=notes)
            self.acc_balance_db.insert_balance(
                {
                    "account_type": "COMBINED",
                    "symbol": self.symbol,
                    "record_date": dt.strftime("%Y-%m-%d"),
                    "record_time": dt.strftime("%H:%M:%S"),
                    "start_balance_usdt": round(equity, 6),
                    "net_flow_usdt": 0.0,
                    "realized_pnl_usdt": round(float(self.realized_grid_profit), 6),
                    "unrealized_pnl_usdt": 0.0,
                    "fees_usdt": 0.0,
                    "end_balance_usdt": round(equity, 6),
                    "notes": notes,
                }
            )
        except Exception as e:
            self.logger.log(f"[AccountBalance] record_hedge_balance error: {e}", level="ERROR")
