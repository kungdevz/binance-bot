# Before/after F18 + F19, BNB footprint blocks (23) + placebo

```
carry_all+gate:fp_buy+tp2  (23 blocks)
  mean -0.96% → -0.87%  (Δ +0.08 pp, better 6, worse 4, same 13)
  median +0.09% → +0.02%   worst -10.92% → -10.76%   profitable 12 → 12
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 1.5/block  rebuilds after hedge exit 0.5/block  hedge closes {'TP': 18, 'MAX_LOSS': 6, 'SL_REVERSAL': 4, 'RECENTER': 14, 'REVERSAL_CUT': 4}
liquidate+tp2  (23 blocks)
  mean -1.72% → -1.61%  (Δ +0.11 pp, better 7, worse 5, same 11)
  median -1.70% → -0.87%   worst -7.40% → -7.15%   profitable 8 → 9
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 2.5/block  rebuilds after hedge exit 1.0/block  hedge closes {'RECENTER': 31, 'TP': 9, 'MAX_LOSS': 13, 'NO_SPOT': 4}
liquidate+gate:fp_buy+tp2  (23 blocks)
  mean -0.73% → -0.62%  (Δ +0.11 pp, better 6, worse 6, same 11)
  median -0.67% → -0.32%   worst -2.73% → -2.95%   profitable 7 → 7
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 1.5/block  rebuilds after hedge exit 0.4/block  hedge closes {'TP': 16, 'MAX_LOSS': 7, 'SL_REVERSAL': 4, 'RECENTER': 8}
liquidate+gate:fp_buy  (23 blocks)
  mean -0.82% → -0.71%  (Δ +0.11 pp, better 6, worse 6, same 11)
  median -0.67% → -0.37%   worst -2.54% → -2.95%   profitable 7 → 7
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 1.5/block  rebuilds after hedge exit 0.4/block  hedge closes {'TP': 16, 'MAX_LOSS': 6, 'SL_REVERSAL': 4, 'RECENTER': 8}
liquidate  (23 blocks)
  mean -2.22% → -1.85%  (Δ +0.37 pp, better 10, worse 2, same 11)
  median -2.07% → -1.06%   worst -8.15% → -7.38%   profitable 7 → 7
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 2.3/block  rebuilds after hedge exit 1.0/block  hedge closes {'RECENTER': 31, 'TP': 9, 'MAX_LOSS': 12, 'NO_SPOT': 3}
placebo shift 168: mean -0.88 worst -3.13 gaps 0.00
placebo shift 336: mean -0.81 worst -4.01 gaps 0.00
placebo shift 504: mean -1.03 worst -3.95 gaps 0.00
real minus mean placebo: +0.29 pp (13/23)
```
