# R6 – Calibration study: design

Section R6 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Disclosure the PLAN must carry
- v2.1 was designed after the v2.0 R8 result was seen on the same calibration data (all 18 runs NO-GO; best yields BTC 5.89%, ETH 4.69%, BNB 5.13%; 42–45% (BTC, ETH) and 27–28% (BNB) of the bars below the floor). The gate thresholds were lowered from 8% / 6% to 5% / 4% afterwards; at 5% several seen v2.0 runs would have passed gate 2 (BTC step ≥ 0.025, BNB). Calibration results of v2.1 are therefore biased toward passing; **only the R9 hold-outs are clean**.
- The v2.0 hold-outs (2017–2021 BTC, ETH, BNB; SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI 2021–2026) were never loaded by any study; they can serve v2.1 once.
- The user decided (2026-12-25) that the R9 hold-out sets stay completely untouched until a tier is frozen.
- Earlier v1 studies used the BTC, ETH, BNB calibration span.

## Run checks
Runs = (6 × BTC + 6 × (ETH, BNB)) × 2 cost levels = 36; errors 0; gap ≤ 0.01 USDT; no entry before scoring; the sweep guard needs a tracked, clean PLAN.md listing every hash.

## As built and result (2026-12-25)
- Tool: `harvester_report run|sweep --version 2.1` (default 2.0 unchanged); `plan_table(version)`; v2.1 gate text and a recycler / sinking-fund table in the sweep report; frozen hashes carry the version (`8111867`, tests `tests/test_harvester21_r06_calibration.py`, 5).
- PLAN `reports/harvester-v2-1-calibration/PLAN.md` committed first (`0fae511`) with the 18 v2.1 hashes and the disclosure; no v2.1 real-data strategy result existed before it.
- Sweeps: `reports/harvester-v2-1-calibration-A/` (12 runs, 12 s) and `-B/` (24 runs, 15 s); errors 0, max |cashflow_gap| 8.8e-11 / 6.8e-11 USDT, no entry before scoring.
- **Result: no candidate eligible in Tier A or Tier B; both tiers NO-GO; nothing frozen; the R7 hold-outs are not run.** Every one of the 18 candidate-coin runs fails gate 2 (yield ≥ 5%) and gate 5 (stress yield ≥ 4%) and passes gates 1, 3 and 4.

| coin | yield range | MDD range | integrity | months with inflow | stress yield | lots held at end (unrealized) |
|---|---|---|---|---|---|---|
| BTC | 3.02–3.16% | 16.5–17.9% | 1.051–1.077 | 97–100% | 2.70–3.04% | 26–30 (−1.1k..−1.5k) |
| ETH | 3.32–3.49% | 16.4–17.2% | 1.073–1.091 | 97–100% | 3.19–3.47% | 24 (−1.3k) |
| BNB | 2.89–3.14% | 9.1–9.8% | 1.060–1.072 | 95–98% | 2.73–3.09% | 23 (−1.2k) |

- Against v2.0 (R8): MDD fell (BTC 32–35% → 17–18%; ETH and BNB also lower) and consistency rose (63–85% → 95–100%), but yield fell (BTC 5.1–5.9% → 3.0–3.2%, ETH 4.2–4.7% → 3.3–3.5%, BNB 4.7–5.1% → 2.9–3.1%). The smaller invested share (45% / 40% vs 60% / 40%, and 25 / 22 rungs of ~100 USDT) earns less per swing; the gap below the yield gate is now 1.5–2.1 pp.
- Recycler: active 4.4k–5.7k h on BTC and 1.1k–1.5k h on ETH, 26–71 closes, 126–180 USDT realized, 6–9% of wallet inflow; BNB never went below its −70% floor (0 h). Sinking fund: 5–21 unlocks per run, 11–94 USDT paid from the reserve, no unamortized deficit. 23–30 lots are still held at the end (main grid filled deep in the 2022 bear market).
- Benchmarks (informational): strategy integrity 1.05–1.09 vs hold X_init −1.9..−5.2%, hold ceiling −9.4..−25.9%, buy-and-hold −22.6..−64.9%.
- Per the PLAN, nothing changes because of this result. Any v2.2 idea would have been designed after seeing two calibration results on this span; only the R9 hold-outs would remain clean.

