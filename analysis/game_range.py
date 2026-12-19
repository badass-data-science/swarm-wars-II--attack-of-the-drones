#!/usr/bin/env python3
"""New contact across the game's spawn range, detection range and sensor delay (NumPy, SciPy).

Usage: python3 analysis/game_range.py {a1|a2|a3|a4|all} DIR

  a1    new contact (G 4 s) vs off at 1.8 / 2.2 / 2.6 km (pre-registered)
  a2    detection (track) range 2500 vs 4000 m at 3.0-3.5 km
  a3    why waves arriving together hurt less farther out (descriptive)
  a4    sensor delay 0 / 2 / 5 s at 2.2 km
  all   all four

DIR holds the Swarm Lab trial rows written by .smoke/grs/queue.sh (sweep = splitNewContact, 0 = off,
4 = on): a1_r<R>_<scen>_b*.json, a2_r<R>_T<range>_<scen>_b*.json, a4_s<delay>_<scen>_b*.json. Designs,
seeds and primary tests are in docs/PREREGISTRATION.md (2026-11-29). Distance from the pilot is about
swarmRange + 800 m. J(10) = pilot damage + 10 * drones lost; negative differences favour new contact.
Results in FINDINGS §25.
"""

import sys
from typing import Any

from labdata import BySeed, J, Row, fmt_ci, load_by_sweep, lost

from statkit import Interval, count, mean, mean_ci, sign_p, total

ByScen = dict[str, dict[Any, BySeed]]
"""One condition's rows: {scenario: {sweep (0 off, 4 on): {seed: row}}}."""

