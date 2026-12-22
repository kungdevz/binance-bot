import math
import unittest
import pandas as pd

from grid_bot.strategy.spacing_calculator import SpacingCalculator


class TestSpacingSize(unittest.TestCase):

    def setUp(self):
        self.calc = SpacingCalculator()

    def _mk_df(self, rows):
        """
        rows: list of (High, Low, Close)
        returns a DataFrame with columns High, Low, Close
        """
        return pd.DataFrame(rows, columns=["High", "Low", "Close"])

    @staticmethod
    def _tr(df):
        return pd.concat([
            df['High'] - df['Low'],
            (df['High'] - df['Close'].shift()).abs(),
            (df['Low'] - df['Close'].shift()).abs()
        ], axis=1).max(axis=1)

    def test_spacing_size_normal_case(self):
        df = pd.DataFrame({
            'High': [10, 12, 11, 13, 15, 14],
            'Low': [8, 9, 10, 11, 12, 13],
            'Close': [9, 11, 10, 12, 14, 13]
        })
        result = self.calc.define_spacing_size(14, df)
        self.assertIsInstance(result["spacing"], float)
        self.assertTrue(result["spacing"] > 0)

    def test_multiplier_is_2_when_last_TR_greater_than_ATR(self):
        """
        Construct data so that the last TR is strictly greater than the rolling ATR.
        We use atr_period=3 and craft the last candle to spike the TR.
        """
        df = self._mk_df([
            (101,  99, 100),  # TR ~ 2
            (104, 101, 102),  # TR ~ 4
            (103, 100, 101),  # TR ~ 3
            (110, 104, 105),  # TR ~ 9  (big spike)
        ])
        result = self.calc.define_spacing_size(atr_period=3, history=df)

        tr = self._tr(df)
        last_tr = float(tr.iloc[-1])
        last_atr = float(tr.rolling(3).mean().iloc[-1])

        self.assertTrue(last_tr > last_atr, "Precondition failed: last TR should be > ATR")
        self.assertAlmostEqual(result["spacing"], last_tr * 2.0, places=10)
        self.assertEqual(result["close"], df['Close'].iloc[-1])

    def test_multiplier_is_1_when_last_TR_not_greater_than_ATR(self):
        """
        Build a steady series so TR is roughly equal/below ATR on the last bar.
        """
        df = self._mk_df([
            (101,  99, 100),
            (102, 100, 101),
            (103, 101, 102),
            (104, 102, 103),
        ])
        result = self.calc.define_spacing_size(atr_period=3, history=df)

        tr = self._tr(df)
        last_tr = float(tr.iloc[-1])
        last_atr = float(tr.rolling(3).mean().iloc[-1])

        self.assertFalse(last_tr > last_atr, "Precondition failed: last TR should be <= ATR")
        self.assertAlmostEqual(result["spacing"], last_tr * 1.0, places=10)
        self.assertEqual(result["close"], df['Close'].iloc[-1])

    def test_handles_insufficient_rows_ATR_nan(self):
        """
        If there are fewer rows than atr_period, ATR on the last row is NaN.
        The comparison (TR > NaN) is False, so multiplier == 1.0 is expected.
        """
        df = self._mk_df([
            (101, 99, 100),
            (102, 98,  99),
        ])
        result = self.calc.define_spacing_size(atr_period=5, history=df)

        tr = self._tr(df)
        last_tr = float(tr.iloc[-1])
        self.assertTrue(math.isnan(tr.rolling(5).mean().iloc[-1]))
        self.assertAlmostEqual(result["spacing"], last_tr * 1.0, places=10)
        self.assertEqual(result["close"], df['Close'].iloc[-1])


if __name__ == '__main__':
    unittest.main()
