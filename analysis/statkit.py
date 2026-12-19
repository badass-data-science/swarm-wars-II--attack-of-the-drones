"""Statistical kernels shared by the analysis scripts (NumPy and SciPy).

Each script keeps the method it was published with: which distribution an interval's critical value comes
from (the normal, or t with n − 1 degrees of freedom) and what it does with fewer than two values. These
functions take those choices as arguments. The critical values are SciPy's quantiles (`Z975`, `t975`); until
2026-12-18 the scripts used rounded constants and short t tables (1.96, 2.02, 1.98, …), so an interval's last
printed digit can differ from the reports of before then.

Sums and means are NumPy's (pairwise summation). Until 2026-12-16 they were exactly rounded (math.fsum and
fractions), so that reports reproduced the browser era's digit for digit; a printed mean next to a rounding
tie can now differ in its last printed digit from those reports (docs/RESEARCH_NOTES.md, Numerics).

    from statkit import Z975, t975, count, total, mean, sd, var, mean_ci, sign_p, line, ols
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

import numpy as np
from scipy import stats

Interval = tuple[float, float, float]
"""(mean, low, high)."""
Crit = float | Callable[[int], float]
"""A critical value: a constant, or a function of the sample size n."""


def as_array(x: Iterable[float]) -> np.ndarray:
    """Return the values of x (a list, tuple, array or any iterable) as a float array."""
    return np.asarray(x if isinstance(x, list | tuple | np.ndarray) else list(x), dtype=float)


Z975 = float(stats.norm.ppf(0.975))
"""The two-sided 95% normal critical value, z₀.₉₇₅ = 1.959964… (SciPy)."""


def t975(n: int) -> float:
    """Return the two-sided 95% t critical value for a sample of n values (n − 1 degrees of freedom; SciPy).

    Fewer than two values give NaN.
    """
    return float(stats.t.ppf(0.975, n - 1)) if n >= 2 else float(np.nan)


def count(x: Iterable[object]) -> int:
    """Return how many values of x are true (np.count_nonzero over their truth values)."""
    return int(np.count_nonzero(np.fromiter((bool(v) for v in x), dtype=bool)))


def total(x: Iterable[float]) -> float:
    """Return the sum of x's values (NumPy's pairwise summation); 0.0 for no values."""
    return float(np.sum(as_array(x)))


def mean(x: Iterable[float]) -> float:
    """Return the arithmetic mean of x, or NaN for no values."""
    a = as_array(x)
    return float(np.mean(a)) if a.size else float(np.nan)


def var(x: Iterable[float]) -> float:
    """Return the sample variance of x (n − 1 in the denominator), or NaN for fewer than two values."""
    a = as_array(x)
    return float(np.var(a, ddof=1)) if a.size >= 2 else float(np.nan)


def sd(x: Iterable[float]) -> float:
    """Return the sample standard deviation of x (denominator n − 1), or NaN for fewer than 2 values."""
    return float(np.sqrt(var(x)))


def mean_ci(x: Iterable[float], crit: Crit = Z975, single: str = "nan") -> Interval:
    """Return (mean, low, high): the mean of x and an interval of half-width crit · SD / √n.

    crit is a number (`Z975`, the default, for the normal approximation) or a function of n giving the
    critical value (`t975` for t). For a single value the interval is (NaN, NaN) with single='nan', or the
    point itself with single='zero'. No values give NaNs.
    """
    a = as_array(x)
    n = a.size
    if not n:
        return (float(np.nan),) * 3
    m = mean(a)
    if n < 2:
        return (m, float(np.nan), float(np.nan)) if single == "nan" else (m, m, m)
    c = crit(n) if callable(crit) else crit
    h = c * sd(a) / float(np.sqrt(n))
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
        return (float(np.nan),) * 3
    r = stats.linregress(xa, ya)
    return float(r.slope), float(r.intercept), float(r.rvalue)


def ols(x: Iterable[float], y: Iterable[float]) -> tuple[float, float, float, float]:
    """Fit y = b0 + b1·x by least squares; return (b0, b1, SE of b0, SE of b1).

    The standard errors are the usual ones from the residual variance on n − 2 degrees of freedom.
    """
    r = stats.linregress(as_array(x), as_array(y))
    return float(r.intercept), float(r.slope), float(r.intercept_stderr), float(r.stderr)
