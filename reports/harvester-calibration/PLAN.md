# Harvester calibration (R8): PLAN

Strategy v2 (`.kiro/specs/cashflow-harvester/`). Committed before the sweep runs and before any calibration result of this study is read. **Nothing in this PLAN changes after a result is seen.** The R9 hold-outs (2017–2021 temporal; SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI cross-sectional) are not loaded, run or inspected in this study.

## Disclosure
- **Smoke run seen (R7, 2026-12-24):** BTCUSDT, step_pct 0.025, K 0.5, calibration span, 1× and 1.5× runs: NO-GO, MDD 34.4%, yield 5.75%, integrity 1.088, 6 cycles, 17 lots held at the end with −2,772 USDT unrealized, stress yield 5.53%. It is one of the 6 Tier A candidates. No other candidate result has been seen. The user decided (2026-12-24) that no rule, grid or threshold changes because of it.
- The calibration span 2021-11 → 2026-12 was used by the current-engine and Pyramid studies (BTC, ETH, BNB); it is a calibration set, not clean data. Tier B is a fixed 2026 list (survivorship bias).
- Spec decisions (gates, thresholds, grids, rule) were written before any harvester result existed, except the smoke run above.

## Data and run settings
- Calibration files `data/<SYM>_1h_pyr_calib.csv` (BTCUSDT, ETHUSDT, BNBUSDT), scored from 2021-11-22 to the last bar 2026-12-21 23:00 (100-day warm-up before), 1h bars, **10,000 USDT per coin**, continuous run (no resets), one cycle state machine per coin (R5).
- Filters: committed `filters.json` (today's exchangeInfo). Fees: spot maker and taker 0.1%, penetration δ 0.03%, base entry as taker at open_{t+1} with half spread (BTC, ETH 0.015%, BNB 0.02%) and 3-term slippage; no futures, no hedge, no locks.
- Each candidate runs twice per coin: 1× costs and 1.5× fees / slippage / half spread (gate 5), same rounding.

## Candidates (6 per tier; hashes are `HarvesterConfig.hash()` of the config with its symbol)
**Tier A** (BTC; X_init 15%, grid 45% in 15 rungs to −35%, ceiling 60%): step_pct ∈ {0.015, 0.025, 0.035} × K ∈ {0, 0.5}

| coin | step_pct | K | config hash (SHA-256) |
|---|---|---|---|
| BTCUSDT | 0.015 | 0.0 | `3accbcb3aae7e3dff3758cdc5e9966491d7e36e64a2954f7cb7fcd7d01adb406` |
| BTCUSDT | 0.015 | 0.5 | `74cf384da29311c8e80244ba805c6d727d9eb71cb8ced82705a9390be9f20f4e` |
| BTCUSDT | 0.025 | 0.0 | `b3d40c93e0170abfde3ae977d62c738feab3cab054b6bb4ffecdc50a0c815ecb` |
| BTCUSDT | 0.025 | 0.5 | `cdb11dc5b1c23ecccfdae81c103f828a20578daa0a07245e9ccddd0ca3129fd4` |
| BTCUSDT | 0.035 | 0.0 | `86e589d3666962e59c37bd6ae8f6212558db6f1f3c03eb93000f9a068ecea6a1` |
| BTCUSDT | 0.035 | 0.5 | `0a95c57e5b78b55f2e4c7d16528bc2e01adadcaadd6c79be1b018075ea49bf62` |

**Tier B** (ETH, BNB; X_init 10%, grid 30% in 12 rungs to −50%, ceiling 40%): step_pct ∈ {0.025, 0.040, 0.055} × K ∈ {0, 0.5}

| coin | step_pct | K | config hash (SHA-256) |
|---|---|---|---|
| ETHUSDT | 0.025 | 0.0 | `abc553f5ada565026efc0325fb8da1adc8af620db2ee24f05b3271130fdccbfb` |
| ETHUSDT | 0.025 | 0.5 | `27cf9181685442edbe4916228d94ce36577966c885fd7362303a4f97774ebc6c` |
| ETHUSDT | 0.04 | 0.0 | `68b36b3c55de921cf24f9c4d71073b3e40bfa14d141c3111566ad69fbc899285` |
| ETHUSDT | 0.04 | 0.5 | `0e435d9919d428d7e569c51aae1423568f89cc74737b666c70de92b00c30a9b9` |
| ETHUSDT | 0.055 | 0.0 | `12b694bd554d40b7713e43e4bf8c818487800f60df5d4c22e685fea313106508` |
| ETHUSDT | 0.055 | 0.5 | `6a7024c0fbf9ae1ba1239663115cf567350f9449cade813735f224db88388cdc` |
| BNBUSDT | 0.025 | 0.0 | `dd8ab01e9103f059c8230add2f381e092a931bbca9f1ea0ec6dc418d201d3537` |
| BNBUSDT | 0.025 | 0.5 | `a43ab443e3f41429861b425a101d7f60761502eb44c82254b6ea3ef96ae2c57d` |
| BNBUSDT | 0.04 | 0.0 | `b477916987ec7a8a43d1ccbe75e07a7e8c19cfec2425e641b49c1e261ad22dab` |
| BNBUSDT | 0.04 | 0.5 | `e104ec6556ccee571cab206c62c617c7971d29d722ef5ab0aa4d9206d16adc70` |
| BNBUSDT | 0.055 | 0.0 | `b3d25bd0178a0fd0181897e9d9094e669bac4242a562bef893822026a9d73e01` |
| BNBUSDT | 0.055 | 0.5 | `f4989d7f616d5f1bf6facb4da4778c28e5ac72476d2d052919f4bd41fd90c18f` |

## The 5 hard gates (per coin, calibration role)
1. Combined equity MDD ≤ 25% (≤ 20% stretch flag, reported).
2. Annualized realized cash yield (wallet inflows / 10,000 / scored years, simple) ≥ **8.0%**.
3. Final combined equity / 10,000 ≥ **1.00**.
4. ≥ **75%** of active calendar months (≥ 168 ACTIVE 1h bars in the UTC month) have wallet inflow > 0; at least one active month is required.
5. Under 1.5× costs: yield ≥ **6.0%** and MDD ≤ 25%.
Verdict: GO = all five on that coin; CONDITIONAL GO does not exist on the calibration role; anything else NO-GO.

## Selection rule
- A candidate is eligible only if it is **GO on every calibration coin of its tier** (Tier A: BTC; Tier B: **both** ETH and BNB).
- Eligible candidates are ranked by the **mean annualized cash yield** over the tier's calibration coins; candidates within **0.5 pp** of the best mean yield are ordered by **lower mean MDD**; the rest by yield; final ties by name.
- The first eligible candidate is **frozen** (step_pct, K) for the tier; its config hashes go into the R9 hold-out PLAN.
- If no candidate is eligible, that tier is **NO-GO**, its hold-outs are not run, and the result is reported as is. No candidate is rescued by relaxing a gate.

## Run checks
Runs = (6 + 12) candidates × coin × 2 cost levels = 36 (Tier A sweep 12, Tier B sweep 24); errors 0; max |cashflow_gap| ≤ 0.01 USDT; no cycle entered at or before the scoring start; the sweep refuses to run unless this file is tracked, clean and lists every hash above.

## Reported next to the verdicts (not gates)
Hold X_init, hold ceiling (60% / 40%) and 100% buy-and-hold over the same bars (taker fee in coin); per candidate: % of time in WAIT, hours below the floor (and their share of the bars), lots held at the end with unrealized PnL, gap-fill losses, cycles and sell-outs, active / positive months, stress yield and MDD. After the selection, the frozen config is run once more with `harvester_report run` per coin for the full per-coin report (monthly inflows, equal-weight portfolio).

## Commands
- Tier A: `uv run --offline --no-project --python 3.12 --with pandas --with numpy python -m grid_bot.tools.harvester_report sweep --symbols BTCUSDT --role calibration --name harvester-calibration-A --plan reports/harvester-calibration/PLAN.md --workers 4`
- Tier B: same with `--symbols ETHUSDT BNBUSDT --name harvester-calibration-B`.
