"""Harvester R1 – package skeleton, tier allocations, strict import ban (current engine, DynamoDB, v1 strategy modules)."""
import ast
import pathlib
import unittest

from grid_bot.strategy.harvester import tiers as T

ROOT = pathlib.Path(__file__).resolve().parents[1]
FILES = sorted((ROOT / "grid_bot" / "strategy" / "harvester").glob("*.py")) + sorted((ROOT / "grid_bot" / "tools").glob("harvester_*.py"))
BANNED = ("grid_bot.base_strategy", "grid_bot.backtest_strategy", "grid_bot.live_strategy", "grid_bot.database")
PYRAMID_ALLOWED = {"grid_bot.strategy.pyramid.indicators", "grid_bot.strategy.pyramid.fills", "grid_bot.strategy.pyramid.grid_math"}


def imports(path: pathlib.Path) -> list:
    tree = ast.parse(path.read_text())
    pkg = ".".join(path.relative_to(ROOT).with_suffix("").parts[:-1])
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                base = pkg.split(".")[: len(pkg.split(".")) - n.level + 1]
                mod = ".".join(base + ([n.module] if n.module else []))
            else:
                mod = n.module or ""
            out.append(mod)
            out += [f"{mod}.{a.name}" for a in n.names]          # `from pkg import module`
    return out


def violations(mods: list) -> list:
    bad = []
    for m in mods:
        if any(m == b or m.startswith(b + ".") or m.startswith(b + "_") for b in BANNED):
            bad.append(m)
        elif m.startswith("grid_bot.strategy.pyramid.") and not any(m == a or m.startswith(a + ".") for a in PYRAMID_ALLOWED):
            bad.append(m)
        elif m == "grid_bot.strategy.pyramid":
            bad.append(m)
    return bad


class TestImportBan(unittest.TestCase):
    def test_files_found(self):
        names = {f.name for f in FILES}
        self.assertTrue({"__init__.py", "tiers.py", "filters.py", "harvester_data.py"} <= names)

    def test_no_banned_import(self):
        for f in FILES:
            self.assertEqual(violations(imports(f)), [], f.name)

    def test_checker_catches_banned(self):
        self.assertEqual(violations(["grid_bot.base_strategy"]), ["grid_bot.base_strategy"])
        self.assertTrue(violations(["grid_bot.database.repos"]))
        self.assertTrue(violations(["grid_bot.strategy.pyramid.engine"]))
        self.assertTrue(violations(["grid_bot.strategy.pyramid.session.PyramidSession"]))
        self.assertTrue(violations(["grid_bot.strategy.pyramid"]))
        self.assertEqual(violations(["grid_bot.strategy.pyramid.fills", "grid_bot.strategy.pyramid.indicators.vwap", "pandas"]), [])


class TestTiers(unittest.TestCase):
    def test_allocations(self):
        a, b = T.TIER_A, T.TIER_B
        self.assertEqual((a.x_init, a.grid, a.n_rungs, a.floor), (0.15, 0.45, 15, 0.65))
        self.assertEqual((b.x_init, b.grid, b.n_rungs, b.floor), (0.10, 0.30, 12, 0.50))
        self.assertAlmostEqual(a.ceiling, 0.60)
        self.assertAlmostEqual(a.buffer, 0.40)
        self.assertAlmostEqual(b.ceiling, 0.40)
        self.assertAlmostEqual(b.buffer, 0.60)
        self.assertEqual(T.CAPITAL, 10_000.0)
        self.assertEqual(a.x_init * T.CAPITAL / a.base_lots, 300.0)
        self.assertEqual(b.x_init * T.CAPITAL / b.base_lots, 200.0)

    def test_universe(self):
        self.assertEqual(len(T.ALL_COINS), 11)
        self.assertEqual(len(set(T.ALL_COINS)), 11)
        self.assertNotIn("ADAUSDT", T.ALL_COINS)
        self.assertNotIn("DOGEUSDT", T.ALL_COINS)
        self.assertEqual(set(T.CROSS_SECTIONAL) | set(T.CALIBRATION["B"]), set(T.TIER_B_COINS))
        self.assertFalse(set(T.CROSS_SECTIONAL) & set(T.CALIBRATION["B"]))
        self.assertTrue(all(s.endswith("USDT") for s in T.ALL_COINS))
        self.assertIs(T.tier_of("BTCUSDT"), T.TIER_A)
        self.assertIs(T.tier_of("SUIUSDT"), T.TIER_B)
        with self.assertRaises(KeyError):
            T.tier_of("ADAUSDT")


if __name__ == "__main__":
    unittest.main()
