# v2.1 vs v2.0 D_ATR (data only, calibration files, scored range; no strategy run)

v2.1 VWAP = sum(P_typ x V_quote) / sum(V_quote); v2.0 VWAP = sum(V_quote) / sum(V_coin); both over 168 h; denominator ATR_1d.

| coin | bars | mean abs delta D_ATR | p99 | max | VWAP ratio (mean) | in zone v2.0 | in zone v2.1 | membership changed | entered | left |
|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 44543 | 0.0213 | 0.1485 | 0.231 | 1.00092 | 49.96% | 50.27% | 0.64% | 0.48% | 0.16% |
| ETHUSDT | 44543 | 0.0273 | 0.1811 | 0.369 | 1.00160 | 50.02% | 50.63% | 0.95% | 0.78% | 0.17% |
| BNBUSDT | 44543 | 0.0221 | 0.1472 | 0.312 | 1.00110 | 48.35% | 48.89% | 0.75% | 0.64% | 0.11% |
