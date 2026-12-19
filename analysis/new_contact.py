#!/usr/bin/env python3
"""New-contact split for staggered attacks (NumPy, SciPy).

Usage: python3 analysis/new_contact.py [robust|choose|test2] DIR

  DIR          pre-registered test and replication (lab spawn distance)
  robust DIR   grace × contact range at game spawn distances (training)
  choose DIR   print "G C" of the chosen variant
  test2 DIR    test of the chosen variant on fresh seeds

Rule: timing only (overlap 6 s, horizon 15 s, no size filter; FINDINGS §21) plus new contact:
a group at least half of whose locusts were first seen more than G = 2 s after the fight's
first contact gets its own disk at once. G was fixed before running; there is no training step.
DIR holds fix_<scen>_b*.json (splitRule 0 single, 3 threat-aware, 4 urgency split),
nc_<scen>_b*.json (splitFilter 6; sweep G = 0 timing only, 2 new contact) and
nct_<scen>_b*.json (splitFilter 7 = threat-aware, G = 2). Seeds 9001–9160.
Pre-registered primary: new contact − timing only, ΔJ(10), pooled over the staggered
scenarios (5, 10, 15, 20 s). J(λ) = pilot damage + λ·drones lost.
"""

import os
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable
from typing import Any

import numpy as np
from labdata import BySeed, J, Row, fmt_ci, load_by_sweep, lost, read_text

from statkit import Interval, count, mean, mean_ci, sign_p

Policies = dict[str, dict[str, BySeed]]
"""{policy: {scenario: {seed: row}}}."""

SCEN = ["A8", "A12", "A18", "E", "C", "D", "S5", "B", "S15", "S20"]
STAG = ("S5", "B", "S15", "S20")
"""Staggered attacks: three groups arriving 5, 10, 15 or 20 s apart."""
SIMUL = ("A8", "A12", "A18", "E", "C", "D")
"""Attacks whose groups arrive together."""
STAGGER = {"A12": 0, "S5": 5, "B": 10, "S15": 15, "S20": 20}
"""Arrival stagger (s) of the 3-group, 12-drone scenarios, for the stagger curve."""
NAMES = [
    "single",
    "urgency split",
    "threat-aware",
    "timing only",
    "new contact",
    "threat-aware + new contact",
]
"""Policies in table order."""


def ci(x: Iterable[float]) -> Interval:
    """Return the mean with a 95% normal-approximation confidence interval (±Z975 SE): (mean, low, high).

    A single value gives the point itself as its interval (this study's published method).
    """
    return mean_ci(x, single="zero")


def cmp(P: Policies, a: str, b: str, ss: Iterable[str], label: str) -> None:
    """Print one paired comparison a − b over scenarios ss, paired by (scenario, seed).

    Δdamage, Δdrones lost and ΔJ(10) with 95% intervals, and pilots saved / lost with an exact sign test.
    """
    units = [(s, x) for s in ss for x in P[a][s] if x in P[b][s]]
    dD = ci([P[a][s][x]["leaderDamage"] - P[b][s][x]["leaderDamage"] for s, x in units])
    dL = ci([P[a][s][x]["dronesLost"] - P[b][s][x]["dronesLost"] for s, x in units])
    dJ = ci([J(P[a][s][x]) - J(P[b][s][x]) for s, x in units])
    sa = count(lost(P[b][s][x]) and not lost(P[a][s][x]) for s, x in units)  # pilots saved by a
    sb = count(lost(P[a][s][x]) and not lost(P[b][s][x]) for s, x in units)  # pilots lost by a
    print(
        f"   {label:<52} n = {len(units):4}  Δdamage {fmt_ci(dD)}  Δdrones lost {fmt_ci(dL, 2)}"
        f"  ΔJ(10) {fmt_ci(dJ)}"
        f"  pilot saved/lost {sa}/{sb} (p = {sign_p(sa, sb):.3f})"
    )


def outcome(r: Row) -> tuple[Any, Any, Any]:
    """Return a fight's (pilot damage, drones lost, duration): equal tuples mean the policies acted alike."""
    return r["leaderDamage"], r["dronesLost"], r["time"]


