#!/usr/bin/env python3
"""Mid-fight screen-policy switching with simulated pilots (NumPy, SciPy).

  python3 analysis/policy_switch.py DIR

DIR holds sw_<attack>_p<start policy>_b*.json from the policy-switch queue: the revealed-design attacks
(D, C, E8, A24, E, A12) and two staggered attacks (S10, S20), the starting screen policy (1 urgency,
2 threat-aware, 3 single), sweep = switchOperator (0 none, 1 new wave → cover every group, 2 pilot damage
≥ 60 → cover every group, 3 erratic), seeds 19001–19080. Pre-registered in docs/PREREGISTRATION.md
(2026-11-29, S3b). Primary: "new wave" − none, pooled over S10/S20 and the threat-aware and single
starting policies. J(10) = pilot damage + 10 * drones lost; negative differences favour switching.
"""

import json
import os
import sys
from collections import defaultdict

from statkit import mean, mean_ci

ATTACKS = ("D", "C", "E8", "A24", "E", "A12", "S10", "S20")
STAGGERED = ("S10", "S20")
START = {1: "urgency", 2: "threat-aware", 3: "single"}
SWITCHER = {0: "none", 1: "new wave", 2: "damage", 3: "erratic"}


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def load(d, attack, start):
    """Rows for one attack and starting policy as {switcher name: {seed: row}}."""
    cells = defaultdict(dict)
    prefix = f"sw_{attack}_p{start}_"
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                cells[SWITCHER[r["sweep"]]][r["seed"]] = r
    return cells


def J(r):
    """Engagement cost J(10) = pilot damage + 10 * drones lost."""
    return r["leaderDamage"] + 10 * r["dronesLost"]


def ci(x):
    """Mean with a 95% normal-approximation interval: (mean, low, high)."""
    return mean_ci(x, single="zero")


def fmt(t, p=1):
    """Format (mean, low, high) as '+m [+lo, +hi]'."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def paired(C, a, cells):
    """(row with switcher a, row with no switcher) for every seed in the (attack, start) cells."""
    out = []
    for key in cells:
        A, B = C[key].get(a, {}), C[key].get("none", {})
        out += [(A[x], B[x]) for x in A if x in B]
    return out


def report(label, pr):
    """Print ΔJ(10), Δdamage, Δdrones lost, fights changed and mean switches for switcher − none."""
    if not pr:
        print(f"   {label:<52} no data")
        return
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    changed = sum((a["leaderDamage"], a["time"]) != (b["leaderDamage"], b["time"]) for a, b in pr)
    sw = mean([a.get("policySwitches") or 0 for a, _ in pr])
    print(
        f"   {label:<52} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}  changed {changed:4}  switches {sw:.1f}"
    )


def main(d):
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
            parts = [
                f"{sw} {fmt(ci([J(x) - J(y) for x, y in paired(C, sw, [(a, s)])]))}"
                if paired(C, sw, [(a, s)])
                else f"{sw} —"
                for sw in ("new wave", "damage", "erratic")
            ]
            print(f"   {a:<4} start {name:<13} " + "   ".join(parts))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        print(__doc__)
