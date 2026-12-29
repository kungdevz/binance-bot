# R2 – Concentrated 9-rung ladder, ATR profit step, inventory skew: design

Section R2 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: draft, to review before code.

- `ladder.py` (rung prices and sizes), `skew.py` (pure functions of q, ATR, P0), `cycle.py` (LIFO lot state per cycle). Reuse the Harvester v2.1 LIFO engine pattern and `sinkfund.py` math by import, not by editing the harvester files.
- Order of a bar (manual §6.2): open taker actions → intra-bar fills (High / Low) → close: indicators, skew re-quote, unlock check, regime at 23:00.
- Upside lots: whether they count toward q is D2.
- Fees: maker for limit fills, taker for open actions; costs × 1.0 and × 1.5 via one config multiplier.
