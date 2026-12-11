"""Seeded PRNG (mulberry32), port of src/core/rng.js.

All simulation randomness comes from here so runs reproduce from a seed. The integer steps
copy JavaScript's 32-bit semantics, so a Python ``Rng(seed)`` yields exactly the same doubles
as the JavaScript one. ``keyed_seed`` is the FNV-1a hash behind ``World.stream(key)``.
"""

from __future__ import annotations

import math

from . import jsmath
from .jsnum import imul, u32
from .vec import Vec3


class Rng:
    """mulberry32 generator: ``next()`` returns a double in [0, 1) with 32 random bits."""

    __slots__ = ("initial_seed", "state")

    def __init__(self, seed: int | float = 1) -> None:
        """Create a generator seeded with seed (see ``seed``)."""
        self.initial_seed = 0
        self.state = 0
        self.seed(seed)

    def seed(self, s: int | float) -> None:
        """Restart the sequence from seed s (taken modulo 2**32, as ``s >>> 0``)."""
        self.initial_seed = u32(s)
        self.state = u32(s)

    def next(self) -> float:
        """Return the next uniform draw in [0, 1)."""
        self.state = (self.state + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.state
        t = imul(t ^ (t >> 15), t | 1)
        t ^= (t + imul(t ^ (t >> 7), t | 61)) & 0xFFFFFFFF
        return (t ^ (t >> 14)) / 4294967296

    def range(self, lo: float, hi: float) -> float:
        """Return a uniform draw in [lo, hi)."""
        return lo + (hi - lo) * self.next()

    def randint(self, lo: int, hi: int) -> int:
        """Return a uniform integer in [lo, hi], both ends included (JavaScript ``rng.int``)."""
        return math.floor(self.range(lo, hi + 1))

    def sign(self) -> int:
        """Return −1 or +1 with equal probability."""
        return -1 if self.next() < 0.5 else 1

    def unit_vector(self, out: Vec3) -> Vec3:
        """Write a uniform random unit vector into out and return it."""
        z = self.range(-1, 1)
        a = self.range(0, math.pi * 2)
        r = math.sqrt(1 - z * z)
        return out.set(r * jsmath.cos(a), r * jsmath.sin(a), z)


def keyed_seed(initial_seed: int, key: str) -> int:
    """Return the seed of the keyed stream ``key`` under world seed ``initial_seed``.

    The hash is FNV-1a over the key's UTF-16 code units, as in the JavaScript.
    """
    h = (0x811C9DC5 ^ initial_seed) & 0xFFFFFFFF
    units = key.encode("utf-16-le")
    for i in range(0, len(units), 2):
        h ^= units[i] | (units[i + 1] << 8)
        h = imul(h, 0x01000193)
    return h
