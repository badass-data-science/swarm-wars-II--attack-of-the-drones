#!/usr/bin/env python3
"""Fifth batch: the opening decision, attackers that do not detour, the tempo cost again (stdlib only).

  python3 analysis/followups_s5.py s5a DIR    opening hold: J against the hold of the first attack order
  python3 analysis/followups_s5.py s5b DIR    attack the screen / split early vs no feint
  python3 analysis/followups_s5.py s5c DIR    a 3 s delay of the first screen order, by the order it replaced
  python3 analysis/followups_s5.py all DIR

DIR is .smoke/s5; s5c also pools with T1 (DIR/../ooda) and S4d (DIR/../s4) when present. Pre-registered in
docs/PREREGISTRATION.md (fifth 2026-11-29 batch); results in FINDINGS §33. J(10) = pilot damage + 10 · drones
lost; negative differences favour the first-named arm.
"""

import json
import math
import os
import statistics as st
import sys
from collections import defaultdict
from typing import Any

Row = dict[str, Any]
Interval = tuple[float, float, float]


def read_json(path: str) -> Any:
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def rows(d: str, prefix: str) -> list[Row]:
    """All rows of DIR/<prefix>*.json (non-empty files) as one list; empty if DIR is missing."""
    out: list[Row] = []
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            out += read_json(os.path.join(d, f))
    return out


def J(r: Row) -> float:
    """Engagement cost J(10) = pilot damage + 10 · drones lost."""
    return r['leaderDamage'] + 10 * r['dronesLost']


def lost(r: Row) -> bool:
    """True if the pilot was killed."""
    return r['outcome'] == 'loss'


def ci(x: list[float]) -> Interval:
    """Mean with a 95% normal-approximation interval: (mean, low, high); NaNs for fewer than 2 values."""
    if len(x) < 2:
        return (st.mean(x) if x else float('nan'), float('nan'), float('nan'))
    m = st.mean(x)
    h = 1.96 * st.stdev(x) / math.sqrt(len(x))
    return m, m - h, m + h


