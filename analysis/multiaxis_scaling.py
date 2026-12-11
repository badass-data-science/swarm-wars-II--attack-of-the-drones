#!/usr/bin/env python3
"""Swarm-size scaling with several attack directions, single screen vs split (NumPy, SciPy).

  python3 analysis/multiaxis_scaling.py DIR [ONE_AXIS_DIR]

DIR holds b_K<directions>_<single|split>_d<drones>_b*.json from .smoke/grs/queue.sh: the FINDINGS §22
grid (wings of 0–24 drones × swarms of 8–48 locusts, 2 raiders, autoScreen, seeds 6001–6080) with 2 or 3
attack directions, under the single screen (splitRule 0) or the threat-aware split with new contact
(splitRule 3). ONE_AXIS_DIR (optional) holds §22's one-direction rows (b_d*.json) for comparison.
Design in docs/PREREGISTRATION.md (2026-11-29, study B); the analysis is descriptive.

J(10, c) = pilot damage + 10 * drones lost + c * drones fielded: c is a cost per drone taken into the
fight (purchase, maintenance, risk), in pilot-damage points.
"""

import json
import os
import sys
from collections import defaultdict

import numpy as np
from scipy import stats

from statkit import mean, mean_ci

DRONES = (0, 4, 8, 12, 16, 20, 24)
LOCUSTS = (8, 16, 24, 32, 40, 48)
COSTS = (0, 1, 2, 5)


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def load(d, prefix):
    """Rows of DIR/<prefix>*.json keyed {(drones, locusts): {seed: row}} (sweep = locusts)."""
    cells = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                cells[(r["drones"], r["sweep"])][r["seed"]] = r
    return cells


def configs(d, one_axis):
    """{name: cells} for every policy and direction count present; a split with 0 drones is the single screen."""
    out = {}
    if one_axis:
        out["1 direction, single"] = load(one_axis, "b_d")
    for K in (2, 3):
        single = load(d, f"b_K{K}_single_")
        out[f"{K} directions, single"] = single
        split = load(d, f"b_K{K}_split_")
        for key, rows in single.items():
            if key[0] == 0:
                split[key] = rows
        out[f"{K} directions, split"] = split
    return {k: v for k, v in out.items() if v}


def J(r, c=0.0):
    """J(10, c) = pilot damage + 10 * drones lost + c * drones fielded."""
    return r["leaderDamage"] + 10 * r["dronesLost"] + c * r["drones"]


def ci(x):
    """Mean with a 95% normal-approximation interval: (mean, low, high)."""
    return mean_ci(x, single="zero")


def table(name, cells, f, fmt):
    """Print a drones × locusts table of f(rows of a cell)."""
    print(f"\n   {name}")
    print("      drones \\ locusts" + "".join(f"{n:>8}" for n in LOCUSTS))
    for dr in DRONES:
        print(
            f"      {dr:>17}"
            + "".join(
                f"{fmt(f(list(cells[(dr, n)].values()))):>8}" if cells.get((dr, n)) else f"{'—':>8}"
                for n in LOCUSTS
            )
        )


def threshold(cells):
    """{locusts: wing size at a 50% win rate (linear interpolation), or None} and the power-law exponent."""
    thr = {}
    for n in LOCUSTS:
        xs = [dr for dr in DRONES if cells.get((dr, n))]
        ws = [mean([r["outcome"] == "win" for r in cells[(dr, n)].values()]) for dr in xs]
        thr[n] = None
        for (x0, w0), (x1, w1) in zip(zip(xs, ws), zip(xs[1:], ws[1:])):
            if w0 < 0.5 <= w1:
                thr[n] = x0 + (0.5 - w0) * (x1 - x0) / (w1 - w0)
                break
    pts = [(n, t) for n, t in thr.items() if t]
    b = None
    if len(pts) >= 3:
        b = stats.linregress(np.log([n for n, _ in pts]), np.log([t for _, t in pts])).slope
    return thr, b


def main(d, one_axis=None):
    """Print the maps, thresholds, split − single differences and the cost-of-fielding optimum."""
    C = configs(d, one_axis)
    for name, cells in C.items():
        n = len(next(iter(cells.values())))
        print(f"\n== {name} ({n} seeds per cell)")
        table(
            "pilot lost", cells, lambda rs: mean([r["outcome"] == "loss" for r in rs]), lambda v: f"{v:.0%}"
        )
        table("pilot damage", cells, lambda rs: mean([r["leaderDamage"] for r in rs]), lambda v: f"{v:.0f}")
        table("drones lost", cells, lambda rs: mean([r["dronesLost"] for r in rs]), lambda v: f"{v:.1f}")
        thr, b = threshold(cells)
        print(
            "   50% win threshold (drones): "
            + "  ".join(f"{n}: {t:.1f}" if t else f"{n}: never" for n, t in thr.items())
            + (f";  N50 ∝ M^{b:.2f}" if b is not None else "")
        )

    print(
        "\n== Split − single screen, same directions and seeds: ΔJ(10) [95% CI] per cell (negative = split better)"
    )
    for K in (2, 3):
        a, s = C.get(f"{K} directions, split"), C.get(f"{K} directions, single")
        if not a or not s:
            continue
        print(f"   {K} directions")
        print("      drones \\ locusts" + "".join(f"{n:>20}" for n in LOCUSTS))
        for dr in DRONES[1:]:
            row = []
            for n in LOCUSTS:
                A, S = a.get((dr, n), {}), s.get((dr, n), {})
                xs = [x for x in A if x in S]
                if len(xs) < 2:
                    row.append("—")
                    continue
                m, lo, hi = ci([J(A[x]) - J(S[x]) for x in xs])
                row.append(f"{m:+6.1f} [{lo:+5.0f},{hi:+4.0f}]")
            print(f"      {dr:>17}" + "".join(f"{v:>20}" for v in row))

    print("\n== Best wing size per swarm with a cost c per drone fielded (lowest mean J(10, c))")
    for name, cells in C.items():
        for c in COSTS:
            best = []
            for n in LOCUSTS:
                opts = [
                    (mean([J(r, c) for r in cells[(dr, n)].values()]), dr)
                    for dr in DRONES
                    if cells.get((dr, n))
                ]
                best.append(f"{n}: {min(opts)[1]:>2} ({min(opts)[0]:.0f})" if opts else f"{n}: —")
            print(f"   {name:<22} c = {c}:  " + "  ".join(best))


if __name__ == "__main__":
    if len(sys.argv) in (2, 3):
        main(*sys.argv[1:])
    else:
        print(__doc__)
