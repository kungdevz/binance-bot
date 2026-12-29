"""Pyramid grid R7 – lock state machine S1 ACTIVE / S2 LOCK_BUY / S3 LOCK_SELL. Pure, evaluated at each 1h close.

`ind` is a mapping with adx, adx_prev, adx_prev2, plus_di, minus_di, d_atr, atr_4h, atr_4h_mean50 (4h values
already shifted to the first 1h row that sees the closed 4h bar, so there is no look-ahead). A NaN input makes
every comparison False: no new lock, no unlock (state stays).
"""
S0, S1, S2, S3, S4 = "S0", "S1", "S2", "S3", "S4"


def lock_signal(ind, cfg):
    """Return "B" (lock buys), "S" (lock sells) or None. A price shock beats an ADX signal on the other side."""
    adx, rising = ind["adx"], ind["adx"] > ind["adx_prev"]
    strong = adx >= cfg.adx_lock and rising
    lb_shock, ls_shock = ind["d_atr"] < -cfg.shock, ind["d_atr"] > cfg.shock
    lb_adx = bool(strong and ind["minus_di"] > ind["plus_di"])
    ls_adx = bool(strong and ind["plus_di"] > ind["minus_di"])
    lb, ls = lb_shock or lb_adx, ls_shock or ls_adx
    if lb and ls:
        return "B" if lb_shock else "S"
    return "B" if lb else ("S" if ls else None)


def unlock_ok(ind, cfg) -> bool:
    adx = ind["adx"]
    calm = abs(ind["d_atr"]) <= cfg.shock and ind["atr_4h"] <= cfg.atr_unlock_ratio * ind["atr_4h_mean50"]
    adx_ok = adx < cfg.adx_unlock or (adx < ind["adx_prev"] < ind["adx_prev2"])
    return bool(calm and adx_ok)


def next_state(prev: str, ind, cfg) -> str:
    if prev not in (S1, S2, S3):
        return prev
    sig = lock_signal(ind, cfg)
    if prev == S1:
        return S2 if sig == "B" else (S3 if sig == "S" else S1)
    if prev == S2:
        if sig == "S":
            return S3
        return S1 if unlock_ok(ind, cfg) else S2
    if sig == "B":
        return S2
    return S1 if unlock_ok(ind, cfg) else S3


def base_ok(ind, cfg) -> bool:
    """S0 qualifying bar: advantageous entry zone entry_zone_min (-2.2) <= D_ATR <= 0 and no strong downtrend."""
    strong_down = ind["adx"] >= cfg.adx_lock and ind["adx"] > ind["adx_prev"] and ind["minus_di"] > ind["plus_di"]
    return bool(cfg.entry_zone_min <= ind["d_atr"] <= 0 and not strong_down)


def exhaustion_ok(ind, cfg) -> bool:
    """Trend exhaustion of the unlock rule without the D_ATR part: ATR_4h <= 1.15 x SMA50(ATR_4h) and
    (ADX < theta_unlock or ADX falling 2 bars). Used by the hedge new-base close."""
    adx = ind["adx"]
    calm = ind["atr_4h"] <= cfg.atr_unlock_ratio * ind["atr_4h_mean50"]
    return bool(calm and (adx < cfg.adx_unlock or (adx < ind["adx_prev"] < ind["adx_prev2"])))
