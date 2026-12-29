# T2 – Volatility sizing and asymmetric trailing exit: requirements
Section T2 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Status: done (2026-12-30). Source: [docs/TREND_FOLLOWING_V1_SPEC.md](../../../../docs/TREND_FOLLOWING_V1_SPEC.md) sections 3 and 4.

## Sizing (`sizing.py`)
1. `size_entry` SHALL compute `P_entry = Open_{t+1} * (1 + s)`, `delta_stop_0 = 3.0 * ATR_14d_d`, `R_unit = 0.01 * E_op_t`, `Q_cap = min(E_op_t * w_max, C_free_t) / (P_entry * (1 + f_taker))`, `Q_risk = R_unit / delta_stop_0` and `Q_qty = floor_step(min(Q_cap, Q_risk), stepSize)`.
2. `floor_step` SHALL round down to a multiple of `stepSize` exactly (decimal arithmetic, so `0.3` with step `0.1` stays `0.3`).
3. The entry SHALL be skipped, without raising, when `ATR_14d` is NaN or <= 0, when `E_op_t`, `C_free_t` or `Open_{t+1}` is not a positive finite number, when `Q_qty < minQty` or when `Q_qty * P_entry < minNotional`. The skip result carries `qty = 0` and a `reason`.
4. A filled quantity SHALL satisfy `Q_qty * delta_stop_0 <= R_unit` and `Q_qty * P_entry * (1 + f_taker) <= min(E_op_t * w_max, C_free_t)`.

## Position (`position.py`)
5. States SHALL be `FLAT_EARN` and `LONG_TREND`, one open position per `Position` object (one symbol).
6. `enter` SHALL record `P_entry`, `Q_qty`, `entry_notional = Q_qty * P_entry`, `entry_fee = entry_notional * f_taker`, `total_entry_cost = entry_notional + entry_fee`, `R_unit`, `P_peak = P_entry` and `P_stop = P_entry - 3.0 * ATR_14d_entry`. It SHALL refuse (`ValueError`) a skipped sizing or an already open position.
7. On the entry bar, `enter` SHALL test `Low_t <= P_stop`. If true it exits at `P_stop * (1 - s)` with reason `intrabar_stop`. Otherwise `P_peak = max(P_entry, High_t)`. The gap test does not apply (the fill is the open).
8. `on_bar` while `LONG_TREND` SHALL: exit at `Open_t * (1 - s)` with reason `gap_stop` if `Open_t <= P_stop`; else exit at `P_stop * (1 - s)` with reason `intrabar_stop` if `Low_t <= P_stop`; else set `P_peak = max(P_peak, High_t)`. `P_stop` never changes inside a bar.
9. When a bar carries a daily row (the `23:00 UTC` bar of a complete day) and the position survived, `P_stop = max(P_stop, P_peak - 3.0 * ATR_14d_d, L_10d_prev_d)`. NaN candidates are ignored. `P_stop` never decreases.
10. A closed trade SHALL carry `exit_price`, `gross_proceeds = Q_qty * P_exit`, `exit_fee = gross_proceeds * f_taker`, `net_proceeds = gross_proceeds - exit_fee`, `pi_net = net_proceeds - total_entry_cost`, `r_multiple = pi_net / R_unit`, `bars_held` (hourly bars from the entry bar to the exit bar, both counted) and `exit_reason`. After a close the state SHALL be `FLAT_EARN`.
11. No module in T2 reads a file, a CSV or the network.
