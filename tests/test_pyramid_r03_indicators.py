"""Pyramid grid R3 – indicators: manual Case 1, hand series, resampling, VWAP fallback, look-ahead."""
import math
import unittest

import numpy as np
import pandas as pd

from grid_bot.strategy.pyramid.indicators import (
    compute_indicators, dm_step, dx, resample_ohlcv, tr_step, vwap, wilder_series, wilder_step, atr_series,
)


def hourly(n, start="2024-01-01", seed=1, qv=True):
    rng = np.random.default_rng(seed)
    c = 100 + np.cumsum(rng.normal(0, 1, n))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + rng.uniform(0.1, 1, n)
    l = np.minimum(o, c) - rng.uniform(0.1, 1, n)
    v = rng.uniform(1, 5, n)
    df = pd.DataFrame({"Time": pd.date_range(start, periods=n, freq="h"), "Open": o, "High": h, "Low": l, "Close": c, "Volume": v})
    if qv:
        df["QuoteVolume"] = v * (h + l + c) / 3 * 1.001
    return df


class TestCase1(unittest.TestCase):
    def test_manual_case_1(self):
        tr = tr_step(2540, 2430, 2560)
        self.assertEqual(tr, 130)
        atr = wilder_step(97.23, tr)
        self.assertAlmostEqual(atr, 99.57, 2)
        self.assertAlmostEqual(atr * math.sqrt(7), 263.44, 1)
        self.assertAlmostEqual(atr * math.sqrt(7) / 2550, 0.1033, 4)
        pdm, mdm = dm_step(2505, 2430, 2520, 2485)
        self.assertEqual((pdm, mdm), (0.0, 55.0))
        spdm, smdm = wilder_step(6.50, pdm), wilder_step(11.20, mdm)
        self.assertAlmostEqual(spdm, 6.04, 2)
        self.assertAlmostEqual(smdm, 14.33, 2)
        pdi, mdi = 100 * spdm / 38.25, 100 * smdm / 38.25
        self.assertAlmostEqual(pdi, 15.79, delta=0.02)  # manual divides the rounded 6.04
        self.assertAlmostEqual(mdi, 37.46, delta=0.02)
        d = dx(pdi, mdi)
        self.assertAlmostEqual(d, 40.69, delta=0.05)
        self.assertAlmostEqual(wilder_step(24.10, d), 25.29, delta=0.01)
        self.assertAlmostEqual((2435 - 2550) / 99.57, -1.15, 2)


class TestSeries(unittest.TestCase):
    def test_wilder_seed_and_recursion(self):
        x = np.arange(1.0, 21.0)
        out = wilder_series(x, 14)
        self.assertTrue(np.isnan(out[12]))
        self.assertAlmostEqual(out[13], 7.5)
        self.assertAlmostEqual(out[14], (13 * 7.5 + 15) / 14)

    def test_atr_hand(self):
        # constant TR of 2 (H-L=2, flat close) -> ATR 2 from bar 15
        n = 20
        df = pd.DataFrame({"High": [11.0] * n, "Low": [9.0] * n, "Close": [10.0] * n})
        a = atr_series(df)
        self.assertTrue(np.isnan(a[13]))
        self.assertAlmostEqual(a[14], 2.0)
        self.assertAlmostEqual(a[-1], 2.0)

    def test_atr_1h_column(self):
        df = hourly(60)
        out = compute_indicators(df)
        self.assertTrue(out["atr_1h"].iloc[:14].isna().all())
        self.assertFalse(np.isnan(out["atr_1h"].iloc[14]))


class TestVwap(unittest.TestCase):
    def test_exact_quote_volume(self):
        df = hourly(10)
        v = vwap(df, 5)
        exp = df["QuoteVolume"].iloc[5:10].sum() / df["Volume"].iloc[5:10].sum()
        self.assertAlmostEqual(v.iloc[9], exp)
        self.assertTrue(np.isnan(v.iloc[3]))

    def test_fallback_typical_price(self):
        df = hourly(10, qv=False)
        v = vwap(df, 5)
        s = df.iloc[5:10]
        tp = (s["High"] + s["Low"] + s["Close"]) / 3
        self.assertAlmostEqual(v.iloc[9], (tp * s["Volume"]).sum() / s["Volume"].sum())

    def test_fallback_on_missing_row(self):
        df = hourly(10)
        df.loc[7, "QuoteVolume"] = np.nan
        s = df.iloc[5:10]
        tp = (s["High"] + s["Low"] + s["Close"]) / 3
        notional = s["QuoteVolume"].fillna(tp * s["Volume"])
        self.assertAlmostEqual(vwap(df, 5).iloc[9], notional.sum() / s["Volume"].sum())


class TestResample(unittest.TestCase):
    def test_4h_ohlc_and_drop_incomplete(self):
        df = hourly(10, start="2024-01-01 02:00")  # 02..11; bars 00 (partial), 04, 08 full, 12 absent
        r = resample_ohlcv(df, "4h")
        self.assertEqual(list(r.index), [pd.Timestamp("2024-01-01 04:00"), pd.Timestamp("2024-01-01 08:00")])
        b = df[(df.Time >= "2024-01-01 04:00") & (df.Time < "2024-01-01 08:00")]
        self.assertEqual(r.iloc[0]["High"], b["High"].max())
        self.assertEqual(r.iloc[0]["Open"], b["Open"].iloc[0])
        self.assertEqual(r.iloc[0]["Close"], b["Close"].iloc[-1])

    def test_1d_alignment(self):
        r = resample_ohlcv(hourly(72, start="2024-01-01"), "1d")
        self.assertEqual(len(r), 3)

    def test_bar_not_visible_before_close(self):
        df = hourly(24 * 20)
        out = compute_indicators(df)
        # first 1d ATR needs 15 daily bars: bar 15 (index 14) opens day 14, closes at day 15 00:00,
        # usable on the 1h row opened 23:00 of day 14.
        first = out["atr_1d"].first_valid_index()
        self.assertEqual(first, pd.Timestamp("2024-01-15 23:00"))
        first4 = out["atr_4h"].first_valid_index()
        self.assertEqual(first4, pd.Timestamp("2024-01-01") + pd.Timedelta(hours=14 * 4 + 3))


class TestNoLookahead(unittest.TestCase):
    def test_future_change_keeps_past(self):
        df = hourly(24 * 30)
        base = compute_indicators(df)
        cut = 24 * 20 + 7
        df2 = df.copy()
        rng = np.random.default_rng(9)
        for col in ["Open", "High", "Low", "Close", "Volume", "QuoteVolume"]:
            df2.loc[cut + 1:, col] = df2.loc[cut + 1:, col] * rng.uniform(0.5, 2, len(df2) - cut - 1)
        new = compute_indicators(df2)
        pd.testing.assert_frame_equal(base.iloc[:cut + 1], new.iloc[:cut + 1])
        self.assertFalse(base.iloc[cut + 1:].equals(new.iloc[cut + 1:]))

    def test_derived_columns(self):
        out = compute_indicators(hourly(24 * 30)).dropna()
        r = out.iloc[-1]
        self.assertAlmostEqual(r["natr_w"], r["atr_1d"] * math.sqrt(7) / r["vwap_168"])
        self.assertTrue((out["adx"].between(0, 100)).all())


if __name__ == "__main__":
    unittest.main()
