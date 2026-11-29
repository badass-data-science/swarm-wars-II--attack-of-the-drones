#!/usr/bin/env python3
"""Fourth batch: the map rule with 8 drones, a gap feint, decision criticality (stdlib only).

  python3 analysis/followups_s4.py s4b DIR    threat-aware vs map rule vs latched map rule, 3 directions, 8 drones
  python3 analysis/followups_s4.py s4c DIR    feint through the gap vs through the weakest disk vs none
  python3 analysis/followups_s4.py s4d DIR    decision criticality: ΔJ when each automation decision is held 3 s
  python3 analysis/followups_s4.py all DIR

DIR is .smoke/s4. Pre-registered in docs/PREREGISTRATION.md (fourth 2026-11-29 batch); results in FINDINGS
§32. (S4a, the E9 design point, uses analysis/revealed_design_point.py.) J(10) = pilot damage + 10 · drones
lost; negative differences favour the first-named policy.
"""

import json
import math
import os
import statistics as st
import sys
from collections import defaultdict


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def rows(d, prefix):
    """All rows of DIR/<prefix>*.json (non-empty files) as one list."""
    out = []
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            out += read_json(os.path.join(d, f))
    return out


def J(r):
    """Engagement cost J(10) = pilot damage + 10 · drones lost."""
    return r['leaderDamage'] + 10 * r['dronesLost']


def lost(r):
    """True if the pilot was killed."""
    return r['outcome'] == 'loss'


def ci(x):
    """Mean with a 95% normal-approximation interval: (mean, low, high)."""
    if len(x) < 2:
        return (st.mean(x) if x else float('nan'), float('nan'), float('nan'))
    m = st.mean(x)
    h = 1.96 * st.stdev(x) / math.sqrt(len(x))
    return m, m - h, m + h


def fmt(t, p=1):
    """Format (mean, low, high) as '+m [+lo, +hi]'."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def sign_p(a, b):
    """Two-sided exact sign (McNemar) test p-value for a vs b discordant pairs."""
    n = a + b
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2**n)


def compare(label, A, B):
    """Print ΔJ(10), Δdamage, Δdrones lost and pilots saved/lost for matched rows a − b."""
    pr = [(A[k], B[k]) for k in A if k in B]
    if not pr:
        print(f"   {label:<40} no data")
        return
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a['leaderDamage'] - b['leaderDamage'] for a, b in pr])
    dL = ci([a['dronesLost'] - b['dronesLost'] for a, b in pr])
    s = sum(lost(b) and not lost(a) for a, b in pr)
    k = sum(lost(a) and not lost(b) for a, b in pr)
    print(f"   {label:<40} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})")


def s4b(d):
    """Map rule with 8 drones against three directions: the primary pilot-loss test and ΔJ."""
    C = {}
    for L in (24, 48):
        for r in rows(d, f's4b_L{L}_'):
            C.setdefault(r['sweep'], {})[(L, r['seed'])] = r
    names = {3: 'threat-aware', 5: 'map rule', 6: 'map rule, latched'}
    print("S4b. Three directions, 8 drones, seeds 25001–25480 (24 and 48 locusts)")
    for k, n in names.items():
        rs = list(C.get(k, {}).values())
        if rs:
            print(f"   {n:<20} pilot damage {st.mean(r['leaderDamage'] for r in rs):5.1f}  drones lost {st.mean(r['dronesLost'] for r in rs):4.2f}  pilot lost {st.mean(lost(r) for r in rs):4.1%}  (n {len(rs)})")
    print("  PRIMARY (pre-registered): threat-aware − map rule (pilot losses, pooled)")
    compare('threat-aware − map rule', C.get(3, {}), C.get(5, {}))
    print("  Secondary:")
    compare('latched map − map rule', C.get(6, {}), C.get(5, {}))
    compare('latched map − threat-aware', C.get(6, {}), C.get(3, {}))
    for L in (24, 48):
        sub = lambda k: {key: v for key, v in C.get(k, {}).items() if key[0] == L}   # noqa: E731
        compare(f'threat-aware − map rule, {L} locusts', sub(3), sub(5))


def s4c(d):
    """Gap feint vs disk feint vs none, by enemy decision delay; the primary pooled gap − none."""
    C = {m: defaultdict(dict) for m in (0, 1)}
    for m in (0, 1):
        for r in rows(d, f's4c_m{m}_'):
            C[m][r['sweep']][r['seed']] = r
    print("S4c. Feint through the gap (mode 1) vs through the weakest disk (mode 0), 3 directions, 12 drones, seeds 26001–26160")
    none = C[1].get(-1, {})
    for dl in (0, 3):
        compare(f'gap feint after {dl} s − none', C[1].get(dl, {}), none)
        compare(f'disk feint after {dl} s − none', C[0].get(dl, {}), C[0].get(-1, {}))
        compare(f'gap − disk feint, after {dl} s', C[1].get(dl, {}), C[0].get(dl, {}))
    pooled_a = {(dl, s): r for dl in (0, 3) for s, r in C[1].get(dl, {}).items()}
    pooled_b = {(dl, s): none[s] for dl in (0, 3) for s in C[1].get(dl, {}) if s in none}
    print("  PRIMARY (pre-registered): gap feint − none, pooled over delays")
    compare('gap feint − none', pooled_a, pooled_b)


def s4d(d):
    """Decision criticality: ΔJ when each decision is held 3 s, by decision type; the pre-registered contrast."""
    R = rows(d, 's4d_')
    fact = {r['seed']: r for r in R if r['k'] == 0}
    held = [r for r in R if r['k'] > 0 and r['seed'] in fact]
    print(f"S4d. Decision criticality, late swarm, seeds 27001–27200: {len(fact)} fights, {len(held)} decisions, each held 3 s")
    types = defaultdict(list)
    for r in held:
        types[f"{r['from']} → {r['to']}"].append(J(r) - J(fact[r['seed']]))
    print(f"   {'decision':<24} {'n':>5} {'ΔJ(10) when held 3 s':>26} {'changed':>8}")
    for t, v in sorted(types.items(), key=lambda kv: -len(kv[1])):
        print(f"   {t:<24} {len(v):>5} {fmt(ci(v)):>26} {sum(x != 0 for x in v):>8}")
    scr = [J(r) - J(fact[r['seed']]) for r in held if r['to'] == 'screen']
    oth = [J(r) - J(fact[r['seed']]) for r in held if r['to'] != 'screen']
    if scr and oth:
        diff = st.mean(scr) - st.mean(oth)
        se = math.sqrt(st.variance(scr) / len(scr) + st.variance(oth) / len(oth))
        print(f"  PRIMARY (pre-registered, H3): mean ΔJ(→ screen) − mean ΔJ(other decisions) = {diff:+.1f} [{diff - 1.96 * se:+.1f}, {diff + 1.96 * se:+.1f}]"
              f"  (screen {st.mean(scr):+.1f}, n {len(scr)}; other {st.mean(oth):+.1f}, n {len(oth)})")


if __name__ == '__main__':
    args = sys.argv[1:]
    cmds = {'s4b': [s4b], 's4c': [s4c], 's4d': [s4d], 'all': [s4b, s4c, s4d]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
