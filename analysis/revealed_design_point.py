#!/usr/bin/env python3
"""A new design point for the revealed drone-value study, between λ = 12.75 and 20.75 (NumPy, SciPy).

Usage: python3 analysis/revealed_design_point.py {candidates|choose|replicate} DIR

  candidates   expected outcomes and break-evens of each candidate
  choose       print "name drones locusts set" of the chosen one (or "none")
  replicate    break-even of the chosen attack on fresh seeds, bootstrap CI

Candidates whose files are not in DIR are skipped, so the same script serves later batches (E9: .smoke/s4).

DIR holds the Swarm Lab rows from .smoke/mrs/queue.sh: dp_<name>_b{1000,2000}.json (the design's seeds
1001–1040 and 2001–2040) and rep_<name>_b*.json (seeds 18001–18160); sweep = splitRule (4 urgency,
3 threat-aware, 0 single). Pre-registered in docs/PREREGISTRATION.md (2026-11-29, S3a): choose the
candidate whose break-even into the single screen lies in [13, 20.75], closest to 16.75. E8 and E are
controls that must reproduce analysis/revealed_design.json.
"""

import os
import random
import sys
from collections.abc import Callable, Iterable

import numpy as np
from labdata import BySeed, load_by_sweep, read_json
from numpy.typing import ArrayLike, NDArray

from statkit import mean

Expected = dict[str, list[float]]
"""Expected outcomes per policy: {policy: [mean pilot damage, mean drones lost]}."""

POLICY = {4: "urgency", 3: "threat", 0: "single"}
"""splitRule sweep value → the screen policy's short name."""
# name: (drones, locusts, Swarm Lab `set` string, condition fields for the design)
CANDIDATES: dict[str, tuple[int, int, str, dict[str, float]]] = {
    "E9": (9, 48, "swarmAxes:3,swarmMainShare:0.5", {"axes": 3, "locusts": 48, "mainShare": 0.5}),
    "E10": (10, 48, "swarmAxes:3,swarmMainShare:0.5", {"axes": 3, "locusts": 48, "mainShare": 0.5}),
    "E40": (12, 40, "swarmAxes:3,swarmMainShare:0.5", {"axes": 3, "locusts": 40, "mainShare": 0.5}),
    "A10": (10, 48, "swarmAxes:3", {"axes": 3, "locusts": 48}),
}
CONTROLS = ("E8", "E")
"""Attacks of the existing design, re-run to check that this directory reproduces revealed_design.json."""
WINDOW, TARGET = (13.0, 20.75), 16.75
"""Pre-registered selection: break-even into the single screen within WINDOW, closest to TARGET."""
LAM = np.arange(401) / 4  # λ grid 0–100
POLICIES = ("urgency", "threat", "single")
"""Policies in tie-break order: at equal J the earlier one is optimal."""


def load(d: str, prefix: str) -> dict[str, BySeed]:
    """Return the rows of DIR/<prefix>*.json as {policy name: {seed: row}}."""
    return {POLICY[k]: v for k, v in load_by_sweep(d, prefix).items()}


def expected(cells: dict[str, BySeed], seeds: Iterable[int] | None = None) -> Expected:
    """Return {policy: [mean pilot damage, mean drones lost]} over the given seeds (default: all)."""
    out = {}
    for k in POLICIES:
        rows = [cells[k][x] for x in (seeds or cells[k])]
        out[k] = [mean([r["leaderDamage"] for r in rows]), mean([r["dronesLost"] for r in rows])]
    return out


def rounded(exp: Expected) -> Expected:
    """Return expected values rounded as in the design file: damage to whole points, drones lost to 0.1."""
    return {k: [round(v[0]), round(v[1], 1)] for k, v in exp.items()}


def best_policy(D: ArrayLike, L: ArrayLike) -> NDArray[np.intp]:
    """Return the index of the J-optimal policy at each λ of the grid.

    D and L are expected damage and drones lost, arrays whose last axis is the policy (in the order of exp);
    any leading axes (bootstrap resamples) are kept, and λ is inserted before the policy axis, so the result
    has shape (..., len(LAM)). J = D + λ·L; argmin gives ties to the first policy, as min() did.
    """
    D, L = np.asarray(D, dtype=float), np.asarray(L, dtype=float)
    return (D[..., None, :] + LAM[:, None] * L[..., None, :]).argmin(axis=-1)


def segments(exp: Expected) -> list[tuple[float, str]]:
    """Return [(λ from, best policy)] for λ on the grid 0–100: where the J-optimal policy changes."""
    names = list(exp)
    b = best_policy([exp[p][0] for p in names], [exp[p][1] for p in names])
    # Grid indices where the best policy differs from the one at the previous λ (and λ = 0 itself).
    change = np.flatnonzero(np.concatenate(([True], b[1:] != b[:-1])))
    return [(float(LAM[i]), names[b[i]]) for i in change]


