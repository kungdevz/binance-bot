# Binance TH Spot Trend-Following Bot

Pure trend-following for Binance TH (`api.binance.th`): long-only spot, USDT pairs, no Futures / Margin / Earn. Status: backtest research plus a SQLite persistence layer and an infrastructure design. **No live code, nothing deployed, no real-money order.**

## Layout
| Path | Content |
|---|---|
| `grid_bot/strategy/trend_v1/` | `trend_v1` backtest engine: daily indicators, 1%-risk sizing, ratcheting Chandelier stop, two-vault ledger, metrics |
| `grid_bot/strategy/trend_v2/` | `trend_v2` backtest engine: daily dual-momentum table, weekly top-2 allocator, position cycle, session on a union timestamp index, metrics and gates |
| `grid_bot/core/` | shared helpers: spot exchange filters (`spot_filters.json`), ATR, UTC resampling |
| `grid_bot/db/` | SQLite store: `vault_snapshots`, `positions`, `signal_snapshots`, `orders_log` |
| `grid_bot/tools/` | `trend_v1_report.py` and `trend_v2_report.py` (one-shot study tools), `fetch_ohlcv.py` (public data) |
| `tests/` | `test_trend_v1_r01..r04.py`, `test_trend_v2_r01..r03.py`, `test_trend_db.py` |
| `docs/` | [TREND_FOLLOWING_V1_SPEC.md](docs/TREND_FOLLOWING_V1_SPEC.md), [TREND_V2_DUAL_MOMENTUM_SPEC.md](docs/TREND_V2_DUAL_MOMENTUM_SPEC.md), [BACKTEST_RESULTS.md](docs/BACKTEST_RESULTS.md), [ARCHITECTURE_DB_AND_INFRA.md](docs/ARCHITECTURE_DB_AND_INFRA.md) |
| `reports/trend-v1-study/`, `reports/trend-v2-study/` | plan, run set, results and summary of each one-shot study |
| `.kiro/specs/trend-following-v1/`, `.kiro/specs/trend-v2-dual-momentum/` | spec sections T1-T4 and M1-M3 |
| `archive/grid_era/` | closed Grid Trading research (code, tests, specs, docs, reports); see its [README](archive/grid_era/README.md) |

## Results so far
Both pre-committed Binance TH studies (`r_earn = 0.0`, 0.10% taker fee, 2 bps slippage, zero parameter sweeps, one run each) are closed as NO-GO. Full tables: [BACKTEST_RESULTS.md](docs/BACKTEST_RESULTS.md).

| Line | Section | Verdict | Result |
|---|---|---|---|
| `trend_v1` (daily Donchian breakout, 1% risk, Chandelier stop) | §1 | **NO-GO** on the 15% CAGR gate | Conservative 1%-risk sizing leaves most capital idle. Positive expectancy in the portfolio cohorts: profit factor 1.72-4.55, MDD 5.2-7.5% (all 20 runs: MDD 2.7-7.6%, buy-and-hold 60-96%); CAGR 13.3%/yr (2018-2021), 4.2%/yr (2021-2026). |
| `trend_v2` (weekly dual-momentum top-2 rotation, vol-targeted) | §2 | **NO-GO**, 0/3 decisive cohorts | 2017-2021 core C1: CAGR 37.7%, PF 2.81, Calmar 1.51, but MDD 24.9% (gate 20%). 2021-2026 altcoin U1 and core C2: PF 0.85 and 1.01, MDD 36.0% and 30.4%, CAGR -5.0% and 0.1% (stop-outs and rotation whipsaws). |

- `trend_v1` is kept as the only reference engine eligible for future forward paper / shadow observation on public `api.binance.th` data (`mode = 'PAPER'`). That needs its own explicit approval; nothing is deployed.
- `trend_v2` is closed with zero further backtest tuning. All 2017-2026 historical spans are spent for both lines: any change of risk unit, stop width, weights, lookbacks, `K_max`, volatility target or band is a new line with its own spec and a PLAN committed before any run.
- The earlier Grid Trading lines (current engine, Pyramid, Harvester, Barbell, Regime v3.0) are also NO-GO; see the executive table in the same file.
## Run the tests
```powershell
uv run --no-project --python 3.12 --with pandas --with numpy --with pytest --with requests python -m pytest -q -p no:cacheprovider
```
`pytest` collects only `tests/` (`archive/`, `reports/`, `data/` are skipped).

## Safety
No order is placed, and no authenticated, testnet or live call is made, without explicit user approval. Binance TH has no testnet: the planned rollout is unit tests, backtest, paper / shadow mode on public data, then live with a `Read + Spot Trading` key (withdrawal disabled, static IP). Details: [ARCHITECTURE_DB_AND_INFRA.md](docs/ARCHITECTURE_DB_AND_INFRA.md).

Git tags: `archive/grid-era-final` (repository before the archive move), `v3.0-research-complete`, `v3.0-grid-research-closed`, `v1.0-trend-study-complete`, `v2.0-clean-trend-foundation`, `v2.1-trend-studies-complete`.
