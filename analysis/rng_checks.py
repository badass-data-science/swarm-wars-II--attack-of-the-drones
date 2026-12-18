#!/usr/bin/env python3
"""Seed-quality checks of the simulation's random numbers over consecutive seeds (NumPy, SciPy).

Usage: scripts/analyze.sh rng_checks [N_SEEDS [FIRST_SEED]]      (default 20000 seeds from 1)

A lab batch runs consecutive seeds, and common random numbers rely on every agent's keyed stream being
independent of the others. These checks look for structure that would break either, in the world generator
(``Rng(seed)``) and in every keyed stream family the simulation uses (``World.stream(key)``: comms, tracks,
sensor, the simulated operators, the lab's AI leader, raiders ``raider:<wave>:<i>`` and drones
``drone:D<i>``), on the first 64 draws of each:

  1 uniformity        χ² of the draws in 20 equal bins, per block of 1,000 consecutive seeds: mean χ²/df
                      (≈ 1 expected) and a Kolmogorov-Smirnov test of the block p-values against U(0, 1)
  2 neighbouring      Pearson r between draw j of seed s and draw j of seed s + 1 (j = 0..7): seeds next to
    seeds             each other must not give related battles
  3 between streams   Pearson r between the first draws of every pair of streams under the same seed: one
                      agent's luck must not predict another's (common random numbers)
  4 within a stream   lag-1 autocorrelation of each stream's 64 draws, pooled over seeds

Each family of correlation tests is summarised by its largest |r|, the share of p-values below 0.05 and the
number Benjamini-Hochberg flags at a 5 % false discovery rate. Under independence |r| has standard error
1/√N (0.007 at 20,000 seeds). The draws come from the same NumPy generators as ``core/rng.py``, which the
script checks first. The browser's mulberry32 generator passed the same kind of checks (FINDINGS §18);
these repeat them for NumPy's PCG64 (docs/RESEARCH_NOTES.md, Numerics).
"""

from __future__ import annotations

import os
import sys

import numpy as np
from scipy import stats

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from swarmwars.core.rng import Rng, stream_seed  # noqa: E402

DRAWS = 64
BLOCK = 1000
BINS = 20
KEYS = [
    "comms",
    "tracks",
    "sensor",
    "overrideOperator",
    "switcher",
    "operator",
    "leader",
    *[f"raider:1:{i}" for i in range(4)],
    *[f"drone:D{i}" for i in range(1, 9)],
]


def draws(seed: int, key: str | None) -> np.ndarray:
    """Return the first DRAWS draws of the world generator (key None) or keyed stream under seed."""
    bits = np.random.PCG64(seed & 0xFFFFFFFF if key is None else stream_seed(seed, key))
    return np.random.Generator(bits).random(DRAWS)


def faithful(seeds: list[int]) -> None:
    """Check that draws() gives exactly what core/rng.py's Rng returns; stop the script if not."""
    for s in seeds:
        for key in (None, *KEYS):
            r = Rng(s if key is None else stream_seed(s, key))
            if [r.next() for _ in range(DRAWS)] != draws(s, key).tolist():
                sys.exit(f"draws() differs from core/rng.py for seed {s}, key {key}")


def table(n: int, first: int) -> np.ndarray:
    """Return every stream's draws as an array [stream, seed, draw] (stream 0 is the world generator)."""
    out = np.empty((len(KEYS) + 1, n, DRAWS))
    for i, s in enumerate(range(first, first + n)):
        out[0, i] = draws(s, None)
        for k, key in enumerate(KEYS, 1):
            out[k, i] = draws(s, key)
    return out


def corr_p(r: np.ndarray, n: int) -> np.ndarray:
    """Return the two-sided p-values of Pearson correlations r from n pairs (t test on n − 2 df)."""
    t = r * np.sqrt((n - 2) / np.maximum(1 - r * r, 1e-300))
    return 2 * stats.t.sf(np.abs(t), n - 2)


def bh(p: np.ndarray, q: float = 0.05) -> int:
    """Return how many of the p-values Benjamini-Hochberg flags at false discovery rate q."""
    s = np.sort(p)
    ok = s <= q * np.arange(1, s.size + 1) / s.size
    return int(np.nonzero(ok)[0].max() + 1) if ok.any() else 0


