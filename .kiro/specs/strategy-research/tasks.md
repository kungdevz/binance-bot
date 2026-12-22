# Tasks: Strategy research

Requirements: #[[file:.kiro/specs/strategy-research/requirements.md]] · Design: #[[file:.kiro/specs/strategy-research/design.md]] · Results: #[[file:reports/README.md]]

Rule: every task that changes code or results gets a `CHANGELOG.md` entry and a `reports/<name>/` folder; defaults change only with user approval.

## Done (2026-12-22)
- [x] R1 Paper sell fee = `spot_fee_rate` + `test_paper_sell_fee_charged`; F9 test updated (commit `6518c2a`)
- [x] R2 Backtest tools: `fetch_ohlcv` (spot), `backtest_report run|windows|sweep`; PnL attribution (grid TP / forced exits / hedge / fees / unrealized)
  - [x] Baseline `reports/bnb-1h-baseline/`
  - [x] Extreme windows (up/down/sideways × BNB/BTC/ETH) `reports/regimes-baseline/`
  - [x] 144-run parameter sweep `reports/param-sweep/`
- [x] R3 Futures data
  - [x] `fetch_ohlcv --futures` (perp klines + funding, estimate for unpublished months)
  - [x] `_hedge_price()` hook; backtest perp pricing + 8h funding + 3 tests
  - [x] Impact measured: −0.02 pp mean (`reports/option-a-perp/` vs `param-sweep/`)
- [x] R4 Option A `recenter_mode=liquidate|carry|carry_all` + 5 tests; 108-run comparison `reports/option-a-perp/`
- [x] R5 Unbiased test: `backtest_report tile|summarize`; 72 non-overlapping labeled blocks × 3 modes `reports/tiles-30d-perp/` (commit `92f2cd7`)
- [x] R6 Order-flow step 1 (candles)
  - [x] `fetch_ohlcv` stores `TakerBuyVolume`; refetched 3 symbols
  - [x] `grid_bot/strategy/order_flow.py` (`volume_profile`, `pressure`, `OrderFlowGate`)
  - [x] `of_gate=off|buy|exit`, `taker_buy_volume` plumbing (backtest, live runner `V`), `BACKTEST_WARMUP_BARS`
  - [x] 9 tests (`tests/test_order_flow.py`); suite 80 passed
  - [x] 414-run comparison, 69 blocks with 720 warm-up `reports/order-flow-gate/` (commit `cc58441`)

- [x] R8 Order-flow step 2 (tick footprint, BNB) — D13 decided 2026-12-23
  - [x] `grid_bot/tools/footprint.py download|build|merge`; BNB aggTrades 2024-12 → 2026-12-21 (4.3 GB), retry on 5xx
  - [x] Data check: footprint volume / taker-buy volume = klines (ratio 1.0, corr 1.0)
  - [x] `of_gate=fp_buy|fp_exit`, `bar_features` plumbing, live rejects `fp_*`; bucket-edge float fix
  - [x] 9 tests (`tests/test_footprint.py`); suite 89 passed
  - [x] 23 BNB blocks × 7 variants = 161 runs `reports/footprint-gate-bnb/`
  - [x] Placebo: features shifted 7/14/21 days, 138 runs `reports/footprint-placebo-shift*/`, `placebo.md`

- [x] R9 Grid's own edge (D14 option 1, user: spot-only + order flow + no ATR) — 2026-12-23
  - [x] `hedge_enabled`, `spacing_mode=atr|vp`, `tp_spacings` (base, backtest, live, `app_runner._strategy_options`)
  - [x] Spot-only downtrend recenter rebuilds the grid (`_rebuild_grid`); default mode unchanged
  - [x] `backtest_report --variants mode:gate[:spacing[:hedge[:tp]]]`
  - [x] 9 tests (`tests/test_spot_vp_grid.py`); suite 98 passed
  - [x] 69 blocks × 9 variants = 621 runs `reports/spot-vp-grid/`

## Open
- [ ] **D15 – user decision on the next step** (design §5)
  - [ ] Option 1: best gate + tp2 with the hedge on, same spot capital
  - [ ] Option 2: spot-only with a 40% spot share (separate capital effect from hedge effect)
  - [ ] Option 3: Option B protective hedge + `carry_all`
  - [ ] Option 4: footprint on BTC/ETH (≈ 20 GB BTC) and/or 15m bars, with placebo
  - [ ] Option 5: adopt a default and continue with Phase 3 (AWS) in `.kiro/specs/stabilize-and-deploy/`
- [ ] D1-repeat – user decision: apply the downtrend `_rebuild_grid` fix to the default (hedge) mode
- [ ] D3 – intrabar fill model (high/low) if a limit-order range grid is tested
- [ ] Live footprint: aggTrade WebSocket stream + per-candle feature builder (only if a footprint mode is adopted)
