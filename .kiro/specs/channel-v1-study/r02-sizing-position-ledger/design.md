Spec index: [README](../README.md). Requirements: [requirements.md](requirements.md).

# R2 Design

Files: `sizing.py`, `position.py`, `ledger.py` in `grid_bot/strategy/channel_v1/`.

## Locked interpretations
- D9 Initial stop price = `P_entry - Delta_stop,0` (so risk per coin equals `Delta`).
- D10 `R_unit = risk_per_trade * E_op,ch` with `E_op` marked at the entry-bar open. `budget = min(E_op * w_max, C_free)`.
- D11 Extra skip reason `tp2_below_tp1`: the entry is skipped when `TP2 = min(KC_mid + 1.5 ATR, 0.995 H20) <= TP1 = KC_mid`.
- D12 Fill prices: TP1 and TP2 fill at `max(Open_t, TP) * (1 - s)` less `f_taker`; stop exits at `P_stop * (1 - s)` (intrabar) or `Open_t * (1 - s)` (gap), less `f_taker`; forced exits at `Open_t * (1 - s)`.
- D13 Per-bar order for a held position: (a) count the bar, gap stop; (b) forced exit at the open (precedence preempt handoff, macro breakdown, time stop); (c) entries; (d) intrabar stop (Low <= P_stop); (e) TP1 then TP2 (both may fill in the same bar, TP1 first); (f) ratchet. The entry bar skips the gap test but gets (d)-(f).
- D14 Ratchet triggers (TP1 filled, or `High >= P_entry + ATR_d` with the ATR locked at entry) update `P_stop` after the bar's own stop test, so the new stop applies from the next bar. `P_stop` never decreases.
- D15 `bars_held` counts the entry bar as 1. When `bars_held >= 240` at the end of a bar, the position exits at the next bar open (`time_stop`).
- D16 Macro breakdown: at the 23:00 bar of day d with `C_d < 0.97 SMA_120d`, exit at the next 00:00 open.
- D17 A trade is one entry plus all its exit legs. `Pi_net = sum(leg net proceeds) - entry cost`; `r_multiple = Pi_net / R_unit`; gross return = `(qty-weighted mean exit price) / P_entry - 1` (prices after slippage, before fees). `exit_reason` = reason of the last leg.
- D18 Sweep is evaluated when the trade closes completely, with `E_op` marked at the exit-bar open, like `trend_v1`.
- D19 Dust has zero value in equity (conservative).
