#!/usr/bin/env python3
"""Seventh batch: the opening hold in the game's own waves, how the early split hurts, counters where the wing is late.

  python3 analysis/followups_s7.py s7a DIR    game waves: no hold vs mode 1 (default) vs mode 2; Swarm Lab check
  python3 analysis/followups_s7.py s7b DIR    the early split traced group by group (descriptive)
  python3 analysis/followups_s7.py s7c DIR    forward escort and earlier trigger with degraded comms and τ = 2 s
  python3 analysis/followups_s7.py all DIR

DIR is .smoke/s7. Pre-registered in docs/PREREGISTRATION.md (seventh batch, 2026-11-30); results in FINDINGS
§35. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. NumPy and SciPy (statkit.py).
"""

import json
import os
import sys
from collections import defaultdict
from typing import Any

import numpy as np

from statkit import mean, mean_ci, sign_p

Row = dict[str, Any]
Interval = tuple[float, float, float]


def read_json(path: str) -> Any:
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def rows(d: str, prefix: str) -> list[Row]:
    """All rows of DIR/<prefix>*.json (non-empty files holding a list) as one list."""
    out: list[Row] = []
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            data = read_json(os.path.join(d, f))
            if isinstance(data, list):
                out += data
    return out


def J(r: Row) -> float:
    """Engagement cost J(10) = pilot damage + 10 · drones lost."""
    return r["leaderDamage"] + 10 * r["dronesLost"]


def lost(r: Row) -> bool:
    """True if the pilot was killed."""
    return r["outcome"] == "loss"


def ci(x: list[float]) -> Interval:
    """Mean with a 95% normal-approximation interval: (mean, low, high); NaNs for fewer than 2 values."""
    return mean_ci(x)


def fmt(t: Interval, p: int = 1) -> str:
    """Format (mean, low, high) as '+m [+lo, +hi]'."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def compare(label: str, A: dict[Any, Row], B: dict[Any, Row]) -> Interval | None:
    """Print ΔJ(10), Δdamage, Δdrones lost and pilots saved/lost for matched rows a − b; return the ΔJ interval."""
    pr = [(A[k], B[k]) for k in A if k in B]
    if not pr:
        print(f"   {label:<40} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    s = sum(lost(b) and not lost(a) for a, b in pr)
    k = sum(lost(a) and not lost(b) for a, b in pr)
    print(
        f"   {label:<40} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}"
        f"  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})"
    )
    return dJ


def by_sweep(rs: list[Row]) -> dict[float, dict[Any, Row]]:
    """{sweep value: {seed: row}}."""
    out: dict[float, dict[Any, Row]] = defaultdict(dict)
    for r in rs:
        out[r["sweep"]][r["seed"]] = r
    return out


def s7a(d: str) -> None:
    """The game's waves: arms by (hold, mode); the primary mode 2 − mode 1; the Swarm Lab check; the decision rule."""
    A: dict[tuple[float, int], dict[Any, Row]] = defaultdict(dict)
    for r in rows(d, "s7a_game_"):
        A[(r["h"], r["mode"])][r["seed"]] = r
    none, m1, m2 = A.get((0, 0), {}), A.get((6, 1), {}), A.get((6, 2), {})
    print(
        "S7a. The game's own waves (Waves.js, normal), 8 drones, AI pilot, to wave 3 cleared or 300 s; seeds 34001–34400"
    )
    for name, R in (("no hold", none), ("6 s, mode 1 (default)", m1), ("6 s, mode 2", m2)):
        if R:
            rs = list(R.values())
            print(
                f"   {name:<22} J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
                f"  cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}  holds per run {mean([r['holds'] for r in rs]):.2f}  (n {len(rs)})"
            )
    same = sum((J(m1[s]), m1[s]["time"]) == (J(none[s]), none[s]["time"]) for s in m1 if s in none)
    print(f"   mode 1 identical to no hold in {same}/{len([s for s in m1 if s in none])} runs")
    prim = compare("mode 2 − mode 1 (PRIMARY)", m2, m1)
    compare("mode 2 − no hold", m2, none)
    ok = []
    print("  Swarm Lab check (seeds 34401–34600), mode 2 − mode 1:")
    for k, name in (("late", "late swarm"), ("raid", "raiders only")):
        C = by_sweep(rows(d, f"s7a_lab_{k}_"))
        dj = compare(name, C.get(2, {}), C.get(1, {}))
        ok.append(dj is not None and (dj[2] < 3 or all(x == 0 for x in dj)))
    if prim:
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
        print(f"  DECISION RULE: {'ADOPT mode 2' if prim[2] < 0 and all(ok) else 'keep mode 1'}")


