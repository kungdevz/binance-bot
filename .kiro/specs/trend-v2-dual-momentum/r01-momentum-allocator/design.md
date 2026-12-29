# M1 – Momentum allocator: design
Section M1 of [trend-v2-dual-momentum](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
- `config.py`: constants (LOCKED dict feeds the hash), `TrendV2Config` frozen dataclass, `exchange_filters`, guard wrappers over `grid_bot/core/plan_guard.py`.
- `indicators.py`: `resample_ohlcv(.., '1d')` keeps complete days only; rolling windows run over existing rows (bridging). `atr_series` is Wilder with a mean seed. `z_*` is NaN when its sigma is not > 0.
- `allocator.py`: stateless. Inputs: eval_time, per-symbol signal rows, held quantities, equity at the Sunday close, filters. Output: `RebalanceResult` with eligible, selected, `w_target` and ordered `SymbolAction` list (sells first). `w_current = qty x close / equity`. Quantities use `floor_step` on decimal forms. FULL_EXIT sells the whole held quantity; dust below the filters is flagged not executable.
- Non-Sunday or non-23:00 `eval_time` returns no actions.