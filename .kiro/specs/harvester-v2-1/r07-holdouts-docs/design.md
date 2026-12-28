# R7 – Hold-outs and documentation: design

Section R7 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Hold-out sets and guard exactly as v2 R9 (temporal BTC / ETH / BNB with the BNB tick override; cross-sectional 8 alts). One PLAN per hold-out set lists the frozen hashes. NO-GO tiers are not run.

## As built: documentation-only close (2026-12-25)
- Decision (user, 2026-12-25): close Strategy v2.1 as NO-GO under the pre-committed gates; R7 is documentation only; every hold-out dataset stays unloaded.
- Hold-outs: no tier was GO at R6, so no hold-out PLAN exists and `harvester_data` / `harvester_report` were not called with the `temporal` or `cross_sectional` role. The 2017–2021 BTC/ETH/BNB and 2021–2026 SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI sets remain clean for a future design.
- Docs: `docs/BACKTEST_RESULTS.md` §12 (v2.0 vs v2.1 design and results side by side, what v2.1 fixed, the capital-density dilution finding, selection notes); `reports/README.md` index line; `.kiro/steering/product.md` status line; `CHANGELOG.md`.
- Final outcome: v2.1 passes MDD (9–18%), integrity (1.05–1.09) and active months (95–100%) on every run, and fails yield (2.9–3.5%/yr vs 5%) and stress yield (2.7–3.5% vs 4%) on every run. Against v2.0, drawdown halves on BTC and yield drops about 2 pp: main rungs of 100 USDT spread to −60% / −70% earn less per swing than v2.0's 250–300 USDT rungs, and the 55–60% buffer earns nothing.
- Not done: grid-reviewer review of the v2.1 code and results, harvester charts in `results_charts`.