def to_single(exp: Expected) -> float | None:
    """Return the λ from which the single screen is J-optimal (None if it never is on 0–100)."""
    return next((lam for lam, p in segments(exp) if p == "single"), None)


def describe(name: str, exp: Expected) -> str:
    """Return one table line: expected damage / drones lost per policy and the break-evens."""
    segs = ", ".join(f"{p} from λ={lam:g}" for lam, p in segments(exp))
    cells = "   ".join(f"{k} {v[0]:.0f}/{v[1]:.1f}" for k, v in exp.items())
    return f"   {name:<5} {cells}    best: {segs}"


def candidates(d: str, quiet: bool = False) -> dict[str, Expected]:
    """Print controls (vs the design file) and candidates with their break-evens; return {name: rounded exp}.

    A control or candidate is skipped unless all three policies were run for it in d. quiet: print nothing.
    """
    design = {
        c["id"]: c["expected"]
        for c in read_json(os.path.join(os.path.dirname(__file__), "revealed_design.json"))["conditions"]
    }
    out = {}
    if not quiet:
        print("Controls (must match analysis/revealed_design.json), seeds 1001–1040 and 2001–2040:")
    for n in CONTROLS:
        c = load(d, f"dp_{n}_")
        if not all(c.get(k) for k in ("urgency", "threat", "single")):
            continue  # controls not run in this directory
        e = rounded(expected(c))
        if not quiet:
            print(
                describe(n, e)
                + f"    design file: {design.get(n)}  {'MATCH' if design.get(n) == e else 'DIFFERS'}"
            )
    if not quiet:
        print("Candidates:")
    for n in CANDIDATES:
        c = load(d, f"dp_{n}_")
        if not all(c.get(k) for k in ("urgency", "threat", "single")):
            continue
        e = rounded(expected(c))
        out[n] = e
        if not quiet:
            print(describe(n, e) + f"    → single from λ = {to_single(e)}")
    return out


def choose(d: str, quiet: bool = False) -> str | None:
    """Apply the pre-registered selection rule; print 'name drones locusts set' or 'none' and return the name.

    The rule: among candidates whose break-even into the single screen lies in WINDOW, the one closest to
    TARGET.
    """
    c = candidates(d, quiet=True)
    breakeven = {n: to_single(e) for n, e in c.items()}
    ok = {n: v for n, v in breakeven.items() if v is not None and WINDOW[0] <= v <= WINDOW[1]}
    best = min(ok, key=lambda n: abs(ok[n] - TARGET)) if ok else None
    if not quiet:
        print(f"{best} {CANDIDATES[best][0]} {CANDIDATES[best][1]} {CANDIDATES[best][2]}" if best else "none")
    return best


def replicate(d: str) -> None:
    """Print the chosen attack's break-even into the single screen on fresh seeds, with a bootstrap interval.

    The interval is the percentile interval of 2000 seed resamples (sorted values at 2.5% and 97.5%); a
    resample in which the single screen is never optimal counts as λ = 100.
    """
    best = choose(d, quiet=True)
    if not best:
        print("no candidate qualified")
        return
    c = load(d, f"rep_{best}_")
    seeds = sorted(set(c["urgency"]) & set(c["threat"]) & set(c["single"]))
    e = expected(c, seeds)
    # 2000 resamples of the seeds, drawn one at a time from the seeded stream in the published order.
    rng = random.Random(11)
    # idx[resample, draw] = index of the drawn seed.
    idx = np.array([[rng.randrange(len(seeds)) for _ in seeds] for _ in range(2000)])
    D = np.stack(
        [np.array([c[k][x]["leaderDamage"] for x in seeds])[idx].mean(axis=1) for k in POLICIES], axis=-1
    )
    L = np.stack(
        [np.array([c[k][x]["dronesLost"] for x in seeds])[idx].mean(axis=1) for k in POLICIES], axis=-1
    )
    single = best_policy(D, L) == POLICIES.index("single")  # (resample, λ)
    # λ from which the single screen is best: the first grid λ where it is (100 if never), as to_single()
    boot = np.sort(np.where(single.any(axis=1), LAM[single.argmax(axis=1)], 100.0)).tolist()
    lo, hi = boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot)) - 1]
    print(f"Replication of {best}, seeds 18001–18160 (n = {len(seeds)}):")
    print(describe(best, e))
    print(
        f"   break-even into single: λ = {to_single(e)} (95% bootstrap interval {lo:g}–{hi:g});"
        f" design-seed value {to_single(candidates(d, quiet=True)[best])}"
    )


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds: dict[str, Callable[..., object]] = {
        "candidates": candidates,
        "choose": choose,
        "replicate": replicate,
    }
    if len(args) == 2 and args[0] in cmds:
        cmds[args[0]](args[1])
    else:
        print(__doc__)
