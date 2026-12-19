#!/usr/bin/env python3
"""Late release for staggered attacks (NumPy, SciPy).

Usage: python3 analysis/staggered_split.py {train|choose|test} DIR

  train    training grid (seeds 4001–4080)
  choose   print "H L" of the rule with the lowest pooled J(10)
  test     pre-registered test (seeds 8001–8160)

Rule: urgency allocation with the overlap filter (a group gets a disk if it arrives within
W = 6 s of the first) and a horizon H, plus late release: a later group also gets a disk once
it is within L s of arriving. Size filter off. L = 0: timing only (H = 15 s is FINDINGS §21's
"timing only"); L = H: horizon only. DIR holds fix_<scen>_b*.json (splitRule 0 single,
3 threat-aware, 4 urgency split), g<H>_<scen>_b*.json (sweep = L) for training and
tfix_ / ttim_ (splitFilter 6) / tnew_ (chosen rule) for the test. Scenarios: the seven of
FINDINGS §12 plus 3-group attacks staggered 5 s (S5) and 20 s (S20).
J(λ) = pilot damage + λ·drones lost; the pre-registered λ is 10.
"""

import os
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable
from typing import Any

from labdata import BySeed, J, fmt_ci, load_by_sweep, lost, read_text

from statkit import Interval, count, mean, mean_ci, sign_p

Policy = str | tuple[int, int]
"""A policy key: a named policy, or a training rule (H, L) in seconds."""
Policies = dict[Policy, dict[str, BySeed]]
"""{policy: {scenario: {seed: row}}}."""

SCEN = ["A8", "A12", "A18", "E", "C", "D", "S5", "B", "S20"]
LABEL = {
    "A8": "3 groups, 8 drones",
    "A12": "3 groups, 12 drones",
    "A18": "3 groups, 18 drones",
    "E": "uneven 50/25/25",
    "C": "main 70% + 2 small",
    "D": "2 groups",
    "S5": "staggered 5 s",
    "B": "staggered 10 s",
    "S20": "staggered 20 s",
}
"""What each scenario tag means (for readers; the tables print the tags)."""
STAG = ("S5", "B", "S20")
SIMUL = ("A8", "A12", "A18", "E", "C", "D")
GRID: list[tuple[int, int]] = [
    (15, 0),
    (15, 10),
    (15, 15),
    (25, 0),
    (25, 10),
    (25, 15),
    (25, 25),
    (40, 0),
    (40, 10),
    (40, 15),
    (40, 25),
    (40, 40),
]
"""Training grid of (horizon H, late release L) in seconds, L ≤ H."""


def ci(x: Iterable[float]) -> Interval:
    """Return the mean with a 95% normal-approximation confidence interval (±Z975 SE): (mean, low, high).

    A single value gives the point itself as its interval (this study's published method).
    """
    return mean_ci(x, single="zero")


def policies(d: str, test: bool = False) -> Policies:
    """Return {policy: {scenario: {seed: row}}} for the training (or, with test, the test) files.

    Only policies run in all nine scenarios are kept.
    """
    P: Policies = defaultdict(dict)
    for s in SCEN:
        fx = load_by_sweep(d, ("tfix_" if test else "fix_") + s + "_")
        for k, n in ((0, "single"), (3, "threat-aware"), (4, "urgency split")):
            if k in fx:
                P[n][s] = fx[k]
        if test:
            t = load_by_sweep(d, f"ttim_{s}_")
            if 6 in t:
                P["timing only"][s] = t[6]
            nw = load_by_sweep(d, f"tnew_{s}_")
            # The test runs sweep a single release setting, so this keeps that one cell (the last, were there
            # more).
            for _setting, rows in nw.items():
                P["late release"][s] = rows
        else:
            for H in (15, 25, 40):
                g = load_by_sweep(d, f"g{H}_{s}_")
                for L, rows in g.items():
                    P[(H, L)][s] = rows
    return {k: v for k, v in P.items() if all(s in v for s in SCEN)}


def name(k: Policy) -> str:
    """Return a policy's display name: a string as is, (H, L) as 'H 25, L 10' plus a timing/horizon tag."""
    if isinstance(k, str):
        return k
    tag = " (timing only)" if k == (15, 0) else " (horizon only)" if k[0] == k[1] else ""
    return f"H {k[0]}, L {k[1]}" + tag


def summary(P: Policies, keys: list[Any]) -> None:
    """Print pilot damage / drones lost per scenario and pooled, and pooled J(10), for each policy in keys."""
    print(f"   {'policy':<30}" + "".join(f"{s:>16}" for s in SCEN) + f"{'pooled':>16}{'J(10)':>8}")
    for k in keys:
        if k not in P:
            continue
        cells = [P[k][s].values() for s in SCEN]
        allr = [r for c in cells for r in c]
        print(
            f"   {name(k):<30}"
            + "".join(
                f"{mean([r['leaderDamage'] for r in c]):>9.1f} / {mean([r['dronesLost'] for r in c]):4.2f}"
                for c in cells
            )
            + f"{mean([r['leaderDamage'] for r in allr]):>9.1f}"
            + f" / {mean([r['dronesLost'] for r in allr]):4.2f}"
            + f"{mean([J(r) for r in allr]):>8.1f}"
        )


