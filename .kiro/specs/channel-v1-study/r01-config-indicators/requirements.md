Spec index: [README](../README.md). Source: `docs/TREND_CHANNEL_V1_SPEC.md` sections 2-3.

# R1 Requirements: config, indicators, signals

1. `ChannelV1Config` is `@dataclass(frozen=True)`; every field of spec 2.3 plus `cost_mult`, `period`, `capital_per_coin`, `sleeve_share` is hashed (SHA-256 of sorted JSON including `f_taker`, `slippage`, `r_earn` = 0.0). Validation rejects unknown mode, symbols outside the 4-coin order, `cost_mult` not in (1.0, 1.5).
2. Daily bars: UTC days with all 24 closed 1h bars only; 4h bars: UTC 4h blocks with all 4 closed 1h bars only. Gaps are bridged.
3. Shared columns (`sma_120d`, `er_14d`, `atr_14d`, `h_20d_prev`) come from `trend_v1.indicators.daily_table` unchanged (bit-for-bit).
4. New columns: `ema_20d` (seed = mean of first 20 closes, alpha 2/21), `kc_mid/lower/upper`, `tp2_d`, `w_half`, `adx_14d` (Wilder), `rsi_14` (Wilder) on the trigger timeframe, `regime_ok`.
5. Entry signal (spec 3.3): sweep, reclaim close, oversold, no-breakout-collision. Causal: row of day d only uses data closed at 23:00 UTC of d; a 4h trigger only uses the latest day whose close is at or before the 4h bar close.
6. No NaN comparison may produce a signal.
