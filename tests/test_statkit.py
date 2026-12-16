"""Tests of analysis/statkit.py, the statistical kernels of the analysis scripts.

Each kernel is checked against the closed-form formula written out in plain Python (sums with builtin sum
over seeded NumPy draws), to a relative tolerance of a few ulps.
"""

from __future__ import annotations

import os
import sys
import unittest

import numpy as np
from scipy.special import comb

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "analysis"))

import statkit  # noqa: E402


def _mean(x: list[float]) -> float:
    """Return the mean as a plain sum over the count."""
    return sum(x) / len(x)


def _var(x: list[float]) -> float:
    """Return the sample variance from its definition."""
    m = _mean(x)
    return sum((v - m) ** 2 for v in x) / (len(x) - 1)


class TestMean(unittest.TestCase):
    """statkit.mean: NumPy's mean."""

    def test_matches_formula(self) -> None:
        """Equal to Σx / n to a few ulps on varied data."""
        rng = np.random.default_rng(1)
        for _ in range(2000):
            n = int(rng.integers(1, 61))
            x = (
                np.round(rng.uniform(-300, 300, n), int(rng.choice([0, 1, 2, 6])))
                * rng.choice([1, 0.1, 1e-3])
            ).tolist()
            self.assertAlmostEqual(statkit.mean(x), _mean(x), delta=1e-12 * max(1.0, abs(_mean(x))))

    def test_empty_and_iterables(self) -> None:
        """No values give NaN; generators, tuples and arrays are accepted."""
        self.assertTrue(np.isnan(statkit.mean([])))
        self.assertEqual(statkit.mean(v for v in (1, 2, 4)), 7 / 3)
        self.assertAlmostEqual(statkit.mean(statkit.as_array([0.1, 0.2])), 0.15, delta=1e-16)


class TestSpread(unittest.TestCase):
    """statkit.var and statkit.sd: sample variance and standard deviation."""

    def test_variance_and_sd(self) -> None:
        """Sample variance and SD agree with the definition to within a few ulps.

        NaN below two values.
        """
        rng = np.random.default_rng(2)
        for _ in range(500):
            x = rng.uniform(-50, 50, int(rng.integers(2, 41))).tolist()
            self.assertAlmostEqual(statkit.var(x), _var(x), delta=1e-12 * _var(x))
            self.assertAlmostEqual(statkit.sd(x), _var(x) ** 0.5, delta=1e-12 * _var(x) ** 0.5)
        self.assertTrue(np.isnan(statkit.var([3.0])))


class TestIntervals(unittest.TestCase):
    """statkit.mean_ci: critical values and the conventions for a single value."""

    def test_mean_ci(self) -> None:
        """Half-width crit · SD / √n; a callable critical value gets n; the two single-value conventions."""
        x = [1.0, 2.0, 4.0, 7.0]
        m, lo, hi = statkit.mean_ci(x)
        h = 1.96 * _var(x) ** 0.5 / 2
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
        self.assertTrue(np.isnan(statkit.mean_ci([5.0])[1]))
        self.assertEqual(statkit.mean_ci([5.0], single="zero"), (5.0, 5.0, 5.0))
        self.assertTrue(all(np.isnan(v) for v in statkit.mean_ci([])))


class TestTests(unittest.TestCase):
    """statkit.sign_p: the exact two-sided sign test."""

    def test_sign_p(self) -> None:
        """Equal to the exact two-sided binomial sum the scripts used before."""
        for a in range(0, 25):
            for b in range(0, 25):
                n = a + b
                ref = (
                    1.0
                    if not n
                    else min(1.0, 2 * sum(comb(n, i, exact=True) for i in range(min(a, b) + 1)) / 2**n)
                )
                self.assertAlmostEqual(statkit.sign_p(a, b), ref, delta=1e-12)


class TestRegression(unittest.TestCase):
    """statkit.line and statkit.ols: least-squares fits."""

    def test_line_and_ols(self) -> None:
        """Slope, intercept, r and standard errors match the closed-form least-squares formulas."""
        rng = np.random.default_rng(3)
        x = [float(i) for i in range(20)]
        y = [2.0 - 0.5 * v + e for v, e in zip(x, rng.normal(0, 1, len(x)).tolist())]
        mx, my = _mean(x), _mean(y)
        sxx = sum((v - mx) ** 2 for v in x)
        b1 = sum((u - mx) * (v - my) for u, v in zip(x, y)) / sxx
        b0 = my - b1 * mx
        s2 = sum((v - b0 - b1 * u) ** 2 for u, v in zip(x, y)) / (len(x) - 2)
        slope, intercept, r = statkit.line(x, y)
        self.assertAlmostEqual(slope, b1)
        self.assertAlmostEqual(intercept, b0)
        syy = sum((v - my) ** 2 for v in y)
        self.assertAlmostEqual(r, b1 * (sxx / syy) ** 0.5)
        c0, c1, se0, se1 = statkit.ols(x, y)
        self.assertAlmostEqual(c0, b0)
        self.assertAlmostEqual(c1, b1)
        self.assertAlmostEqual(se0, (s2 * (1 / len(x) + mx * mx / sxx)) ** 0.5)
        self.assertAlmostEqual(se1, (s2 / sxx) ** 0.5)
        self.assertTrue(all(np.isnan(v) for v in statkit.line([1.0, 1.0], [2.0, 3.0])))


if __name__ == "__main__":
    unittest.main()
