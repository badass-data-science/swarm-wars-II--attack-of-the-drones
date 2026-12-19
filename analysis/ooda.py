#!/usr/bin/env python3
"""The Boyd Cycle (OODA loop) studies T1–T4 (NumPy, SciPy). Pre-registered in docs/PREREGISTRATION.md.

Usage: python3 analysis/ooda.py {t1|t2|t3|t4|all} DIR

  t1    value of tempo: J against the shift Δt of the automation's screen decision
  t2    OODA phase latencies of the automation's swarm response
  t3    do key conclusions survive imperfect observation (track picture)?
  t4    an enemy that orients: the feint, with and without commitment
  all   all four

DIR is .smoke/ooda (t1_tau<τ>_b*.json from ?tempoShift runs; t2_b*.json with ?ooda=1; t3a/t3b/t3c and t4
files from the ooda-models queue). J(10) = pilot damage + 10 · drones lost; FINDINGS §31.

Rows with an OODA record carry row['ooda'], the times (s, from the start of the fight) at which the
automation's swarm response passed each mark: detect (first locust seen), trigger (swarm threat declared),
order (screen order issued), delivered (order received by the drones), onStation (screen formed) and arrival
(first locust within 300 m of the pilot). A mark the fight never reached is None.
"""

import sys
from collections import defaultdict
from typing import Any

import numpy as np
from labdata import BySeed, J, Row, fmt_ci, lost, rows

from statkit import Interval, count, mean, mean_ci, sign_p


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    The interval is NaN for fewer than two values (the published method of this study).
    """
    return mean_ci(x)


def t1(d: str) -> None:
    """Print study T1, the value of tempo: J against the shift Δt of the automation's first screen order.

    Each seed is run as the factual fight (dt None; t0 = the time of its first screen order) and re-run with
    that order moved by Δt s (dt). Per τ (re-tasking delay) and Δt: the realized shift (the decision is
    evaluated about every 0.52 s, so it differs from Δt), ΔJ against Δt = 0, pilot losses and how many fights
    changed.
    Primary (pre-registered, τ = 0): the asymmetry A = [J(+4) − J(0)] − [J(0) − J(−4)]; A > 0 means that
    being late costs more than being early gains.
    """
    print(
        "T1. Value of tempo: the automation's first screen order moved by Δt (same seed, nothing else "
        "changed)"
    )
    for tau in (0, 2):
        R = rows(d, f"t1_tau{tau}_")
        by: dict[Any, BySeed] = defaultdict(dict)  # seed → {dt or None: row}
        for r in R:
            by[r["seed"]][r["dt"]] = r
        # Seeds with a factual screen order and the three shifts of the primary.
        seeds = [
            s
            for s, v in by.items()
            if None in v and v[None]["t0"] is not None and all(k in v for k in (-4, 0, 4))
        ]
        if not seeds:
            print(f"  τ = {tau} s: no data")
            continue
        same0 = count(
            J(by[s][0]) == J(by[s][None]) and by[s][0]["time"] == by[s][None]["time"] for s in seeds
        )
        print(
            f"  τ = {tau} s: {len(seeds)} seeds (Δt = 0 reproduces the factual run in {same0}/{len(seeds)})"
        )
        print(
            f"     {'Δt asked':>9} {'realized':>9} {'ΔJ(10) vs Δt = 0':>24} {'pilot lost':>11} {'changed':>8}"
        )
        for dt in sorted(k for k in by[seeds[0]] if k is not None):
            ss = [s for s in seeds if dt in by[s]]
            real = mean(
                [
                    by[s][dt]["ooda"]["order"] - by[s][dt]["t0"]
                    for s in ss
                    if by[s][dt]["ooda"]["order"] is not None
                ]
            )
            dj = ci([J(by[s][dt]) - J(by[s][0]) for s in ss])
            pl = mean([lost(by[s][dt]) for s in ss])
            ch = count(J(by[s][dt]) != J(by[s][0]) or by[s][dt]["time"] != by[s][0]["time"] for s in ss)
            print(f"     {dt:>+8g}s {real:>+8.2f}s {fmt_ci(dj):>24} {pl:>10.0%} {ch:>4}/{len(ss)}")
        A = ci([(J(by[s][4]) - J(by[s][0])) - (J(by[s][0]) - J(by[s][-4])) for s in seeds])
        tag = "PRIMARY (pre-registered)" if tau == 0 else "same statistic"
        print(f"     {tag}: asymmetry A = [J(+4) − J(0)] − [J(0) − J(−4)] = {fmt_ci(A)}")
        anyc = count(any(J(by[s][k]) != J(by[s][0]) for k in by[s] if k is not None) for s in seeds)
        print(f"     seeds where any shift changed J: {anyc}/{len(seeds)}")


def latency(rs: list[Row], a: str, b: str) -> tuple[float, int]:
    """Return the median time (s) from OODA mark a to mark b over fights reaching both, and their count."""
    v = [r["ooda"][b] - r["ooda"][a] for r in rs if r["ooda"][a] is not None and r["ooda"][b] is not None]
    return (float(np.median(v)) if v else float("nan")), len(v)


def t2(d: str) -> None:
    """Print study T2, the OODA phase latencies of the automation's swarm response in the factual runs.

    Per comms mode: median time between consecutive marks (detect → trigger → order → delivered → on station,
    and detect → arrival), how often the screen was not complete before the first locust arrived, J and pilot
    losses.
    """
    R = [r for r in rows(d, "t2_") if r.get("ooda")]
    print("T2. OODA phase latencies of the automation's swarm response (times from first detection, s)")
    for comms in ("ideal", "degraded"):
        rs = [r for r in R if r["comms"] == comms and r["ooda"]["detect"] is not None]
        if not rs:
            continue
        parts = []
        for name, (a, b) in (
            ("observe→orient (detect→trigger)", ("detect", "trigger")),
            ("orient→decide (trigger→order)", ("trigger", "order")),
            ("decide→delivered", ("order", "delivered")),
            ("delivered→on station (act)", ("delivered", "onStation")),
            ("detect→arrival (the swarm)", ("detect", "arrival")),
            ("on station→arrival (margin)", ("onStation", "arrival")),
        ):
            m, n = latency(rs, a, b)
            parts.append(f"{name} {m:.1f} s (n {n})")
        # Margin: first arrival minus screen on station; negative means the screen formed too late.
        margin = [
            r["ooda"]["arrival"] - r["ooda"]["onStation"]
            for r in rs
            if r["ooda"]["onStation"] is not None and r["ooda"]["arrival"] is not None
        ]
        late = count(x < 0 for x in margin)
        print(f"  comms {comms} ({len(rs)} fights): " + "; ".join(parts))
        print(
            f"     screen not complete before the first locust arrived in {late}/{len(margin)} fights;"
            f" J(10) {mean([J(r) for r in rs]):.1f}, pilot lost {mean([lost(r) for r in rs]):.0%}"
        )


def paired(A: list[Row], B: list[Row]) -> list[tuple[Row, Row]]:
    """Return the (a, b) row pairs of two arms matched by seed, in the order of A's seeds."""
    a = {r["seed"]: r for r in A}
    b = {r["seed"]: r for r in B}
    return [(a[s], b[s]) for s in a if s in b]


