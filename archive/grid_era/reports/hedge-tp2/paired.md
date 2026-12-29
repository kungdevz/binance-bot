# Paired analysis: hedge on + tp2 (D15 option 1)

Generated from results.json with `variant_name`; returns in %, PnL parts in USDT per block (grid TP, forced exits, hedge), buys per block, mean max DD.

```
=== hedge-tp2 (69 blocks) ===
labels {'down': 19, 'drift': 25, 'sideways': 9, 'up': 16}
variant                               mean  median   worst prof      down    drift sideways       up |  tp   forced hedge buys  DD
carry_all+tp2                        -1.49   +0.03  -13.94 35/69    -6.57    +0.05    -0.29    +1.45 |  +9.0   +0.7  +1.2  56.2 -4.21
carry_all                            -1.67   -0.23  -13.98 32/69    -6.57    -0.14    -0.45    +1.07 |  +9.7   -1.8  +1.5  70.9 -4.12
carry_all+gate:buy+tp2               -1.57   -0.59  -11.78 28/69    -5.58    -0.50    -0.48    +0.91 |  +6.6   +0.9  -0.5  36.0 -3.54
liquidate+gate:buy+tp2               -1.57   -1.37   -6.23 16/69    -3.50    -1.43    -1.12    +0.27 |  +8.6  -21.2  -0.1  37.0 -2.55
liquidate+gate:buy                   -1.75   -1.39   -6.41 15/69    -3.53    -1.64    -1.33    -0.04 |  +8.6  -22.5  -0.0  45.1 -2.54
liquidate+tp2                        -2.02   -1.48   -8.49 16/69    -4.63    -1.86    -1.35    +0.46 | +12.9  -29.7  +0.5  56.6 -3.30
liquidate                            -2.25   -1.63   -8.61 13/69    -4.61    -2.21    -1.63    +0.12 | +14.4  -32.9  +0.4  71.1 -3.32

paired vs liquidate: mean pp, blocks better
  carry_all+tp2                       +0.76 pp  49/69
  carry_all                           +0.58 pp  46/69
  carry_all+gate:buy+tp2              +0.68 pp  49/69
  liquidate+gate:buy+tp2              +0.69 pp  49/69
  liquidate+gate:buy                  +0.51 pp  44/69
  liquidate+tp2                       +0.24 pp  54/69

paired tp2 vs tp1 (same mode+gate): mean pp, blocks better, per label
  liquidate+tp2                      vs liquidate               +0.24 pp  54/69  down:-0.02 drift:+0.34 sideways:+0.29 up:+0.35
  liquidate+gate:buy+tp2             vs liquidate+gate:buy      +0.18 pp  62/69  down:+0.02 drift:+0.21 sideways:+0.21 up:+0.30
  carry_all+tp2                      vs carry_all               +0.18 pp  55/69  down:-0.00 drift:+0.19 sideways:+0.16 up:+0.38

=== footprint-tp2-bnb (23 BNB blocks) ===
labels {'down': 4, 'drift': 12, 'sideways': 1, 'up': 6}
variant                               mean  median   worst prof      down    drift sideways       up |  tp   forced hedge buys  DD
carry_all+gate:fp_buy+tp2            -0.96   +0.09  -10.92 12/23    -5.23    -0.12    -0.32    +0.11 |  +2.4   +0.3  +0.6  15.9 -2.36
liquidate+gate:fp_buy+tp2            -0.73   -0.67   -2.73  7/23    -1.69    -0.85    -0.32    +0.08 |  +2.8   -8.7  +0.1  15.8 -1.29
liquidate+gate:fp_buy                -0.82   -0.67   -2.54  7/23    -1.75    -0.95    -0.37    -0.02 |  +2.4   -9.1  +0.1  18.2 -1.27
liquidate+tp2                        -1.72   -1.70   -7.40  8/23    -4.30    -2.15    -0.54    +0.66 | +13.1  -26.9  +0.6  54.4 -3.04
liquidate                            -2.22   -2.07   -8.15  7/23    -4.51    -2.82    -0.74    +0.27 | +13.3  -30.1  +0.5  66.3 -3.25

paired vs liquidate: mean pp, blocks better
  carry_all+gate:fp_buy+tp2           +1.26 pp  15/23
  liquidate+gate:fp_buy+tp2           +1.48 pp  16/23
  liquidate+gate:fp_buy               +1.40 pp  15/23
  liquidate+tp2                       +0.49 pp  20/23

paired tp2 vs tp1 (same mode+gate): mean pp, blocks better, per label
  liquidate+tp2                      vs liquidate               +0.49 pp  20/23  down:+0.21 drift:+0.67 sideways:+0.20 up:+0.39
  liquidate+gate:fp_buy+tp2          vs liquidate+gate:fp_buy   +0.09 pp  17/23  down:+0.06 drift:+0.09 sideways:+0.05 up:+0.10

placebo: liquidate+gate:fp_buy+tp2
  shift 168h: mean -1.03 worst -3.26 blocked 82%  real-placebo +0.30 pp (13/23)
  shift 336h: mean -0.85 worst -3.31 blocked 81%  real-placebo +0.12 pp (13/23)
  shift 504h: mean -1.41 worst -7.93 blocked 83%  real-placebo +0.67 pp (14/23)
  real vs mean of 3 placebos: +0.36 pp (13/23); real blocked 81%
```
