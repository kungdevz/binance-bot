# Grid era archive (closed, NO-GO)

Everything built for Grid Trading on Binance: the current engine (ATR lower-only grid with a futures hedge), Pyramid VWAP-ATR-ADX, Harvester v2.0 / v2.1, Barbell portfolio and Regime v3.0. Every line failed its pre-registered gates. This folder is kept for reference only. Active code never imports from it, and `pytest` does not collect it (`pyproject.toml`, `norecursedirs`).

| Folder | Content |
|---|---|
| `code/` | Source at its old relative paths: `grid_bot/{base,backtest,live}_strategy.py`, `exchange.py`, `live_runner.py`, `database/` (DynamoDB), `datas/`, `interface/`, `utils/`, `strategy/{pyramid,harvester,regime_v3}/` and the grid tools; also `app_runner.py`, `Containerfile`, `compose.yaml`, `.containerignore`, `.env.example`, the old `requirements.txt` / `requirements-dev.txt` (ccxt, boto3, websockets, matplotlib, python-binance). |
| `tests/` | The grid tests and `fakes.py`. |
| `specs/` | `.kiro/specs/` of every grid line. |
| `docs/` | Manuals, runbooks, `GRID_BACKTEST_RESULTS.md` (sections 1-14) and the old README (`README_GRID_BOT.md`). |
| `kiro/` | The grid agents (`grid-engineer`, `grid-researcher`, `grid-reviewer`) and skills (`pyramid-grid`, `grid-engine-fix`, `grid-backtest-study`, `cashflow-audit`, `trading-research-principles`). |
| `reports/` | All grid report folders and their index (`README.md`). |

Moved with `git mv`, so `git log --follow <file>` still shows the history. The code inside refers to its old import paths (`grid_bot.strategy.pyramid...`) and root-relative report paths. To run or reproduce anything, check out the tag `archive/grid-era-final` (the whole repository before the move) in a separate worktree:

```powershell
git worktree add .worktrees/grid-era archive/grid-era-final
```

Shared helpers the trend code needed were copied (not moved) to `grid_bot/core/`: spot filters (from `harvester/filters.py` + `filters.json`) and ATR / resampling (from `pyramid/indicators.py`). The archived originals are unchanged.

Other tags: `archive/cashflow-harvester` and `archive/refactor-base-strategy-modes` (old unmerged branch tips), `v3.0-research-complete`, `v3.0-grid-research-closed`.
