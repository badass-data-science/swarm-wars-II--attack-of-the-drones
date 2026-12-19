"""Scalar math for the simulation, computed with NumPy.

The simulation works on single numbers and 3-vectors, so it calls these one value at a time. Each function
applies NumPy's ufunc to a Python float and returns a Python float (or int, or bool): NumPy's float64 scalar
is several times slower than float in ordinary arithmetic, and plain floats keep JSON output unchanged.

Out-of-domain arguments give IEEE results without NumPy's RuntimeWarning, as JavaScript's Math did and as
the simulation relies on: ``log(0)`` is −inf, ``log`` of a negative number and ``acos`` / ``asin`` outside
[−1, 1] are NaN, and ``exp`` overflows to +inf. ``floor``, ``ceil`` and ``trunc`` return ints, for indexing.
``count`` and ``int_sum`` reduce a list (of truth values, of integers) to a Python int, ``total`` and ``mean``
a list of floats to a Python float.

Until 2026-12-16 this was ``jsmath``, which reproduced the browser's Math bit for bit (correctly rounded
through gmpy2, and LLVM's atan2 and V8's hypot operation for operation). NumPy's functions agree with those to
within an ulp or so; docs/RESEARCH_NOTES.md (Numerics) records the switch and its check.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

PI = float(np.pi)
INF = float(np.inf)
NAN = float(np.nan)
EXP_MAX = 709.782712893384  # largest x with a finite exp(x): log(DBL_MAX)

_sin, _cos, _tan, _atan = np.sin, np.cos, np.tan, np.arctan
_asin, _acos, _atan2 = np.arcsin, np.arccos, np.arctan2
_exp, _log, _sqrt, _hypot = np.exp, np.log, np.sqrt, np.hypot
_floor, _ceil, _trunc, _copysign = np.floor, np.ceil, np.trunc, np.copysign
_isnan, _isfinite, _degrees, _radians = np.isnan, np.isfinite, np.degrees, np.radians
_count_nonzero, _sum, _asarray = np.count_nonzero, np.sum, np.asarray


def sin(x: float) -> float:
    """Return the sine of x radians."""
    return float(_sin(x))


def cos(x: float) -> float:
    """Return the cosine of x radians."""
    return float(_cos(x))


def tan(x: float) -> float:
    """Return the tangent of x radians."""
    return float(_tan(x))


def asin(x: float) -> float:
    """Return arcsin(x) in [−π/2, π/2]; NaN outside [−1, 1]."""
    return float(_asin(x)) if -1.0 <= x <= 1.0 else NAN


def acos(x: float) -> float:
    """Return arccos(x) in [0, π]; NaN outside [−1, 1]."""
    return float(_acos(x)) if -1.0 <= x <= 1.0 else NAN


def atan(x: float) -> float:
    """Return arctan(x) in [−π/2, π/2]."""
    return float(_atan(x))


def atan2(y: float, x: float) -> float:
    """Return the angle of the point (x, y) in [−π, π]."""
    return float(_atan2(y, x))


def exp(x: float) -> float:
    """Return e**x; +inf on overflow."""
    return float(_exp(x)) if x <= EXP_MAX else INF


def log(x: float) -> float:
    """Return the natural logarithm of x; −inf at 0 and NaN below."""
    if x > 0.0:
        return float(_log(x))
    return -INF if x == 0.0 else NAN


def sqrt(x: float) -> float:
    """Return the square root of x; NaN below 0."""
    return float(_sqrt(x)) if x >= 0.0 else NAN


def hypot(*args: float) -> float:
    """Return the Euclidean norm of the arguments (0 for none), as √(Σ x²) without overflow."""
    if len(args) == 2:
        return float(_hypot(args[0], args[1]))
    if not args:
        return 0.0
    return float(np.linalg.norm(args))


def floor(x: float) -> int:
    """Return the largest integer not above x."""
    return int(_floor(x))


def ceil(x: float) -> int:
    """Return the smallest integer not below x."""
    return int(_ceil(x))


def trunc(x: float) -> int:
    """Return x rounded toward zero."""
    return int(_trunc(x))


def copysign(x: float, y: float) -> float:
    """Return |x| with the sign of y."""
    return float(_copysign(x, y))


def isnan(x: float) -> bool:
    """Return whether x is NaN."""
    return bool(_isnan(x))


def isfinite(x: float) -> bool:
    """Return whether x is neither infinite nor NaN."""
    return bool(_isfinite(x))


def degrees(x: float) -> float:
    """Return x radians in degrees."""
    return float(_degrees(x))


def radians(x: float) -> float:
    """Return x degrees in radians."""
    return float(_radians(x))


def isinf(x: float) -> bool:
    """Return whether x is +inf or −inf."""
    return bool(np.isinf(x))


def count(x: Sequence[object]) -> int:
    """Return how many values of x are true (np.count_nonzero), as an int."""
    return int(_count_nonzero(_asarray(x, dtype=bool)))


def total(x: Sequence[float]) -> float:
    """Return the sum of the floats x (np.sum, NumPy's pairwise summation), as a float; 0.0 for no values."""
    return float(_sum(_asarray(x, dtype=np.float64)))


def mean(x: Sequence[float]) -> float:
    """Return the mean of the floats x (np.mean), as a float; NaN for no values."""
    return float(np.mean(_asarray(x, dtype=np.float64))) if len(x) else NAN


def int_sum(x: Sequence[int]) -> int:
    """Return the sum of the integers x (np.sum in int64), as an int; 0 for no values."""
    return int(_sum(_asarray(x, dtype=np.int64)))
