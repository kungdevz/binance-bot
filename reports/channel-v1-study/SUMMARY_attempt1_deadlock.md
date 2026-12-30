# channel_v1: one-shot study SUMMARY

Run-set hash `9c77472a8168418ddaf6af6249de3b844488c24fa93c76e621ebdd1eda308812`; PLAN commit `154169d98cdee840e8bd730a29dab152e882508d`; forced rerun: False.

## Verdict: **NO-GO**
A mode is GO iff gates C1-C6 all pass (definitions D26-D31 in `.kiro/specs/channel-v1-study/r04-one-shot-study/design.md`). The study is GO iff at least one mode is GO; if both are GO the chosen mode is `1D_PURE`. P1 and P2 decide C1, C3, C4; C2 and C5 use P1, P2 and P3. A NO-GO is reported as NO-GO.

| Mode | C1 | C2 | C3 | C4 | C5 | C6 | GO |
|---|---|---|---|---|---|---|---|
| 1D_PURE | FAIL | pass | FAIL | FAIL | pass | pass | NO-GO |
| HYBRID_1D_4H | FAIL | pass | FAIL | FAIL | pass | pass | NO-GO |

C6 detail: {"hashes_equal": true, "diff_empty": true, "tests_ok": true, "detail": {"n_hashes": 20, "passed": 332}, "pass": true}

## Standalone channel sleeve
| Run | CAGR | MDD | I_op min | PF | Trades | Win | Median win gross | Time in mkt | Wallet end | Skips |
|---|---|---|---|---|---|---|---|---|---|---|
| P1:1D_PURE:x1.0 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 0 |
| P1:1D_PURE:x1.5 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 0 |
| P1:HYBRID_1D_4H:x1.0 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 10 |
| P1:HYBRID_1D_4H:x1.5 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 10 |
| P2:1D_PURE:x1.0 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 1 |
| P2:1D_PURE:x1.5 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 1 |
| P2:HYBRID_1D_4H:x1.0 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 26 |
| P2:HYBRID_1D_4H:x1.5 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 26 |
| P3:1D_PURE:x1.0 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 0 |
| P3:1D_PURE:x1.5 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 0 |
| P3:HYBRID_1D_4H:x1.0 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 0 |
| P3:HYBRID_1D_4H:x1.5 | 0.0% | 0.0% | 1.000 | 0.00 | 0 | 0% | n/a | 0.0% | 0 | 0 |

## Combined 70/30 vs standalone trend_v1 (full capital)
| Run | Comb CAGR | Comb MDD | Comb Calmar | Trend CAGR | Trend MDD | Trend Calmar | Overlap bars | Mutex blocks | Handoffs |
|---|---|---|---|---|---|---|---|---|---|
| P1:1D_PURE:x1.0 | 9.7% | 5.1% | 1.91 | 13.3% | 6.6% | 2.01 | 0 | 0 | 0 |
| P1:1D_PURE:x1.5 | 9.6% | 5.1% | 1.88 | 13.1% | 6.6% | 1.97 | 0 | 0 | 0 |
| P1:HYBRID_1D_4H:x1.0 | 9.7% | 5.1% | 1.91 | 13.3% | 6.6% | 2.01 | 0 | 0 | 0 |
| P1:HYBRID_1D_4H:x1.5 | 9.6% | 5.1% | 1.88 | 13.1% | 6.6% | 1.97 | 0 | 0 | 0 |
| P2:1D_PURE:x1.0 | 3.0% | 5.5% | 0.54 | 4.2% | 7.5% | 0.56 | 0 | 0 | 0 |
| P2:1D_PURE:x1.5 | 2.9% | 5.7% | 0.50 | 4.0% | 7.6% | 0.52 | 0 | 0 | 0 |
| P2:HYBRID_1D_4H:x1.0 | 3.0% | 5.5% | 0.54 | 4.2% | 7.5% | 0.56 | 0 | 0 | 0 |
| P2:HYBRID_1D_4H:x1.5 | 2.9% | 5.7% | 0.50 | 4.0% | 7.6% | 0.52 | 0 | 0 | 0 |
| P3:1D_PURE:x1.0 | 1.8% | 3.7% | 0.48 | 2.5% | 5.2% | 0.49 | 0 | 0 | 0 |
| P3:1D_PURE:x1.5 | 1.7% | 3.8% | 0.44 | 2.4% | 5.2% | 0.45 | 0 | 0 | 0 |
| P3:HYBRID_1D_4H:x1.0 | 1.8% | 3.7% | 0.48 | 2.5% | 5.2% | 0.49 | 0 | 0 | 0 |
| P3:HYBRID_1D_4H:x1.5 | 1.7% | 3.8% | 0.44 | 2.4% | 5.2% | 0.45 | 0 | 0 | 0 |

Exit reasons (standalone, 1.0x):
- P1:1D_PURE:x1.0: {}
- P1:HYBRID_1D_4H:x1.0: {}
- P2:1D_PURE:x1.0: {}
- P2:HYBRID_1D_4H:x1.0: {}
- P3:1D_PURE:x1.0: {}
- P3:HYBRID_1D_4H:x1.0: {}

Disclosure: no window is unseen (same files as the closed trend_v1 study and earlier grid studies); two modes tested without multiplicity adjustment.
