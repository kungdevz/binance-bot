# Handoff: regime-cashflow-v3, Task R5 (one-shot hold-outs) on a new computer

Written 2026-12-28 on the old (corporate) Mac. Target: a personal **Windows** computer with **PowerShell** and an unfiltered network (no proxy, no CA bundle, `fapi.binance.com` reachable). Spec: `.kiro/specs/regime-cashflow-v3/`. Manual: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`.

## 1. Repository state

| Item | Value |
|---|---|
| Branch | `regime-cashflow-v3` (worktree `.worktrees/regime-cashflow-v3` on the old Mac) |
| Tip | `fd13822` (R4 + O1). R1 `6e54b64`, R2 `7458872`, R3 `50b2a91` |
| Base | `5f7bbed`; `main` is at `d5a6224` and does not contain the v3 commits |
| Remote | pushed to `origin` (`https://github.com/kungdevz/binance-grid-bot`) on 2026-12-28 |
| Data | TEMPORARY orphan branch `regime-v3-data-transfer` (20 CSVs, 55 MB, `SHA256SUMS.txt`); **delete it after R5 testing** (§2) |
| Tests | 159 green: `tests/test_regime_v3_r01.py` … `r04.py` (synthetic data only) |
| R5 work done | nothing committed. One attempt to fetch the USD-M filter snapshot failed (see §3, step 1) |

On the new computer (PowerShell; needs Git for Windows and uv: `winget install Git.Git`, `winget install astral-sh.uv`):
```powershell
git config --global core.autocrlf input          # keep LF line endings in the repo
git clone https://github.com/kungdevz/binance-grid-bot
cd binance-grid-bot
git fetch origin regime-cashflow-v3
git worktree add .worktrees/regime-cashflow-v3 regime-cashflow-v3     # after the branch is pushed
Add-Content .git/info/exclude ".worktrees/"      # not in .gitignore (Kiro turns .gitignore lines into file deny rules)
cd .worktrees/regime-cashflow-v3
uv run --no-project --python 3.12 --with pandas --with numpy --with pytest `
  python -m pytest -q -p no:cacheprovider tests/test_regime_v3_r01.py tests/test_regime_v3_r02.py tests/test_regime_v3_r03.py tests/test_regime_v3_r04.py
```
- The old Mac needed `--offline`, the Krungsri CA bundle (`EXTRA_CA_BUNDLE`, `SSL_CERT_FILE`) and `rtk`; none of them apply here. Drop `rtk` prefixes from commands in the spec README.
- PowerShell: line continuation is the backtick `` ` ``; set env vars with `$env:PYTHONPATH = "."` (scripts outside tests); no `export`, `sed -i` or heredocs.
- Expected result: 159 passed. If a test fails only on Windows, check paths (`os.path`), line endings and the `subprocess` import test in `test_regime_v3_r01.py` first.

## 2. Data to copy (gitignored, root `data/`, 55 MB)

The files are on the TEMPORARY orphan branch `regime-v3-data-transfer` (no shared history with `main` or `regime-cashflow-v3`). Its `README.md` has the PowerShell copy commands; verify with `Get-FileHash data\*.csv -Algorithm SHA256` against `data/SHA256SUMS.txt`.

