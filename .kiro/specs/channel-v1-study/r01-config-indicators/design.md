Spec index: [README](../README.md). Requirements: [requirements.md](requirements.md).

# R1 Design

Files: `grid_bot/strategy/channel_v1/config.py`, `indicators.py`.

## Locked interpretations (spec is silent or ambiguous; fixed before any CSV)
- D1 `H_{20d,d-1}` = column `h_20d_prev` of row d (max of highs of days d-20..d-1), same as `trend_v1`.
- D2 ADX: TR, +DM, -DM from complete days (row 0 NaN), each smoothed with `core.indicators.wilder_series` (seed = mean of first 14 valid values). `DI = 100 * smoothed DM / smoothed TR`, `DX = 100 |+DI - -DI| / (+DI + -DI)` (0 when the denominator is 0), `ADX = wilder_series(DX)`.
- D3 RSI: Wilder, seed = mean of the first 14 close changes; `RSI = 100` when avg loss is 0 and avg gain > 0, `50` when both are 0. First defined index 14.
- D4 `1D_PURE`: trigger bar tau = complete day d; RSI on daily closes; `tau-1` = previous complete day row. Execution at day d+1 00:00 open.
- D5 `HYBRID_1D_4H`: trigger bar tau = complete 4h block (RSI on 4h closes; `tau-1` = previous complete 4h row). Levels come from the latest complete day d with `d + 24h <= close(tau)`; for the 20:00 block that is the same UTC day. Execution at the 1h open that follows the block (`close(tau)`). Regime gate and `W_half` are those of day d.
- D6 Discount rank value `(KC_mid - C_tau) / ATR` is stored with each signal.
- D7 Config symbols are an ordered subset of the 4-coin tuple, 3 or 4 symbols (P1 has no SOL data), same rule as `TrendV1Config`.
- D8 Capital: `capital = capital_per_coin * len(symbols) * sleeve_share`, defaults 10,000 and 0.30. Standalone channel runs use the same 30% sleeve capital.

## API
- `daily_table(df_1h) -> DataFrame`, `bars_4h(df_1h) -> DataFrame`, `signal_table(df_1h, mode) -> DataFrame` (index = exec time; columns kc_mid, kc_lower, atr, tp2_d, h20, discount, day).

## Attempt 2 amendments (in place)
- D35 `regime_ok_d = (C_d > SMA_120) and (C_d <= H20_prev_d) and (ER_14 <= 0.30) and (ADX_14 < 28.0) and (0.035 <= W_half <= 0.180)`. `KC_lower = EMA20 - 1.75 ATR`, `KC_upper = EMA20 + 1.75 ATR`, `TP2_d = EMA20 + 1.5 ATR` unchanged.
- D36 Oversold: `min(RSI_tau, RSI_tau-1) < 42.0`. Condition 4 stays `C_tau <= H20_prev`.
- D37 Each signal also carries `sweep_low = min(L_tau, L_tau-1)` (daily lows in `1D_PURE`, 4h lows in `HYBRID_1D_4H`).