def summary(name: str, r: np.ndarray, p: np.ndarray) -> None:
    """Print one family of correlation tests: count, largest |r|, share p < 0.05, BH flags, KS p."""
    print(
        f"  {name:34s} {r.size:6d} tests  max |r| {np.max(np.abs(r)):.4f}  p<0.05 {np.mean(p < 0.05):5.1%}"
        f"  BH {bh(p):3d}  KS {stats.kstest(p, 'uniform').pvalue:.3f}"
    )


def uniformity(t: np.ndarray) -> None:
    """Print section 1: χ² uniformity per block of consecutive seeds, per stream."""
    n = t.shape[1] // BLOCK * BLOCK
    blocks = t[:, :n].reshape(t.shape[0], -1, BLOCK * DRAWS)
    counts = np.stack(
        [
            np.apply_along_axis(lambda x: np.bincount(x, minlength=BINS), -1, b)
            for b in (np.minimum((blocks * BINS).astype(int), BINS - 1),)
        ]
    )[0]
    expected = BLOCK * DRAWS / BINS
    chi2 = ((counts - expected) ** 2 / expected).sum(-1)
    p = stats.chi2.sf(chi2, BINS - 1)
    print(f"1. Uniformity: χ² in {BINS} bins per block of {BLOCK} seeds × {DRAWS} draws")
    print(
        f"  {chi2.size} blocks: mean χ²/df {np.mean(chi2) / (BINS - 1):.3f}  p<0.05 {np.mean(p < 0.05):5.1%}"
        f"  BH {bh(p.ravel())}  KS {stats.kstest(p.ravel(), 'uniform').pvalue:.3f}"
    )
    worst = np.argmax(np.abs(chi2.mean(1) / (BINS - 1) - 1))
    print(
        f"  stream furthest from 1: {(['world', *KEYS])[worst]}"
        f" (mean χ²/df {chi2[worst].mean() / (BINS - 1):.3f})"
    )


def neighbours(t: np.ndarray) -> None:
    """Print section 2: correlation between the same draw of consecutive seeds, per stream and draw."""
    a, b = t[:, :-1, :8], t[:, 1:, :8]
    r = np.array([[np.corrcoef(a[k, :, j], b[k, :, j])[0, 1] for j in range(8)] for k in range(t.shape[0])])
    print("2. Neighbouring seeds: r(draw j of seed s, draw j of seed s + 1), j = 0..7")
    summary("every stream × draw", r.ravel(), corr_p(r.ravel(), a.shape[1]))


def between(t: np.ndarray) -> None:
    """Print section 3: correlation between the first draws of every pair of streams under one seed."""
    r = np.corrcoef(t[:, :, 0])
    iu = np.triu_indices(t.shape[0], 1)
    print("3. Between streams of one seed: r(first draw of stream a, first draw of stream b)")
    summary("every pair of streams", r[iu], corr_p(r[iu], t.shape[1]))
    r4 = np.array([np.corrcoef(t[:, :, j])[iu] for j in range(1, 4)]).ravel()
    summary("pairs, draws 2-4", r4, corr_p(r4, t.shape[1]))


def within(t: np.ndarray) -> None:
    """Print section 4: lag-1 autocorrelation within each stream, pooled over seeds."""
    x, y = t[:, :, :-1].reshape(t.shape[0], -1), t[:, :, 1:].reshape(t.shape[0], -1)
    r = np.array([np.corrcoef(x[k], y[k])[0, 1] for k in range(t.shape[0])])
    print("4. Within a stream: lag-1 autocorrelation of the 64 draws, pooled over seeds")
    summary("every stream", r, corr_p(r, x.shape[1]))


def main(n: int = 20000, first: int = 1) -> None:
    """Run the four checks on n consecutive seeds from first and print them."""
    faithful([first, first + 1, first + n - 1])
    print(
        f"Seeds {first}–{first + n - 1}: world generator and {len(KEYS)} keyed streams, first {DRAWS} draws"
    )
    print(f"(standard error of r under independence: {1 / np.sqrt(n):.4f})\n")
    t = table(n, first)
    uniformity(t)
    neighbours(t)
    between(t)
    within(t)


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:3]))
