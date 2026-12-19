#!/usr/bin/env python3
"""Fifth batch: the opening decision, attackers that do not detour, the tempo cost again (NumPy, SciPy).

  python3 analysis/followups_s5.py s5a DIR    opening hold: J against the hold of the first attack order
  python3 analysis/followups_s5.py s5b DIR    attack the screen / split early vs no feint
  python3 analysis/followups_s5.py s5c DIR    a 3 s delay of the first screen order, by the order it replaced
  python3 analysis/followups_s5.py all DIR

DIR is .smoke/s5; s5c also pools with T1 (DIR/../ooda) and S4d (DIR/../s4) when present. Pre-registered in
docs/PREREGISTRATION.md (fifth 2026-11-29 batch); results in FINDINGS §33. J(10) = pilot damage + 10 · drones
lost; negative differences favour the first-named arm.
"""

import os
import sys
from collections import defaultdict
from typing import Any

import labdata
from labdata import BySeed, J, Row, by_sweep, fmt_ci, lost, rows

from statkit import Interval, count, mean, mean_ci


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    The interval is NaN for fewer than two values (the published method of this batch).
    """
    return mean_ci(x)


def compare(label: str, A: BySeed, B: BySeed) -> Interval | None:
    """Print the paired comparison A − B (labdata.compare, this batch's label width); return ΔJ."""
    return labdata.compare(label, A, B, width=44)


def s5a(d: str) -> None:
    """Print the opening-hold study S5a: dose-response, the primary test, generalisation and the decision.

    The automation's first attack order is held h s (sweep = h). Primary (pre-registered): h = 3 − h = 0 in
    the late swarm. Generalisation G1–G3 repeats h = 3 − 0 in three other scenarios; the decision rule adopts
    h = 3 s as the default only if the primary is confirmed (upper bound < 0) and no generalisation upper
    bound exceeds +3.
    """
    C = by_sweep(rows(d, "s5a_b"))
    print(
        "S5a. Opening hold h: the automation's first attack order waits h s (late swarm, seeds 28001–28400)"
    )
    base = C.get(0, {})
    if base:
        print(
            f"   h = 0: J(10) {mean([J(r) for r in base.values()]):.1f}, "
            f"pilot lost {mean([lost(r) for r in base.values()]):.1%} (n {len(base)})"
        )
    prim = None
    for h in sorted(k for k in C if k):
        dj = compare(f"h = {h:g} s − h = 0", C[h], base)
        if h == 3:
            prim = dj
    if prim:
        print(
            f"  PRIMARY (pre-registered): h = 3 − 0 {fmt_ci(prim)} → "
            f"{'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )
    print("  Generalisation (seeds 28401–28600, h = 3 − 0):")
    ok = []  # one entry per scenario: its ΔJ upper bound stays below +3
    for g, name in (
        ("g1", "G1 raiders only"),
        ("g2", "G2 swarm from the start"),
        ("g3", "G3 three directions"),
    ):
        G = by_sweep(rows(d, f"s5a_{g}_"))
        dj = compare(name, G.get(3, {}), G.get(0, {}))
        ok.append(dj is not None and dj[2] < 3)
    if prim:
        adopt = prim[2] < 0 and all(ok)
        print(
            "  DECISION RULE: primary confirmed and every G upper bound < +3 → "
            f"{'ADOPT h = 3 s as default' if adopt else 'keep default 0'}"
        )


def s5b(d: str) -> None:
    """Print study S5b: attack the screen (mode 2) and split early (mode 3), each against no feint.

    sweep = the feint delay in s, or −1 for no feint. Primary: mode 2 − none, pooled over the delays 0 and 3 s
    (each delay's rows paired with the no-feint row of the same seed).
    """
    M2, M3 = by_sweep(rows(d, "s5b_m2_")), by_sweep(rows(d, "s5b_m3_"))
    print("S5b. Attackers that do not detour, 3 directions, 12 drones, seeds 30001–30160")
    for dl in (0, 3):
        fired = count(r.get("feintAt") is not None for r in M2.get(dl, {}).values())
        compare(f"attack the screen after {dl} s − none ({fired} fired)", M2.get(dl, {}), M2.get(-1, {}))
    none2 = M2.get(-1, {})
    # Pool the two delays: key each row by (delay, seed) and pair it with the no-feint row of its seed.
    pa = {(dl, s): r for dl in (0, 3) for s, r in M2.get(dl, {}).items()}
    pb = {(dl, s): none2[s] for dl in (0, 3) for s in M2.get(dl, {}) if s in none2}
    print("  PRIMARY (pre-registered): attack the screen − none, pooled over delays")
    compare("attack the screen − none", pa, pb)
    print("  Secondary:")
    fired = count(r.get("feintAt") is not None for r in M3.get(0, {}).values())
    compare(f"split early − none ({fired} fired)", M3.get(0, {}), M3.get(-1, {}))


def first_screen_from(f: Row) -> str | None:
    """Return the order the first screen decision of a factual fight replaced (None if it never screened)."""
    for x in f.get("decisions") or []:
        if x["to"] == "screen":
            return x["from"]
    return None


def s5c(d: str) -> None:
    """Print study S5c: the first screen order delayed by 3 s; primary, by replaced order, and pooled.

    Each seed is run three ways (row field dt): the factual fight (dt None), a branch from the moment of the
    first screen order with no change (dt 0, which must reproduce the factual fight), and the branch with the
    order delayed by 3 s (dt 3). The pooled estimate adds the equivalent contrasts of T1 and S4d.
    """
    by: dict[Any, BySeed] = defaultdict(dict)  # seed → {dt: row}
    for r in rows(d, "s5c_"):
        by[r["seed"]][r["dt"]] = r
    seeds = [s for s, v in by.items() if all(k in v for k in (None, 0, 3))]
    # Sanity check: the unchanged branch (dt 0) should reproduce the factual fight's J and duration exactly.
    same = count((J(by[s][0]), by[s][0]["time"]) == (J(by[s][None]), by[s][None]["time"]) for s in seeds)
    print(
        "S5c. The first screen order moved +3 s (late swarm, τ = 0, seeds 29001–29400): "
        f"{len(seeds)} fights, Δt = 0 reproduces {same}"
    )
    dJ = {s: J(by[s][3]) - J(by[s][0]) for s in seeds}
    prim = ci(list(dJ.values()))
    print(
        f"  PRIMARY (pre-registered): ΔJ(10)(+3) − (0) = {fmt_ci(prim)} → "
        f"{'confirmed' if prim[1] > 0 else 'not confirmed'}"
    )
    compare("+3 s − 0 (details)", {s: by[s][3] for s in seeds}, {s: by[s][0] for s in seeds})
    groups: dict[str, list[float]] = defaultdict(list)
    for s in seeds:
        groups[str(first_screen_from(by[s][None]))].append(dJ[s])
    print("  Secondary: by the order the screen replaced")
    for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        print(f"   from {k:<8} n = {len(v):4}  ΔJ(10) {fmt_ci(ci(v))}")
    # Pooled over the three seed sets: T1 (shift +3 vs 0), S4d (first screen decision held 3 s), S5c.
    pooled = list(dJ.values())
    t1: dict[Any, BySeed] = defaultdict(dict)  # seed → {dt: row}
    for r in rows(os.path.join(d, "..", "ooda"), "t1_tau0_"):
        t1[r["seed"]][r["dt"]] = r
    t1d = [J(v[3]) - J(v[0]) for v in t1.values() if 3 in v and 0 in v]
    # S4d: row k = 0 is the factual fight, row k = i + 1 holds its i-th decision; use the first screen one.
    s4 = rows(os.path.join(d, "..", "s4"), "s4d_")
    fact = {r["seed"]: r for r in s4 if r["k"] == 0}
    s4d = []
    for s, f in fact.items():
        ks = next((i + 1 for i, x in enumerate(f["decisions"]) if x["to"] == "screen"), None)
        h = [r for r in s4 if r["seed"] == s and r["k"] == ks] if ks else []
        if h:
            s4d.append(J(h[0]) - J(f))
    print("  Pooled estimate of a 3 s delay of the first screen order:")
    for name, v in (
        ("T1 (seeds 20001–20200)", t1d),
        ("S4d (seeds 27001–27200)", s4d),
        ("S5c (seeds 29001–29400)", pooled),
    ):
        if v:
            print(f"   {name:<26} n = {len(v):4}  ΔJ(10) {fmt_ci(ci(v))}")
    allv = t1d + s4d + pooled
    print(f"   {'pooled':<26} n = {len(allv):4}  ΔJ(10) {fmt_ci(ci(allv))}")


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"s5a": [s5a], "s5b": [s5b], "s5c": [s5c], "all": [s5a, s5b, s5c]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
