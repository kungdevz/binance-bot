# R1 – Spec and scope: design

Section R1 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Package layout
```
grid_bot/strategy/harvester/
  __init__.py
  tiers.py       Tier A / B allocations and the coin → tier map                          R1
  filters.py     exchange filters from the committed snapshot filters.json            R2
  config.py      HarvesterConfig (tier, step_pct, K, allocations; frozen; config hash)   R3
  ladder.py      rung prices, rung notionals, rounding, dust rule                        R3
  engine.py      HarvesterEngine: rungs, base lots, paired sells, wallet, ledger          R4–R5
  metrics.py     yield, MDD, integrity, monthly consistency, gates                       R6
grid_bot/tools/harvester_data.py      filters (exchangeInfo snapshot), check (data files)   R2
grid_bot/tools/harvester_report.py    run, sweep (R8), holdout (R9)                       R7–R9
tests/test_harvester_rNN_<slug>.py    one file per section
```

## Reused from v1 (imported, not copied)
- `grid_bot/strategy/pyramid/indicators.py`: VWAP_168, ATR_1d, D_ATR (only D_ATR is used, for the entry zone).
- `grid_bot/strategy/pyramid/fills.py`: maker fill with 0.03% penetration, gap fill at the open (taker), bar path walk, buy fee in coin, 3-term slippage, cost multiplier.
- `grid_bot/strategy/pyramid/grid_math.py`: `floor_to`, `ceil_to`; symbol filters are extended in R3.
- `grid_bot/tools/pyramid_guard.py`: the committed-PLAN guard for hold-outs.
- `grid_bot/tools/fetch_ohlcv.py`: public spot klines with quote volume.

## Boundaries (import ban, tested)
- Banned: `grid_bot.base_strategy`, `grid_bot.backtest_strategy`, `grid_bot.live_strategy`, `grid_bot.database` (current engine, DynamoDB) and every v1 strategy module of `grid_bot.strategy.pyramid` (`engine`, `session`, `state_machine`, `hedge`, `config`, `metrics`, `validation`).
- Allowed from v1, pure functions only: `grid_bot.strategy.pyramid.indicators`, `.fills`, `.grid_math`; tools `grid_bot.tools.fetch_ohlcv`, `.pyramid_data`, `.pyramid_guard`. Anything else from `grid_bot.strategy.pyramid` fails the test.
- Deterministic, in memory; a 5-year 1h run per coin in under 5 s.
- Public market data only; no exchange account calls from the dev Mac.

## Tiers (user spec, 10,000 USDT per coin)
| | Tier A (BTC) | Tier B (ETH, BNB, SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI) |
|---|---|---|
| X_init | 15% = 1,500 USDT, 5 lots of 300 | 10% = 1,000 USDT, 5 lots of 200 |
| Buy grid | 45% = 4,500 USDT, N = 15 rungs | 30% = 3,000 USDT, N = 12 rungs |
| Max coin exposure (at cost) | 60% | 40% |
| USDT safety buffer | 40% | 60% |
| Floor | 0.65 × P0 (−35%) | 0.50 × P0 (−50%) |
