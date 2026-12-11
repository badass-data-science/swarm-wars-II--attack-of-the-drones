"""Tests of analysis/statkit.py, the statistical kernels of the analysis scripts.

The scripts' published reports were made with the statistics module and hand-written formulas; statkit must
give the same printed numbers, so its means are checked against statistics.mean bit for bit.
"""

from __future__ import annotations

import math
import os
import random
import statistics
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "analysis"))

import statkit  # noqa: E402


class TestMean(unittest.TestCase):
    """statkit.mean: exactly rounded, so equal to the statistics module's mean."""

    def test_matches_statistics_mean(self) -> None:
        """Exactly rounded: equal to statistics.mean, bit for bit, on varied data."""
        rng = random.Random(1)
        for _ in range(5000):
            n = rng.randint(1, 60)
            x = [
                round(rng.uniform(-300, 300), rng.choice([0, 1, 2, 6])) * rng.choice([1, 0.1, 1e-3])
                for _ in range(n)
            ]
            self.assertEqual(statkit.mean(x), statistics.mean(x), x)

    def test_double_rounding_case(self) -> None:
        """A mean just below a rounding tie stays below it (summing then dividing would land on the tie)."""
        x = [-13.75 + 1e-15 * k for k in (-1, 1, -2, 2)] + [-13.75 - 2.5e-16]
        self.assertEqual(statkit.mean(x), statistics.mean(x))

    def test_empty_and_iterables(self) -> None:
        """No values give NaN; generators, tuples and arrays are accepted."""
        self.assertTrue(math.isnan(statkit.mean([])))
        self.assertEqual(statkit.mean(v for v in (1, 2, 4)), statistics.mean([1, 2, 4]))
        self.assertEqual(statkit.mean(statkit.as_array([0.1, 0.2])), statistics.mean([0.1, 0.2]))


class TestSpread(unittest.TestCase):
    """statkit.var and statkit.sd: sample variance and standard deviation."""

    def test_variance_and_sd(self) -> None:
        """Sample variance and SD agree with the statistics module to within a few ulps.

        NaN below two values.
        """
        rng = random.Random(2)
        for _ in range(500):
            x = [rng.uniform(-50, 50) for _ in range(rng.randint(2, 40))]
            self.assertAlmostEqual(
                statkit.var(x), statistics.variance(x), delta=1e-12 * statistics.variance(x)
            )
            self.assertAlmostEqual(statkit.sd(x), statistics.stdev(x), delta=1e-12 * statistics.stdev(x))
        self.assertTrue(math.isnan(statkit.var([3.0])))


class TestIntervals(unittest.TestCase):
    """statkit.mean_ci: critical values and the conventions for a single value."""

    def test_mean_ci(self) -> None:
        """Half-width crit · SD / √n; a callable critical value gets n; the two single-value conventions."""
        x = [1.0, 2.0, 4.0, 7.0]
        m, lo, hi = statkit.mean_ci(x)
        h = 1.96 * statistics.stdev(x) / 2
        self.assertEqual(m, 3.5)
        self.assertAlmostEqual(lo, 3.5 - h)
        self.assertAlmostEqual(hi, 3.5 + h)
        seen: list[int] = []

        def crit(n: int) -> float:
            """Return a fixed critical value, recording the n it was asked for."""
            seen.append(n)
            return 2.0

        statkit.mean_ci(x, crit)
        self.assertEqual(seen, [4])
        self.assertTrue(math.isnan(statkit.mean_ci([5.0])[1]))
        self.assertEqual(statkit.mean_ci([5.0], single="zero"), (5.0, 5.0, 5.0))
        self.assertTrue(all(math.isnan(v) for v in statkit.mean_ci([])))


class TestTests(unittest.TestCase):
    """statkit.sign_p: the exact two-sided sign test."""

    def test_sign_p(self) -> None:
        """Equal to the exact two-sided binomial sum the scripts used before."""
        for a in range(0, 25):
            for b in range(0, 25):
                n = a + b
                ref = (
                    1.0 if not n else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2**n)
                )
                self.assertAlmostEqual(statkit.sign_p(a, b), ref, delta=1e-12)


class TestRegression(unittest.TestCase):
    """statkit.line and statkit.ols: least-squares fits."""

    def test_line_and_ols(self) -> None:
        """Slope, intercept, r and standard errors match the closed-form least-squares formulas."""
        rng = random.Random(3)
        x = [float(i) for i in range(20)]
        y = [2.0 - 0.5 * v + rng.gauss(0, 1) for v in x]
        mx, my = statistics.mean(x), statistics.mean(y)
        sxx = sum((v - mx) ** 2 for v in x)
        b1 = sum((u - mx) * (v - my) for u, v in zip(x, y)) / sxx
        b0 = my - b1 * mx
        s2 = sum((v - b0 - b1 * u) ** 2 for u, v in zip(x, y)) / (len(x) - 2)
        slope, intercept, r = statkit.line(x, y)
        self.assertAlmostEqual(slope, b1)
        self.assertAlmostEqual(intercept, b0)
        self.assertAlmostEqual(r, statistics.correlation(x, y))
        c0, c1, se0, se1 = statkit.ols(x, y)
        self.assertAlmostEqual(c0, b0)
        self.assertAlmostEqual(c1, b1)
        self.assertAlmostEqual(se0, math.sqrt(s2 * (1 / len(x) + mx * mx / sxx)))
        self.assertAlmostEqual(se1, math.sqrt(s2 / sxx))
        self.assertTrue(all(math.isnan(v) for v in statkit.line([1.0, 1.0], [2.0, 3.0])))


if __name__ == "__main__":
    unittest.main()
