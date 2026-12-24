# R7 – Benchmarks and report tool: requirements

Section R7 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Benchmarks SHALL be reported next to every result, never as gates: hold X_init (15% / 10% coin bought at the first scored close), hold ceiling (60% / 40%), and 100% buy-and-hold, each with taker fee at entry.
2. `python -m grid_bot.tools.harvester_report run|sweep` SHALL write `reports/<name>/results.json`, `results.md`, `summary.md`; every result SHALL store its config hash and the survivorship disclosure.