def main(d: str) -> None:
    """Print the pre-registered test and replication of the new-contact split at the lab spawn distance.

    Builds P = {policy: {scenario: {seed: row}}} for the fixed policies, timing only and new contact, and
    prints per-scenario pilot damage / drones lost, the primary paired comparison (new contact − timing only,
    staggered scenarios) and the secondary ones, the stagger curve, the best policy by λ, and the replication
    on seeds 10001–10160 if its files are present.
    """
    P0: Policies = defaultdict(dict)
    for s in SCEN:
        fx, nc, nt = (
            load_by_sweep(d, f"fix_{s}_"),
            load_by_sweep(d, f"nc_{s}_"),
            load_by_sweep(d, f"nct_{s}_"),
        )
        for code, n in ((0, "single"), (3, "threat-aware"), (4, "urgency split")):
            if code in fx:
                P0[n][s] = fx[code]
        if 0 in nc:
            P0["timing only"][s] = nc[0]
        if 2 in nc:
            P0["new contact"][s] = nc[2]
        if 2 in nt:
            P0["threat-aware + new contact"][s] = nt[2]
    P = {k: v for k, v in P0.items() if all(s in v for s in SCEN)}  # policies run in every scenario
    if "new contact" not in P:
        print("incomplete")
        return
    print(
        f"New-contact split, seeds 9001–9160 ({len(P['new contact']['A12'])} per scenario)."
        " Pilot damage / drones lost; J(10) pooled"
    )
    print(
        f"   {'policy':<28}"
        + "".join(f"{s:>15}" for s in SCEN)
        + f"{'staggered':>15}{'simult.':>15}{'J10 stag':>9}{'J10 all':>9}"
    )

    def pooled(policy: str, scenarios: Iterable[str]) -> list[Row]:
        """Return all fights of one policy over the given scenarios, scenario by scenario."""
        return [r for s in scenarios for r in P[policy][s].values()]

    def damage_lost(rs: list[Row]) -> str:
        """Return mean pilot damage / mean drones lost over the fights rs, formatted for the table."""
        return f"{mean([r['leaderDamage'] for r in rs]):>8.1f} /{mean([r['dronesLost'] for r in rs]):5.2f}"

    for k in NAMES:
        if k not in P:
            continue
        print(
            f"   {k:<28}"
            + "".join(damage_lost(list(P[k][s].values())) for s in SCEN)
            + damage_lost(pooled(k, STAG))
            + damage_lost(pooled(k, SIMUL))
            + f"{mean([J(r) for r in pooled(k, STAG)]):>9.1f}{mean([J(r) for r in pooled(k, SCEN)]):>9.1f}"
        )

    print("\nPrimary (pre-registered): new contact − timing only, staggered scenarios")
    cmp(P, "new contact", "timing only", STAG, "new contact − timing only, staggered")
    print("Secondary:")
    # With simultaneous arrivals no group is a late contact, so the rule should change nothing.
    same = count(
        outcome(P["new contact"][s][x]) == outcome(P["timing only"][s][x])
        for s in SIMUL
        for x in P["new contact"][s]
    )
    print(
        f"   simultaneous scenarios: new contact identical to timing only in {same}"
        f"/{int(np.sum([len(P['new contact'][s]) for s in SIMUL]))} engagements"
    )
    cmp(P, "new contact", "timing only", SIMUL, "new contact − timing only, simultaneous")
    cmp(P, "new contact", "urgency split", STAG, "new contact − urgency split, staggered")
    cmp(P, "new contact", "urgency split", SCEN, "new contact − urgency split, all")
    cmp(P, "new contact", "threat-aware", SCEN, "new contact − threat-aware, all")
    cmp(
        P,
        "threat-aware + new contact",
        "threat-aware",
        STAG,
        "threat-aware + new contact − threat-aware, staggered",
    )
    cmp(P, "timing only", "urgency split", STAG, "timing only − urgency split, staggered")
    print("\nPer staggered scenario, new contact − timing only:")
    for s in STAG:
        cmp(P, "new contact", "timing only", (s,), f"   stagger {STAGGER[s]} s")
    print("\nStagger curve (3 groups, 12 drones): pilot damage / drones lost / pilot lost")
    for k in NAMES:
        if k in P:
            parts = []
            for s in ("A12", "S5", "B", "S15", "S20"):
                rs = list(P[k][s].values())
                parts.append(
                    f"   {STAGGER[s]:>2} s: {mean([r['leaderDamage'] for r in rs]):5.1f}"
                    f" / {mean([r['dronesLost'] for r in rs]):4.2f} / {mean([lost(r) for r in rs]):3.0%}"
                )
            print(f"   {k:<28}" + "".join(parts))
    print("\nBest policy by J(λ), staggered pooled vs simultaneous pooled:")
    for lam in (0, 5, 10, 20, 40):
        for grp, ss in (("staggered", STAG), ("simultaneous", SIMUL)):
            js = {k: mean([J(r, lam) for s in ss for r in P[k][s].values()]) for k in NAMES if k in P}
            b = min(js, key=lambda k: js[k])
            print(
                f"   λ = {lam:>2}, {grp:<12} best {b:<28} J {js[b]:6.1f}  "
                f" (new contact {js['new contact']:6.1f},"
                f" timing only {js['timing only']:6.1f}, urgency {js['urgency split']:6.1f})"
            )

    # Replication on seeds 10001–10160 (staggered scenarios only; rep_nc_ / rep_nct_, sweep G = 0 / 2).
    R: Policies = defaultdict(dict)
    for s in STAG:
        a, b2 = load_by_sweep(d, f"rep_nc_{s}_"), load_by_sweep(d, f"rep_nct_{s}_")
        if 0 in a and 2 in a:
            R["timing only"][s], R["new contact"][s] = a[0], a[2]
        if 0 in b2 and 2 in b2:
            R["threat-aware"][s], R["threat-aware + new contact"][s] = b2[0], b2[2]
    if all(
        len(R[k]) == len(STAG)
        for k in ("timing only", "new contact", "threat-aware", "threat-aware + new contact")
    ):
        print(
            "\nReplication, seeds 10001–10160, staggered scenarios"
            f" ({len(R['new contact']['B'])} per scenario):"
        )
        cmp(R, "new contact", "timing only", STAG, "new contact − timing only, staggered")
        cmp(
            R,
            "threat-aware + new contact",
            "threat-aware",
            STAG,
            "threat-aware + new contact − threat-aware, staggered",
        )
        for s in STAG:
            cmp(R, "new contact", "timing only", (s,), f"   stagger {STAGGER[s]} s")


