# R3 – Capital partition, 4-vault ledger, watermark split, Earn: design

Section R3 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: draft, to review before code.

- `session.py` (hourly loop, vaults, telemetry arrays), `metrics.py` (gates as a pure function of telemetry). Reuse `barbell_report.py` patterns for Earn accrual, monthly table and MDD, by import or copy without changing that tool.
- `V_alpha` is a balance only in R3; the pod that spends it comes in R4 (R3 tests run with the pod off).
- A "positive month" counts net wallet inflow > 0 over all calendar months of the run (not only active months, unlike Barbell) — D7 if the user wants active months.
