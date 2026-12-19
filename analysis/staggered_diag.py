#!/usr/bin/env python3
"""Why the new-contact gain vanishes at game spawn distances: per-group diagnostic (NumPy, SciPy).

Usage: python3 analysis/staggered_diag.py DIR [PREFIX SPAWNS]

PREFIX and SPAWNS (comma-separated swarmRange values) select other runs with the same layout, e.g.
`.smoke/grs a1_r 1000,1400,1800` for the game-range study A1 (FINDINGS §25, §29).

DIR holds d_r<R>_<scen>_b*.json: the new-contact test (seeds 12001–12160, threat-aware base,
sweep splitNewContact 0 = off, 4 = on), rerun with the Swarm Lab's read-only per-group logging
(row['diag']). Groups: k = 0 launches at t = 0, k = 1 and 2 launch k·stagger s later, each
swarmRange m from where the pilot is at launch. Per group: spawn, first-seen (a locust within
2500 m), first-covered (≥ 3 screening drones with their axis within 45° of its bearing) and
arrival (a locust within 300 m of the pilot) times; screening drones on its bearing at
arrival; the angle between its bearing at arrival and group 0's (offAxis); pilot damage it did.

Each group record (row['diag']['groups'][k]) has spawnT, seenT, coverT, arriveT (s; None if never reached),
cover (mean screening drones on its bearing while inbound; None if never inbound), coverArrive, offAxis (°;
None if it never arrived) and dmg; row['diag']['dmgRaider'] is the pilot damage done by raiders.
"""

import sys
from collections import defaultdict
from collections.abc import Callable
from typing import Any

import numpy as np
from labdata import BySeed, J, Row, fmt_ci, load_by_sweep

from statkit import Interval, mean, mean_ci, total

Group = dict[str, Any]
"""One locust group's diagnostic record (see the module docstring)."""

SCEN = [("A12", 0), ("S5", 5), ("B", 10), ("S15", 15), ("S20", 20)]
"""Scenarios as (file tag, stagger s): A12 is the simultaneous attack (no late groups)."""
SPAWN: tuple[int, ...] = (1500, 2200, 2600)
"""swarmRange values (m) of the runs (set from the command line)."""
PREFIX = "d_r"  # file prefix before the swarmRange value (set from the command line)
LATE = (1, 2)
"""The late groups' indices k."""


def load(d: str, R: int, s: str) -> dict[Any, BySeed]:
    """Return the trials of spawn setting R and scenario s: {sweep (new contact 0 or 4): {seed: row}}."""
    return load_by_sweep(d, f"{PREFIX}{R}_{s}_")


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation confidence interval (±Z975 SE): (mean, low, high).

    A single value gives the point itself as its interval; an empty list gives NaNs.
    """
    return mean_ci(x, single="zero")


def G(r: Row) -> list[Group]:
    """Return the per-group diagnostic records of a trial row (empty if the row has none)."""
    return (r.get("diag") or {}).get("groups", [])


def late(rows: BySeed, xs: list[Any], f: Callable[[Group], float]) -> list[float]:
    """Return f(group) for every late group (k = 1, 2) of the paired seeds xs that arrived and was covered."""
    return [
        f(G(rows[x])[k])
        for x in xs
        for k in LATE
        if len(G(rows[x])) > k
        and G(rows[x])[k]["arriveT"] is not None
        and G(rows[x])[k]["coverT"] is not None
    ]


def lead(g: Group) -> float:
    """Return a covered group's lead time: its arrival time minus the time it was first covered (s)."""
    return float(g["arriveT"] - g["coverT"])


def cover_at_arrival(g: Group) -> float:
    """Return the number of screening drones on a group's bearing when it arrived."""
    return float(g["coverArrive"])


def late_damage(rows: BySeed, x: Any) -> float:
    """Return the pilot damage done by the late groups (k = 1, 2) of seed x."""
    return total(G(rows[x])[k]["dmg"] for k in LATE if len(G(rows[x])) > k)


def group0_damage(r: Row) -> float:
    """Return the pilot damage done by group 0 (0 if the row has no group records)."""
    return float(G(r)[0]["dmg"]) if G(r) else 0


def mean_cover(rows: BySeed, xs: list[Any]) -> float:
    """Return the mean inbound cover of the late groups of seeds xs (groups never inbound are left out)."""
    return mean(
        [
            G(rows[x])[k]["cover"]
            for x in xs
            for k in LATE
            if len(G(rows[x])) > k and G(rows[x])[k]["cover"] is not None
        ]
    )


