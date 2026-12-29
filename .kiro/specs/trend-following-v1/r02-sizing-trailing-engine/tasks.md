# T2 – Volatility sizing and asymmetric trailing exit: tasks
Section T2 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Test file: `tests/test_trend_v1_r02.py` (synthetic data only).

- [x] 2.1 Requirements, then design.
- [x] 2.2 `sizing.py`.
- [x] 2.3 `position.py`.
- [x] 2.4 `tests/test_trend_v1_r02.py`: risk sizing across volatility, `w_max` / `C_free` caps, step floor, minQty / minNotional skips, entry-bar stop, gap vs intra-bar fills, monotonic ratchet and Chandelier / L10 handoff, exact PnL and R.
- [x] 2.5 Run r01 and r02 once with `pytest -q`; update README handoff for T3 and CHANGELOG; commit.
