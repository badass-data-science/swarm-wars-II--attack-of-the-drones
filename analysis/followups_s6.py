#!/usr/bin/env python3
"""Sixth batch: a 6 s opening hold, counters to the early split, removing the tempo cost of leaving defend.

Usage: python3 analysis/followups_s6.py {s6a|s6b|s6c|all} DIR

  s6a   opening hold 6 s (mode 1): generalisation, decision rule, mechanism
  s6b   early split under each counter (four axes, reserve) and at other ranges
  s6c   forward escort and earlier trigger from defend (C1, C2), C1 tempo cost
  all   all three

DIR is .smoke/s6. Pre-registered in docs/PREREGISTRATION.md (sixth batch, 2026-11-30); results in FINDINGS
§34. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. NumPy and SciPy
(statkit.py).
"""

import sys
from collections import defaultdict
from typing import Any

import labdata
import numpy as np
from labdata import BySeed, J, Row, by_sweep, fmt_ci, rows

from statkit import Interval, count, mean, mean_ci


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    The interval is NaN for fewer than two values (the published method of this batch).
    """
    return mean_ci(x)


def compare(label: str, A: BySeed, B: BySeed) -> Interval | None:
    """Print the paired comparison A − B (labdata.compare, this batch's label width); return ΔJ."""
    return labdata.compare(label, A, B, width=46)


def identical(A: BySeed, B: BySeed) -> str:
    """Return 'k/n identical': of the n keys both arms share, k have the same J, duration and outcome.

    Used to show that a setting which should not change a fight (e.g. a hold that never applies) did not.
    """
    ks = [k for k in A if k in B]
    same = count(
        (J(A[k]), A[k]["time"], A[k]["outcome"]) == (J(B[k]), B[k]["time"], B[k]["outcome"]) for k in ks
    )
    return f"{same}/{len(ks)} identical"


def mech(label: str, R: BySeed) -> None:
    """Print the mechanism summary of a set of fights: when and where raiders die, and the pilot's damage.

    Per fight, from the row's raiderDeaths log ({t, d, drone}: time, distance from the pilot in m, killed by a
    drone) and its diag record (damage by source): the first raider kill (median over fights), the distance
    of drone kills (median), raiders killed in the first 25 s, the share killed by drones, and pilot damage
    from raiders and from everything else (means).
    """
    first: list[float] = []
    dist: list[float] = []
    byDrone: list[float] = []
    early: list[float] = []
    dmgR: list[float] = []
    dmgO: list[float] = []
    for r in R.values():
        rd = r.get("raiderDeaths") or []
        if rd:
            first.append(rd[0]["t"])
        dist += [x["d"] for x in rd if x["drone"]]
        byDrone.append(np.count_nonzero([x["drone"] for x in rd]) / len(rd) if rd else 0)
        early.append(int(np.count_nonzero([x["t"] < 25 for x in rd])))
        if r.get("diag"):
            dmgR.append(r["diag"]["dmgRaider"])
            dmgO.append(r["diag"]["dmgOther"])
    parts = [
        f"first raider kill {np.median(first):.1f} s (median)" if first else "no raider kills",
        f"drone kills at {np.median(dist):.0f} m from the pilot (median)" if dist else "",
        f"raiders killed before 25 s {mean(early):.2f}",
        f"share killed by drones {mean(byDrone):.0%}",
    ]
    if dmgR:
        parts.append(f"pilot damage from raiders {mean(dmgR):.1f}, from locusts/other {mean(dmgO):.1f}")
    print(f"   {label:<14} " + "; ".join(p for p in parts if p))


def s6a(d: str) -> None:
    """Print study S6a, the 6 s opening hold in mode 1: primary, mode-0 identity, generalisation, decision.

    Mode 1 holds the first attack order only while no locust is within track range; mode 0 (S5a's) always
    holds. sweep = the hold h in s. The decision rule adopts h = 6 s, mode 1, only if the primary is confirmed
    (upper bound < 0) and every mode-1 generalisation upper bound is below +3 (or the hold changed nothing).
    """
    C = by_sweep(rows(d, "s6a_b"))
    print(
        "S6a. Opening hold 6 s, mode 1 (only while no locust within track range); "
        "late swarm, seeds 31001–31400"
    )
    prim = compare("h = 6 s − h = 0 (PRIMARY)", C.get(6, {}), C.get(0, {}))
    if prim:
        verdict = "confirmed" if prim[2] < 0 else "not confirmed"
        print(f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {verdict}")
    m0 = by_sweep(rows(d, "s6a_m0_")).get(6, {})
    if m0:
        print(f"   mode 0 vs mode 1 at h = 6 (seeds 31001–31040): {identical(m0, C.get(6, {}))}")
    print("  Mechanism (late swarm):")
    mech("h = 0", C.get(0, {}))
    mech("h = 6 s", C.get(6, {}))
    print("  Generalisation (seeds 31401–31600), h = 6 − 0:")
    ok = True  # every mode-1 generalisation passes the decision rule's bound
    for g, name in (
        ("g1", "G1 raiders only"),
        ("g2", "G2 swarm from the start"),
        ("g3", "G3 three directions"),
    ):
        for m in (1, 0):
            G = by_sweep(rows(d, f"s6a_{g}_m{m}_"))
            dj = compare(f"{name}, mode {m}", G.get(6, {}), G.get(0, {}))
            if m == 1:
                # Passes if the upper bound is below +3, or if the hold never applied (all-zero interval).
                ok = ok and dj is not None and (dj[2] < 3 or (dj[0] == 0 and dj[1] == 0 and dj[2] == 0))
                if g != "g1":
                    print(f"      mode 1: {identical(G.get(6, {}), G.get(0, {}))} with no hold")
            if g == "g1" and m == 1:
                mech("  G1 h = 0", G.get(0, {}))
                mech("  G1 h = 6 s", G.get(6, {}))
    if prim:
        adopt = prim[2] < 0 and ok
        print(
            "  DECISION RULE (primary confirmed and every G upper bound < +3, mode 1): "
            f"{'ADOPT h = 6 s, mode 1' if adopt else 'keep default 0'}"
        )


def s6b(d: str) -> None:
    """Print study S6b: the early split's cost under each counter, the interaction, and its cost by range.

    Each arm (a counter, or a different split range) runs the early split (sweep 0) and no feint (sweep −1) on
    the same seeds. The cost of the split is ΔJ = J(split) − J(none) per seed; a counter's interaction is its
    cost minus the no-counter cost on the same seed (a difference of differences).
    """
    print("S6b. The early split (feintMode 3) against counters; 3 directions, 12 drones, seeds 32001–32160")
    arms = {k: by_sweep(rows(d, f"s6b_{k}_")) for k in ("base", "ax4", "res2", "at03", "at08")}
    names = {
        "base": "no counter (3 axes)",
        "ax4": "four axes",
        "res2": "reserve of 2",
        "at03": "split at 0.3",
        "at08": "split at 0.8",
    }
    cost: dict[str, dict[Any, float]] = {}  # arm → {seed: J(split) − J(none)}
    for k, C in arms.items():
        A, B = C.get(0, {}), C.get(-1, {})
        compare(f"split early − none, {names[k]}", A, B)
        cost[k] = {s: J(A[s]) - J(B[s]) for s in A if s in B}

    def inter(k: str) -> Interval:
        """Return the interaction of counter k: its split cost minus the no-counter split cost, by seed."""
        return ci([cost[k][s] - cost["base"][s] for s in cost[k] if s in cost["base"]])

    print(f"  PRIMARY (pre-registered): four axes − no counter, interaction {fmt_ci(inter('ax4'))}")
    print(f"  Secondary: reserve − no counter, interaction {fmt_ci(inter('res2'))}")
    print("  Each counter's own cost, no feint (counter − baseline):")
    for k in ("ax4", "res2"):
        compare(f"{names[k]} − 3 axes, no feint", arms[k].get(-1, {}), arms["base"].get(-1, {}))
    print("  The split's range (no counter; 0.6 is section 33's):")
    for k in ("at03", "base", "at08"):
        c = list(cost[k].values())
        print(f"   {names[k] if k != 'base' else 'split at 0.6':<18} ΔJ(10) {fmt_ci(ci(c))}")


def first_screen_from(r: Row) -> str | None:
    """Return the order the first screen decision of a fight replaced (None: never screened, or no log)."""
    for x in r.get("decisions") or []:
        if x["to"] == "screen":
            return x["from"]
    return None


def s6c(d: str) -> None:
    """Print study S6c: forward escort and earlier trigger against none, and C1's tempo cost.

    C1 (swarm only) holds the primary, forward escort − none. C2 (late swarm with raiders) is also split by
    the order the first screen replaced, defend or attack. The tempo cost re-runs C1 fights from the first
    screen order with that order moved by 0 s (must reproduce the fight) and by +3 s.
    """
    print("S6c. Leaving defend for the screen: forward escort (0.5) and earlier trigger (+700 m) vs none")
    for c, seeds in (("c1", "33001–33400, swarm only"), ("c2", "33401–33800, late swarm with raiders")):
        # sweep = forward-escort share (0 = none) in F; trigger distance offset in m in T.
        F, T = by_sweep(rows(d, f"s6c_{c}_fwd_")), by_sweep(rows(d, f"s6c_{c}_trig_"))
        none = F.get(0, {})
        escort = F.get(0.5, {})
        out = count((r.get("forwardUpdates") or 0) > 0 for r in escort.values())
        print(f"  {c.upper()} (seeds {seeds}); fights with a forward escort out: {out}/{len(escort)}")
        prim = compare("forward escort − none", F.get(0.5, {}), none)
        compare("earlier trigger − none", T.get(700, {}), none)
        if c == "c1" and prim:
            print(
                f"  PRIMARY (pre-registered, C1): forward escort − none {fmt_ci(prim)} → "
                f"{'confirmed' if prim[2] < 0 else 'not confirmed'}"
            )
        if c == "c2":
            for origin in ("defend", "attack"):
                keep = {s for s, r in none.items() if first_screen_from(r) == origin}
                print(f"   first screen replaced {origin} ({len(keep)} fights):")
                compare(
                    "  forward escort − none",
                    {s: r for s, r in F.get(0.5, {}).items() if s in keep},
                    {s: none[s] for s in keep},
                )
                compare(
                    "  earlier trigger − none",
                    {s: r for s, r in T.get(700, {}).items() if s in keep},
                    {s: none[s] for s in keep},
                )
    by: dict[Any, BySeed] = defaultdict(dict)  # seed → {dt: row}; dt None is the factual fight
    for r in rows(d, "s6c_c1_tempo_"):
        by[r["seed"]][r["dt"]] = r
    ss = [s for s, v in by.items() if all(k in v for k in (None, 0, 3))]
    if ss:
        same = count((J(by[s][0]), by[s][0]["time"]) == (J(by[s][None]), by[s][None]["time"]) for s in ss)
        print(f"  C1 tempo cost (seeds 33001–33200, {len(ss)} fights; Δt = 0 reproduces {same}):")
        compare("first screen +3 s − 0", {s: by[s][3] for s in ss}, {s: by[s][0] for s in ss})


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"s6a": [s6a], "s6b": [s6b], "s6c": [s6c], "all": [s6a, s6b, s6c]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