SCEN = ["A8", "A12", "A18", "E", "C", "D", "S5", "B", "S15", "S20"]
STAG = ("S5", "B", "S15", "S20")
"""Staggered attacks: groups arrive 5, 10, 15 or 20 s apart."""
SIMUL = ("A8", "A12", "A18", "E", "C", "D")
"""Attacks whose groups arrive together."""
GROUPS = (("staggered", STAG), ("simultaneous", SIMUL))
OFF, ON = 0, 4
"""splitNewContact sweep values: rule off, and on with G = 4 s."""


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    A single value gives the point itself as its interval; an empty list gives NaNs.
    """
    return mean_ci(x, single="zero")


def pairs(cells_by_scen: ByScen, scens: tuple[str, ...]) -> list[tuple[Row, Row]]:
    """Return (on row, off row) for every scenario in scens and seed run both ways."""
    out = []
    for s in scens:
        c = cells_by_scen.get(s, {})
        on, off = c.get(ON, {}), c.get(OFF, {})
        out += [(on[x], off[x]) for x in on if x in off]
    return out


def compare(label: str, pr: list[tuple[Row, Row]]) -> Interval | None:
    """Print one paired comparison (on − off) and return its ΔJ interval (None without pairs).

    Printed: ΔJ, Δdamage and Δdrones lost with 95% intervals, the identical fights (same pilot damage and
    duration: the rule never acted) and the discordant pilot outcomes with an exact sign test.
    """
    if not pr:
        print(f"   {label:<44} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    same = count((a["leaderDamage"], a["time"]) == (b["leaderDamage"], b["time"]) for a, b in pr)
    saved = count(lost(b) and not lost(a) for a, b in pr)
    killed = count(lost(a) and not lost(b) for a, b in pr)
    print(
        f"   {label:<44} n = {len(pr):4}  ΔJ(10) {fmt_ci(dJ)}  Δdamage {fmt_ci(dD)}  Δlost {fmt_ci(dL, 2)}"
        f"  identical {same:4}  pilot saved/lost {saved}/{killed} (p = {sign_p(saved, killed):.3f})"
    )
    return dJ


def a1(d: str) -> None:
    """Print study A1, new contact vs off across the game's spawn range: the pre-registered primary and more.

    Primary: staggered scenarios pooled over 1.8 / 2.2 / 2.6 km. Secondary: simultaneous, pooled (no harm if
    the upper limit is below +2), and each staggered scenario pooled over distance.
    """
    R = (1000, 1400, 1800)  # swarmRange (m); the swarm spawns about 800 m farther from the pilot
    C = {r: {s: load_by_sweep(d, f"a1_r{r}_{s}_") for s in SCEN} for r in R}
    n = len(C[1400]["A12"].get(OFF, {}))
    print(f"A1. New contact (G 4 s) − off, threat-aware base, seeds 13001–13160 ({n} per cell so far)")
    for r in R:
        print(f"  spawn {(r + 800) / 1000:.1f} km from the pilot (swarmRange {r})")
        for g, ss in GROUPS:
            compare(g, pairs(C[r], ss))
    print("  PRIMARY (pre-registered): staggered, pooled over 1.8 / 2.2 / 2.6 km")
    compare("staggered, pooled", [p for r in R for p in pairs(C[r], STAG)])
    print("  Secondary: simultaneous, pooled (no harm if the upper limit is below +2)")
    compare("simultaneous, pooled", [p for r in R for p in pairs(C[r], SIMUL)])
    print("  Per staggered scenario, pooled over distance:")
    for s in STAG:
        compare(s, [p for r in R for p in pairs(C[r], (s,))])


def a2(d: str) -> None:
    """Print study A2, detection range 2500 vs 4000 m beyond the game's range.

    Per distance and range, new contact − off. Primary (staggered): the interaction, the rule's gain at
    4000 m minus its gain at 2500 m, per seed; and the main effect of the longer range with the rule off.
    """
    R, T = (2200, 2600), (2500, 4000)  # swarmRange (m), track range (m)
    C = {(r, t): {s: load_by_sweep(d, f"a2_r{r}_T{t}_{s}_") for s in SCEN} for r in R for t in T}
    print("A2. Detection (track + contact) range 2500 vs 4000 m, seeds 14001–14080")
    for r in R:
        for t in T:
            print(f"  {(r + 800) / 1000:.1f} km, track range {t} m: new contact − off")
            for g, ss in GROUPS:
                compare(g, pairs(C[(r, t)], ss))

    def gain(r: int, t: int, s: str, x: Any) -> float:
        """Return the rule's effect on seed x at spawn r, track range t, scenario s: J(on) − J(off)."""
        c = C[(r, t)][s]
        return J(c[ON][x]) - J(c[OFF][x])

    def seeds(r: int, s: str) -> list[Any]:
        """Return the seeds of spawn r, scenario s run in all four cells (both ranges, rule on and off)."""
        return [
            x
            for x in C[(r, 2500)][s].get(ON, {})
            if all(x in C[(r, t)][s].get(v, {}) for t in T for v in (ON, OFF))
        ]

    for g, ss in GROUPS:
        inter = [gain(r, 4000, s, x) - gain(r, 2500, s, x) for r in R for s in ss for x in seeds(r, s)]
        main = [
            J(C[(r, 4000)][s][OFF][x]) - J(C[(r, 2500)][s][OFF][x])
            for r in R
            for s in ss
            for x in seeds(r, s)
        ]
        tag = "PRIMARY (pre-registered) " if g == "staggered" else ""
        print(
            f"  {tag}{g}: interaction [gain at 4000 m] − [gain at 2500 m]"
            f", n = {len(inter)}: {fmt_ci(ci(inter))}"
        )
        print(f"     {g}: effect of the 4000 m range itself (rule off), ΔJ(10) {fmt_ci(ci(main))}")


def arrivals(x: Row) -> list[float]:
    """Return the arrival times (s) of a trial's locust groups that reached the pilot (row['diag'])."""
    return [g["arriveT"] for g in x["diag"]["groups"] if g["arriveT"] is not None]