# ---- Robustness at game spawn distances (FINDINGS §24, follow-up) ----
# DIR holds r<R>_<scen>_b*.json (threat-aware base, sweep G = 0 off / 2, contact range 2500),
# g_r<R>_c<C>_<scen>_b*.json (sweep G; contact range C), seeds 11001–11080 (training), and
# t_r<R>_<scen>_b*.json (sweep 0 / chosen G at the chosen C), seeds 12001–12160 (test).
SPAWN = (2200, 2600)
"""swarmRange values (m) of the robustness study (about 3.0 and 3.4 km from the pilot)."""
VARIANTS = [(2, 2500), (4, 2500), (6, 2500), (2, 4000), (4, 4000), (6, 4000)]
"""Candidate variants (grace G in s, contact range in m), in tie-break order."""

Variant = tuple[int, int] | str
"""A robustness cell's rule: a variant (G, contact range), or 'off'."""


def robust_cells(d: str) -> dict[tuple[int, Variant], dict[str, BySeed]]:
    """Return {(R, variant or 'off'): {scenario: {seed: row}}} of the training runs, complete cells only."""
    C: dict[tuple[int, Variant], dict[str, BySeed]] = defaultdict(dict)
    for R in SPAWN:
        for s in SCEN:
            a = load_by_sweep(d, f"r{R}_{s}_")
            if 0 in a:
                C[(R, "off")][s] = a[0]
            if 2 in a:
                C[(R, (2, 2500))][s] = a[2]
            for c in (2500, 4000):
                g = load_by_sweep(d, f"g_r{R}_c{c}_{s}_")
                for G, rows in g.items():
                    C[(R, (G, c))][s] = rows
    return {k: v for k, v in C.items() if all(s in v for s in SCEN)}


def choose(d: str, quiet: bool = False) -> tuple[tuple[int, int], dict[tuple[int, int], float]]:
    """Pick the variant (grace G, contact range) with the lowest pooled J(10) on the training seeds.

    Prints 'G C' unless quiet. Returns (best variant, {variant: pooled J}); only variants run at both spawn
    distances compete, and ties go to the earlier variant of VARIANTS.
    """
    C = robust_cells(d)
    pooled = {
        v: mean([J(r) for R in SPAWN for s in SCEN for r in C[(R, v)][s].values()])
        for v in VARIANTS
        if all((R, v) in C for R in SPAWN)
    }
    best = min(pooled, key=lambda v: pooled[v])
    if not quiet:
        print(best[0], best[1])
    return best, pooled


