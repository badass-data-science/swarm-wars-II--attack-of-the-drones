"""JavaScript number semantics the simulation relies on.

Python floats and JavaScript numbers are both IEEE 754 doubles, so + - * / and sqrt give
bit-identical results. The differences live in integer bit operations (JavaScript works on
32-bit integers), rounding (``Math.round`` rounds halves up, Python's ``round`` rounds them to
even) and ``toFixed``. The helpers here reproduce the JavaScript behaviour exactly.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

M32 = 0xFFFFFFFF


def u32(x: int | float) -> int:
    """Return ``x >>> 0``: ToUint32 (truncate toward zero, then wrap modulo 2**32; NaN and ±∞ give 0)."""
    if isinstance(x, float):
        if not math.isfinite(x):
            return 0
        x = math.trunc(x)
    return x & M32


def i32(x: int | float) -> int:
    """Return ``x | 0``: ToInt32 (as u32, then reinterpret as signed)."""
    v = u32(x)
    return v - 0x100000000 if v & 0x80000000 else v


def imul(a: int, b: int) -> int:
    """Return ``Math.imul(a, b) >>> 0``: the low 32 bits of the product, as an unsigned integer."""
    return ((a & M32) * (b & M32)) & M32


def js_round(x: float) -> float:
    """Return ``Math.round(x)``: nearest integer, halves rounded toward +∞ (Python's round() rounds them to even)."""
    if not math.isfinite(x):
        return x
    f = math.floor(x)
    return float(f + 1) if x - f >= 0.5 else float(f)


def to_fixed(x: float, digits: int) -> str:
    """Return ``x.toFixed(digits)``: decimal rounding of the exact double, halves away from zero."""
    if not math.isfinite(x):
        return 'NaN' if math.isnan(x) else ('Infinity' if x > 0 else '-Infinity')
    if x == 0:
        x = 0.0  # (-0).toFixed(2) is "0.00"; (-0.001).toFixed(2) stays "-0.00", as in JavaScript
    q = Decimal(x).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return format(q, 'f')


def js_str(x: float) -> str:
    """Return ``String(x)`` for numbers of everyday size: integers without ".0", others as the shortest repr."""
    if math.isfinite(x) and x == int(x) and abs(x) < 1e21:
        return str(int(x))
    return repr(x)
