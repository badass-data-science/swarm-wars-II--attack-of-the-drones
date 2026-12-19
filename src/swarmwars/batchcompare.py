"""Statistical comparison of two runs of the same Swarm Lab batch, condition by condition (NumPy, SciPy).

A batch rerun under different numerics (another random number generator, other math; docs/RESEARCH_NOTES.md,
Numerics) cannot match its saved rows trial for trial, because a seed plays a different battle. It should
match them in distribution. For every cell of a trials file (drones, order, comms, sweep value) this compares
the saved rows with the rerun's:

  rate     the win rate and the loss rate (Fisher's exact test)
  level    mean time, leader damage and drones lost (Welch's t-test on the trial values)
  effect   each cell's effect against the file's first cell, paired by seed within each run (the quantity the
           findings report): Welch's t-test on the two sets of paired differences, for time, leader damage,
           drones lost and wins

If nothing but the random numbers changed, the p-values are uniform: about 5 % fall below 0.05 (fewer for the
discrete rate and win tests, which are conservative) and Benjamini-Hochberg at a 5 % false discovery rate
flags none. Used by ``scripts/compare_batches.py`` and ``scripts/reproduce.py run``.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np
from scipy import stats

LEVELS = ("time", "leaderDamage", "dronesLost")
CELL = ("drones", "order", "comms", "sweep")

Rows = list[dict[str, Any]]
BySeed = dict[Any, dict[str, Any]]


def is_trials(data: Any) -> bool:
    """Return whether data is a Swarm Lab trials file: a non-empty list of rows with an outcome."""
    return isinstance(data, list) and bool(data) and isinstance(data[0], dict) and "outcome" in data[0]


def cells(rows: Rows) -> dict[tuple[Any, ...], BySeed]:
    """Return the rows grouped by cell (in the file's order), each cell's rows keyed by seed."""
    out: dict[tuple[Any, ...], BySeed] = {}
    for r in rows:
        out.setdefault(tuple(r.get(k) for k in CELL), {})[r["seed"]] = r
    return out


def field(r: dict[str, Any], key: str) -> float:
    """Return a row's value of key as a float: 1/0 for key 'win' (the outcome), NaN when missing."""
    if key == "win":
        return float(r["outcome"] == "win")
    return np.nan if r.get(key) is None else float(r[key])


def paired(rows: BySeed, base: BySeed, key: str) -> np.ndarray:
    """Return the differences cell − base of key, paired by seed over the seeds both have."""
    return np.array([field(rows[s], key) - field(base[s], key) for s in rows if s in base])


def welch(a: np.ndarray, b: np.ndarray) -> float | None:
    """Return Welch's two-sided p-value for samples a and b, or None if undefined (too few, or constant)."""
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if a.size < 2 or b.size < 2 or (np.ptp(a) == 0 and np.ptp(b) == 0):
        return None
    return float(stats.ttest_ind(a, b, equal_var=False).pvalue)


def fisher(k1: int, n1: int, k2: int, n2: int) -> float | None:
    """Return Fisher's exact two-sided p-value for k1/n1 against k2/n2, or None if both are 0 or all."""
    if k1 + k2 in (0, n1 + n2):
        return None
    return float(stats.fisher_exact([[k1, n1 - k1], [k2, n2 - k2]]).pvalue)


def _mean(a: np.ndarray) -> float | None:
    """Return the mean of the finite values of a, or None if it has none."""
    a = a[np.isfinite(a)]
    return float(np.mean(a)) if a.size else None


def compare_rows(old: Rows, new: Rows) -> list[dict[str, Any]]:
    """Return one test per (cell, quantity) of a trials file: cell, kind, what, p, old and new estimates.

    The p-value is None where the test is undefined (a rate of 0 or 1 in both runs, constant values).
    """
    co, cn = cells(old), cells(new)
    keys = [c for c in co if c in cn]
    out: list[dict[str, Any]] = []
    for c in keys:
        o, n = co[c], cn[c]
        for outcome in ("win", "loss"):
            ko = int(np.count_nonzero([r["outcome"] == outcome for r in o.values()]))
            kn = int(np.count_nonzero([r["outcome"] == outcome for r in n.values()]))
            p = fisher(ko, len(o), kn, len(n))
            out.append(
                {"cell": c, "kind": "rate", "what": outcome, "p": p, "old": ko / len(o), "new": kn / len(n)}
            )
        for key in LEVELS:
            a = np.array([field(r, key) for r in o.values()])
            b = np.array([field(r, key) for r in n.values()])
            out.append(
                {"cell": c, "kind": "level", "what": key, "p": welch(a, b), "old": _mean(a), "new": _mean(b)}
            )
        if c != keys[0]:
            for key in (*LEVELS, "win"):
                a, b = paired(o, co[keys[0]], key), paired(n, cn[keys[0]], key)
                out.append(
                    {
                        "cell": c,
                        "kind": "effect",
                        "what": key,
                        "p": welch(a, b),
                        "old": _mean(a),
                        "new": _mean(b),
                    }
                )
    return out


def bh(p: np.ndarray, q: float = 0.05) -> int:
    """Return how many of the p-values Benjamini-Hochberg flags at false discovery rate q."""
    if not p.size:
        return 0
    s = np.sort(p)
    ok = s <= q * np.arange(1, s.size + 1) / s.size
    return int(np.nonzero(ok)[0].max() + 1) if ok.any() else 0


def summary(tests: list[dict[str, Any]]) -> list[tuple[str, int, float, float, int]]:
    """Return per kind of test, then for all: (name, tests, share p < 0.05, KS p vs U(0, 1), BH flags).

    Undefined tests (p None) are left out. The KS p-value is NaN for the "all" row.
    """
    by: dict[str, list[float]] = defaultdict(list)
    for t in tests:
        if t["p"] is not None:
            by[f"{t['kind']} {t['what']}"].append(t["p"])
    out = []
    for name, ps in sorted(by.items()):
        p = np.array(ps)
        out.append((name, p.size, float(np.mean(p < 0.05)), float(stats.kstest(p, "uniform").pvalue), bh(p)))
    allp = np.array([t["p"] for t in tests if t["p"] is not None])
    if allp.size:
        out.append(("all", allp.size, float(np.mean(allp < 0.05)), np.nan, bh(allp)))
    return out


def format_summary(tests: list[dict[str, Any]]) -> str:
    """Return the summary table as text, one line per kind of test and a last line for all of them."""
    lines = [f"{'test':24s} {'n':>6s} {'p<0.05':>8s} {'KS p (uniform)':>15s} {'BH 5%':>6s}"]
    for name, n, share, ks, flags in summary(tests):
        kstext = "" if np.isnan(ks) else f"{ks:.3g}"
        lines.append(f"{name:24s} {n:6d} {share:8.1%} {kstext:>15s} {flags:6d}")
    return "\n".join(lines)
