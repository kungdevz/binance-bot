# R1 – Optional forward risk fraction, zero hash impact: requirements
Section R1 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. `TrendV1Config` SHALL accept `risk_per_trade: float = 0.01` and `w_max_override: Optional[float] = None`. Defaults reproduce the studied behaviour exactly.
2. `risk_per_trade` SHALL be finite with `0 < risk_per_trade <= 0.05`; `w_max_override` SHALL be `None` or `0 < w <= 1`. Other values raise `ValueError`.
3. `TrendV1Config.w_max` SHALL return `w_max_override` when set, else `W_MAX[mode]`.
4. The config hash SHALL be unchanged when `risk_per_trade == 0.01` and `w_max_override is None`: every one of the 20 `config_hash` values in `reports/trend-v1-study/runs.json` SHALL be rebuilt bit-identical. A non-default value SHALL enter the hash.
5. `size_entry(..., risk_per_trade=0.01)` SHALL use `R_unit = risk_per_trade × E_op`; the default keeps every existing result. `TrendV1Session` SHALL pass `cfg.risk_per_trade`.
6. No locked constant (`LOCKED`, `RISK_PER_TRADE`, `W_MAX`) changes.
