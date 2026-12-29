"""
Print a status summary of a live/testnet run from DynamoDB (uses the same env as the bot).

    podman-compose run --rm bot-live python -m grid_bot.tools.status
"""
import json
import os
from collections import Counter
from datetime import datetime, timezone

from grid_bot.database.account_balance import AccountBalance
from grid_bot.database.future_orders import FuturesOrders
from grid_bot.database.ohlcv_data import OhlcvData
from grid_bot.database.spot_orders import SpotOrders
from grid_bot.database.strategy_state import StrategyState


def _ts(ms):
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if ms else "-"


def main() -> None:
    symbol = os.getenv("SYMBOL", "BNB/USDT")
    prefix = os.getenv("DYNAMODB_TABLE_PREFIX", "gridbot_")
    print(f"symbol={symbol} table_prefix={prefix}")

    candles = OhlcvData().get_recent_ohlcv(symbol, 3)
    if candles.empty:
        print("candles: none yet")
    else:
        last = candles.iloc[0]
        print(f"candles: last open={_ts(last['timestamp'])} close={last['close']} atr14={last['atr_14']:.4f} ema14={last['ema_14']:.4f}")

    state = StrategyState().load(symbol)
    if not state:
        print("state: none saved yet")
    else:
        pos = state.get("positions", [])
        h = state.get("hedge_position")
        print(f"state: positions={len(pos)} qty={sum(p['qty'] for p in pos):.6f} hedge={'qty=%.6f entry=%.4f' % (h['qty'], h['entry']) if h else 'none'}")
        print(f"       budget spot={state.get('available_capital'):.4f} futures={state.get('futures_available_margin'):.4f} realized={state.get('realized_grid_profit'):.4f}")
        print(f"       pending_recenter={state.get('pending_recenter')} recovery_mode={state.get('recovery_mode')} grid_group={state.get('grid_group_id')}")
        for p in pos:
            print(f"       - entry={p['entry_price']:.4f} qty={p['qty']:.6f} target={p['target_price']:.4f} level={p['grid_price']:.4f} opened={_ts(p['opened_at'])}")

    # live records use Binance's symbol (BNBUSDT); backtest mocks use the ccxt symbol (BNB/USDT)
    repo = SpotOrders()
    spot = repo.list_orders(symbol.replace("/", "")) + (repo.list_orders(symbol) if "/" in symbol else [])
    print(f"spot orders: {len(spot)} {dict(Counter((r.get('side'), r.get('status')) for r in spot))}")
    fut = FuturesOrders().list_orders(os.getenv("FUTURES_SYMBOL", symbol))
    print(f"futures rows: {len(fut)} {dict(Counter(r.get('status') for r in fut))}")

    bal = AccountBalance()
    for t, sym in (("SPOT", symbol), ("FUTURES", os.getenv("FUTURES_SYMBOL", symbol))):
        row = bal.get_latest_balance_by_type(t, sym)
        if row:
            print(f"balance {t}: total={row['start_balance_usdt']} free={row['end_balance_usdt']} at {row['record_date']} {row['record_time']}")

    if os.getenv("STATUS_JSON"):
        print(json.dumps(state or {}, indent=2))


if __name__ == "__main__":
    main()
