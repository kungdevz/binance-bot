"""Shared spot exchange filters from the committed public `exchangeInfo` snapshot (`spot_filters.json`).

Promoted from the archived Harvester package (`archive/grid_era/code/grid_bot/strategy/harvester/filters.py`); logic and snapshot are unchanged.
"""
import json
import os
from dataclasses import dataclass
from typing import Dict

PATH = os.path.join(os.path.dirname(__file__), "spot_filters.json")


@dataclass(frozen=True)
class Filters:
    step: float
    min_qty: float
    tick: float
    min_notional: float


def parse_exchange_info(info: dict, symbols) -> Dict[str, dict]:
    """exchangeInfo JSON -> {symbol: {stepSize, minQty, tickSize, minNotional, status}}. NOTIONAL wins over MIN_NOTIONAL."""
    out = {}
    for s in info["symbols"]:
        if s["symbol"] not in symbols:
            continue
        f = {x["filterType"]: x for x in s["filters"]}
        notional = f.get("NOTIONAL") or f.get("MIN_NOTIONAL")
        if not notional or "LOT_SIZE" not in f or "PRICE_FILTER" not in f:
            raise ValueError(f"{s['symbol']}: missing LOT_SIZE / PRICE_FILTER / NOTIONAL")
        out[s["symbol"]] = {"stepSize": float(f["LOT_SIZE"]["stepSize"]), "minQty": float(f["LOT_SIZE"]["minQty"]),
                            "tickSize": float(f["PRICE_FILTER"]["tickSize"]), "minNotional": float(notional["minNotional"]),
                            "status": s["status"]}
    missing = set(symbols) - set(out)
    if missing:
        raise ValueError(f"exchangeInfo lacks {sorted(missing)}")
    return out


def load(path: str = PATH) -> dict:
    return json.load(open(path))


def get(symbol: str, period: str = "current", path: str = PATH) -> Filters:
    """Filters of a symbol; period 'temporal' applies the snapshot's history overrides (if any) for the 2017–2021 hold-out."""
    snap = load(path)
    f = dict(snap["symbols"][symbol])
    if period != "current":
        f.update(snap.get("history_overrides", {}).get(period, {}).get(symbol, {}))
    return Filters(f["stepSize"], f["minQty"], f["tickSize"], f["minNotional"])
