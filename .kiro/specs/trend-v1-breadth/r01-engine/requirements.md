# Requirements: Engine
[Back to spec](../README.md)

Add `breadth` mode to `TrendV1Config` (`capital_override`, `max_open_slots`, `heat_cap_r`, `w_max_thin`, `thin_symbols`), per-coin slippage overlay, `Position.open_risk`, slot and heat rules in `TrendV1Session`, and `breadth.py` helpers.

All 20 studied config hashes unchanged (test). Portfolio configs give identical telemetry and trades to `43ca9e1`. With `max_open_slots`, candidates rank by `(-ER_14d, symbol)`; rejections are counted. `heat_cap_r` rejects a candidate when summed `open_risk` plus its own exceeds `heat_cap_r * risk_per_trade * E_op`. Thin coins use `w_max_thin`.
