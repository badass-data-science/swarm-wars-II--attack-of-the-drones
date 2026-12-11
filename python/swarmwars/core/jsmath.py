"""JavaScript's Math functions, bit for bit as the reference browser computes them.

The reference traces come from Chromium 158, whose V8 returns *correctly rounded* results for
Math.sin, cos, tan, asin, acos, atan, atan2, exp and log: the exact value rounded to the nearest
double (checked on 20,000 random arguments per function; see python/README.md). Correct rounding
has exactly one answer, so any correctly rounded library reproduces it. Python's ``math`` module
calls glibc, which misses correct rounding in roughly 1 call in 1,000, and a single last-bit
difference, fed into a chaotic dogfight, changes the outcome. These functions use MPFR (through
gmpy2) at double precision, which guarantees correct rounding.

Math.hypot is not correctly rounded in V8: it scales by the largest magnitude and sums squares
with Kahan compensation (src/builtins/math.tq). ``hypot`` repeats that algorithm.

Without gmpy2 the functions fall back to ``math`` (``EXACT`` is False): fine for exploring, but
runs then drift from the JavaScript after a few seconds of combat. Arithmetic, ``math.sqrt``,
``math.floor`` and friends are exact in both languages and need no replacement.

Older Chromium versions and Firefox use fdlibm instead, which is not correctly rounded, so the
same seed can play out differently in those browsers (docs/RESEARCH_NOTES.md §3, Browser math).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

try:
    import gmpy2

    _CTX: Any = gmpy2.context(precision=53, emin=-1073, emax=1024, subnormalize=True)
    EXACT = True
except ImportError:  # pragma: no cover - exercised only without gmpy2
    _CTX = None
    EXACT = False


def _cr1(name: str, fallback: Callable[[float], float]) -> Callable[[float], float]:
    """Return a correctly rounded one-argument function (MPFR), or fallback without gmpy2."""
    if _CTX is None:
        return fallback
    f = getattr(_CTX, name)

    def cr(x: float) -> float:
        """Return f(x) correctly rounded to a double (MPFR evaluates f exactly, then rounds once)."""
        return float(f(x))

    cr.__name__ = name
    cr.__doc__ = f"Return Math.{name}(x), correctly rounded."
    return cr


def _math_log(x: float) -> float:
    """math.log with JavaScript's results outside the domain (−inf at 0, NaN below)."""
    if x > 0 or math.isnan(x):
        return math.log(x)
    return -math.inf if x == 0 else math.nan


def _math_acos(x: float) -> float:
    """math.acos with NaN outside [−1, 1], as in JavaScript."""
    return math.acos(x) if -1 <= x <= 1 else math.nan


def _math_exp(x: float) -> float:
    """math.exp with +inf on overflow, as in JavaScript."""
    try:
        return math.exp(x)
    except OverflowError:
        return math.inf


sin = _cr1("sin", math.sin)
cos = _cr1("cos", math.cos)
tan = _cr1("tan", math.tan)
asin = _cr1("asin", lambda x: math.asin(x) if -1 <= x <= 1 else math.nan)
acos = _cr1("acos", _math_acos)
atan = _cr1("atan", math.atan)
exp = _cr1("exp", _math_exp)
log = _cr1("log", _math_log)


def atan2(y: float, x: float) -> float:
    """Return Math.atan2(y, x), correctly rounded."""
    if _CTX is None:
        return math.atan2(y, x)
    return float(_CTX.atan2(y, x))


def hypot(*args: float) -> float:
    """Return Math.hypot(...args), as V8 computes it.

    V8 scales by the largest magnitude and sums the squares with Kahan compensation.
    """
    if not args:
        return 0.0
    one_nan = False
    mx = 0.0
    absv = []
    for v in args:
        if math.isnan(v):
            one_nan = True
            absv.append(0.0)
        else:
            a = abs(v)
            absv.append(a)
            if a > mx:
                mx = a
    if mx == math.inf:
        return math.inf
    if one_nan:
        return math.nan
    if mx == 0:
        return 0.0
    total = 0.0
    compensation = 0.0
    for a in absv:
        n = a / mx
        summand = n * n - compensation
        preliminary = total + summand
        compensation = (preliminary - total) - summand
        total = preliminary
    return math.sqrt(total) * mx
