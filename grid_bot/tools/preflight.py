"""
Read-only preflight for a testnet run. Places NO orders.

    podman-compose run --rm bot-live python -m grid_bot.tools.preflight

Checks: environment guard, market rules, spot + futures API keys (balances), futures one-way
position mode, wallet funding vs the bot budget, and DynamoDB access. Exit code 1 on any FAIL.
"""
import os
import sys

from grid_bot.exchange import ExchangeSync, resolve_binance_env

results = []


def check(name, fn):
    try:
        ok, detail = fn()
    except Exception as e:  # noqa: BLE001 - report every failure, keep going
        ok, detail = False, f"{type(e).__name__}: {str(e)[:200]}"
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    return ok


def main() -> int:
    symbol = os.getenv("SYMBOL", "BNB/USDT")
    fut_symbol = os.getenv("FUTURES_SYMBOL", symbol)
    capital = float(os.getenv("INITIAL_CAPITAL", "0") or 0)
    reserve = float(os.getenv("RESERVE_RATIO", "0.3") or 0.3)
    spot_need = capital * (1 - reserve)  # spot budget + reserve stay on the spot wallet
    fut_need = capital * reserve  # futures margin share

    env = resolve_binance_env()
    check("environment", lambda: (env == "testnet", f"BINANCE_ENV={env}"))
    check("keys present", lambda: (all(os.getenv(k) for k in ("API_SPOT_KEY_TEST", "API_SPOT_SECRET_TEST", "API_TEST_KEY_FUTURE", "API_TEST_SECRET_FUTURE")), "4 testnet key variables set"))

    ex = ExchangeSync(symbol, fut_symbol, binance_env=env)
    check("markets", lambda: (True, f"spot {symbol} min notional {ex.spot_min_notional()} | futures {ex.symbol_futures} min notional {ex.futures_min_notional()}"))

    def spot_bal():
        b = ex.fetch_spot_balance()
        usdt = float((b.get("USDT") or {}).get("free") or 0)
        base = ex.base_asset(symbol)
        held = float((b.get(base) or {}).get("total") or 0)
        return usdt >= spot_need, f"USDT free={usdt:.2f} (need ≥ {spot_need:.2f}), {base} held={held}"

    def fut_bal():
        b = ex.fetch_futures_balance()
        info = b.get("info") or {}
        avail = float(info.get("availableBalance") or (b.get("USDT") or {}).get("free") or 0)
        return avail >= fut_need, f"USDT available={avail:.2f} (need ≥ {fut_need:.2f})"

    def one_way():
        r = ex.futures.fapiPrivateGetPositionSideDual()
        dual = str(r.get("dualSidePosition")).lower() == "true"
        return not dual, "one-way mode" if not dual else "HEDGE MODE is on → switch the futures account to One-way mode"

    def short_pos():
        qty, entry = ex.fetch_futures_short()
        return True, f"current short qty={qty} entry={entry}"

    check("spot key + balance", spot_bal)
    check("futures key + balance", fut_bal)
    check("futures position mode", one_way)
    check("futures position read", short_pos)

    def dynamo():
        from grid_bot.database.strategy_state import StrategyState

        st = StrategyState().load(symbol)
        return True, f"strategy_state reachable, saved state: {'yes' if st else 'none'}"

    check("dynamodb", dynamo)

    failed = results.count(False)
    print(f"\n{len(results) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
