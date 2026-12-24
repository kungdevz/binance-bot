# R1 – Spec and scope: design

Section R1 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Package layout
```
grid_bot/strategy/pyramid/
  __init__.py
  config.py          PyramidConfig (all parameters, defaults from the manual; built in R6)
  indicators.py      R3
  grid_math.py       R4
  fills.py           R5
  engine.py          R6–R8 (PyramidGridEngine, IPyramidIO, BacktestPyramidIO)
  state_machine.py   R7–R8
  metrics.py         R9
grid_bot/tools/pyramid_data.py     R2 (split, check)
grid_bot/tools/pyramid_report.py   R9–R10 (run, sweep, walkforward, holdout, stress)
tests/test_pyramid_rNN_<slug>.py   one test file per section (r02 … r10); run only that file when the section is done
```

## Boundaries
- No import from `grid_bot/base_strategy.py` or the DynamoDB repos. The current engine is untouched.
- The engine sees fills only through `IPyramidIO` (place/cancel intents → fills). `BacktestPyramidIO` is the only implementation in this spec.
- X (starting coin share) is a `PyramidConfig` field: default 0.5, range [0, 1].

## Documents to update
- `.kiro/steering/product.md`: X exception (this strategy only).
- `.kiro/steering/structure.md`, `tech.md`: new package, tools, commands.
- `CHANGELOG.md`: one entry per task.