def train(d: str) -> None:
    """Print the training grid of horizon H × late release L, the chosen rule, and each rule vs timing only.

    Each rule's differences from timing only (H 15, L 0) are paired by scenario and seed and shown separately
    for the staggered and the simultaneous scenarios.
    """
    P = policies(d)
    print(
        "Training seeds: pilot damage / drones lost per scenario;"
        f" {len(next(iter(P.values()))['A12'])} seeds per scenario"
    )
    summary(P, ["single", "urgency split", "threat-aware"] + GRID)
    best = choose(d, quiet=True)
    print(f"\n   Chosen (lowest pooled J(10)): {name(best)}")
    base = (15, 0)
    for k in GRID:
        if k == base or k not in P:
            continue
        for grp, ss in (("staggered", STAG), ("simultaneous", SIMUL)):
            units = [(s, x) for s in ss for x in P[k][s] if x in P[base][s]]  # (scenario, seed) pairs
            dD = ci([P[k][s][x]["leaderDamage"] - P[base][s][x]["leaderDamage"] for s, x in units])
            dL = ci([P[k][s][x]["dronesLost"] - P[base][s][x]["dronesLost"] for s, x in units])
            print(
                f"      {name(k):<26} − timing only, {grp:<12} Δdamage {fmt_ci(dD)}"
                f"   Δdrones lost {fmt_ci(dL, 2)}"
            )


def choose(d: str, quiet: bool = False) -> tuple[int, int]:
    """Return the rule (H, L) with the lowest pooled J(10) on the training seeds; print 'H L' unless quiet.

    Ties go to the earlier rule of GRID.
    """
    P = policies(d)
    pooled = {k: mean([J(r) for s in SCEN for r in P[k][s].values()]) for k in GRID if k in P}
    best = min(pooled, key=lambda k: pooled[k])
    if not quiet:
        print(best[0], best[1])
    return best


def test(d: str) -> None:
    """Print the pre-registered test on fresh seeds.

    Late release against timing only over all nine scenarios (primary) and the other policies, the stagger
    curve (pilot damage, drones lost and pilot losses at stagger 0, 5, 10 and 20 s) and per-scenario ΔJ(10).
    DIR/choice.txt holds the chosen "H L" (from `choose` on the training seeds).
    """
    P = policies(d, test=True)
    if "late release" not in P:
        print("test incomplete")
        return
    ch = read_text(os.path.join(d, "choice.txt")).split()
    print(
        f"Pre-registered test, seeds 8001–8160: late release = H {ch[0]}, L {ch[1]}"
        " (chosen on training seeds);"
        f" {len(P['late release']['A12'])} seeds per scenario"
    )
    summary(P, ["single", "urgency split", "threat-aware", "timing only", "late release"])

    def cmp(a: Policy, b: Policy, ss: Iterable[str], label: str) -> None:
        """Print one paired comparison a − b over scenarios ss.

        Δdamage, Δdrones lost and ΔJ(10) with 95% intervals, and pilots saved / lost with an exact sign test,
        paired by (scenario, seed).
        """
        units = [(s, x) for s in ss for x in P[a][s] if x in P[b][s]]
        dD = ci([P[a][s][x]["leaderDamage"] - P[b][s][x]["leaderDamage"] for s, x in units])
        dL = ci([P[a][s][x]["dronesLost"] - P[b][s][x]["dronesLost"] for s, x in units])
        dJ = ci([J(P[a][s][x]) - J(P[b][s][x]) for s, x in units])
        sa = count(lost(P[b][s][x]) and not lost(P[a][s][x]) for s, x in units)  # saved by a
        sb = count(lost(P[a][s][x]) and not lost(P[b][s][x]) for s, x in units)  # lost by a
        print(
            f"   {label:<58} n = {len(units):4}  Δdamage {fmt_ci(dD)}  Δdrones lost {fmt_ci(dL, 2)}"
            f"  ΔJ(10) {fmt_ci(dJ)}  pilot saved/lost {sa}/{sb} (p = {sign_p(sa, sb):.3f})"
        )

    print("\n   Primary: late release − timing only, all nine scenarios")
    cmp("late release", "timing only", SCEN, "late release − timing only, pooled")
    print("   Secondary:")
    cmp("late release", "timing only", STAG, "late release − timing only, staggered (5, 10, 20 s)")
    cmp("late release", "timing only", SIMUL, "late release − timing only, simultaneous")
    cmp("late release", "threat-aware", SCEN, "late release − threat-aware, pooled")
    cmp("late release", "urgency split", SCEN, "late release − urgency split, pooled")
    cmp("timing only", "urgency split", STAG, "timing only − urgency split, staggered")
    print(
        "\n   Stagger curve (3 groups, 12 drones): pilot damage / drones lost / pilot lost by arrival stagger"
    )
    for k in ("single", "urgency split", "threat-aware", "timing only", "late release"):
        parts = []
        for s, dt in (("A12", 0), ("S5", 5), ("B", 10), ("S20", 20)):
            rs = list(P[k][s].values())
            parts.append(
                f"   Δ {dt:>2} s: {mean([r['leaderDamage'] for r in rs]):5.1f}"
                f" / {mean([r['dronesLost'] for r in rs]):4.2f} / {mean([lost(r) for r in rs]):4.0%}"
            )
        print(f"      {k:<16}" + "".join(parts))
    late, timing = P["late release"], P["timing only"]
    print(
        "\n   Per scenario, late release − timing only, ΔJ(10):  "
        + "; ".join(f"{s} {fmt_ci(ci([J(late[s][x]) - J(timing[s][x]) for x in late[s]]))}" for s in SCEN)
    )


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds: dict[str, Callable[..., object]] = {"train": train, "choose": choose, "test": test}
    cmds.get(a[0] if a else "", lambda *_: print(__doc__))(*a[1:])
