# B2 – Continuous Sleeve A runner, synchronized aggregator, foreground verification report: design

Section B2 of [barbell-portfolio](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- Aggregator is pure post-processing of the sleeves' hourly equity and wallet series; it never re-runs or tunes an engine.
- Sleeve ledgers are time-aligned on the common hourly index; start = first bar where all sleeves have complete indicators.
- Open decisions D-B1 to D-B4 below must be answered before coding.
