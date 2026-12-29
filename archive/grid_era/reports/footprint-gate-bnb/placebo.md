# Placebo control: footprint signals shifted in time

Same BNB blocks, same `fp_*` columns cyclically shifted by 7, 14 or 21 days (np.roll) — same signal frequency, wrong timing. If the real signals carry information, REAL should beat the shifted runs.

```
variant                    mean    median  worst   profitable  blocked%  buys   down   drift  up
liquidate off               -2.22%  -2.07%  -8.15%   7/23        0.0   66.3  -4.51  -2.82  +0.27
liquidate fp_buy REAL       -0.82%  -0.67%  -2.54%   7/23       81.3   18.2  -1.75  -0.95  -0.02
liquidate fp_buy shift 7d   -1.07%  -0.74%  -3.19%   6/23       82.0   21.4  -1.70  -1.24  -0.39
liquidate fp_buy shift 14d  -0.96%  -0.66%  -3.41%   6/23       81.3   19.8  -1.99  -1.14  +0.00
liquidate fp_buy shift 21d  -1.53%  -0.91%  -7.99%   5/23       82.6   21.0  -3.05  -1.66  -0.43

carry_all off               -1.28%  -0.07% -13.23%  11/23        0.0   68.3  -7.69  -0.39  +0.99
carry_all fp_buy REAL       -1.01%  +0.04% -10.95%  12/23       81.3   18.4  -5.16  -0.20  +0.01
carry_all fp_buy shift 7d   -1.24%  -0.06% -10.78%  10/23       82.0   21.6  -5.43  -0.56  +0.05
carry_all fp_buy shift 14d  -1.02%  +0.00%  -7.65%  10/23       81.3   20.4  -3.73  -0.70  +0.03
carry_all fp_buy shift 21d  -0.98%  +0.00% -11.56%  11/23       82.6   21.1  -4.43  -0.35  -0.01

liquidate fp_buy REAL minus placebo mean: +0.37 pp per block, real better in 14/23 blocks
carry_all fp_buy REAL minus placebo mean: +0.07 pp per block, real better in 11/23 blocks
```
