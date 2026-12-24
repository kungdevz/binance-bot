# R1 – Spec and scope: requirements

Section R1 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Strategy v2 SHALL be spot only: no futures, no hedge, no funding, no trend locks that cancel sell orders.
2. The code SHALL live in `grid_bot/strategy/harvester/`, separate from `BaseGridStrategy` and from `grid_bot/strategy/pyramid/`. The current engine and its defaults SHALL NOT change.
3. Each coin SHALL run on its own 10,000 USDT; gates are per coin.
4. This spec covers backtests only. Live or paper trading needs a later spec and user approval.
5. Requirements and design SHALL be written and approved before code. Every change SHALL get a `CHANGELOG.md` entry; `tasks.md` SHALL stay in sync. One test file per section.
6. Survivorship bias of the fixed Tier B list SHALL be disclosed in every report.
