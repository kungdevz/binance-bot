# Before/after F18 + F19 (design §2.7a), paired on the same 69 blocks

Before: reports/hedge-tp2/ (old engine). After: this folder. F18 alone on the default: reports/fix-f18-only/.

```
liquidate  (69 blocks)
  mean -2.25% → -2.31%  (Δ -0.05 pp, better 6, worse 8, same 55)
  median -1.63% → -1.53%   worst -8.61% → -8.61%   profitable 13 → 13
  by label: down -4.61→-4.87  drift -2.21→-2.07  sideways -1.63→-1.80  up +0.12→+0.08
  per block USDT: gridTP +14.4→+14.6  forced -32.9→-33.4  hedge +0.4→-0.3  hedgeOpen →+0.0  buys 71→72  DD -3.32→-3.33
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 0.0/block  rebuilds after hedge exit 0.0/block  hedge closes {'RECENTER': 134, 'TP': 21, 'MAX_LOSS': 73, 'NO_SPOT': 20}

carry_all+tp2  (69 blocks)
  mean -1.49% → -1.56%  (Δ -0.06 pp, better 14, worse 9, same 46)
  median +0.03% → +0.10%   worst -13.94% → -16.03%   profitable 35 → 36
  by label: down -6.57→-6.98  drift +0.05→+0.13  sideways -0.29→-0.25  up +1.45→+1.50
  per block USDT: gridTP +9.0→+9.0  forced +0.7→+1.3  hedge +1.2→+0.6  hedgeOpen →-0.3  buys 56→55  DD -4.21→-4.24
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 2.5/block  rebuilds after hedge exit 0.4/block  hedge closes {'RECENTER': 138, 'TP': 11, 'SL_REVERSAL': 16, 'MAX_LOSS': 16, 'REVERSAL_CUT': 5}
carry_all  (69 blocks)
  mean -1.67% → -1.76%  (Δ -0.09 pp, better 12, worse 13, same 44)
  median -0.23% → -0.13%   worst -13.98% → -16.04%   profitable 32 → 32
  by label: down -6.57→-7.00  drift -0.14→-0.09  sideways -0.45→-0.44  up +1.07→+1.11
  per block USDT: gridTP +9.7→+9.7  forced -1.8→-1.1  hedge +1.5→+0.6  hedgeOpen →-0.3  buys 71→70  DD -4.12→-4.19
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 2.5/block  rebuilds after hedge exit 0.4/block  hedge closes {'RECENTER': 138, 'TP': 11, 'SL_REVERSAL': 15, 'MAX_LOSS': 15, 'REVERSAL_CUT': 6}
carry_all+gate:buy+tp2  (69 blocks)
  mean -1.57% → -1.43%  (Δ +0.14 pp, better 21, worse 15, same 33)
  median -0.59% → -0.58%   worst -11.78% → -15.97%   profitable 28 → 30
  by label: down -5.58→-5.31  drift -0.50→-0.33  sideways -0.48→-0.45  up +0.91→+0.91
  per block USDT: gridTP +6.6→+6.7  forced +0.9→+1.7  hedge -0.5→-0.7  hedgeOpen →-0.2  buys 36→35  DD -3.54→-3.45
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 1.9/block  rebuilds after hedge exit 0.7/block  hedge closes {'TP': 56, 'MAX_LOSS': 17, 'SL_REVERSAL': 30, 'RECENTER': 78, 'REVERSAL_CUT': 3}
liquidate+tp2  (69 blocks)
  mean -2.02% → -1.99%  (Δ +0.03 pp, better 23, worse 20, same 26)
  median -1.48% → -1.24%   worst -8.49% → -10.36%   profitable 16 → 21
  by label: down -4.63→-5.00  drift -1.86→-1.56  sideways -1.35→-1.48  up +0.46→+0.63
  per block USDT: gridTP +12.9→+13.1  forced -29.7→-30.0  hedge +0.5→+0.4  hedgeOpen →-0.0  buys 57→59  DD -3.30→-3.45
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 2.7/block  rebuilds after hedge exit 1.1/block  hedge closes {'RECENTER': 104, 'TP': 22, 'MAX_LOSS': 46, 'NO_SPOT': 8, 'SL_REVERSAL': 2}
liquidate  (69 blocks)
  mean -2.25% → -2.24%  (Δ +0.01 pp, better 24, worse 18, same 27)
  median -1.63% → -1.53%   worst -8.61% → -10.69%   profitable 13 → 13
  by label: down -4.61→-5.05  drift -2.21→-1.83  sideways -1.63→-1.72  up +0.12→+0.16
  per block USDT: gridTP +14.4→+14.5  forced -32.9→-33.3  hedge +0.4→+0.5  hedgeOpen →+0.0  buys 71→74  DD -3.32→-3.43
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 2.7/block  rebuilds after hedge exit 1.0/block  hedge closes {'RECENTER': 103, 'TP': 22, 'MAX_LOSS': 48, 'NO_SPOT': 5, 'SL_REVERSAL': 1}
liquidate+gate:buy+tp2  (69 blocks)
  mean -1.57% → -1.48%  (Δ +0.08 pp, better 27, worse 15, same 27)
  median -1.37% → -1.12%   worst -6.23% → -9.43%   profitable 16 → 16
  by label: down -3.50→-3.62  drift -1.43→-1.18  sideways -1.12→-1.01  up +0.27→+0.33
  per block USDT: gridTP +8.6→+8.4  forced -21.2→-20.0  hedge -0.1→-0.2  hedgeOpen →-0.0  buys 37→36  DD -2.55→-2.57
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 1.8/block  rebuilds after hedge exit 0.8/block  hedge closes {'TP': 68, 'MAX_LOSS': 35, 'SL_REVERSAL': 16, 'RECENTER': 50, 'REVERSAL_CUT': 4}
liquidate+gate:buy  (69 blocks)
  mean -1.75% → -1.65%  (Δ +0.10 pp, better 28, worse 14, same 27)
  median -1.39% → -1.27%   worst -6.41% → -9.10%   profitable 15 → 16
  by label: down -3.53→-3.55  drift -1.64→-1.41  sideways -1.33→-1.24  up -0.04→+0.01
  per block USDT: gridTP +8.6→+8.4  forced -22.5→-21.3  hedge -0.0→-0.2  hedgeOpen →-0.0  buys 45→44  DD -2.54→-2.51
  after: max |cashflow_gap| 0.00  naked-hedge bars 0  down half-sells 1.8/block  rebuilds after hedge exit 0.8/block  hedge closes {'TP': 66, 'MAX_LOSS': 34, 'SL_REVERSAL': 16, 'RECENTER': 51, 'REVERSAL_CUT': 4}
```
