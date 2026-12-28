"""Harvester R2 – exchangeInfo parsing, committed filter snapshot, scored ranges, data files (skipped when not present)."""
import os
import pathlib
import unittest

import numpy as np
import pandas as pd

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester.tiers import ALL_COINS
from grid_bot.tools import harvester_data as H

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA_ROOT = pathlib.Path(os.environ.get("HARVESTER_DATA", "/Users/11414695/Workspaces/binance-grid-bot/data"))


def sym(name, step="0.001", tick="0.01", notional=("NOTIONAL", "5.0")):
    return {"symbol": name, "status": "TRADING", "filters": [
        {"filterType": "PRICE_FILTER", "tickSize": tick}, {"filterType": "LOT_SIZE", "stepSize": step, "minQty": step},
        {"filterType": notional[0], "minNotional": notional[1]}]}


class TestParse(unittest.TestCase):
    def test_parse(self):
        info = {"symbols": [sym("AUSDT"), sym("BUSDT", "1", "0.00001", ("MIN_NOTIONAL", "10")), sym("CUSDT")]}
        out = F.parse_exchange_info(info, ["AUSDT", "BUSDT"])
        self.assertEqual(set(out), {"AUSDT", "BUSDT"})
        self.assertEqual(out["AUSDT"]["stepSize"], 0.001)
        self.assertEqual(out["BUSDT"]["minNotional"], 10.0)
        self.assertEqual(out["BUSDT"]["tickSize"], 0.00001)

    def test_missing_symbol_or_filter(self):
        with self.assertRaises(ValueError):
            F.parse_exchange_info({"symbols": [sym("AUSDT")]}, ["AUSDT", "ZUSDT"])
        bad = sym("AUSDT")
        bad["filters"] = bad["filters"][:2]
        with self.assertRaises(ValueError):
            F.parse_exchange_info({"symbols": [bad]}, ["AUSDT"])


class TestSnapshot(unittest.TestCase):
    def test_committed_snapshot(self):
        snap = F.load()
        self.assertIn("data-api.binance.vision", snap["source"])
        self.assertEqual(set(snap["symbols"]), set(ALL_COINS))
        for s in ALL_COINS:
            f = F.get(s)
            self.assertGreater(f.step, 0)
            self.assertGreater(f.tick, 0)
            self.assertGreater(f.min_notional, 0)
            self.assertLessEqual(f.min_qty, f.step + 1e-15)
            self.assertEqual(snap["symbols"][s]["status"], "TRADING")
        self.assertEqual((F.get("BTCUSDT").step, F.get("BTCUSDT").tick, F.get("BTCUSDT").min_notional), (0.00001, 0.01, 5.0))

    def test_history_override(self):
        import json
        import tempfile
        p = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump({"symbols": {"XUSDT": {"stepSize": 0.001, "minQty": 0.001, "tickSize": 0.1, "minNotional": 5.0}},
                   "history_overrides": {"temporal": {"XUSDT": {"tickSize": 0.0001}}}}, p)
        p.close()
        self.assertEqual(F.get("XUSDT", path=p.name).tick, 0.1)
        self.assertEqual(F.get("XUSDT", "temporal", path=p.name).tick, 0.0001)
        os.unlink(p.name)


def frame(start, n):
    t = pd.date_range(start, periods=n, freq="h")
    c = np.full(n, 10.0)
    v = np.ones(n)
    return pd.DataFrame({"Time": t, "Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c, "Volume": v, "QuoteVolume": v * 10.0})


class TestRanges(unittest.TestCase):
    def test_calibration_and_cross_sectional(self):
        s, e = H.scored_range(frame("2021-08-14", 10), "calibration")
        self.assertEqual((s, e), (pd.Timestamp("2021-11-22"), pd.Timestamp("2026-12-22")))
        s, _ = H.scored_range(frame("2023-05-03", 10), "cross_sectional")    # SUI-like late listing
        self.assertEqual(s, pd.Timestamp("2023-05-03") + pd.Timedelta(days=100))

    def test_temporal(self):
        s, e = H.scored_range(frame("2017-08-17", 10), "temporal")
        self.assertEqual(s, pd.Timestamp("2017-11-25"))
        self.assertEqual(e, pd.Timestamp("2021-11-22"))

    def test_check_dataset(self):
        c = H.check_dataset(frame("2021-08-14", 24 * 110), "calibration")
        self.assertEqual(c["violations"], 0)
        self.assertTrue(c["warmup_ok"] and c["no_overlap"] and c["has_quote_volume"])
        short = H.check_dataset(frame("2021-11-01", 24 * 30), "calibration")
        self.assertFalse(short["warmup_ok"])
        noqv = H.check_dataset(frame("2021-08-14", 10).drop(columns=["QuoteVolume"]), "calibration")
        self.assertFalse(noqv["has_quote_volume"])

    def test_datasets_cover_universe(self):
        d = H.datasets()
        self.assertEqual({x["symbol"] for x in d if x["role"] != "temporal"}, set(ALL_COINS))
        self.assertEqual({x["symbol"] for x in d if x["role"] == "temporal"}, {"BTCUSDT", "ETHUSDT", "BNBUSDT"})


@unittest.skipUnless((DATA_ROOT / "SUIUSDT_1h_harv_xs.csv").exists(), "data files not present")
class TestRealFiles(unittest.TestCase):
    def test_all_files_pass(self):
        for d in H.datasets():
            p = DATA_ROOT / pathlib.Path(d["path"]).name
            self.assertTrue(p.exists(), p)
            df = pd.read_csv(p, parse_dates=["Time"])
            c = H.check_dataset(df, d["role"])
            self.assertEqual(c["violations"], 0, d)
            self.assertTrue(c["has_quote_volume"] and c["warmup_ok"] and c["no_overlap"], d)
            self.assertGreaterEqual(pd.Timestamp(c["last_bar"]), pd.Timestamp("2021-11-21") if d["role"] == "temporal" else pd.Timestamp("2026-12-21"))


if __name__ == "__main__":
    unittest.main()