def main(d: str) -> None:
    """Print the four diagnostic tables.

    1. pilot damage by source (rule off); 2. late-group timing (rule off); 3. late-group coverage, rule on −
    off; 4. late-group damage by arrival direction relative to group 0 (rule off).
    """
    D = {(R, s): load(d, R, s) for R in SPAWN for s, _ in SCEN}
    n = len(D[(SPAWN[-1], "B")].get(0, {}))
    print(
        f"Per-group diagnostic, files {PREFIX}*, swarmRange {', '.join(map(str, SPAWN))} ({n} per cell),"
        " threat-aware base, 12 drones, 48 locusts in 3 groups"
    )

    print("\n1. Where the pilot's damage comes from (rule off): mean pilot damage by source")
    print(
        f"   {'spawn':>6} {'attack':<6} {'total':>6} {'raiders':>8}"
        f" {'group 0':>8} {'group 1':>8} {'group 2':>8}"
    )
    for R in SPAWN:
        for s, _ in SCEN:
            rows = list(D[(R, s)][0].values())
            gd = [mean([G(r)[k]["dmg"] if len(G(r)) > k else 0 for r in rows]) for k in range(3)]
            print(
                f"   {R:>6} {s:<6} {mean([r['leaderDamage'] for r in rows]):6.1f}"
                f" {mean([r['diag']['dmgRaider'] for r in rows]):8.1f}" + "".join(f"{x:8.1f}" for x in gd)
            )

    print(
        "\n2. Late groups (k = 1, 2), rule off: timing. Seen delay = first seen − launch;"
        " the share already in view at launch"
    )
    print(
        "   'before g0' = share first seen before group 0 has arrived; warning = arrival − first seen;"
        " offAxis = angle from group 0's bearing"
    )
    print(
        f"   {'spawn':>6} {'attack':<6} {'seen delay':>10} {'in view':>8} {'before g0':>10} {'arrive':>7}"
        f" {'warning':>8} {'offAxis':>8} {'>90°':>6}"
    )
    for R in SPAWN:
        for s, dt in SCEN:
            if not dt:
                continue
            # (row, late group, group 0) for every late group that was launched.
            L = [
                (r, G(r)[k], G(r)[0])
                for r in D[(R, s)][0].values()
                for k in LATE
                if len(G(r)) > k and G(r)[k]["spawnT"] is not None
            ]
            seen = [g for _, g, _ in L if g["seenT"] is not None]
            arr = [g for g in seen if g["arriveT"] is not None]
            seen_delay = mean([g["seenT"] - g["spawnT"] for g in seen])
            in_view = mean([g["seenT"] - g["spawnT"] < 0.15 for g in seen])  # seen within 0.15 s of launch
            before_g0 = mean(
                [
                    g0["arriveT"] is None or g["seenT"] < g0["arriveT"]
                    for _, g, g0 in L
                    if g["seenT"] is not None
                ]
            )
            off_axis = [g["offAxis"] for g in arr if g["offAxis"] is not None]
            print(
                f"   {R:>6} {s:<6} {seen_delay:9.1f}s {in_view:8.0%} {before_g0:10.0%}"
                f" {len(arr) / max(1, len(L)):7.0%} {mean([g['arriveT'] - g['seenT'] for g in arr]):7.1f}s"
                f" {mean(off_axis):7.0f}° {mean([a > 90 for a in off_axis]):6.0%}"
            )

    print("\n3. Late groups: coverage, rule on − rule off (paired by seed and group)")
    print(
        "   lead = arrival − first covered (s); cover = mean screening drones on its bearing while inbound;"
        " at arrival = drones on its bearing then"
    )
    print(
        f"   {'spawn':>6} {'attack':<6} {'lead off':>9} {'lead on':>8} {'cover off':>10} {'cover on':>9}"
        f" {'arr. off':>9} {'arr. on':>8} {'Δ late-group dmg':>22} {'Δ group-0 dmg':>20} {'ΔJ(10)':>20}"
    )
    for R in SPAWN:
        for s, dt in SCEN:
            if not dt:
                continue
            off, on = D[(R, s)][0], D[(R, s)].get(4, {})
            xs = [x for x in on if x in off]  # seeds run with the rule both off and on
            d_late = ci([late_damage(on, x) - late_damage(off, x) for x in xs])
            d_g0 = ci([group0_damage(on[x]) - group0_damage(off[x]) for x in xs])
            d_j = ci([J(on[x]) - J(off[x]) for x in xs])
            print(
                f"   {R:>6} {s:<6} {mean(late(off, xs, lead)):8.1f}s {mean(late(on, xs, lead)):7.1f}s"
                f" {mean_cover(off, xs):10.1f} {mean_cover(on, xs):9.1f}"
                f" {mean(late(off, xs, cover_at_arrival)):9.1f} {mean(late(on, xs, cover_at_arrival)):8.1f}"
                f" {fmt_ci(d_late):>22} {fmt_ci(d_g0):>20} {fmt_ci(d_j):>20}"
            )

    print("\n4. Late-group pilot damage (rule off) by arrival direction relative to group 0")
    print(
        f"   {'spawn':>6} {'≤ 45°':>14} {'45–90°':>14} {'90–135°':>14} {'> 135°':>14}"
        "   (mean damage per arriving group, share of groups)"
    )
    for R in SPAWN:
        B: dict[int, list[float]] = defaultdict(list)  # direction bin 0–3 → damage per arriving late group
        for s, dt in SCEN:
            if not dt:
                continue
            for r in D[(R, s)][0].values():
                for k in LATE:
                    if len(G(r)) > k and G(r)[k]["offAxis"] is not None:
                        a = G(r)[k]["offAxis"]
                        B[0 if a <= 45 else 1 if a <= 90 else 2 if a <= 135 else 3].append(G(r)[k]["dmg"])
        tot = int(np.sum([len(v) for v in B.values()])) or 1
        print(f"   {R:>6}" + "".join(f"{mean(B[i]):8.1f} ({len(B[i]) / tot:3.0%})" for i in range(4)))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        PREFIX, SPAWN = sys.argv[2], tuple(int(x) for x in sys.argv[3].split(","))
    if len(sys.argv) in (2, 4):
        main(sys.argv[1])
    else:
        print(__doc__)
