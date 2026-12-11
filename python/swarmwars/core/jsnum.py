"""JavaScript number semantics the simulation relies on.

Python floats and JavaScript numbers are both IEEE 754 doubles, so + - * / and sqrt give
bit-identical results. The differences live in integer bit operations (JavaScript works on
32-bit integers), rounding (``Math.round`` rounds halves up, Python's ``round`` rounds them to
even) and ``toFixed``. The helpers here reproduce the JavaScript behaviour exactly.
"""

from __future__ import annotations

import dataclasses
import json as _json
import math
import re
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
    """Return ``Math.round(x)``: the nearest integer, halves rounded toward +∞.

    Python's round() rounds halves to even, so it cannot be used.
    """
    if not math.isfinite(x):
        return x
    f = math.floor(x)
    return float(f + 1) if x - f >= 0.5 else float(f)


def to_fixed(x: float, digits: int) -> str:
    """Return ``x.toFixed(digits)``: decimal rounding of the exact double, halves away from zero."""
    if not math.isfinite(x):
        return "NaN" if math.isnan(x) else ("Infinity" if x > 0 else "-Infinity")
    if x == 0:
        x = 0.0  # (-0).toFixed(2) is "0.00"; (-0.001).toFixed(2) stays "-0.00", as in JavaScript
    q = Decimal(x).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return format(q, "f")


def js_str(x: float) -> str:
    """Return ``String(x)`` for a number (ECMAScript Number::toString).

    The shortest round-trip digits, written without an exponent from 1e-7 to below 1e21 and as ``1.5e+21`` /
    ``1e-7`` outside that range.
    """
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        x = float(x) if abs(x) >= 2**53 else x
        if isinstance(x, int):
            return str(x)
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    mant, _, exp = repr(abs(x)).partition("e")  # shortest round-trip digits, as JavaScript uses
    whole, _, frac = mant.partition(".")
    frac = "" if frac == "0" else frac
    digits = (whole + frac).lstrip("0")
    n = (
        len(whole) + int(exp or 0) - (len(whole + frac) - len((whole + frac).lstrip("0")))
    )  # value = 0.digits × 10^n
    digits = digits.rstrip("0")
    k = len(digits)
    if k <= n <= 21:
        out = digits + "0" * (n - k)
    elif 0 < n <= 21:
        out = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        out = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        out = digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + ("+" if e > 0 else "-") + str(abs(e))
    return sign + out


def js_json(v: object) -> str:
    """Return ``JSON.stringify(v)`` (no indentation) for dicts, lists, strings, numbers, booleans and None.

    Numbers are written as ``String(x)``, NaN and ±∞ as ``null``; keys keep insertion order; a dataclass
    becomes an object with camelCase keys in field order.
    """
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, int | float):
        return js_str(v) if math.isfinite(v) else "null"
    if isinstance(v, str):
        return _json.dumps(v, ensure_ascii=False)
    if isinstance(v, dict):
        return (
            "{"
            + ",".join(_json.dumps(str(k), ensure_ascii=False) + ":" + js_json(x) for k, x in v.items())
            + "}"
        )
    if isinstance(v, list | tuple):
        return "[" + ",".join(js_json(x) for x in v) + "]"
    if dataclasses.is_dataclass(v) and not isinstance(
        v, type
    ):  # e.g. FlightParams: the JavaScript object's keys
        return js_json({_camel(f.name): getattr(v, f.name) for f in dataclasses.fields(v)})
    raise TypeError(f"not JSON-serializable: {type(v).__name__}")


def _camel(name: str) -> str:
    """Return the JavaScript spelling of a snake_case name (max_speed → maxSpeed)."""
    return re.sub(r"_([a-z])", lambda m: m.group(1).upper(), name)
