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

- [x] R10 Hedge on + tp2 (D15 option 1) — 2026-12-23
  - [x] 69 blocks × 7 variants = 483 runs `reports/hedge-tp2/` (+ `paired.md`)
  - [x] 23 BNB blocks × 5 footprint variants = 115 runs `reports/footprint-tp2-bnb/`
  - [x] Placebo `liquidate + fp_buy + tp2`, 69 runs `reports/footprint-tp2-placebo-shift*/`

## Open
- [ ] **D16 – user decision on the next step** (design §5)
  - [ ] Option 0: opt-in cool-down after a downtrend recenter (post-fix engine)
  - [ ] Option 1: adopt `liquidate + gate:buy + tp2` or `carry_all + tp2` as default, then Phase 3 (AWS) in `.kiro/specs/stabilize-and-deploy/`
  - [ ] Option 2: Option B protective hedge (larger, earlier, held longer) + `carry_all + tp2`
  - [ ] Option 3: spot-only with a 40% spot share (separate capital effect from hedge effect)
  - [ ] Option 4: footprint on BTC/ETH (≈ 20 GB BTC) and/or 15m bars, with placebo
- [x] D1-repeat – fixed as F19 with F18/F20 (stabilize-and-deploy §2.7a); hedged studies rerun `reports/hedge-tp2-fixed/`, `reports/footprint-tp2-bnb-fixed/`; spot-only at equal capital `reports/spot-only-400/`
- [ ] D17 gaps from `docs/Reseach-Report.md` (skill `trading-research-principles`)
  - [x] Hold-out data: 2021-11 → 2024-12 public klines/perp/funding, 108 blocks; 4 frozen candidates run once `reports/holdout-2022-2024/` (all 3 hold vs default)
  - [ ] Report fields: profit factor and mean/stdev of block returns, variants-compared count, neighbour stability
  - [ ] Fill sensitivity: next-bar-open fills / ±0.05% slippage option in the backtest
  - [ ] Opt-in drawdown circuit breaker (design entry + user approval)
- [ ] D3 – intrabar fill model (high/low) if a limit-order range grid is tested
- [ ] Live footprint: aggTrade WebSocket stream + per-candle feature builder (only if a footprint mode is adopted)