def robust(d: str) -> None:
    """Print the training grid of grace × contact range at longer spawn distances and the chosen variant.

    Per variant: its pooled J(10), and ΔJ(10) against the rule off at each distance, for simultaneous and
    staggered attacks.
    """
    C = robust_cells(d)
    best, pooled = choose(d, quiet=True)
    off = mean([J(r) for R in SPAWN for s in SCEN for r in C[(R, "off")][s].values()])
    print(
        "Robustness at game spawn distances (threat-aware base; training seeds 11001–11080)."
        f" Pooled J(10): off {off:.1f}"
    )
    for v in VARIANTS:
        if v not in pooled:
            continue
        parts = []
        for R in SPAWN:
            for grp, ss in (("simult.", SIMUL), ("stagg.", STAG)):
                units = [(s, x) for s in ss for x in C[(R, v)][s] if x in C[(R, "off")][s]]
                dj = ci([J(C[(R, v)][s][x]) - J(C[(R, "off")][s][x]) for s, x in units])
                parts.append(f"{R} m {grp} {fmt_ci(dj)}")
        print(
            f"   G {v[0]} s, contact range {v[1]} m: pooled J(10) {pooled[v]:.1f};  ΔJ(10) vs off: "
            + ";  ".join(parts)
        )
    print(f"   chosen: G {best[0]} s, contact range {best[1]} m")


def test2(d: str) -> None:
    """Print the test of the chosen variant on fresh seeds (12001–12160) at each spawn distance.

    The chosen "G C" is read from DIR/choice.txt. Per distance (1500, 2200 and 2600 m) and scenario group:
    new contact − off. Then the pre-registered primary, ΔJ(10) pooled over 2200 and 2600 m and all scenarios.
    """
    ch = read_text(os.path.join(d, "choice.txt")).split()
    G, Cr = int(ch[0]), int(ch[1])
    print(f"Test, seeds 12001–12160: new contact (G {G} s, contact range {Cr} m) − off, threat-aware base")
    for R in (1500, 2200, 2600):
        T = {s: load_by_sweep(d, f"t_r{R}_{s}_") for s in SCEN}
        if not all(0 in T[s] and G in T[s] for s in SCEN):
            print(f"   {R} m incomplete")
            continue
        for grp, ss in (("all", SCEN), ("simultaneous", SIMUL), ("staggered", STAG)):
            units = [(s, x) for s in ss for x in T[s][G] if x in T[s][0]]
            dD = ci([T[s][G][x]["leaderDamage"] - T[s][0][x]["leaderDamage"] for s, x in units])
            dL = ci([T[s][G][x]["dronesLost"] - T[s][0][x]["dronesLost"] for s, x in units])
            dJ = ci([J(T[s][G][x]) - J(T[s][0][x]) for s, x in units])
            same = count(
                (T[s][G][x]["leaderDamage"], T[s][G][x]["time"])
                == (T[s][0][x]["leaderDamage"], T[s][0][x]["time"])
                for s, x in units
            )
            sa = count(lost(T[s][0][x]) and not lost(T[s][G][x]) for s, x in units)
            sb = count(lost(T[s][G][x]) and not lost(T[s][0][x]) for s, x in units)
            print(
                f"   spawn {R} m, {grp:<12} n = {len(units):4}  Δdamage {fmt_ci(dD)}"
                f"  Δdrones lost {fmt_ci(dL, 2)}"
                f"  ΔJ(10) {fmt_ci(dJ)}  identical {same}"
                f"  pilot saved/lost {sa}/{sb} (p = {sign_p(sa, sb):.3f})"
            )
    units3 = [(R, s, x) for R in SPAWN for s in SCEN for x in load_by_sweep(d, f"t_r{R}_{s}_").get(G, {})]
    TT = {(R, s): load_by_sweep(d, f"t_r{R}_{s}_") for R in SPAWN for s in SCEN}
    dJ = ci([J(TT[(R, s)][G][x]) - J(TT[(R, s)][0][x]) for R, s, x in units3])
    print(
        "   PRIMARY (pre-registered): pooled over 2200 and 2600 m, all scenarios,"
        f" n = {len(units3)}: ΔJ(10) {fmt_ci(dJ)}"
    )


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds: dict[str, Callable[..., object]] = {"choose": choose, "robust": robust, "test2": test2}
    if a and a[0] in cmds:
        cmds[a[0]](*a[1:])
    elif a:
        main(a[0])
    else:
        print(__doc__)
