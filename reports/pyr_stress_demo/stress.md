# pyr_stress_demo: stress tests

| variant | coin | final | CAGR | eqMDD | PF | fee drag | wk yield | Sharpe |
|---|---|---|---|---|---|---|---|---|
| base | BTCUSDT | 731 | -6.0% | 71.7% | 3.11 | 6.5% | 0.111% | 0.07 |
| base | ETHUSDT | 418 | -15.8% | 66.3% | 0.29 | 13.1% | -0.114% | -0.13 |
| base | BNBUSDT | 1033 | 0.6% | 67.8% | 0.44 | 9.0% | -0.066% | 0.26 |
| w_minus | BTCUSDT | 537 | -11.5% | 72.6% | 0.76 | 9.4% | -0.043% | -0.12 |
| w_minus | ETHUSDT | 494 | -13.0% | 68.9% | 0.39 | 11.5% | -0.109% | -0.12 |
| w_minus | BNBUSDT | 1065 | 1.2% | 57.3% | 0.68 | 10.8% | -0.044% | 0.24 |
| w_plus | BTCUSDT | 851 | -3.1% | 72.0% | 3.35 | 6.6% | 0.146% | 0.13 |
| w_plus | ETHUSDT | 457 | -14.3% | 68.4% | 0.45 | 10.8% | -0.140% | -0.07 |
| w_plus | BNBUSDT | 918 | -1.7% | 68.2% | 0.29 | 10.0% | -0.112% | 0.23 |
| cost_1.5x | BTCUSDT | 795 | -4.4% | 71.8% | 3.04 | 10.8% | 0.125% | 0.10 |
| cost_1.5x | ETHUSDT | 413 | -16.0% | 66.7% | 0.27 | 20.3% | -0.117% | -0.13 |
| cost_1.5x | BNBUSDT | 1025 | 0.5% | 67.8% | 0.43 | 14.0% | -0.068% | 0.26 |
| adverse | BTCUSDT | 747 | -5.6% | 72.0% | 3.08 | 7.6% | 0.112% | 0.07 |
| adverse | ETHUSDT | 452 | -14.5% | 70.6% | 0.23 | 17.5% | -0.126% | -0.11 |
| adverse | BNBUSDT | 986 | -0.3% | 67.9% | 0.35 | 9.9% | -0.076% | 0.24 |

Manual §8.3 pass test at 1.5x costs (profit factor > 1.5 and positive mean weekly net cash flow): BTCUSDT: PASS, ETHUSDT: FAIL, BNBUSDT: FAIL

