# R1 – Optional forward risk fraction, zero hash impact: design
Section R1 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- `grid_bot/strategy/trend_v1/config.py`: two new dataclass fields at the end, `risk_per_trade` and `w_max_override`. `to_json()` builds `asdict(self)` and drops `risk_per_trade` when it equals `RISK_PER_TRADE` and `w_max_override` when it is `None`, so the JSON text of a default config is byte-identical to the old one. A non-default value stays in the JSON and changes the hash.
- `grid_bot/strategy/trend_v1/sizing.py`: `size_entry` gets a keyword `risk_per_trade: float = C.RISK_PER_TRADE`; `r_unit = risk_per_trade * e_op`. With the default the float product is the same as before.
- `grid_bot/strategy/trend_v1/session.py`: passes `risk_per_trade=cfg.risk_per_trade`; `cfg.w_max` already flows into sizing.
- Profiles: `r10 = TrendV1Config(mode="portfolio", symbols=PORTFOLIO_SYMBOLS)` (hash equal to the studied 4-coin standard config), `r20 = ... risk_per_trade=0.02, w_max_override=0.35`.
- Test: rebuild each run of `runs.json` from `mode, symbols, period, r_earn, cost_mult` and compare `cfg.hash()` with `config_hash`; also with `risk_per_trade=0.01` passed explicitly.
