# R1 – Spec and scope: requirements

Section R1 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. The new strategy SHALL live in `grid_bot/strategy/pyramid/`, separate from `BaseGridStrategy`.
2. The current engine, its defaults and its results SHALL NOT change.
3. The starting coin share X SHALL be a setting, default 0.5, with 0 allowed. The "capital is 100% USDT" rule is waived for this strategy only.
4. This spec covers backtests only. Live orders come in a later phase, through an I/O interface.
5. Requirements and design SHALL be written before any code. Every change SHALL get a `CHANGELOG.md` entry, and `tasks.md` SHALL stay in sync.
