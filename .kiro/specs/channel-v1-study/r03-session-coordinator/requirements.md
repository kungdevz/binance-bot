Spec index: [README](../README.md). Source: `docs/TREND_CHANNEL_V1_SPEC.md` sections 4.5 and 5.

# R3 Requirements: session and coordinator

1. `ChannelV1Session` runs hourly bars causally: signals precomputed from complete bars, executed only at their exec time, never queued across a missing bar.
2. At most `max_open_positions = 2` open positions; simultaneous candidates ranked by discount (tie: config order).
3. Coordinator: `trend_v1` is evaluated first with its own sleeve cash (70%). `channel_v1` uses its own sleeve cash (30%). No cash moves between sleeves.
4. Preemption: when `trend_v1` fills a long on symbol i while `channel_v1` holds i, `channel_v1` closes at `Open_t (1 - s)` with `exit_reason = "trend_preempt_handoff"`, proceeds to the channel sleeve.
5. Mutex: while `trend_v1` holds i (entry bar through exit bar, inclusive), `channel_v1` entries on i are rejected and counted as `BLOCKED_BY_TREND_MUTEX`.
6. Output telemetry per bar: both sleeves' `C_op`, `W_cf`, equity, conservation gaps, and per-symbol held flags, so the zero-overlap test is computed from state, not from the mutex rule.
