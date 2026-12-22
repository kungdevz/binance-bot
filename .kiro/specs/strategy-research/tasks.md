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

## Open
- [ ] **D13 – user decision on the next step** (design §5)
  - [ ] Option 1: order-flow step 2 – download BNB aggTrades, build per-candle footprint (price buckets, bid/ask volume), detect absorption + stacked imbalances, re-run the block test
  - [ ] Option 2: Option B – protective hedge for carried spot (size ≈ 100% of spot, hold until reversal, no early TP/RECENTER close), faster down signal, test with `carry_all`
  - [ ] Option 3: adopt a default variant, then continue with Phase 3 (AWS) in `.kiro/specs/stabilize-and-deploy/`
- [ ] D3 – intrabar fill model (high/low) if a limit-order range grid is tested
