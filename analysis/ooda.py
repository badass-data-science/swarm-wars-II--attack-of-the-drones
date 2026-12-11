#!/usr/bin/env python3
"""The Boyd Cycle (OODA loop) studies T1–T4 (NumPy, SciPy). Pre-registered in docs/PREREGISTRATION.md.

  python3 analysis/ooda.py t1 DIR    value of tempo: J against the shift Δt of the automation's screen
  decision
  python3 analysis/ooda.py t2 DIR    OODA phase latencies of the automation's swarm response
  python3 analysis/ooda.py t3 DIR    do key conclusions survive imperfect observation (track picture)?
  python3 analysis/ooda.py t4 DIR    an enemy that orients: the feint, with and without commitment
  python3 analysis/ooda.py all DIR

DIR is .smoke/ooda (t1_tau<τ>_b*.json from ?tempoShift runs; t2_b*.json with ?ooda=1; t3a/t3b/t3c and t4
files from the ooda-models queue). J(10) = pilot damage + 10 · drones lost; FINDINGS §31.
"""

import json
import os
import sys
from collections import defaultdict

import numpy as np

from statkit import mean, mean_ci, sign_p


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def rows(d, prefix):
    """All rows of DIR/<prefix>*.json (non-empty files) as one list."""
    out = []
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            out += read_json(os.path.join(d, f))
    return out


def J(r):
    """Engagement cost J(10) = pilot damage + 10 · drones lost."""
    return r["leaderDamage"] + 10 * r["dronesLost"]


def lost(r):
    """True if the pilot was killed."""
    return r["outcome"] == "loss"


def ci(x):
    """Mean with a 95% normal-approximation interval: (mean, low, high); NaNs for fewer than 2 values."""
    return mean_ci(x)


