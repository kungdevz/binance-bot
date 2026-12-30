# R1 – Optional forward risk fraction, zero hash impact: tasks
Section R1 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 1.1 Add `risk_per_trade` and `w_max_override` to `TrendV1Config` with validation; hash-neutral `to_json`.
- [x] 1.2 `size_entry(risk_per_trade=...)`; session passes `cfg.risk_per_trade`.
- [x] 1.3 Tests `test_r01_*`: 20 `runs.json` hashes identical (default and explicit 0.01), r20 hash differs, `w_max` override, validation, sizing scales with the risk fraction.
