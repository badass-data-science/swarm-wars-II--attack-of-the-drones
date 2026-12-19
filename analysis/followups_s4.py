#!/usr/bin/env python3
"""Fourth batch: the map rule with 8 drones, a gap feint, decision criticality (NumPy, SciPy).

Usage: python3 analysis/followups_s4.py {s4b|s4c|s4d|all} DIR

  s4b   threat-aware vs map rule vs latched map rule, 3 directions, 8 drones
  s4c   feint through the gap vs through the weakest disk vs none
  s4d   decision criticality: ΔJ when each automation decision is held 3 s
  all   all three

DIR is .smoke/s4. Pre-registered in docs/PREREGISTRATION.md (fourth 2026-11-29 batch); results in FINDINGS
§32. (S4a, the E9 design point, uses analysis/revealed_design_point.py.) J(10) = pilot damage + 10 · drones
lost; negative differences favour the first-named policy.
"""

import sys
from collections import defaultdict
from typing import Any

import labdata
import numpy as np
from labdata import BySeed, J, by_sweep, fmt_ci, lost, rows

from statkit import Z975, Interval, count, mean, mean_ci, var


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    The interval is NaN for fewer than two values (the published method of this batch).
    """
    return mean_ci(x)


def compare(label: str, A: BySeed, B: BySeed) -> None:
    """Print the paired comparison A − B (labdata.compare) at this batch's label width."""
    labdata.compare(label, A, B, width=40)


def s4b(d: str) -> None:
    """Print study S4b, the map rule with 8 drones against three directions, against threat-aware.

    sweep = split rule (3 threat-aware, 5 map rule, 6 map rule latched). The two swarm sizes (24 and 48
    locusts) are pooled, each row keyed by (swarm size, seed). Primary (pre-registered): threat-aware − map
    rule, pooled; then each swarm size alone.
    """
    C: dict[Any, BySeed] = {}  # split rule → {(locusts, seed): row}
    for L in (24, 48):
        for r in rows(d, f"s4b_L{L}_"):
            C.setdefault(r["sweep"], {})[(L, r["seed"])] = r
    names = {3: "threat-aware", 5: "map rule", 6: "map rule, latched"}
    print("S4b. Three directions, 8 drones, seeds 25001–25480 (24 and 48 locusts)")
    for k, n in names.items():
        rs = list(C.get(k, {}).values())
        if rs:
            print(
                f"   {n:<20} pilot damage {mean([r['leaderDamage'] for r in rs]):5.1f}"
                f"  drones lost {mean([r['dronesLost'] for r in rs]):4.2f}"
                f"  pilot lost {mean([lost(r) for r in rs]):4.1%}  (n {len(rs)})"
            )
    print("  PRIMARY (pre-registered): threat-aware − map rule (pilot losses, pooled)")
    compare("threat-aware − map rule", C.get(3, {}), C.get(5, {}))
    print("  Secondary:")
    compare("latched map − map rule", C.get(6, {}), C.get(5, {}))
    compare("latched map − threat-aware", C.get(6, {}), C.get(3, {}))

    def at_swarm_size(rule: int, locusts: int) -> BySeed:
        """Return the rows of split rule `rule` whose key's swarm size is `locusts`."""
        return {key: v for key, v in C.get(rule, {}).items() if key[0] == locusts}

    for L in (24, 48):
        compare(f"threat-aware − map rule, {L} locusts", at_swarm_size(3, L), at_swarm_size(5, L))


def s4c(d: str) -> None:
    """Print study S4c: a feint through the gap and through the weakest disk, each against none.

    mode 1 = gap feint, mode 0 = disk feint; sweep = the feint's delay in s (−1: no feint). Primary
    (pre-registered): gap feint − none, pooled over the delays 0 and 3 s.
    """
    C = {m: by_sweep(rows(d, f"s4c_m{m}_")) for m in (0, 1)}
    print(
        "S4c. Feint through the gap (mode 1) vs through the weakest disk (mode 0), 3 directions, 12 drones, "
        "seeds 26001–26160"
    )
    none = C[1].get(-1, {})
    for dl in (0, 3):
        compare(f"gap feint after {dl} s − none", C[1].get(dl, {}), none)
        compare(f"disk feint after {dl} s − none", C[0].get(dl, {}), C[0].get(-1, {}))
        compare(f"gap − disk feint, after {dl} s", C[1].get(dl, {}), C[0].get(dl, {}))
    # Pool the two delays: key each row by (delay, seed) and pair it with the no-feint row of its seed.
    pooled_a = {(dl, s): r for dl in (0, 3) for s, r in C[1].get(dl, {}).items()}
    pooled_b = {(dl, s): none[s] for dl in (0, 3) for s in C[1].get(dl, {}) if s in none}
    print("  PRIMARY (pre-registered): gap feint − none, pooled over delays")
    compare("gap feint − none", pooled_a, pooled_b)


def s4d(d: str) -> None:
    """Print study S4d, decision criticality: ΔJ when each automation decision is held 3 s, by type.

    Row k = 0 of a seed is the factual fight; row k > 0 re-runs it with its k-th decision (from → to) held
    3 s. Primary (pre-registered, H3): holding a decision to screen costs more than holding any other, tested
    as the difference of the two group means with a Welch standard error and a normal interval (± Z975 SE).
    """
    R = rows(d, "s4d_")
    fact = {r["seed"]: r for r in R if r["k"] == 0}
    held = [r for r in R if r["k"] > 0 and r["seed"] in fact]
    print(
        f"S4d. Decision criticality, late swarm, seeds 27001–27200: {len(fact)} fights,"
        f" {len(held)} decisions, each held 3 s"
    )
    types = defaultdict(list)  # "from → to" → ΔJ of holding each such decision
    for r in held:
        types[f"{r['from']} → {r['to']}"].append(J(r) - J(fact[r["seed"]]))
    print(f"   {'decision':<24} {'n':>5} {'ΔJ(10) when held 3 s':>26} {'changed':>8}")
    for t, v in sorted(types.items(), key=lambda kv: -len(kv[1])):
        print(f"   {t:<24} {len(v):>5} {fmt_ci(ci(v)):>26} {count(x != 0 for x in v):>8}")
    scr = [J(r) - J(fact[r["seed"]]) for r in held if r["to"] == "screen"]
    oth = [J(r) - J(fact[r["seed"]]) for r in held if r["to"] != "screen"]
    if scr and oth:
        diff = mean(scr) - mean(oth)
        se = np.sqrt(var(scr) / len(scr) + var(oth) / len(oth))
        print(
            f"  PRIMARY (pre-registered, H3): mean ΔJ(→ screen) − mean ΔJ(other decisions) = {diff:+.1f}"
            f" [{diff - Z975 * se:+.1f}, {diff + Z975 * se:+.1f}]"
            f"  (screen {mean(scr):+.1f}, n {len(scr)}; other {mean(oth):+.1f}, n {len(oth)})"
        )


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"s4b": [s4b], "s4c": [s4c], "s4d": [s4d], "all": [s4b, s4c, s4d]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
