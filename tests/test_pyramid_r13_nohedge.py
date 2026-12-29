"""Pyramid v1 spot-only ablation: hedge_enabled=False never opens a short, old hashes stay unchanged."""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_pyramid_r08_base_resets import grid_sess, row  # noqa: E402
from test_pyramid_r08_hedge import BEAR_DI  # noqa: E402

from grid_bot.strategy.pyramid.config import PyramidConfig  # noqa: E402
from grid_bot.strategy.pyramid.session import FROZEN  # noqa: E402
from grid_bot.tools import pyramid_nohedge as N  # noqa: E402


class TestNoHedge(unittest.TestCase):
    def test_hash_unchanged_when_enabled(self):
        self.assertNotIn("hedge_enabled", json.loads(PyramidConfig().to_json()))
        self.assertNotEqual(PyramidConfig().hash(), PyramidConfig(hedge_enabled=False).hash())

    def test_no_short_below_d_but_grid_freezes(self):
        s = grid_sess(below_d="hedge", hedge_enabled=False)
        s.close_bar(5, 90.0, row(**BEAR_DI), 100.0)
        s.close_bar(6, 90.5, row(**BEAR_DI), 100.0)
        self.assertEqual(s.phase, FROZEN)
        self.assertEqual((s.hedge.pending, s.hedge.is_open), ("", False))

    def test_variants(self):
        self.assertTrue(N.VARIANTS["S3"]["margin_reserve"] == 0.15 and "hedge_enabled" not in N.VARIANTS["S3"])
        self.assertEqual((N.VARIANTS["B"]["margin_reserve"], N.VARIANTS["C"]["x"]), (0.0, 0.3))
        self.assertTrue(all(N.VARIANTS[v]["hedge_enabled"] is False for v in "ABC"))

    def test_wallet_total_compounds(self):
        self.assertAlmostEqual(N.wallet_total([10, 10], [0.1, 0.0]), 10 + 11)

if __name__ == "__main__":
    unittest.main()
