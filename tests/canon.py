"""Tolerant comparison of results with the golden outputs (tests/golden/, scripts/rebaseline.py).

The simulation's math is NumPy's. The tests run it without its AVX-512 code (tests/__init__.py), so every x86
machine computes alike; NumPy or libm versions may still differ in the last bit, so numbers are compared to a
relative tolerance, not for identity. Everything else (strings, booleans, structure) must be equal. State-hash
fields are skipped: a hash of positions rounded to 6 decimals changes with any last-digit difference, and
replays verify their own hash on the machine that runs them.
"""

from __future__ import annotations

import json
import re
from typing import Any

import numpy as np

RTOL_FN = 1e-12  # a single function evaluation: a few ulps
RTOL_RUN = 1e-6  # a fight over many ticks: ulp differences grow but stay small (docs/RESEARCH_NOTES.md)
ATOL = 1e-9  # absolute floor, for values that should be 0
HASH_KEYS = frozenset({"endHash", "hash", "stateHash"})


def _num(x: Any) -> bool:
    """Return whether x is a JSON number (not a bool)."""
    return isinstance(x, int | float) and not isinstance(x, bool)


def close(a: float, b: float, rtol: float, atol: float = ATOL) -> bool:
    """Return whether two numbers agree to rtol (relative) or atol (absolute); NaN matches NaN, ±∞ itself."""
    if a == b:
        return True
    fa, fb = float(a), float(b)
    if np.isnan(fa) or np.isnan(fb):
        return bool(np.isnan(fa) and np.isnan(fb))
    if np.isinf(fa) or np.isinf(fb):
        return False
    return abs(fa - fb) <= max(atol, rtol * max(abs(fa), abs(fb)))


def first_difference(a: Any, b: Any, rtol: float = RTOL_RUN, path: str = "") -> str | None:
    """Return where expected a and result b first differ beyond the tolerance, or None if they agree.

    JSON text is parsed first, so outputs stored as text compare by value.
    """
    if isinstance(a, str) and isinstance(b, str) and a[:1] in "[{" and b[:1] in "[{":
        try:
            a, b = json.loads(a), json.loads(b)
        except ValueError:
            pass
    if _num(a) and _num(b):
        return None if close(a, b, rtol) else f"{path or '.'}: {b!r} != expected {a!r}"
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return f"{path or '.'}: keys {sorted(b.keys() ^ a.keys())} differ"
        for k in a:
            if k in HASH_KEYS:
                continue
            d = first_difference(a[k], b[k], rtol, f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{path or '.'}: length {len(b)} != expected {len(a)}"
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            d = first_difference(x, y, rtol, f"{path}[{i}]")
            if d:
                return d
        return None
    return None if a == b else f"{path or '.'}: {b!r} != expected {a!r}"


_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def text_difference(a: str, b: str, rtol: float = RTOL_RUN) -> str | None:
    """Return where printed text b first differs from expected a, or None.

    The words must be equal; each printed number must agree to rtol or to one unit in its last printed digit
    (a value near a rounding boundary may print one digit differently on another machine).
    """
    pa, pb = _NUMBER.split(a), _NUMBER.split(b)
    na, nb = _NUMBER.findall(a), _NUMBER.findall(b)
    if pa != pb or len(na) != len(nb):
        for i, (la, lb) in enumerate(zip(a.splitlines(), b.splitlines(), strict=False)):
            if _NUMBER.split(la) != _NUMBER.split(lb):
                return f"line {i + 1}: {lb!r} != expected {la!r}"
        return f"line count {len(b.splitlines())} != expected {len(a.splitlines())}"
    for x, y in zip(na, nb, strict=True):
        frac = x.split("e")[0].split("E")[0].partition(".")[2]
        unit = 10.0 ** -len(frac) if "e" not in x.lower() else 0.0
        if not (close(float(x), float(y), rtol) or abs(float(x) - float(y)) <= unit * 1.0000001):
            return f"number {y} != expected {x}"
    return None
