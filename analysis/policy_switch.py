#!/usr/bin/env python3
"""Mid-fight screen-policy switching with simulated pilots (NumPy, SciPy).

Usage: python3 analysis/policy_switch.py DIR

DIR holds sw_<attack>_p<start policy>_b*.json from the policy-switch queue: the revealed-design attacks
(D, C, E8, A24, E, A12) and two staggered attacks (S10, S20), the starting screen policy (1 urgency,
2 threat-aware, 3 single), sweep = switchOperator (0 none, 1 new wave → cover every group, 2 pilot damage
≥ 60 → cover every group, 3 erratic), seeds 19001–19080. Pre-registered in docs/PREREGISTRATION.md
(2026-11-29, S3b). Primary: "new wave" − none, pooled over S10/S20 and the threat-aware and single
starting policies. J(10) = pilot damage + 10 * drones lost; negative differences favour switching.
"""

import sys

from labdata import BySeed, J, Row, fmt_ci, load_by_sweep

from statkit import Interval, count, mean, mean_ci

Cell = tuple[str, int]
"""A scenario cell: (attack, starting policy code)."""

ATTACKS = ("D", "C", "E8", "A24", "E", "A12", "S10", "S20")
STAGGERED = ("S10", "S20")
START = {1: "urgency", 2: "threat-aware", 3: "single"}
"""Starting screen policy code → name."""
SWITCHER = {0: "none", 1: "new wave", 2: "damage", 3: "erratic"}
"""switchOperator sweep value → the simulated pilot's name."""


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    A single value gives the point itself as its interval (this study's published method).
    """
    return mean_ci(x, single="zero")


def load(d: str, attack: str, start: int) -> dict[str, BySeed]:
    """Return the rows of one attack and starting policy as {switcher name: {seed: row}}."""
    return {SWITCHER[k]: v for k, v in load_by_sweep(d, f"sw_{attack}_p{start}_").items()}


def paired(C: dict[Cell, dict[str, BySeed]], a: str, cells: list[Cell]) -> list[tuple[Row, Row]]:
    """Return (row with switcher a, row with no switcher) for every seed in the (attack, start) cells."""
    out = []
    for key in cells:
        A, B = C[key].get(a, {}), C[key].get("none", {})
        out += [(A[x], B[x]) for x in A if x in B]
    return out


def report(label: str, pr: list[tuple[Row, Row]]) -> None:
    """Print switcher − none over the pairs.

    Printed: ΔJ(10), Δdamage and Δdrones lost with 95% intervals, the fights the switcher changed (different
    pilot damage or duration) and its mean number of policy switches per fight.
    """
    if not pr:
        print(f"   {label:<52} no data")
        return
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    changed = count((a["leaderDamage"], a["time"]) != (b["leaderDamage"], b["time"]) for a, b in pr)
    sw = mean([a.get("policySwitches") or 0 for a, _ in pr])
    print(
        f"   {label:<52} n = {len(pr):4}  ΔJ(10) {fmt_ci(dJ)}  Δdamage {fmt_ci(dD)}  Δlost {fmt_ci(dL, 2)}"
        f"  changed {changed:4}  switches {sw:.1f}"
    )


def main(d: str) -> None:
    """Print the primary and secondary comparisons and the per-attack table."""
    C = {(a, s): load(d, a, s) for a in ATTACKS for s in START}
    n = len(C[("S10", 2)].get("none", {}))
    print(f"Mid-fight policy switching with simulated pilots, seeds 19001–19080 ({n} per cell)")
    print("  PRIMARY (pre-registered): new wave − none, staggered attacks, threat-aware and single starts")
    report(
        "new wave − none (S10, S20; start threat-aware or single)",
        paired(C, "new wave", [(a, s) for a in STAGGERED for s in (2, 3)]),
    )
    print("  Secondary, pooled over all attacks and starting policies:")
    for sw in ("new wave", "damage", "erratic"):
        report(f"{sw} − none", paired(C, sw, list(C)))
    print("\n  Per attack and starting policy, ΔJ(10) switcher − none:")
    for a in ATTACKS:
        for s, name in START.items():
            parts = []
            for sw in ("new wave", "damage", "erratic"):
                pr = paired(C, sw, [(a, s)])
                parts.append(f"{sw} {fmt_ci(ci([J(x) - J(y) for x, y in pr]))}" if pr else f"{sw} —")
            print(f"   {a:<4} start {name:<13} " + "   ".join(parts))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        print(__doc__)
