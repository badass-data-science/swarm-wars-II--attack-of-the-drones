"""Statistical kernels shared by the analysis scripts (NumPy and SciPy).

Each script keeps the method it was published with: which critical value an interval uses (1.96, a t table, a
fixed constant) and what it does with fewer than two values. These functions take those choices as arguments,
so a script's report is unchanged when its arithmetic moves here.

Sums are exactly rounded (math.fsum over the NumPy array), not NumPy's pairwise sum, and means are exactly
rounded too, as the statistics module's were. A printed mean sitting next to a rounding tie (12.25 → 12.2)
then does not depend on the order of the data, and the published reports reproduce digit for digit.

    from statkit import mean, sd, var, mean_ci, sign_p, line, ols
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from fractions import Fraction

import numpy as np
from scipy import stats

Interval = tuple[float, float, float]
"""(mean, low, high)."""
Crit = float | Callable[[int], float]
"""A critical value: a constant, or a function of the sample size n."""


def as_array(x: Iterable[float]) -> np.ndarray:
    """Return the values of x (a list, tuple, array or any iterable) as a float array."""
    return np.asarray(x if isinstance(x, list | tuple | np.ndarray) else list(x), dtype=float)


def total(a: np.ndarray) -> float:
    """Return the exactly rounded sum of an array's values."""
    return math.fsum(a.ravel())


def mean(x: Iterable[float]) -> float:
    """Return the exactly rounded arithmetic mean of x, or NaN for no values.

    The sum is carried in two floats, its exactly rounded value s and the exactly rounded remainder e (both
    math.fsum), and (s + e) / n is rounded once. Dividing s alone would round twice: a block mean of
    −13.749999999999998 came out as −13.75 and printed as −13.8 instead of the published −13.7.
    """
    a = as_array(x).ravel()
    n = a.size
    if not n:
        return math.nan
    s = math.fsum(a)
    if not math.isfinite(s):
        return s / n
    e = math.fsum(np.append(a, -s))
    return float((Fraction(s) + Fraction(e)) / n)


def var(x: Iterable[float]) -> float:
    """Return the sample variance of x (n − 1 in the denominator), or NaN for fewer than two values."""
    a = as_array(x)
    if a.size < 2:
        return math.nan
    return total((a - mean(a)) ** 2) / (a.size - 1)


def sd(x: Iterable[float]) -> float:
    """Return the sample standard deviation of x (denominator n − 1), or NaN for fewer than 2 values."""
    return math.sqrt(var(x))


def mean_ci(x: Iterable[float], crit: Crit = 1.96, single: str = "nan") -> Interval:
    """Return (mean, low, high): the mean of x and an interval of half-width crit · SD / √n.

    crit is a number (1.96 for the normal approximation) or a function of n giving the critical value (a t
    table, say). For a single value the interval is (NaN, NaN) with single='nan', or the point itself with
    single='zero'. No values give NaNs.
    """
    a = as_array(x)
    n = a.size
    if not n:
        return (math.nan, math.nan, math.nan)
    m = mean(a)
    if n < 2:
        return (m, math.nan, math.nan) if single == "nan" else (m, m, m)
    c = crit(n) if callable(crit) else crit
    h = c * sd(a) / math.sqrt(n)
    return (m, m - h, m + h)


def sign_p(a: int, b: int) -> float:
    """Return the two-sided exact sign-test (McNemar) p-value for a against b discordant pairs.

    Under the null each discordant pair goes either way with probability 1/2: a binomial test of min(a, b)
    successes in a + b trials. With no discordant pairs there is no evidence either way, and p = 1.
    """
    n = a + b
    if not n:
        return 1.0
    return float(stats.binomtest(min(a, b), n, 0.5).pvalue)


def line(x: Iterable[float], y: Iterable[float]) -> tuple[float, float, float]:
    """Fit y = a + b·x by least squares; return (slope b, intercept a, Pearson r). NaNs if x is constant."""
    xa, ya = as_array(x), as_array(y)
    if xa.size < 2 or np.all(xa == xa[0]):
        return (math.nan, math.nan, math.nan)
    r = stats.linregress(xa, ya)
    return float(r.slope), float(r.intercept), float(r.rvalue)


def ols(x: Iterable[float], y: Iterable[float]) -> tuple[float, float, float, float]:
    """Fit y = b0 + b1·x by least squares; return (b0, b1, SE of b0, SE of b1).

    The standard errors are the usual ones from the residual variance on n − 2 degrees of freedom.
    """
    r = stats.linregress(as_array(x), as_array(y))
    return float(r.intercept), float(r.slope), float(r.intercept_stderr), float(r.stderr)
