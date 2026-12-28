# B3 – Sub-account configs and runbook: design

> **Not applicable / skipped (2026-12-28).** B2 failed 4 of 5 hard gates (NO-GO), so the line is closed and B3 is not built.

Section B3 of [barbell-portfolio](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- Neither engine has a live runner today (Pyramid and Harvester are backtest only). B3 either specifies the live adapters as future work or limits itself to configs and runbook; decision D-B5.
- This Mac must not connect to Binance testnet or mainnet; the runbook is executed on another machine.
