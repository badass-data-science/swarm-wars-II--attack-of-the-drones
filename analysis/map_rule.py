#!/usr/bin/env python3
"""A split rule chosen from the multi-direction scaling map, against the gate of 4 and the threat-aware split.

Usage: python3 analysis/map_rule.py DIR

DIR holds s1_K<directions>_w<drones>_L<locusts>_b*.json from .smoke/mrs/queue.sh: 2 or 3 attack
directions, wings of 8 / 12 / 24, swarms of 24 / 48 locusts, seeds 17001–17160, sweep = splitRule
(0 single screen, 2 gate 4, 3 threat-aware, 5 map rule: threat-aware only against at least 3 directions
with at least 8 drones). Pre-registered in docs/PREREGISTRATION.md (2026-11-29, S1). Co-primary tests at
α = 0.025 each: P1 map − threat-aware over the 2-direction cells; P2 map − gate 4 over all cells.
J(10) = pilot damage + 10 * drones lost; negative differences favour the map rule.
"""

import sys

from labdata import BySeed, J, Row, fmt_ci, load_by_sweep, lost
from scipy import stats

from statkit import Z975, Interval, count, mean, mean_ci, sign_p

Cell = tuple[int, int, int]
"""A scenario cell: (attack directions K, drones w, locusts L)."""

RULES = {0: "single", 2: "gate 4", 3: "threat-aware", 5: "map rule"}
"""splitRule sweep value → the rule's name in the tables."""
CELLS: list[Cell] = [(K, w, L) for K in (2, 3) for w in (8, 12, 24) for L in (24, 48)]
Z_COPRIMARY = float(stats.norm.ppf(1 - 0.025 / 2))
"""Two-sided normal critical value at α = 0.025 per co-primary test (2.241; SciPy)."""


def ci(x: list[float], z: float = Z975) -> Interval:
    """Return the mean with a normal-approximation interval of half-width z·SE: (mean, low, high).

    A single value gives the point itself as its interval (this study's published method).
    """
    return mean_ci(x, z, single="zero")


def load(d: str, K: int, w: int, L: int) -> dict[str, BySeed]:
    """Return the rows of one cell as {rule name: {seed: row}}."""
    return {RULES[k]: v for k, v in load_by_sweep(d, f"s1_K{K}_w{w}_L{L}_").items()}


def paired(C: dict[Cell, dict[str, BySeed]], a: str, b: str, cells: list[Cell]) -> list[tuple[Row, Row]]:
    """Return (row under rule a, row under rule b) for every seed of the given cells run under both."""
    out = []
    for key in cells:
        A, B = C[key].get(a, {}), C[key].get(b, {})
        out += [(A[x], B[x]) for x in A if x in B]
    return out


def report(label: str, pr: list[tuple[Row, Row]], z: float = Z975) -> None:
    """Print the paired differences a − b over the pairs.

    Printed: ΔJ(10) (interval half-width z·SE), Δdamage and Δdrones lost (95%), the number of identical fights
    (same pilot damage and duration: the two rules made the same decisions) and the discordant pilot outcomes
    with an exact sign test.
    """
    if not pr:
        print(f"   {label:<46} no data")
        return
    dJ = ci([J(a) - J(b) for a, b in pr], z)
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    same = count((a["leaderDamage"], a["time"]) == (b["leaderDamage"], b["time"]) for a, b in pr)
    s = count(lost(b) and not lost(a) for a, b in pr)
    k = count(lost(a) and not lost(b) for a, b in pr)
    print(
        f"   {label:<46} n = {len(pr):4}  ΔJ(10) {fmt_ci(dJ)}  Δdamage {fmt_ci(dD)}  Δlost {fmt_ci(dL, 2)}"
        f"  identical {same:4}  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})"
    )


def main(d: str) -> None:
    """Print per-cell summaries, every rule against the single screen, and the two co-primary tests."""
    C = {c: load(d, *c) for c in CELLS}
    n = len(C[(3, 12, 48)].get("single", {}))
    print(f"Map rule study, seeds 17001–17160 ({n} per cell). Pilot damage / drones lost / pilot lost:")
    print(f"   {'cell':<22}" + "".join(f"{name:>22}" for name in RULES.values()))
    for c in CELLS:
        row = []
        for name in RULES.values():
            rs = list(C[c].get(name, {}).values())
            row.append(
                f"{mean([r['leaderDamage'] for r in rs]):5.0f} / {mean([r['dronesLost'] for r in rs]):3.1f}"
                f" / {mean([lost(r) for r in rs]):3.0%}"
                if rs
                else "—"
            )
        print(f"   {f'{c[0]} dir, {c[1]} drones, {c[2]} loc':<22}" + "".join(f"{v:>22}" for v in row))
    two = [c for c in CELLS if c[0] == 2]
    print("\n  CO-PRIMARY (pre-registered, 97.5% intervals):")
    report(
        "P1: map − threat-aware, 2-direction cells", paired(C, "map rule", "threat-aware", two), Z_COPRIMARY
    )
    report("P2: map − gate 4, all cells", paired(C, "map rule", "gate 4", CELLS), Z_COPRIMARY)
    print("\n  Secondary (95% intervals), pooled:")
    for a in ("gate 4", "threat-aware", "map rule"):
        for K in (2, 3):
            report(f"{a} − single, {K} directions", paired(C, a, "single", [c for c in CELLS if c[0] == K]))
    report(
        "map − threat-aware, 3-direction cells",
        paired(C, "map rule", "threat-aware", [c for c in CELLS if c[0] == 3]),
    )
    print("\n  Per cell, ΔJ(10) of each rule − single screen:")
    for c in CELLS:
        parts = []
        for a in ("gate 4", "threat-aware", "map rule"):
            pr = paired(C, a, "single", [c])
            parts.append(f"{a} {fmt_ci(ci([J(x) - J(y) for x, y in pr]))}" if pr else f"{a} —")
        print(f"   {c[0]} dir, {c[1]:>2} drones, {c[2]} loc:  " + "   ".join(parts))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        print(__doc__)
