"""Seeded random numbers for the simulation: NumPy's PCG64 generator.

All simulation randomness comes from here so runs reproduce from a seed. ``World.rng`` serves scenario
draws; ``World.stream(key)`` gives each agent or subsystem its own generator (common random numbers), seeded
by NumPy's ``SeedSequence`` from the world seed and the key, so one stream's draws never shift another's.

Until 2026-12-16 this was the browser's mulberry32 generator, ported bit for bit; the same seed now plays a
different (statistically equivalent) battle. docs/RESEARCH_NOTES.md (Numerics) records the switch.
"""

from __future__ import annotations

import numpy as np

from . import npmath
from .vec import Vec3

_BLOCK = 64  # doubles drawn from PCG64 at a time (the same sequence as one at a time, ~5× faster)


def stream_seed(initial_seed: int, key: str) -> np.random.SeedSequence:
    """Return the seed of the keyed stream ``key`` under world seed ``initial_seed``.

    NumPy's SeedSequence hashes the world seed with the key's UTF-8 bytes as its spawn key, so every
    (seed, key) pair has its own well-mixed, independent stream.
    """
    return np.random.SeedSequence(entropy=initial_seed, spawn_key=tuple(key.encode("utf-8")))


class Rng:
    """A seeded PCG64 generator: ``next()`` returns a double in [0, 1) with 53 random bits."""

    __slots__ = ("_buf", "_gen", "draws", "initial_seed")

    def __init__(self, seed: int | float | np.random.SeedSequence = 1) -> None:
        """Create a generator from seed: an integer (modulo 2**32) or a SeedSequence (a keyed stream)."""
        self.initial_seed = 0
        self.draws = 0
        self._buf: list[float] = []
        self._gen = np.random.Generator(np.random.PCG64(0))
        self.seed(seed)

    def seed(self, s: int | float | np.random.SeedSequence) -> None:
        """Restart the sequence from seed s."""
        if isinstance(s, np.random.SeedSequence):
            self.initial_seed = int(s.entropy) if isinstance(s.entropy, int) else 0
            bits = np.random.PCG64(s)
        else:
            self.initial_seed = int(s) & 0xFFFFFFFF
            bits = np.random.PCG64(self.initial_seed)
        self._gen = np.random.Generator(bits)
        self._buf = []
        self.draws = 0

    @property
    def state(self) -> int:
        """Return the number of draws taken so far (the generator's position, for replay hashes)."""
        return self.draws

    def next(self) -> float:
        """Return the next uniform draw in [0, 1)."""
        if not self._buf:
            # Reversed, so pop() takes them in the order drawn.
            self._buf = self._gen.random(_BLOCK).tolist()[::-1]
        self.draws += 1
        return self._buf.pop()

    def range(self, lo: float, hi: float) -> float:
        """Return a uniform draw in [lo, hi)."""
        return lo + (hi - lo) * self.next()

    def randint(self, lo: int, hi: int) -> int:
        """Return a uniform integer in [lo, hi], both ends included."""
        return npmath.floor(self.range(lo, hi + 1))

    def sign(self) -> int:
        """Return −1 or +1 with equal probability."""
        return -1 if self.next() < 0.5 else 1

    def unit_vector(self, out: Vec3) -> Vec3:
        """Write a uniform random unit vector into out and return it (Archimedes: z uniform on [−1, 1])."""
        z = self.range(-1, 1)
        a = self.range(0, npmath.PI * 2)
        r = npmath.sqrt(1 - z * z)
        return out.set(r * npmath.cos(a), r * npmath.sin(a), z)
