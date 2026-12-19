#!/usr/bin/env python3
"""Seventh batch: the opening hold in the game's waves, how the early split hurts, counters for a late wing.

Usage: python3 analysis/followups_s7.py {s7a|s7b|s7c|all} DIR

  s7a   game waves: no hold vs mode 1 (default) vs mode 2; Swarm Lab check
  s7b   the early split traced group by group (descriptive)
  s7c   forward escort and earlier trigger with degraded comms and τ = 2 s
  all   all three

DIR is .smoke/s7. Pre-registered in docs/PREREGISTRATION.md (seventh batch, 2026-11-30); results in FINDINGS
§35. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. NumPy and
SciPy (statkit.py).
"""

import sys
from collections import defaultdict

import labdata
import numpy as np
from labdata import BySeed, J, Row, by_sweep, fmt_ci, lateness, lost, rows

from statkit import Interval, count, mean, mean_ci


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    The interval is NaN for fewer than two values (the published method of this batch).
    """
    return mean_ci(x)


def compare(label: str, A: BySeed, B: BySeed) -> Interval | None:
    """Print the paired comparison A − B (labdata.compare, this batch's label width); return ΔJ."""
    return labdata.compare(label, A, B, width=40)


def s7a(d: str) -> None:
    """Print study S7a, the opening hold in the game's own waves, with the Swarm Lab check and the decision.

    Game runs (rows s7a_game_*) carry the hold h and its mode: no hold (0, 0), 6 s mode 1 (the default: hold
    only while no locust is in track range) and 6 s mode 2. Primary: mode 2 − mode 1. Mode 2 is adopted only
    if the primary is confirmed and both Swarm Lab checks stay below +3 (or show no change at all).
    """
    A: dict[tuple[float, int], BySeed] = defaultdict(dict)  # (hold, mode) → {seed: row}
    for r in rows(d, "s7a_game_"):
        A[(r["h"], r["mode"])][r["seed"]] = r
    none, m1, m2 = A.get((0, 0), {}), A.get((6, 1), {}), A.get((6, 2), {})
    print(
        "S7a. The game's own waves (Waves.js, normal), 8 drones, AI pilot, to wave 3 cleared or 300 s; "
        "seeds 34001–34400"
    )
    for name, R in (("no hold", none), ("6 s, mode 1 (default)", m1), ("6 s, mode 2", m2)):
        if R:
            rs = list(R.values())
            print(
                f"   {name:<22} J(10) {mean([J(r) for r in rs]):6.1f}"
                f"  pilot lost {mean([lost(r) for r in rs]):5.1%}"
                f"  cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}"
                f"  holds per run {mean([r['holds'] for r in rs]):.2f}  (n {len(rs)})"
            )
    # Mode 1 rarely applies in the game (a locust is usually in track range), so most runs should match.
    same = count((J(m1[s]), m1[s]["time"]) == (J(none[s]), none[s]["time"]) for s in m1 if s in none)
    print(f"   mode 1 identical to no hold in {same}/{len([s for s in m1 if s in none])} runs")
    prim = compare("mode 2 − mode 1 (PRIMARY)", m2, m1)
    compare("mode 2 − no hold", m2, none)
    ok = []  # one entry per lab check: upper bound below +3, or no change at all
    print("  Swarm Lab check (seeds 34401–34600), mode 2 − mode 1:")
    for k, name in (("late", "late swarm"), ("raid", "raiders only")):
        C = by_sweep(rows(d, f"s7a_lab_{k}_"))
        dj = compare(name, C.get(2, {}), C.get(1, {}))
        ok.append(dj is not None and (dj[2] < 3 or all(x == 0 for x in dj)))
    if prim:
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )
        print(f"  DECISION RULE: {'ADOPT mode 2' if prim[2] < 0 and all(ok) else 'keep mode 1'}")


def group(r: Row, k: int) -> Row | None:
    """Return locust group k of a row's per-group diagnostic (row['diag']['groups']), or None."""
    G = (r.get("diag") or {}).get("groups") or []
    return G[k] if k < len(G) else None


def column(R: BySeed, k: int, key: str) -> list[float]:
    """Return the values of one per-group field of group k over the rows that have it."""
    out = []
    for r in R.values():
        x = group(r, k)
        if x and x.get(key) is not None:
            out.append(x[key])
    return out


