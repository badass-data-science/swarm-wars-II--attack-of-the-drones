#!/usr/bin/env python3
"""Compare rerun Swarm Lab batches with the saved originals statistically, condition by condition.

After a change that alters the random numbers or the math (docs/RESEARCH_NOTES.md, Numerics), a seed plays a
different battle, so a rerun batch cannot match its saved rows trial for trial. It should match them in
distribution. For every data file present in both directories (``scripts/reproduce.py run`` writes the
rerun under the saved file's name) and every cell in it (drones, order, comms, sweep value), this compares:

  rates     the win rate and the loss rate (Fisher's exact test)
  levels    time, leader damage and drones lost (Welch's t-test on the trial values)
  effects   each cell's effect against the file's first cell, paired by seed within each batch (the
            quantity the findings report): Welch's t-test on the two sets of paired differences

If nothing but the random numbers changed, the p-values are uniform: about 5 % fall below 0.05, a
Kolmogorov-Smirnov test against U(0, 1) does not reject, and Benjamini-Hochberg at 5 % flags (almost) none.

    scripts/compare_batches.py SAVED RERUN [SAVED RERUN …] [--json OUT.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

LEVELS = ("time", "leaderDamage", "dronesLost")
CELL = ("drones", "order", "comms", "sweep")


def cells(rows: list[dict[str, Any]]) -> dict[tuple[Any, ...], dict[int, dict[str, Any]]]:
    """Return the rows grouped by cell, each cell's rows keyed by seed (in the file's cell order)."""
    out: dict[tuple[Any, ...], dict[int, dict[str, Any]]] = {}
    for r in rows:
        out.setdefault(tuple(r.get(k) for k in CELL), {})[r["seed"]] = r
    return out


def welch(a: np.ndarray, b: np.ndarray) -> float | None:
    """Return Welch's two-sided p-value for samples a and b, or None if it is undefined (constant data)."""
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if a.size < 2 or b.size < 2 or (np.ptp(a) == 0 and np.ptp(b) == 0):
        return None
    return float(stats.ttest_ind(a, b, equal_var=False).pvalue)


def fisher(k1: int, n1: int, k2: int, n2: int) -> float | None:
    """Return Fisher's exact two-sided p-value for k1/n1 against k2/n2, or None if both are 0 or all."""
    if k1 + k2 in (0, n1 + n2):
        return None
    return float(stats.fisher_exact([[k1, n1 - k1], [k2, n2 - k2]]).pvalue)


def values(rows: dict[int, dict[str, Any]], key: str) -> np.ndarray:
    """Return field key of every row as a float array (missing as NaN)."""
    return np.array([np.nan if r.get(key) is None else float(r[key]) for r in rows.values()])


def field(r: dict[str, Any], key: str) -> float:
    """Return a row's value of key as a float: 1/0 for key 'win' (the outcome), NaN when missing."""
    if key == "win":
        return float(r["outcome"] == "win")
    return np.nan if r.get(key) is None else float(r[key])


def paired(rows: dict[int, dict[str, Any]], base: dict[int, dict[str, Any]], key: str) -> np.ndarray:
    """Return the differences cell − base of key, paired by seed over the seeds both have."""
    return np.array([field(rows[s], key) - field(base[s], key) for s in rows if s in base])


def compare_file(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return one test row per (cell, quantity) of a data file: p-value and the two estimates."""
    co, cn = cells(old), cells(new)
    out: list[dict[str, Any]] = []
    keys = [c for c in co if c in cn]
    base = keys[0] if keys else None
    for c in keys:
        o, n = co[c], cn[c]
        for outcome in ("win", "loss"):
            ko = sum(r["outcome"] == outcome for r in o.values())
            kn = sum(r["outcome"] == outcome for r in n.values())
            p = fisher(ko, len(o), kn, len(n))
            out.append(
                {"cell": c, "kind": "rate", "what": outcome, "p": p, "old": ko / len(o), "new": kn / len(n)}
            )
        for key in LEVELS:
            a, b = values(o, key), values(n, key)
            out.append(
                {
                    "cell": c,
                    "kind": "level",
                    "what": key,
                    "p": welch(a, b),
                    "old": float(np.nanmean(a)) if np.isfinite(a).any() else None,
                    "new": float(np.nanmean(b)) if np.isfinite(b).any() else None,
                }
            )
        if base is not None and c != base:
            for key in (*LEVELS, "win"):
                a, b = paired(o, co[base], key), paired(n, cn[base], key)
                out.append(
                    {
                        "cell": c,
                        "kind": "effect",
                        "what": key,
                        "p": welch(a, b),
                        "old": float(np.nanmean(a)) if np.isfinite(a).any() else None,
                        "new": float(np.nanmean(b)) if np.isfinite(b).any() else None,
                    }
                )
    return out


def bh(p: np.ndarray, q: float = 0.05) -> int:
    """Return how many of the p-values Benjamini-Hochberg flags at false discovery rate q."""
    s = np.sort(p)
    ok = s <= q * np.arange(1, s.size + 1) / s.size
    return int(np.nonzero(ok)[0].max() + 1) if ok.any() else 0


def main(argv: list[str] | None = None) -> int:
    """Compare each SAVED / RERUN directory pair and print the p-value summary per kind of test."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+", help="SAVED RERUN pairs of directories")
    ap.add_argument("--json", help="write every test row to this file")
    a = ap.parse_args(argv)
    if len(a.dirs) % 2:
        ap.error("give SAVED RERUN pairs")
    rows: list[dict[str, Any]] = []
    files = 0
    for saved, rerun in zip(a.dirs[::2], a.dirs[1::2]):
        for f in sorted(Path(rerun).rglob("*.json")):
            orig = Path(saved) / f.relative_to(rerun)
            if not orig.exists():
                continue
            old, new = json.loads(orig.read_text()), json.loads(f.read_text())
            if not (isinstance(old, list) and old and isinstance(old[0], dict) and "outcome" in old[0]):
                continue
            files += 1
            for r in compare_file(old, new):
                rows.append({"file": str(orig), **r, "cell": list(r["cell"])})
    print(f"{files} data files, {len(rows)} tests")
    by: dict[tuple[str, str], list[float]] = defaultdict(list)
    for r in rows:
        if r["p"] is not None:
            by[(r["kind"], r["what"])].append(r["p"])
    print(f"{'test':24s} {'n':>6s} {'p<0.05':>8s} {'KS p (uniform)':>15s} {'BH 5%':>6s}")
    for (kind, what), ps in sorted(by.items()):
        p = np.array(ps)
        print(
            f"{kind + ' ' + what:24s} {p.size:6d} {np.mean(p < 0.05):8.1%} "
            f"{stats.kstest(p, 'uniform').pvalue:15.3g} {bh(p):6d}"
        )
    allp = np.array([r["p"] for r in rows if r["p"] is not None])
    if allp.size:
        print(f"{'all':24s} {allp.size:6d} {np.mean(allp < 0.05):8.1%} {'':15s} {bh(allp):6d}")
    if a.json:
        Path(a.json).write_text(json.dumps(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
