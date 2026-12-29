"""Pyramid grid R2 – data: kline parsing with quote volume, date window, calibration/hold-out split, data check."""
import unittest
from datetime import datetime, timezone

import pandas as pd

from grid_bot.tools.fetch_ohlcv import date_window_ms, klines_to_frame
from grid_bot.tools.pyramid_data import CALIB_START, WARMUP_DAYS, check_frame, split_frame


def kline(ts: str, o, h, l, c, v, qv, tbv=0.0):
    ms = int(datetime.fromisoformat(ts).replace(tzinfo=timezone.utc).timestamp() * 1000)
    # Binance kline: 0 open time, 1-5 OHLCV, 6 close time, 7 quote volume, 8 trades, 9 taker buy base, 10 taker buy quote, 11 ignore
    return [ms, str(o), str(h), str(l), str(c), str(v), ms + 3_599_999, str(qv), 10, str(tbv), "0", "0"]


def frame(rows):
    df = pd.DataFrame(rows, columns=["Time", "Open", "High", "Low", "Close", "Volume", "TakerBuyVolume", "QuoteVolume"])
    df["Time"] = pd.to_datetime(df["Time"])
    return df


def hourly(start: str, hours: int, price=100.0):
    t0 = pd.Timestamp(start)
    return frame([[t0 + pd.Timedelta(hours=i), price, price + 1, price - 1, price, 2.0, 1.0, 2.0 * price] for i in range(hours)])


class TestKlineParsing(unittest.TestCase):
    def test_quote_volume_only_with_flag(self):
        rows = [kline("2021-01-01T00:00:00", 100, 110, 90, 105, 2.0, 210.0, 1.5)]
        old = klines_to_frame(rows)
        self.assertEqual(list(old.columns), ["Time", "Open", "High", "Low", "Close", "Volume", "TakerBuyVolume"])
        new = klines_to_frame(rows, quote_volume=True)
        self.assertEqual(list(new.columns), ["Time", "Open", "High", "Low", "Close", "Volume", "TakerBuyVolume", "QuoteVolume"])
        self.assertEqual(new.loc[0, "QuoteVolume"], 210.0)
        self.assertEqual(new.loc[0, "TakerBuyVolume"], 1.5)
        self.assertEqual(new.loc[0, "Time"], pd.Timestamp("2021-01-01 00:00:00"))

    def test_duplicates_dropped_and_sorted(self):
        rows = [kline("2021-01-01T01:00:00", 1, 2, 1, 1, 1, 1), kline("2021-01-01T00:00:00", 1, 2, 1, 1, 1, 1), kline("2021-01-01T01:00:00", 1, 2, 1, 1, 1, 1)]
        df = klines_to_frame(rows, quote_volume=True)
        self.assertEqual(len(df), 2)
        self.assertTrue(df["Time"].is_monotonic_increasing)

    def test_date_window_utc_end_exclusive(self):
        start, end = date_window_ms("2017-01-01", "2017-01-02")
        self.assertEqual(start, int(datetime(2017, 1, 1, tzinfo=timezone.utc).timestamp() * 1000))
        self.assertEqual(end, int(datetime(2017, 1, 2, tzinfo=timezone.utc).timestamp() * 1000) - 1)


class TestSplit(unittest.TestCase):
    def test_split_ranges_and_no_scored_overlap(self):
        df = hourly("2021-06-01", 24 * 300)
        holdout, calib = split_frame(df)
        self.assertTrue((holdout["Time"] < CALIB_START).all())
        self.assertEqual(calib["Time"].min(), CALIB_START - pd.Timedelta(days=WARMUP_DAYS))
        self.assertTrue((calib["Time"] >= CALIB_START - pd.Timedelta(days=WARMUP_DAYS)).all())
        # scored ranges: hold-out < CALIB_START, calibration >= CALIB_START
        self.assertLess(holdout["Time"].max(), CALIB_START)
        self.assertEqual(len(holdout) + len(df[df["Time"] >= CALIB_START]), len(df))


class TestCheck(unittest.TestCase):
    def test_clean_file_passes(self):
        res = check_frame(hourly("2021-01-01", 48))
        self.assertEqual(res["violations"], 0)
        self.assertEqual(res["gaps"], [])

    def test_vwap_outside_bar_range_is_a_violation(self):
        df = hourly("2021-01-01", 5)
        df.loc[2, "QuoteVolume"] = df.loc[2, "Volume"] * 150.0  # average price 150, bar range 99..101
        res = check_frame(df)
        self.assertEqual(res["violations"], 1)
        self.assertEqual(res["bad_price_rows"], [2])

    def test_zero_volume_with_quote_volume_is_a_violation(self):
        df = hourly("2021-01-01", 5)
        df.loc[1, "Volume"] = 0.0
        df.loc[3, "Volume"], df.loc[3, "QuoteVolume"] = 0.0, 0.0  # clean zero bar
        res = check_frame(df)
        self.assertEqual(res["bad_zero_rows"], [1])
        self.assertEqual(res["violations"], 1)

    def test_duplicates_and_unsorted_are_violations(self):
        df = hourly("2021-01-01", 5)
        dup = pd.concat([df, df.iloc[[2]]], ignore_index=True)
        self.assertEqual(check_frame(dup)["duplicates"], 1)
        unsorted = df.iloc[[0, 2, 1, 3, 4]].reset_index(drop=True)
        self.assertFalse(check_frame(unsorted)["sorted"])
        self.assertGreater(check_frame(unsorted)["violations"], 0)

    def test_gap_is_reported_not_a_violation(self):
        df = hourly("2021-01-01", 10).drop(index=[4, 5, 6]).reset_index(drop=True)
        res = check_frame(df)
        self.assertEqual(res["violations"], 0)
        self.assertEqual(res["gaps"], [(pd.Timestamp("2021-01-01 04:00:00"), 3)])


if __name__ == "__main__":
    unittest.main()