> **REMINDER: delete the data branch when R5 testing is complete** (part of R5's final commit checklist):
> `git push origin --delete regime-v3-data-transfer` and `git branch -D regime-v3-data-transfer`.


Copy these files into the new root checkout's `data/` and also into the worktree's `data/` (Windows symlinks need Developer Mode or admin rights, so plain copies are simpler; `data/` is gitignored in both checkouts). PowerShell: `New-Item -ItemType Directory data -Force; Copy-Item ..\..\data\*_pyr_*.csv, ..\..\data\*_harv_xs.csv, ..\..\data\*_1857d.csv data\` from the worktree.

| Role | Files | Notes |
|---|---|---|
| Cohort 1, 2017–2021 temporal hold-out | `BTCUSDT_1h_pyr_holdout.csv`, `ETHUSDT_1h_pyr_holdout.csv`, `BNBUSDT_1h_pyr_holdout.csv` | first bar (BTC/ETH 2017-08-17 04:00, BNB 2017-11-06 03:00) → 2021-11-21 23:00; never scored by any study (100 warm-up days and the R2 data check were seen) |
| Cohort 2 (2025-12-22 → 2026-12-22) and D5 reference | `BTCUSDT_1h_pyr_calib.csv`, `ETHUSDT_1h_pyr_calib.csv`, `BNBUSDT_1h_pyr_calib.csv` | 2021-08-14 00:00 → 2026-12-21 23:00; rows ≥ 2025-12-15 are hold-out |
| Perp klines + funding | `<SYM>_PERP_1h_1857d.csv`, `<SYM>_FUNDING_1857d.csv` for BTC/ETH/BNB | start 2021-11-22 05:00 (no perp data for cohort 1); funding columns `Time,Rate,Estimated` |
| Cohort 3, unseen Tier B | `SOLUSDT_1h_harv_xs.csv`, `XRPUSDT…`, `LINKUSDT…`, `UNIUSDT…`, `AVAXUSDT…`, `NEARUSDT…`, `AAVEUSDT…`, `SUIUSDT_1h_harv_xs.csv` | 2021-08-14 → 2026-12-21 23:00 (SUI from 2023-05-03 12:00); never loaded by any study |

Alternatively re-download from public data with `python -m grid_bot.tools.fetch_ohlcv <SYM> --interval 1h --quote-volume --start … --end 2026-12-22 --out …` (spot) and `--futures` (perp + funding); the v3 indicators need the `QuoteVolume` column. Re-downloaded files must give the same rows; check row counts against `.kiro/specs/pyramid-grid/r02-data/design.md` and `.kiro/specs/cashflow-harvester/r02-data/design.md`.

## 3. Pending task R5 (user instruction of 2026-12-28, strict order, foreground runs only, no `nohup`)

User confirmations already given: the R4 choices (perp data and filters required when `alpha_enabled=True`; perp taker fee 0.05% × cost multiplier and maintenance margin 0.4%; commit a public USD-M filter snapshot before `PLAN.md`).

### Step 1. Filter snapshot, CLI tool, tests (before opening any market CSV)
1. **Perp filter snapshot (first action on the new computer).** On the old Mac `https://fapi.binance.com/fapi/v1/exchangeInfo` (and `fapi1-3`, `www.binance.com/fapi`) returned HTTP 403 from the corporate web filter. The new computer has no filter: fetch the public endpoint (no keys, market data only) with the script in §6, keep BTCUSDT / ETHUSDT / BNBUSDT `PERPETUAL`, and commit `grid_bot/strategy/regime_v3/perp_filters.json` with `tickSize` (PRICE_FILTER), `stepSize` / `minQty` (LOT_SIZE), `marketStepSize` / `marketMinQty` (MARKET_LOT_SIZE), `minNotional` (MIN_NOTIONAL `notional`), source URL and fetch time. The fetch script used on the old Mac is reproduced in §6. Open point: pod orders are market orders, so use MARKET_LOT_SIZE for `PerpFilters(step, min_qty, min_notional)` unless the user decides otherwise.
2. Build `grid_bot/tools/regime_v3_report.py` (planned design):
   - `filters` (raw exchangeInfo JSON → `perp_filters.json`), `plan` (writes the frozen run set and prints its SHA-256 "run-set hash"), `run --plan reports/regime-v3-holdouts/PLAN.md` (refuses unless PLAN.md is tracked, clean and carries the run-set hash, writes a `.holdout_ran` marker; reuse `grid_bot/tools/pyramid_guard.py` `check_plan` / `guard`), `summarize`.
   - Per coin 4 deterministic runs: `r_earn` 0.035 (gate baseline) and 0.00 (diagnostic) × cost 1.0× and 1.5×. Gates use the 0.035 runs (`metrics.gates(m_1.0x, m_1.5x)`); the 0.00 pair is reported beside them.
   - Loading through `regime_v3.config.load_hourly(path, plan_path)` (refuses hold-out names without an existing PLAN; cuts rows ≥ 2025-12-15 without a plan). Truncate every frame at the run's end time before the session sees it.
   - Warm-up rule: load up to 120 days before the score start where history exists; score from `max(span start, first bar after the first ready daily row)` (`daily_frame(...).ready` → its `exec_time`).
   - Runner API: `RegimeV3Session(RegimeV3Config(symbol, capital=10000, r_earn, cost_mult, alpha_enabled, period), flt=harvester.filters.get(symbol, period), perp_flt=PerpFilters(...)).run(df_1h, score_from, perp, funding)`; `metrics.run_metrics(tel, 10000, session.pod)`; ledger counters on `session.ledger` (`sinking_unlocks`, `bear_cashouts`, `organic_sellouts`, `deficit_paid`, `unamortized_deficit`, `earn_settled`); regime time share from `tel["state"]`; pod sweeps = trades with `swept > 0`.
   - Equal-weight portfolio rollup (cohorts 1, 2 and the D5 row): inner-join the coins' telemetry on shared scored hours; sum `equity_core`, `combined_equity`, `inflow`; `w_cf` = cumulative shared inflow; I_op from Σ(I_op × C_0) / Σ C_0; C_0 = 30,000.
   - Cash-flow audit before any verdict (R5 requirement 6): `max |book_gap|` and `max |coin_gap|` ≤ 1e-9 on every run, plus an end-to-end reconciliation (equity change = realized + Earn settled + alpha PnL + unrealized coin value). Note: the 1e-9 absolute tolerance has only been shown on 1-year synthetic runs (≤ 3.7e-12); 4-year real runs are longer.
3. Map files by name (table in §2): cohort 1 → `*_pyr_holdout.csv`, `alpha_enabled=False` (no perp data), `period="temporal"` (BNB tick 0.0001); cohort 2 → `*_pyr_calib.csv` rows 2025-08-24 → 2026-12-22 with perp + funding, `alpha_enabled=True`, score 2025-12-22 → 2026-12-22; cohort 3 → `*_harv_xs.csv`, `alpha_enabled=False`, `period="current"`; D5 → `*_pyr_calib.csv` cut at 2025-12-15, perp + funding, `alpha_enabled=True` (the file has only 100 days before 2021-11-22, so scoring starts at the first ready bar, about 2021-12-12).
4. Synthetic tests `tests/test_regime_v3_r05.py` (guard refusals, run-set hash stability, warm-up rule, rollup math, summary output on synthetic data); run R1–R5 test files.

### Step 2. Commit `reports/regime-v3-holdouts/PLAN.md` before any real-data run
Freeze: every config hash, exact CSV path, span, warm-up rule, `alpha_enabled` and `period` per run; cohorts 1–3 and the D5 information row (no decision power); the Step 7 hard gates (core MDD ≤ 25.0%; I_op ≥ 0.80 every bar and ≥ 1.00 at the end; wallet yield ≥ 6.5%/yr at 1.0× with r_earn 0.035; ≥ 90.0% positive full months of ≥ 672 h; 1.5×: yield ≥ 5.0%/yr and MDD ≤ 25.0%); informational MDD ≤ 20%, yield ≥ 8%.
- **Open decision for the user: cohort pass criteria.** Proposal matching earlier studies ("GO = all five on that coin"): coin GO = all five hard gates; cohort 1 / 2 GO = all three coins GO and the portfolio rollup passes; cohort 3 GO = all eight coins GO; line GO = all three cohorts GO. Confirm or change before committing PLAN.md.
- Disclosures to write in PLAN.md: the 2025-12-22 → 2026-12-22 span was seen by Pyramid study diagnostics (windows up to 2026-11-22), so cohort 2 is not fully clean; cohort 1 has no perp data (pod off); Tier B is a 2026 survivor list; spot filters are today's (except the BNB tick override); SUI is scored after its own warm-up from 2023-05-03.

### Step 3. Single foreground run, then report
- Run every cohort once (0 errors, conservation ≤ 1e-9 per run, no parameter change after results).
- `reports/regime-v3-holdouts/SUMMARY.md` (+ `results.json`): per coin and cohort: core MDD, combined MDD, I_op min / end, wallet yield at 3.5% vs 0.0% Earn, 1.5× stress yield, positive months %, regime time share (WAIT / SIDEWAYS_HARVEST / DEFENSIVE_FREEZE / BEAR_CASH_OUT), sinking unlocks, bear cash-outs, alpha trades / +3R sweeps, verdict.
- Delete the TEMPORARY data branch `regime-v3-data-transfer` (local and `origin`) once testing is complete, and note it in `CHANGELOG.md`.
- Add `docs/BACKTEST_RESULTS.md` §14 "Regime-Adaptive Concentrated LIFO & House-Money Alpha (v3.0) clean hold-out study"; update `r05-one-shot-holdouts/` (requirements, design, tasks), the spec README status, `CHANGELOG.md`, `.kiro/steering/product.md` status line; rerun tests; commit.

## 4. Decisions already fixed (do not reopen)
D1–D8 (exact wording in the spec README), R1 / R2 / R4 design choices (user-confirmed), O1 (unlock gate counts held downside rungs only, 1–3; L_rem and the exit cover all held lots). Zero parameter sweeps; every constant comes from the manual or a recorded decision.

## 5. Memories to recreate on the new computer (Kiro memory is local to each machine)

Repository-scoped memories (repo `github/kungdevz/binance-grid-bot`). Recreate the ones marked **key** with the content below; the others can be recreated from their description when needed.

| Title | Type | Read when | Key |
|---|---|---|---|
| `next-gen-cashflow-grid-v3-concept` | SEMANTIC | any v3.0 work | **key** |
| `grid-bot-run-tests-via-uv` | SEMANTIC | running tests / backtests / downloads | **key** (portable part below) |
| `grid-bot-strategy-work-in-worktree` | USER_PREFERENCE | starting strategy work: branch, worktree, data symlinks, merges | **key** |
| `grid-bot-backtest-hedge-needs-futures-data` | USER_PREFERENCE | any futures leg in a backtest | **key** |
| `grid-bot-public-data-availability` | SEMANTIC | planning data spans | **key** |
| `barbell-portfolio-v1-no-go-and-data-gotchas` | SEMANTIC | barbell, or reading `*_pyr_calib.csv` (rows after 2025-12-15) | **key** |
| `no-binance-exchange-calls-from-dev-mac` | USER_PREFERENCE | any Binance call (written for the corporate Mac; ask the user whether it applies to the new computer) | **key** |
| `grid-bot-fix-bugs-before-backtest` | USER_PREFERENCE | a bug that distorts results: design entry → failing test → fix → rerun | **key** |
| `grid-bot-spec-one-folder-per-requirement` | USER_PREFERENCE | creating a spec (layout is also in `.kiro/steering/product.md`) | |
| `pyramid-tests-per-section` | USER_PREFERENCE | Pyramid section tests | |
| `pyramid-section-flow-in-worktree-no-workflow` | USER_PREFERENCE | Pyramid section flow | |
| `kiro-shell-sandbox-blocks-agents-dir` | SEMANTIC | Kiro sandbox limits on `.kiro/` files (old Mac specific) | |
| `cashflow-harvester-v2-spec-decisions` | SEMANTIC | Harvester v2 (closed NO-GO) | |
| `pyramid-grid-calibration-no-go-result` | SEMANTIC | Pyramid (closed NO-GO) | |
| `grid-bot-strategy-study-findings` | SEMANTIC | current-engine tuning | |
| `grid-bot-keep-own-engine-not-lean-backtrader` | USER_PREFERENCE | proposals to migrate to a framework | |

Global user preference to recreate: `low-cost-sessions-one-task-handoff` (one task per session; handoff in the spec README; no polling; long jobs in the background with a log, except where the user asks for foreground runs, as in R5). Global memories about the Krungsri proxy and CA bundle, GitLab, Harbor, podman, AWS accounts and Jenkins belong to the corporate Mac; do not recreate them on the personal Windows computer. `kiro-shell-sandbox-blocks-agents-dir` describes the macOS sandbox and may not apply on Windows.

### Key memory contents (as of 2026-12-28)

**next-gen-cashflow-grid-v3-concept**: v3.0 line. Docs: manual `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` (agent-maintained), user draft `docs/Next_Gen_Cashflow_Grid.md` (never rewrite). Spec `.kiro/specs/regime-cashflow-v3/` R1–R5. Branch `regime-cashflow-v3` from `5f7bbed`; commits R1 `6e54b64`, R2 `7458872`, R3 `50b2a91`, R4 + O1 `fd13822`. Code `grid_bot/strategy/regime_v3/{config,regime,ladder,skew,cycle,ledger,sinkfund,session,metrics,alpha_pod}.py`; one test file per section `tests/test_regime_v3_r0N.py` (later ones import helpers from `tests.test_regime_v3_r01`). Gotchas: numpy float64 into `pyramid.grid_math.floor_to` (Decimal(repr)) crashes, cast to float; `to_numpy` arrays may be read-only, copy before editing. Rules: zero sweeps; hold-outs untouched until R5 (PLAN committed first, one run per set). Gates: core MDD ≤ 25.0%; I_op ≥ 0.80 every bar, ≥ 1.00 end; wallet yield ≥ 6.5%/yr at 1.0×; ≥ 90% positive full months (≥ 672 h); 1.5×: yield ≥ 5.0%, MDD ≤ 25.0%. Baseline to beat: Harvester v2.1 + 3.5% Earn ≈ 5.1% BTC / 5.8% ETH / 5.5% BNB (`docs/BACKTEST_RESULTS.md` §13.4).

**grid-bot-run-tests-via-uv** (portable part, Windows): no venv in the repo; run tests in a temporary uv env from the repo root: `uv run --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider <test files>` (add `--with requests` for tests importing `fetch_ohlcv`; `--with-requirements requirements.txt` for the full suite). Scripts outside tests need `$env:PYTHONPATH = "."`. DynamoDB Local / podman are only needed for current-engine backtests, not for v3. Binance klines have about 28 outage gaps 2017–2026, the same hours on all coins. BNBUSDT tick is 0.1 today: 2017–2021 runs use the 0.0001 history override (`filters.json` `history_overrides.temporal`).

**grid-bot-strategy-work-in-worktree**: strategy work on its own branch in `.worktrees/<name>`; root checkout stays on `main` for merges. `.worktrees/` ignored via `.git/info/exclude`, not `.gitignore`. Data CSVs stay in the root `data/`; symlink individual files into the worktree's `data/`, never the directory. `reports/**/results.json` are tracked. Pushing to origin is the user's decision; do not push unasked (push works with plain `git push` over HTTPS; `GIT_TERMINAL_PROMPT=0`).

**grid-bot-backtest-hedge-needs-futures-data**: futures legs are valued with perp klines and funding, never the spot close. `fetch_ohlcv --futures` writes `<SYM>_PERP_1h_*.csv` and `<SYM>_FUNDING_*.csv`; current-month funding is estimated (mean of the last 90 rates, flagged `Estimated`); report funding separately and say when rows are estimated.

**grid-bot-public-data-availability**: spot 1h klines start 2017-08-17 04:00 (BTC, ETH) and 2017-11-06 03:00 (BNB); SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE have 1h history from 2021-08-14; SUI from 2023-05-03 12:00. USD-M perp klines / funding exist only from 2019-09 (local files from 2021-11-22). Kline field 7 = quote volume. Spot filters via `https://data-api.binance.vision/api/v3/exchangeInfo?symbols=[...]`.

**barbell-portfolio-v1-no-go-and-data-gotchas**: the `*_1h_pyr_calib.csv` files contain rows through 2026-12-21 (the 2025-12-22+ hold-out span); every non-hold-out study must cut `Time < 2025-12-15` at load. Worktrees have no `data/` directory (symlink files).

**no-binance-exchange-calls-from-dev-mac**: written for the corporate Mac (no testnet / mainnet trading, `bot-live`, `preflight` or authenticated calls there; public market data downloads approved). On the new personal computer public market data (`fapi.binance.com/fapi/v1/exchangeInfo`, `data.binance.vision`, `data-api.binance.vision`) is fine; anything authenticated, testnet or live still needs the user's explicit approval (`.kiro/steering/product.md` safety rules). The steering line "This development Mac must not connect…" refers to the corporate Mac; ask the user before changing it.

**grid-bot-fix-bugs-before-backtest**: when a bug distorts backtest results: write the design entry first (cause, measured impact, fix), then a failing-first regression test, then the fix, then rerun the affected backtests and report before / after. The design entry always comes before code.

## 6. Snapshot fetch script (run from the worktree root: `uv run --no-project --python 3.12 --with requests python fetch_perp_filters.py`)
```python
import json, datetime as dt, requests
URL = "https://fapi.binance.com/fapi/v1/exchangeInfo"
info = requests.get(URL, timeout=30).json()
out = {}
for s in info["symbols"]:
    if s["symbol"] in ("BTCUSDT", "ETHUSDT", "BNBUSDT") and s.get("contractType") == "PERPETUAL":
        f = {x["filterType"]: x for x in s["filters"]}
        out[s["symbol"]] = {"tickSize": float(f["PRICE_FILTER"]["tickSize"]), "stepSize": float(f["LOT_SIZE"]["stepSize"]),
                            "minQty": float(f["LOT_SIZE"]["minQty"]), "marketStepSize": float(f["MARKET_LOT_SIZE"]["stepSize"]),
                            "marketMinQty": float(f["MARKET_LOT_SIZE"]["minQty"]), "minNotional": float(f["MIN_NOTIONAL"]["notional"]),
                            "status": s["status"], "contractType": s["contractType"]}
snap = {"source": URL, "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "symbols": out}
json.dump(snap, open("grid_bot/strategy/regime_v3/perp_filters.json", "w"), indent=2, sort_keys=True)
```
