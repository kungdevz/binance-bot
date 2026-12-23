import asyncio
import os

from grid_bot.backtest_strategy import BacktestGridStrategy
from grid_bot.database.logger import Logger


def _strategy_options() -> dict:
    """Opt-in strategy options shared by backtest and live (defaults keep the original behavior)."""
    return {
        "recenter_mode": os.getenv("RECENTER_MODE", "liquidate"),
        "of_gate": os.getenv("OF_GATE", "off"),
        "hedge_enabled": os.getenv("HEDGE_ENABLED", "true").lower() in ("1", "true", "yes"),
        "spacing_mode": os.getenv("SPACING_MODE", "atr"),
        "tp_spacings": float(os.getenv("TP_SPACINGS", "1") or 1),
    }


async def main():

    logger = Logger()
    mode = os.getenv("MODE")
    spot_symbol = os.getenv("SYMBOL")
    futures_symbol = os.getenv("FUTURES_SYMBOL")

    if mode == "backtest":
        bt = BacktestGridStrategy(
            symbol=spot_symbol,
            symbol_future=futures_symbol,
            initial_capital=float(os.getenv("INITIAL_CAPITAL", 1000) or 1000),
            grid_levels=int(os.getenv("GRID_LEVELS", 10)),
            atr_multiplier=float(os.getenv("ATR_MULTIPLIER", 1.0)),
            reserve_ratio=float(os.getenv("RESERVE_RATIO", 0.3)),
            logger=logger,
            order_size_usdt=float(os.getenv("ORDER_SIZE_USDT", 0) or 0),
            futures_file=os.getenv("FUTURES_OHLCV_FILE") or None,
            funding_file=os.getenv("FUNDING_FILE") or None,
            **_strategy_options(),
        )
        file_path = os.getenv("OHLCV_FILE")
        if not file_path or not os.path.exists(file_path):
            raise ValueError("OHLCV_FILE must be set in env or config for backtest and point to an existing file")
        bt._run(file_path)
        return

    # ---------------- live (Binance testnet by default; mainnet needs ALLOW_MAINNET=true) ----------------
    from grid_bot.exchange import resolve_binance_env
    from grid_bot.live_runner import install_stop_signals, run_live, ws_url
    from grid_bot.live_strategy import LiveGridStrategy

    binance_env = resolve_binance_env()
    timeframe = os.getenv("TIMEFRAME", "1h")

    lg = LiveGridStrategy(
        symbol_spot=spot_symbol,
        symbol_future=futures_symbol,
        initial_capital=float(os.getenv("INITIAL_CAPITAL", 0) or 0),
        grid_levels=int(os.getenv("GRID_LEVELS", 5)),
        atr_multiplier=float(os.getenv("ATR_MULTIPLIER", 1.0)),
        order_size_usdt=float(os.getenv("ORDER_SIZE_USDT", 10)),
        reserve_ratio=float(os.getenv("RESERVE_RATIO", 0.3)),
        logger=logger,
        binance_env=binance_env,
        **_strategy_options(),
    )

    stop = asyncio.Event()
    install_stop_signals(stop)
    url = ws_url(spot_symbol, timeframe, binance_env)
    logger.log(f"✅ Live bot env={binance_env} symbol={spot_symbol} timeframe={timeframe}", level="INFO")
    await run_live(lg, lg.exchange, spot_symbol, timeframe, url, stop=stop)


if __name__ == "__main__":
    asyncio.run(main())