def compare(label: str, pr: list[tuple[Row, Row]]) -> Interval | None:
    """Print the paired differences a − b over the given pairs; return the ΔJ(10) interval.

    As labdata.compare (ΔJ(10), Δdamage, Δdrones lost, pilots saved/lost with a sign test), but on a list of
    pairs and indented as a sub-item of this study's tables. None if there are no pairs.
    """
    if not pr:
        print(f"     {label:<46} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    s = count(lost(b) and not lost(a) for a, b in pr)
    k = count(lost(a) and not lost(b) for a, b in pr)
    print(
        f"     {label:<46} n = {len(pr):4}  ΔJ(10) {fmt_ci(dJ)}  Δdamage {fmt_ci(dD)}  Δlost {fmt_ci(dL, 2)}"
        f"  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})"
    )
    return dJ


def t3(d: str) -> None:
    """Print study T3: whether three conclusions survive when the automation acts on tracks, not truth.

    The automation sees the hostiles through a track picture refreshed every T s with 25 m noise (T = 0:
    perfect information). Conclusions: (a) screen beats defend in the late swarm, (b) the threat-aware split
    beats a single screen against three directions, (c) the new-contact rule helps against staggered attacks.
    Primary (pre-registered): a conclusion survives at T = 2 s if its effect has the same sign as at T = 0
    and its 95% interval excludes 0.
    """
    print(
        "T3. Imperfect observation: the automation acts on tracks (scan period T, 25 m noise; T = 0 is truth)"
    )
    verdict: dict[tuple[str, int], Interval | None] = {}  # (conclusion, T) → ΔJ interval
    for T in (0, 1, 2):
        print(f"  T = {T} s")
        a = rows(d, f"t3a_T{T}_")
        dj = compare(
            "(a) screen − defend (late swarm)",
            paired([r for r in a if r["order"] == "autoScreen"], [r for r in a if r["order"] == "auto"]),
        )
        verdict[("a", T)] = dj
        b = rows(d, f"t3b_T{T}_")
        dj = compare(
            "(b) threat-aware split − single (3 directions)",
            paired([r for r in b if r["sweep"] == 3], [r for r in b if r["sweep"] == 0]),
        )
        verdict[("b", T)] = dj
        # the same seeds run in both stagger scenarios, so pair within each scenario
        c5, c10 = rows(d, f"t3c_T{T}_S5_"), rows(d, f"t3c_T{T}_S10_")
        pr = paired([r for r in c5 if r["sweep"] == 4], [r for r in c5 if r["sweep"] == 0]) + paired(
            [r for r in c10 if r["sweep"] == 4], [r for r in c10 if r["sweep"] == 0]
        )
        verdict[("c", T)] = compare("(c) new contact − off (staggered 5 s and 10 s)", pr)
    print(
        "  PRIMARY (pre-registered): survives at T = 2 s if same sign as at T = 0 and the 95% interval "
        "excludes 0"
    )
    for k, name in (("a", "screen vs defend"), ("b", "split vs single"), ("c", "new contact")):
        v0, v2 = verdict.get((k, 0)), verdict.get((k, 2))
        if not v0 or not v2:
            continue
        same = (v0[0] < 0) == (v2[0] < 0)
        excl = v2[1] > 0 or v2[2] < 0
        outcome = "survives" if same and excl else "same sign, not significant" if same else "REVERSED"
        print(f"     {name:<18} T=0 {fmt_ci(v0)}  T=2 {fmt_ci(v2)}  → {outcome}")


def t4(d: str) -> None:
    """Print study T4, an orienting enemy: the feint's cost by decision delay, with and without commitment.

    f s after the wing's split screen forms (sweep = f; −1: no feint), the last locust group re-routes through
    the weakest other disk (the one with the fewest drones), to a point 300 m beyond it, then resumes its
    attack. Commitment (file c1; FINDINGS §13): once a group has a disk, it keeps it while it lasts. Primary
    1: the feint hurts without commitment (pooled over f). Primary 2 (H5): commitment makes the feint
    costlier, tested on the per-seed difference of the two feint costs, pooled over f.
    """
    print(
        "T4. An orienting enemy: the last locust group re-routes through the weakest disk after the split "
        "forms"
    )
    C: dict[int, dict[Any, BySeed]] = {
        c: defaultdict(dict) for c in (0, 1)
    }  # commitment → sweep → seed → row
    for c in (0, 1):
        for r in rows(d, f"t4_c{c}_"):
            C[c][r["sweep"]][r["seed"]] = r
    for c in (0, 1):
        print(f"  commitment {'on' if c else 'off'}:")
        for f in (0, 3, 6):
            A, B = C[c].get(f, {}), C[c].get(-1, {})
            fired = count(r.get("feintAt") is not None for r in A.values())
            compare(
                f"feint after {f} s − none (fired in {fired}/{len(A)})", [(A[s], B[s]) for s in A if s in B]
            )
    pooled0 = [(C[0][f][s], C[0][-1][s]) for f in (0, 3, 6) for s in C[0].get(f, {}) if s in C[0].get(-1, {})]
    print("  PRIMARY 1 (pre-registered): the feint hurts, commitment off, pooled over delays")
    compare("feint − none, commitment off", pooled0)
    # Per seed and delay: (feint cost with commitment) − (feint cost without), where all four runs exist.
    inter = [
        (J(C[1][f][s]) - J(C[1][-1][s])) - (J(C[0][f][s]) - J(C[0][-1][s]))
        for f in (0, 3, 6)
        for s in C[1].get(f, {})
        if s in C[1].get(-1, {}) and s in C[0].get(f, {}) and s in C[0].get(-1, {})
    ]
    print(
        "  PRIMARY 2 (pre-registered, H5): [feint cost with commitment] − [without], pooled:"
        f" {fmt_ci(ci(inter))} (n = {len(inter)})"
    )


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"t1": [t1], "t2": [t2], "t3": [t3], "t4": [t4], "all": [t1, t2, t3, t4]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