def s7b(d: str) -> None:
    """The early split traced: per-group pilot damage, cover while inbound, arrival and bearing, split vs none."""
    C = by_sweep(rows(d, "s7b_"))
    none, split = C.get(-1, {}), C.get(0, {})
    print(
        "S7b. The early split traced by group (seeds 30001–30160, 32001–32160); group 3 = the half that re-routed"
    )
    compare("split early − none", split, none)

    def g(r: Row, k: int) -> Row | None:
        """Group k of a row's diagnostic, or None."""
        G = (r.get("diag") or {}).get("groups") or []
        return G[k] if k < len(G) else None

    def col(R: dict[Any, Row], k: int, key: str) -> list[float]:
        """Values of one per-group field over the rows that have it."""
        out = []
        for r in R.values():
            x = g(r, k)
            if x and x.get(key) is not None:
                out.append(x[key])
        return out

    print(
        f"   {'group':<34} {'n':>5} {'pilot dmg':>10} {'cover inbound':>14} {'cover at arrival':>17} {'arrives (s)':>12} {'off axis °':>11} {'killed by drones':>17}"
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
        n = col(R, k, "n")
        if not n:
            continue
        # Mean of each per-group field over the rows that have it, formatted; "—" when no row has it.
        cells = {
            key: col(R, k, key)
            for key in ("dmg", "cover", "coverArrive", "arriveT", "offAxis", "killedDrone")
        }
        m = {key: f"{mean(v):.2f}" if v else "—" for key, v in cells.items()}
        print(
            f"   {label:<34} {mean(n):5.1f} {m['dmg']:>10} {m['cover']:>14} {m['coverArrive']:>17} {m['arriveT']:>12} {m['offAxis']:>11} {m['killedDrone']:>17}"
        )
    d2 = []
    for s in split:
        a2, a3, b2 = g(split[s], 2), g(split[s], 3), g(none[s], 2) if s in none else None
        if a2 and a3 and b2:
            d2.append(a2["dmg"] + a3["dmg"] - b2["dmg"])
    print(f"   pilot damage from the last group's locusts, split − none: {fmt(ci(d2))} (n {len(d2)})")
    for k in (0, 1):
        dk = []
        for s in split:
            a, b = g(split[s], k), g(none[s], k) if s in none else None
            if a and b:
                dk.append(a["dmg"] - b["dmg"])
        print(f"   pilot damage from group {k}, split − none: {fmt(ci(dk))}")


def lateness(r: Row) -> float | None:
    """Screen on station minus first locust arrival (s; positive = late), or None."""
    o = r.get("ooda") or {}
    if o.get("onStation") is None or o.get("arrival") is None:
        return None
    return o["onStation"] - o["arrival"]


def s7c(d: str) -> None:
    """Counters with degraded comms and τ = 2 s: the primary and the screen's lateness per arm."""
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
            print(
                f"   {name:<24} J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
                + (
                    f"  screen on station − arrival: median {np.median(lt):+.1f} s, late in {sum(x > 0 for x in lt)}/{len(lt)}"
                    if lt
                    else ""
                )
            )
    prim = compare("forward escort − none (PRIMARY)", F.get(0.5, {}), none)
    compare("earlier trigger − none", T.get(700, {}), none)
    if prim:
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"s7a": [s7a], "s7b": [s7b], "s7c": [s7c], "all": [s7a, s7b, s7c]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