def fmt(t, p=1):
    """Format (mean, low, high) as '+m [+lo, +hi]'."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def t1(d):
    """Value of tempo: per τ, J against the requested and realized shift; the pre-registered asymmetry A."""
    print(
        "T1. Value of tempo: the automation's first screen order moved by Δt (same seed, nothing else changed)"
    )
    for tau in (0, 2):
        R = rows(d, f"t1_tau{tau}_")
        by = defaultdict(dict)  # seed → {dt or None: row}
        for r in R:
            by[r["seed"]][r["dt"]] = r
        seeds = [
            s
            for s, v in by.items()
            if None in v and v[None]["t0"] is not None and all(k in v for k in (-4, 0, 4))
        ]
        if not seeds:
            print(f"  τ = {tau} s: no data")
            continue
        same0 = sum(J(by[s][0]) == J(by[s][None]) and by[s][0]["time"] == by[s][None]["time"] for s in seeds)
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
            ch = sum(J(by[s][dt]) != J(by[s][0]) or by[s][dt]["time"] != by[s][0]["time"] for s in ss)
            print(f"     {dt:>+8g}s {real:>+8.2f}s {fmt(dj):>24} {pl:>10.0%} {ch:>4}/{len(ss)}")
        A = ci([(J(by[s][4]) - J(by[s][0])) - (J(by[s][0]) - J(by[s][-4])) for s in seeds])
        tag = "PRIMARY (pre-registered)" if tau == 0 else "same statistic"
        print(f"     {tag}: asymmetry A = [J(+4) − J(0)] − [J(0) − J(−4)] = {fmt(A)}")
        anyc = sum(any(J(by[s][k]) != J(by[s][0]) for k in by[s] if k is not None) for s in seeds)
        print(f"     seeds where any shift changed J: {anyc}/{len(seeds)}")


def latency(rs, a, b):
    """Median time from OODA mark a to mark b over the fights rs that reached both, and how many did."""
    v = [r["ooda"][b] - r["ooda"][a] for r in rs if r["ooda"][a] is not None and r["ooda"][b] is not None]
    return (np.median(v) if v else float("nan")), len(v)


def t2(d):
    """OODA phase latencies (factual runs): detection → trigger → order → delivered → on station, and arrival."""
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
        margin = [
            r["ooda"]["arrival"] - r["ooda"]["onStation"]
            for r in rs
            if r["ooda"]["onStation"] is not None and r["ooda"]["arrival"] is not None
        ]
        late = sum(x < 0 for x in margin)
        print(f"  comms {comms} ({len(rs)} fights): " + "; ".join(parts))
        print(
            f"     screen not complete before the first locust arrived in {late}/{len(margin)} fights; J(10) {mean([J(r) for r in rs]):.1f}, pilot lost {mean([lost(r) for r in rs]):.0%}"
        )


def paired(A, B):
    """(a, b) row pairs matched by seed."""
    a = {r["seed"]: r for r in A}
    b = {r["seed"]: r for r in B}
    return [(a[s], b[s]) for s in a if s in b]


def compare(label, pr):
    """Print ΔJ(10), Δdamage, Δdrones lost and pilots saved/lost for the pairs; return the ΔJ interval."""
    if not pr:
        print(f"     {label:<46} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    s = sum(lost(b) and not lost(a) for a, b in pr)
    k = sum(lost(a) and not lost(b) for a, b in pr)
    print(
        f"     {label:<46} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})"
    )
    return dJ


def t3(d):
    """Conclusions (a) screen vs defend, (b) threat-aware vs single, (c) new contact, at each track scan period."""
    print(
        "T3. Imperfect observation: the automation acts on tracks (scan period T, 25 m noise; T = 0 is truth)"
    )
    verdict = {}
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
        "  PRIMARY (pre-registered): survives at T = 2 s if same sign as at T = 0 and the 95% interval excludes 0"
    )
    for k, name in (("a", "screen vs defend"), ("b", "split vs single"), ("c", "new contact")):
        v0, v2 = verdict.get((k, 0)), verdict.get((k, 2))
        if not v0 or not v2:
            continue
        same = (v0[0] < 0) == (v2[0] < 0)
        excl = v2[1] > 0 or v2[2] < 0
        print(
            f"     {name:<18} T=0 {fmt(v0)}  T=2 {fmt(v2)}  → {'survives' if same and excl else 'same sign, not significant' if same else 'REVERSED'}"
        )


def t4(d):
    """Feint: cost by enemy decision delay, with and without commitment, and the pre-registered tests."""
    print(
        "T4. An orienting enemy: the last locust group re-routes through the weakest disk after the split forms"
    )
    C = {c: defaultdict(dict) for c in (0, 1)}
    for c in (0, 1):
        for r in rows(d, f"t4_c{c}_"):
            C[c][r["sweep"]][r["seed"]] = r
    for c in (0, 1):
        print(f"  commitment {'on' if c else 'off'}:")
        for f in (0, 3, 6):
            A, B = C[c].get(f, {}), C[c].get(-1, {})
            fired = sum(r.get("feintAt") is not None for r in A.values())
            compare(
                f"feint after {f} s − none (fired in {fired}/{len(A)})", [(A[s], B[s]) for s in A if s in B]
            )
    pooled0 = [(C[0][f][s], C[0][-1][s]) for f in (0, 3, 6) for s in C[0].get(f, {}) if s in C[0].get(-1, {})]
    print("  PRIMARY 1 (pre-registered): the feint hurts, commitment off, pooled over delays")
    compare("feint − none, commitment off", pooled0)
    inter = [
        (J(C[1][f][s]) - J(C[1][-1][s])) - (J(C[0][f][s]) - J(C[0][-1][s]))
        for f in (0, 3, 6)
        for s in C[1].get(f, {})
        if s in C[1].get(-1, {}) and s in C[0].get(f, {}) and s in C[0].get(-1, {})
    ]
    print(
        f"  PRIMARY 2 (pre-registered, H5): [feint cost with commitment] − [without], pooled: {fmt(ci(inter))} (n = {len(inter)})"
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
