# B1 – Workspace and spec: design

Section B1 of [barbell-portfolio](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- `git merge --no-ff harvester-v2-1` into the new branch. Conflicts: `CHANGELOG.md` (both entries kept, newest first) and `docs/Harvester_v2_1_Mathematical_Specification_EN.pdf` (main's 430 KB version kept; the branch had a 214 KB older copy).
- No code is copied: both engines stay in their own packages (`grid_bot/strategy/pyramid/`, `grid_bot/strategy/harvester/`).
