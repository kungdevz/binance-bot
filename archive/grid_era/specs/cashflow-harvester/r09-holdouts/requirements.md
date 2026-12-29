# R9 – Hold-outs: requirements

Section R9 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Two single-shot hold-outs SHALL run with the frozen configs and zero re-tuning: temporal (BTC with Tier A; ETH, BNB with Tier B; 2017–2021) and cross-sectional (SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI with Tier B; 2021-11 → 2026-12, SUI from 2023).
2. Each hold-out SHALL refuse to run without a committed hold-out PLAN.md carrying the config hashes (R10 guard of v1), and SHALL refuse a second run unless forced with a logged reason.
3. Results SHALL be reported per coin against the same 5 gates, with the per-coin outcome GO / CONDITIONAL GO / NO-GO of the design.
