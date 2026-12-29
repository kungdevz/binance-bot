# R6 – Metrics and hard gates: design

Section R6 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Definitions
- Combined equity (hourly) = operating cash + wallet + coin × close. MDD = max peak-to-trough on it.
- Years = scored hours / (24 × 365).
- Wallet inflows = Σ 0.8 × realized of profitable closes (not capped, never withdrawn).
- Active calendar month (user decision 3): a UTC month with at least 168 hours (7 days, 42 4h bars) in ACTIVE. Other months are WAIT / transitional, excluded from gate 4 and counted separately.
- Thresholds were lowered from 10% / 7% to 8% / 6% by the user before any run (0%-yield USDT buffer).
- Gate 5 reruns the same config with `cost_mult = 1.5` (fees and slippage) and the same rounding.

## Implementation (R6, 2026-12-24)
`metrics.py`: `compute(run_result, cfg)` over the scored range `[start:]` only (MDD, simple yield = Σ inflow / capital / years, integrity, active-month table, Sharpe / Sortino × √365, % WAIT, gap-fill losses, lots held at the end and unrealized PnL, hours below the floor, hold-ceiling MDD of the same period), `evaluate(base, stress, role)` → `Verdict` (GO / CONDITIONAL GO / NO-GO with the five gate booleans), `assess(df, cfg, role, start_time)` (runs 1× and 1.5×, shares one indicator frame), `rank_candidates(results, base_metrics, tie_pp=0.005)`.
- Gate 4 needs at least one active month (zero active months fails, never vacuous); partial first and last months count only with ≥ 168 ACTIVE bars.
- CONDITIONAL GO: temporal role only; gates 2, 3, 4 pass, stress yield ≥ 6%, and the only failures are MDD > 25% on the base and/or 1.5× run; both runs' MDD < 40% and < the hold-ceiling MDD (60% / 40% coin share at the first scored close, taker fee × cost multiplier); no calendar-year condition (user, 2026-12-24: the 2017–2021 span also holds the 2019 retests and the March 2020 crash).
- Ranking: eligible = GO on every calibration coin of the tier (a CONDITIONAL GO is not eligible); score = mean yield over the coins; candidates within 0.5 pp of the best yield are ordered by lower mean MDD, the rest by yield; final ties by name. The 0.5 pp band can place a candidate with a slightly lower yield first (user confirmed, 2026-12-24).
