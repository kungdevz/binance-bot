Spec index: [README](../README.md). Design: [design.md](design.md).

# R2 Tasks
- [x] `sizing.py`: `size_entry` with skip reasons bad_atr, bad_input, rr_below_min, edge_below_min, below_min_qty, below_min_notional.
- [x] `position.py`: `ChannelPosition` with partial exits, ratchet, forced exits, `ClosedTrade`.
- [x] `ledger.py`: `SleeveLedger` (cash identity, coin identity with dust, sweep).
- [x] Tests: sizing numbers by hand, floor_step, fee deduction, TP1 fallback to full exit, stop-before-TP in one bar, ratchet monotonic, time stop at 240, dust conservation <= 1e-9.
