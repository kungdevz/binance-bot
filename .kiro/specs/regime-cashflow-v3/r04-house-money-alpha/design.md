# R4 – House-money alpha futures pod: design

Section R4 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: draft, to review before code.

- `alpha_pod.py`: `AlphaPod.on_bar(perp_bar, funding)`, `signal(daily_row, regime)`. ATR4h from 4h resampled perp bars.
- Stop checks intra-bar on perp High / Low; stop fill at the stop price × (1 ∓ s), gap-through fills at the open.
- Data: `*_PERP_1h_1857d.csv`, `*_FUNDING_1857d.csv` (seen span only, cut at 2025-12-15).
