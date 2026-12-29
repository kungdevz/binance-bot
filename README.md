# Binance TH Spot Trend-Following Bot

Pure trend-following for Binance TH (`api.binance.th`): long-only spot, USDT pairs, no Futures / Margin / Earn. Status: backtest research plus a SQLite persistence layer and an infrastructure design. **No live code, nothing deployed, no real-money order.**

## Layout
| Path | Content |
|---|---|
| `grid_bot/strategy/trend_v1/` | `trend_v1` backtest engine: daily indicators, 1%-risk sizing, ratcheting Chandelier stop, two-vault ledger, metrics |
| `grid_bot/core/` | shared helpers: spot exchange filters (`spot_filters.json`), ATR, UTC resampling |
| `grid_bot/db/` | SQLite store: `vault_snapshots`, `positions`, `signal_snapshots`, `orders_log` |
| `grid_bot/tools/` | `trend_v1_report.py` (one-shot study tool), `fetch_ohlcv.py` (public data) |
| `tests/` | `test_trend_v1_r01..r04.py`, `test_trend_db.py` |
| `docs/` | [TREND_FOLLOWING_V1_SPEC.md](docs/TREND_FOLLOWING_V1_SPEC.md), [BACKTEST_RESULTS.md](docs/BACKTEST_RESULTS.md), [ARCHITECTURE_DB_AND_INFRA.md](docs/ARCHITECTURE_DB_AND_INFRA.md) |
| `reports/trend-v1-study/` | plan, run set, results and summary of the `trend_v1` study |
| `.kiro/specs/trend-following-v1/` | spec sections T1-T4 |
| `archive/grid_era/` | closed Grid Trading research (code, tests, specs, docs, reports); see its [README](archive/grid_era/README.md) |

## Results so far
`trend_v1` (one-shot study, 20 runs, zero sweeps): drawdowns of 2.7-7.6% against 60-96% for buy-and-hold, but CAGR of 13.3%/yr (2018-2021) and 4.2%/yr (2021-2026) against the 15% gate. Closed as NO-GO ([BACKTEST_RESULTS.md](docs/BACKTEST_RESULTS.md) section 1). The earlier Grid Trading lines (current engine, Pyramid, Harvester, Barbell, Regime v3.0) are also NO-GO; see the executive table in the same file.

## Run the tests
```powershell
uv run --no-project --python 3.12 --with pandas --with numpy --with pytest --with requests python -m pytest -q -p no:cacheprovider
```
`pytest` collects only `tests/` (`archive/`, `reports/`, `data/` are skipped).

## Safety
No order is placed, and no authenticated, testnet or live call is made, without explicit user approval. Binance TH has no testnet: the planned rollout is unit tests, backtest, paper / shadow mode on public data, then live with a `Read + Spot Trading` key (withdrawal disabled, static IP). Details: [ARCHITECTURE_DB_AND_INFRA.md](docs/ARCHITECTURE_DB_AND_INFRA.md).

Git tags: `archive/grid-era-final` (repository before the archive move), `v3.0-research-complete`, `v3.0-grid-research-closed`, `v1.0-trend-study-complete`, `v2.0-clean-trend-foundation`.
