# R8 – Calibration study: requirements

Section R8 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Candidates: Tier A step_pct ∈ {0.015, 0.025, 0.035} × K ∈ {0, 0.5}; Tier B step_pct ∈ {0.025, 0.040, 0.055} × K ∈ {0, 0.5}: 6 per tier.
2. Calibration data: 2021-11-22 → 2026-12-22. Tier A selected on BTC; Tier B selected on ETH and BNB pooled.
3. A `PLAN.md` with the selection rule SHALL be committed before any calibration result is read.
4. The chosen config per tier SHALL be frozen (config hash) before any hold-out runs.