def a3(d: str) -> None:
    """Print study A3: for waves arriving together, pilot damage by source and group timing, by distance.

    Rule-off fights of the simultaneous scenarios from A1 (1.8–2.6 km) and A2 (3.0–3.4 km, track range 2500 m)
    that carry the per-group diagnostic: pilot damage (total, by raiders, by locusts), the share of groups
    that arrived, the spread and time of arrivals, the screening drones on a group's bearing at arrival, and
    how far the pilot had travelled.
    """
    rows: dict[int, list[Row]] = {}  # distance from the pilot (m) → rule-off rows
    for r in (1000, 1400, 1800):
        rows[r + 800] = [x for s in SIMUL for x in load_by_sweep(d, f"a1_r{r}_{s}_").get(OFF, {}).values()]
    for r in (2200, 2600):
        rows[r + 800] = [
            x for s in SIMUL for x in load_by_sweep(d, f"a2_r{r}_T2500_{s}_").get(OFF, {}).values()
        ]
    print("A3. Waves arriving together (6 scenarios), rule off: why do they hurt less farther out?")
    print(
        f"   {'distance':>9} {'n':>5} {'damage':>7} {'raiders':>8} {'locusts':>8} {'arrive':>7}"
        f" {'arrival spread':>15} {'first arrival':>14} {'cover at arr.':>14} {'pilot travel':>13}"
    )
    nan = float("nan")
    for dist in sorted(rows):
        R = [x for x in rows[dist] if x.get("diag")]
        if not R:
            continue
        groups = [g for x in R for g in x["diag"]["groups"]]
        arrived = [g for g in groups if g["arriveT"] is not None]
        spread = [max(arrivals(x)) - min(arrivals(x)) for x in R if len(arrivals(x)) >= 2]  # last − first
        first = [min(arrivals(x)) for x in R if arrivals(x)]
        locust_dmg = mean([total(g["dmg"] for g in x["diag"]["groups"]) for x in R])
        cover = mean([g["coverArrive"] for g in arrived]) if arrived else nan
        travel = mean([g["travel"] for g in arrived if g["travel"] is not None]) if arrived else nan
        print(
            f"   {dist / 1000:8.1f}k {len(R):5} {mean([x['leaderDamage'] for x in R]):7.1f}"
            f" {mean([x['diag']['dmgRaider'] for x in R]):8.1f} {locust_dmg:8.1f}"
            f" {len(arrived) / max(1, len(groups)):7.0%} {mean(spread) if spread else nan:14.1f}s"
            f" {mean(first) if first else nan:13.1f}s {cover:14.1f} {travel:12.0f}m"
        )


def a4(d: str) -> None:
    """Print study A4, sensor delay: parts of a known group are detected late.

    Each locust's detection is delayed by an exponential delay with the given mean (0, 2 or 5 s). Per delay,
    new contact − off; primary (pre-registered): no harm to simultaneous attacks at 5 s (upper limit below
    +2). Then the effect of the delay itself with the rule off.
    """
    S = (0, 2, 5)
    C = {delay: {s: load_by_sweep(d, f"a4_s{delay}_{s}_") for s in SCEN} for delay in S}
    print(
        "A4. Sensor delay (mean exponential detection delay per locust), 2.2 km, seeds 15001–15080:"
        " new contact − off"
    )
    for delay in S:
        print(f"  mean delay {delay} s")
        for g, ss in GROUPS:
            dj = compare(g, pairs(C[delay], ss))
            if delay == 5 and g == "simultaneous" and dj:
                print(
                    f"      PRIMARY (pre-registered): no harm if the upper limit {dj[2]:+.1f} < +2"
                    f" → {'met' if dj[2] < 2 else 'NOT met'}"
                )
    print("  Effect of the delay itself (rule off), ΔJ(10) vs no delay:")
    for delay in (2, 5):
        for g, ss in GROUPS:
            pr = [
                (C[delay][s][OFF][x], C[0][s][OFF][x])
                for s in ss
                for x in C[delay][s].get(OFF, {})
                if x in C[0][s].get(OFF, {})
            ]
            print(f"     {delay} s, {g:<13} n = {len(pr):4}  {fmt_ci(ci([J(a) - J(b) for a, b in pr]))}")


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"a1": [a1], "a2": [a2], "a3": [a3], "a4": [a4], "all": [a1, a2, a3, a4]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
