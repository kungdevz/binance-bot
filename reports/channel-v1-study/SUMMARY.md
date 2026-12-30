# channel_v1: one-shot study SUMMARY

Run-set hash `c4f156c048ea92803e8dc8adb56271efc3eff02f9a4546b3107e00d2a1e9ec50`; PLAN commit `e4e9a161ffb5c4ef794b47f5926c4068dc8227ee`; forced rerun: True.

## Verdict: **NO-GO**
A mode is GO iff gates C1-C6 all pass (definitions D26-D31 in `.kiro/specs/channel-v1-study/r04-one-shot-study/design.md`). The study is GO iff at least one mode is GO; if both are GO the chosen mode is `1D_PURE`. P1 and P2 decide C1, C3, C4; C2 and C5 use P1, P2 and P3. A NO-GO is reported as NO-GO.

| Mode | C1 | C2 | C3 | C4 | C5 | C6 | GO |
|---|---|---|---|---|---|---|---|
| 1D_PURE | FAIL | pass | pass | pass | pass | pass | NO-GO |
| HYBRID_1D_4H | FAIL | pass | FAIL | FAIL | pass | pass | NO-GO |

C6 detail: {"hashes_equal": true, "diff_empty": true, "tests_ok": true, "detail": {"n_hashes": 20, "passed": 336}, "pass": true}

## Standalone channel sleeve
| Run | CAGR | MDD | I_op min | PF | Trades | Win | Median win gross | Time in mkt | Wallet end | Skips |
|---|---|---|---|---|---|---|---|---|---|---|
| P1:1D_PURE:x1.0 | 1.7% | 2.3% | 0.998 | 5.23 | 5 | 80% | 10.0% | 2.3% | 0 | 8 |
| P1:1D_PURE:x1.5 | 1.7% | 2.3% | 0.998 | 5.06 | 5 | 80% | 10.0% | 2.3% | 0 | 8 |
| P1:HYBRID_1D_4H:x1.0 | 0.6% | 4.8% | 0.972 | 1.08 | 15 | 47% | 9.2% | 4.4% | 0 | 3 |
| P1:HYBRID_1D_4H:x1.5 | 0.5% | 4.9% | 0.971 | 1.04 | 15 | 40% | 9.5% | 4.4% | 0 | 3 |
| P2:1D_PURE:x1.0 | 0.1% | 4.4% | 0.989 | 1.05 | 13 | 54% | 4.2% | 3.9% | 171 | 22 |
| P2:1D_PURE:x1.5 | -0.0% | 4.5% | 0.986 | 1.00 | 13 | 31% | 6.0% | 3.9% | 169 | 22 |
| P2:HYBRID_1D_4H:x1.0 | 1.3% | 3.9% | 0.979 | 1.63 | 40 | 68% | 3.3% | 8.7% | 182 | 10 |
| P2:HYBRID_1D_4H:x1.5 | 0.7% | 6.1% | 0.977 | 1.30 | 41 | 32% | 6.0% | 8.7% | 179 | 8 |
| P3:1D_PURE:x1.0 | -2.8% | 2.9% | 0.972 | 0.01 | 4 | 25% | 0.3% | 4.1% | 0 | 1 |
| P3:1D_PURE:x1.5 | -2.9% | 3.0% | 0.971 | 0.00 | 4 | 0% | n/a | 4.1% | 0 | 1 |
| P3:HYBRID_1D_4H:x1.0 | -2.0% | 3.7% | 0.980 | 0.33 | 6 | 33% | 2.2% | 7.2% | 0 | 2 |
| P3:HYBRID_1D_4H:x1.5 | -4.2% | 5.3% | 0.958 | 0.00 | 7 | 0% | n/a | 7.2% | 0 | 0 |

## Combined 70/30 vs standalone trend_v1 (full capital)
| Run | Comb CAGR | Comb MDD | Comb Calmar | Trend CAGR | Trend MDD | Trend Calmar | Overlap bars | Mutex blocks | Handoffs |
|---|---|---|---|---|---|---|---|---|---|
| P1:1D_PURE:x1.0 | 10.1% | 5.0% | 2.01 | 13.3% | 6.6% | 2.01 | 0 | 0 | 0 |
| P1:1D_PURE:x1.5 | 10.0% | 5.1% | 1.98 | 13.1% | 6.6% | 1.97 | 0 | 0 | 0 |
| P1:HYBRID_1D_4H:x1.0 | 9.9% | 5.1% | 1.95 | 13.3% | 6.6% | 2.01 | 0 | 0 | 0 |
| P1:HYBRID_1D_4H:x1.5 | 9.7% | 5.1% | 1.91 | 13.1% | 6.6% | 1.97 | 0 | 0 | 0 |
| P2:1D_PURE:x1.0 | 3.0% | 5.3% | 0.57 | 4.2% | 7.5% | 0.56 | 0 | 0 | 0 |
| P2:1D_PURE:x1.5 | 2.9% | 5.4% | 0.53 | 4.0% | 7.6% | 0.52 | 0 | 0 | 0 |
| P2:HYBRID_1D_4H:x1.0 | 3.3% | 5.3% | 0.63 | 4.2% | 7.5% | 0.56 | 0 | 0 | 0 |
| P2:HYBRID_1D_4H:x1.5 | 3.1% | 5.5% | 0.56 | 4.0% | 7.6% | 0.52 | 0 | 0 | 0 |
| P3:1D_PURE:x1.0 | 0.9% | 4.5% | 0.21 | 2.5% | 5.2% | 0.49 | 0 | 0 | 0 |
| P3:1D_PURE:x1.5 | 0.8% | 4.6% | 0.17 | 2.4% | 5.2% | 0.45 | 0 | 0 | 0 |
| P3:HYBRID_1D_4H:x1.0 | 1.2% | 4.3% | 0.27 | 2.5% | 5.2% | 0.49 | 0 | 0 | 0 |
| P3:HYBRID_1D_4H:x1.5 | 0.4% | 4.9% | 0.08 | 2.4% | 5.2% | 0.45 | 0 | 0 | 0 |

Exit reasons (standalone, 1.0x):
- P1:1D_PURE:x1.0: {'intrabar_stop': 2, 'time_stop': 2, 'tp2': 1}
- P1:HYBRID_1D_4H:x1.0: {'intrabar_stop': 10, 'macro_breakdown': 1, 'time_stop': 3, 'tp2': 1}
- P2:1D_PURE:x1.0: {'intrabar_stop': 9, 'macro_breakdown': 1, 'time_stop': 1, 'tp2': 2}
- P2:HYBRID_1D_4H:x1.0: {'intrabar_stop': 27, 'macro_breakdown': 2, 'time_stop': 7, 'tp2': 4}
- P3:1D_PURE:x1.0: {'intrabar_stop': 4}
- P3:HYBRID_1D_4H:x1.0: {'intrabar_stop': 5, 'time_stop': 1}

Disclosure: no window is unseen (same files as the closed trend_v1 study and earlier grid studies); two modes tested without multiplicity adjustment.
