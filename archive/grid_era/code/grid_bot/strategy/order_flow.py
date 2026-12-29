"""
Candle-based order-flow signals (approximation of docs/Grid-Order-Flow.md without tick data).

- Volume Profile from candles: each candle's volume is spread evenly over its [low, high] range
  into price bins; POC = densest bin; Value Area = bins around the POC holding `value_area` of volume.
- Pressure: (taker buy − taker sell) / total volume over the last `pressure_bars` candles, in [-1, 1].
  Taker buy volume = aggressive (market) buys; taker sell = volume − taker buy.

Gate states (used by BaseGridStrategy when of_gate != "off"):
  balanced  – price inside [VAL, VAH] and |pressure| ≤ balanced_max  → grid may buy
  breakdown – price < VAL and pressure ≤ −break_min                    → no buys; of_gate=exit sells spot
  breakout  – price > VAH and pressure ≥ +break_min                    → no buys (price left the range up)
  outside   – anything else (outside range, or pressure not balanced)  → no buys
  warmup    – not enough history yet                                    → no buys
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque, Optional, Tuple

import numpy as np


def volume_profile(highs, lows, vols, bins: int = 50, value_area: float = 0.70) -> Tuple[float, float, float]:
    """Return (VAL, POC, VAH) for the given candles."""
    highs = np.asarray(highs, dtype=float)
    lows = np.asarray(lows, dtype=float)
    vols = np.asarray(vols, dtype=float)
    lo, hi = float(lows.min()), float(highs.max())
    if hi <= lo:
        return lo, lo, hi
    edges = np.linspace(lo, hi, bins + 1)
    width = edges[1] - edges[0]
    hist = np.zeros(bins)
    for h, l, v in zip(highs, lows, vols):
        if v <= 0:
            continue
        if h <= l:  # flat candle: all volume in one bin
            hist[min(bins - 1, int((l - lo) / width))] += v
            continue
        # overlap of [l, h] with each bin, proportional allocation
        overlap = np.clip(np.minimum(edges[1:], h) - np.maximum(edges[:-1], l), 0.0, None)
        hist += v * overlap / (h - l)
    poc_i = int(hist.argmax())
    total = hist.sum()
    lo_i = hi_i = poc_i
    acc = hist[poc_i]
    while acc < value_area * total and (lo_i > 0 or hi_i < bins - 1):
        below = hist[lo_i - 1] if lo_i > 0 else -1.0
        above = hist[hi_i + 1] if hi_i < bins - 1 else -1.0
        if above >= below:
            hi_i += 1
            acc += above
        else:
            lo_i -= 1
            acc += below
    return float(edges[lo_i]), float((edges[poc_i] + edges[poc_i + 1]) / 2), float(edges[hi_i + 1])


def pressure(vols, taker_buys) -> float:
    vols = np.asarray(vols, dtype=float)
    tb = np.asarray(taker_buys, dtype=float)
    total = vols.sum()
    if total <= 0:
        return 0.0
    return float((2.0 * tb.sum() - total) / total)


@dataclass
class GateReading:
    state: str
    val: float = 0.0
    poc: float = 0.0
    vah: float = 0.0
    pressure: float = 0.0


class OrderFlowGate:
    def __init__(self, profile_bars: int = 336, pressure_bars: int = 6, balanced_max: float = 0.10, break_min: float = 0.10, bins: int = 50, value_area: float = 0.70):
        self.profile_bars = int(profile_bars)
        self.pressure_bars = int(pressure_bars)
        self.balanced_max = float(balanced_max)
        self.break_min = float(break_min)
        self.bins = int(bins)
        self.value_area = float(value_area)
        self._buf: Deque[Tuple[float, float, float, Optional[float]]] = deque(maxlen=self.profile_bars)

    def update(self, high: float, low: float, volume: float, taker_buy_volume: Optional[float]) -> None:
        self._buf.append((float(high), float(low), float(volume), None if taker_buy_volume is None else float(taker_buy_volume)))

    def read(self, price: float) -> GateReading:
        if len(self._buf) < self.profile_bars:
            return GateReading("warmup")
        hs, ls, vs, tbs = zip(*self._buf)
        val, poc, vah = volume_profile(hs, ls, vs, bins=self.bins, value_area=self.value_area)
        recent = list(self._buf)[-self.pressure_bars :]
        if any(t is None for _, _, _, t in recent):
            p = 0.0  # no taker data → range-only gate
        else:
            p = pressure([v for _, _, v, _ in recent], [t for _, _, _, t in recent])
        if price < val and p <= -self.break_min:
            state = "breakdown"
        elif price > vah and p >= self.break_min:
            state = "breakout"
        elif val <= price <= vah and abs(p) <= self.balanced_max:
            state = "balanced"
        else:
            state = "outside"
        return GateReading(state, val, poc, vah, p)