def fmt(t: Interval, p: int = 1) -> str:
    """Format (mean, low, high) as '+m [+lo, +hi]'."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def sign_p(a: int, b: int) -> float:
    """Two-sided exact sign (McNemar) test p-value for a vs b discordant pairs."""
    n = a + b
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2**n)


def compare(label: str, A: dict[Any, Row], B: dict[Any, Row]) -> Interval | None:
    """Print ΔJ(10), Δdamage, Δdrones lost and pilots saved/lost for matched rows a − b; return the ΔJ interval."""
    pr = [(A[k], B[k]) for k in A if k in B]
    if not pr:
        print(f"   {label:<44} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a['leaderDamage'] - b['leaderDamage'] for a, b in pr])
    dL = ci([a['dronesLost'] - b['dronesLost'] for a, b in pr])
    s = sum(lost(b) and not lost(a) for a, b in pr)
    k = sum(lost(a) and not lost(b) for a, b in pr)
    print(
        f"   {label:<44} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}"
        f"  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})"
    )
    return dJ


def by_sweep(rs: list[Row]) -> dict[float, dict[Any, Row]]:
    """{sweep value: {seed: row}}."""
    out: dict[float, dict[Any, Row]] = defaultdict(dict)
    for r in rs:
        out[r['sweep']][r['seed']] = r
    return out


def s5a(d: str) -> None:
    """Opening hold: dose-response and the primary (h = 3 − 0) in the late swarm; generalisation G1–G3; the decision rule."""
    C = by_sweep(rows(d, 's5a_b'))
    print("S5a. Opening hold h: the automation's first attack order waits h s (late swarm, seeds 28001–28400)")
    base = C.get(0, {})
    if base:
        print(f"   h = 0: J(10) {st.mean(J(r) for r in base.values()):.1f}, pilot lost {st.mean(lost(r) for r in base.values()):.1%} (n {len(base)})")
    prim = None
    for h in sorted(k for k in C if k):
        dj = compare(f'h = {h:g} s − h = 0', C[h], base)
        if h == 3:
            prim = dj
    if prim:
        print(f"  PRIMARY (pre-registered): h = 3 − 0 {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
    print("  Generalisation (seeds 28401–28600, h = 3 − 0):")
    ok = []
    for g, name in (('g1', 'G1 raiders only'), ('g2', 'G2 swarm from the start'), ('g3', 'G3 three directions')):
        G = by_sweep(rows(d, f's5a_{g}_'))
        dj = compare(name, G.get(3, {}), G.get(0, {}))
        ok.append(dj is not None and dj[2] < 3)
    if prim:
        adopt = prim[2] < 0 and all(ok)
        print(f"  DECISION RULE: primary confirmed and every G upper bound < +3 → {'ADOPT h = 3 s as default' if adopt else 'keep default 0'}")


def s5b(d: str) -> None:
    """Attack the screen (mode 2) and split early (mode 3) vs no feint; the primary pooled over delays."""
    M2, M3 = by_sweep(rows(d, 's5b_m2_')), by_sweep(rows(d, 's5b_m3_'))
    print("S5b. Attackers that do not detour, 3 directions, 12 drones, seeds 30001–30160")
    for dl in (0, 3):
        fired = sum(r.get('feintAt') is not None for r in M2.get(dl, {}).values())
        compare(f'attack the screen after {dl} s − none ({fired} fired)', M2.get(dl, {}), M2.get(-1, {}))
    none2 = M2.get(-1, {})
    pa = {(dl, s): r for dl in (0, 3) for s, r in M2.get(dl, {}).items()}
    pb = {(dl, s): none2[s] for dl in (0, 3) for s in M2.get(dl, {}) if s in none2}
    print("  PRIMARY (pre-registered): attack the screen − none, pooled over delays")
    compare('attack the screen − none', pa, pb)
    print("  Secondary:")
    fired = sum(r.get('feintAt') is not None for r in M3.get(0, {}).values())
    compare(f'split early − none ({fired} fired)', M3.get(0, {}), M3.get(-1, {}))


def first_screen_from(f: Row) -> str | None:
    """The order the first screen decision of a factual fight replaced (None if the wing never screened)."""
    for x in f.get('decisions') or []:
        if x['to'] == 'screen':
            return x['from']
    return None


def s5c(d: str) -> None:
    """A 3 s delay of the first screen order: the primary, the split by replaced order, and the pooled estimate."""
    by: dict[Any, dict[Any, Row]] = defaultdict(dict)
    for r in rows(d, 's5c_'):
        by[r['seed']][r['dt']] = r
    seeds = [s for s, v in by.items() if all(k in v for k in (None, 0, 3))]
    same = sum((J(by[s][0]), by[s][0]['time']) == (J(by[s][None]), by[s][None]['time']) for s in seeds)
    print(f"S5c. The first screen order moved +3 s (late swarm, τ = 0, seeds 29001–29400): {len(seeds)} fights, Δt = 0 reproduces {same}")
    dJ = {s: J(by[s][3]) - J(by[s][0]) for s in seeds}
    prim = ci(list(dJ.values()))
    print(f"  PRIMARY (pre-registered): ΔJ(10)(+3) − (0) = {fmt(prim)} → {'confirmed' if prim[1] > 0 else 'not confirmed'}")
    compare('+3 s − 0 (details)', {s: by[s][3] for s in seeds}, {s: by[s][0] for s in seeds})
    groups: dict[str, list[float]] = defaultdict(list)
    for s in seeds:
        groups[str(first_screen_from(by[s][None]))].append(dJ[s])
    print("  Secondary: by the order the screen replaced")
    for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        print(f"   from {k:<8} n = {len(v):4}  ΔJ(10) {fmt(ci(v))}")
    # Pooled over the three seed sets: T1 (shift +3 vs 0), S4d (first screen decision held 3 s), S5c.
    pooled = list(dJ.values())
    t1: dict[Any, dict[Any, Row]] = defaultdict(dict)
    for r in rows(os.path.join(d, '..', 'ooda'), 't1_tau0_'):
        t1[r['seed']][r['dt']] = r
    t1d = [J(v[3]) - J(v[0]) for v in t1.values() if 3 in v and 0 in v]
    s4 = rows(os.path.join(d, '..', 's4'), 's4d_')
    fact = {r['seed']: r for r in s4 if r['k'] == 0}
    s4d = []
    for s, f in fact.items():
        ks = next((i + 1 for i, x in enumerate(f['decisions']) if x['to'] == 'screen'), None)
        h = [r for r in s4 if r['seed'] == s and r['k'] == ks] if ks else []
        if h:
            s4d.append(J(h[0]) - J(f))
    print("  Pooled estimate of a 3 s delay of the first screen order:")
    for name, v in (('T1 (seeds 20001–20200)', t1d), ('S4d (seeds 27001–27200)', s4d), ('S5c (seeds 29001–29400)', pooled)):
        if v:
            print(f"   {name:<26} n = {len(v):4}  ΔJ(10) {fmt(ci(v))}")
    allv = t1d + s4d + pooled
    print(f"   {'pooled':<26} n = {len(allv):4}  ΔJ(10) {fmt(ci(allv))}")


if __name__ == '__main__':
    args = sys.argv[1:]
    cmds = {'s5a': [s5a], 's5b': [s5b], 's5c': [s5c], 'all': [s5a, s5b, s5c]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