def s7b(d: str) -> None:
    """Print study S7b, the early split traced group by group, split against none (descriptive).

    Per locust group: its size, the pilot damage it did, screening drones on its bearing while inbound and at
    arrival, its arrival time, how far off group 0's axis it arrived, and locusts killed by drones. With the
    early split, the last group is two: group 2 stayed on its axis, group 3 re-routed.
    """
    C = by_sweep(rows(d, "s7b_"))
    none, split = C.get(-1, {}), C.get(0, {})
    print(
        "S7b. The early split traced by group (seeds 30001–30160, 32001–32160); "
        "group 3 = the half that re-routed"
    )
    compare("split early − none", split, none)
    print(
        f"   {'group':<34} {'n':>5} {'pilot dmg':>10} {'cover inbound':>14} {'cover at arrival':>17}"
        f" {'arrives (s)':>12} {'off axis °':>11} {'killed by drones':>17}"
    )
    for label, R, k in (
        ("none: group 0", none, 0),
        ("none: group 1", none, 1),
        ("none: group 2 (whole)", none, 2),
        ("split: group 0", split, 0),
        ("split: group 1", split, 1),
        ("split: group 2 (stayed)", split, 2),
        ("split: group 3 (re-routed)", split, 3),
    ):
        n = column(R, k, "n")
        if not n:
            continue
        # Mean of each per-group field over the rows that have it, formatted; "—" when no row has it.
        cells = {
            key: column(R, k, key)
            for key in ("dmg", "cover", "coverArrive", "arriveT", "offAxis", "killedDrone")
        }
        m = {key: f"{mean(v):.2f}" if v else "—" for key, v in cells.items()}
        print(
            f"   {label:<34} {mean(n):5.1f} {m['dmg']:>10} {m['cover']:>14} {m['coverArrive']:>17}"
            f" {m['arriveT']:>12} {m['offAxis']:>11} {m['killedDrone']:>17}"
        )
    # The last group's damage: with the split it is groups 2 + 3, without it group 2 alone.
    d2 = []
    for s in split:
        a2, a3, b2 = group(split[s], 2), group(split[s], 3), group(none[s], 2) if s in none else None
        if a2 and a3 and b2:
            d2.append(a2["dmg"] + a3["dmg"] - b2["dmg"])
    print(f"   pilot damage from the last group's locusts, split − none: {fmt_ci(ci(d2))} (n {len(d2)})")
    for k in (0, 1):
        dk = []
        for s in split:
            a, b = group(split[s], k), group(none[s], k) if s in none else None
            if a and b:
                dk.append(a["dmg"] - b["dmg"])
        print(f"   pilot damage from group {k}, split − none: {fmt_ci(ci(dk))}")


def s7c(d: str) -> None:
    """Print study S7c, counters with degraded comms and τ = 2 s: each arm's lateness, and the primary.

    sweep = forward-escort share (0 = none) in the fwd rows, trigger distance offset (m) in the trig rows.
    Primary (pre-registered): forward escort − none.
    """
    F, T = by_sweep(rows(d, "s7c_fwd_")), by_sweep(rows(d, "s7c_trig_"))
    none = F.get(0, {})
    print("S7c. Swarm only (32 locusts at 25 s), degraded comms, τ = 2 s; seeds 35001–35400")
    for name, R in (
        ("none", none),
        ("forward escort 0.5", F.get(0.5, {})),
        ("earlier trigger +700 m", T.get(700, {})),
    ):
        lt = [x for x in (lateness(r) for r in R.values()) if x is not None]
        if R:
            rs = list(R.values())
            late = (
                f"  screen on station − arrival: median {np.median(lt):+.1f} s,"
                f" late in {count(x > 0 for x in lt)}/{len(lt)}"
                if lt
                else ""
            )
            print(
                f"   {name:<24} J(10) {mean([J(r) for r in rs]):6.1f}"
                f"  pilot lost {mean([lost(r) for r in rs]):5.1%}" + late
            )
    prim = compare("forward escort − none (PRIMARY)", F.get(0.5, {}), none)
    compare("earlier trigger − none", T.get(700, {}), none)
    if prim:
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"s7a": [s7a], "s7b": [s7b], "s7c": [s7c], "all": [s7a, s7b, s7c]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
