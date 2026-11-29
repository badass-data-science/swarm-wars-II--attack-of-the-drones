#!/usr/bin/env python3
"""A split rule chosen from the multi-direction scaling map, against the gate of 4 and the threat-aware split.

  python3 analysis/map_rule.py DIR

DIR holds s1_K<directions>_w<drones>_L<locusts>_b*.json from .smoke/mrs/queue.sh: 2 or 3 attack
directions, wings of 8 / 12 / 24, swarms of 24 / 48 locusts, seeds 17001–17160, sweep = splitRule
(0 single screen, 2 gate 4, 3 threat-aware, 5 map rule: threat-aware only against at least 3 directions
with at least 8 drones). Pre-registered in docs/PREREGISTRATION.md (2026-11-29, S1). Co-primary tests at
α = 0.025 each: P1 map − threat-aware over the 2-direction cells; P2 map − gate 4 over all cells.
J(10) = pilot damage + 10 * drones lost; negative differences favour the map rule.
"""

import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

RULES = {0: 'single', 2: 'gate 4', 3: 'threat-aware', 5: 'map rule'}
CELLS = [(K, w, L) for K in (2, 3) for w in (8, 12, 24) for L in (24, 48)]
Z975 = 2.241   # two-sided 97.5% normal quantile (α = 0.025 per co-primary test)


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def load(d, K, w, L):
    """Rows of one cell as {rule name: {seed: row}}."""
    cells = defaultdict(dict)
    prefix = f's1_K{K}_w{w}_L{L}_'
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                cells[RULES[r['sweep']]][r['seed']] = r
    return cells


def J(r):
    """Engagement cost J(10) = pilot damage + 10 * drones lost."""
    return r['leaderDamage'] + 10 * r['dronesLost']


def lost(r):
    """True if the pilot was killed."""
    return r['outcome'] == 'loss'


def ci(x, z=1.96):
    """Mean with a normal-approximation interval of half-width z·SE: (mean, low, high)."""
    m = st.mean(x)
    h = z * st.stdev(x) / math.sqrt(len(x)) if len(x) > 1 else 0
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


def paired(C, a, b, cells):
    """(row under rule a, row under rule b) for every seed of the given cells run under both."""
    out = []
    for key in cells:
        A, B = C[key].get(a, {}), C[key].get(b, {})
        out += [(A[x], B[x]) for x in A if x in B]
    return out


def report(label, pr, z=1.96):
    """Print ΔJ(10), Δdamage, Δdrones lost, identical fights and pilots saved/lost for a − b."""
    if not pr:
        print(f"   {label:<46} no data")
        return
    dJ = ci([J(a) - J(b) for a, b in pr], z)
    dD = ci([a['leaderDamage'] - b['leaderDamage'] for a, b in pr])
    dL = ci([a['dronesLost'] - b['dronesLost'] for a, b in pr])
    same = sum((a['leaderDamage'], a['time']) == (b['leaderDamage'], b['time']) for a, b in pr)
    s = sum(lost(b) and not lost(a) for a, b in pr)
    k = sum(lost(a) and not lost(b) for a, b in pr)
    print(
        f"   {label:<46} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}"
        f"  identical {same:4}  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})"
    )


def main(d):
    """Per-cell summaries, every rule against the single screen, and the two co-primary tests."""
    C = {c: load(d, *c) for c in CELLS}
    n = len(C[(3, 12, 48)].get('single', {}))
    print(f"Map rule study, seeds 17001–17160 ({n} per cell). Pilot damage / drones lost / pilot lost:")
    print(f"   {'cell':<22}" + ''.join(f"{name:>22}" for name in RULES.values()))
    for c in CELLS:
        row = []
        for name in RULES.values():
            rs = list(C[c].get(name, {}).values())
            row.append(f"{st.mean(r['leaderDamage'] for r in rs):5.0f} / {st.mean(r['dronesLost'] for r in rs):3.1f} / {st.mean(lost(r) for r in rs):3.0%}" if rs else '—')
        print(f"   {f'{c[0]} dir, {c[1]} drones, {c[2]} loc':<22}" + ''.join(f"{v:>22}" for v in row))
    two = [c for c in CELLS if c[0] == 2]
    print("\n  CO-PRIMARY (pre-registered, 97.5% intervals):")
    report('P1: map − threat-aware, 2-direction cells', paired(C, 'map rule', 'threat-aware', two), Z975)
    report('P2: map − gate 4, all cells', paired(C, 'map rule', 'gate 4', CELLS), Z975)
    print("\n  Secondary (95% intervals), pooled:")
    for a in ('gate 4', 'threat-aware', 'map rule'):
        for K in (2, 3):
            report(f'{a} − single, {K} directions', paired(C, a, 'single', [c for c in CELLS if c[0] == K]))
    report('map − threat-aware, 3-direction cells', paired(C, 'map rule', 'threat-aware', [c for c in CELLS if c[0] == 3]))
    print("\n  Per cell, ΔJ(10) of each rule − single screen:")
    for c in CELLS:
        parts = []
        for a in ('gate 4', 'threat-aware', 'map rule'):
            pr = paired(C, a, 'single', [c])
            parts.append(f"{a} {fmt(ci([J(x) - J(y) for x, y in pr]))}" if pr else f"{a} —")
        print(f"   {c[0]} dir, {c[1]:>2} drones, {c[2]} loc:  " + '   '.join(parts))


if __name__ == '__main__':
    if len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        print(__doc__)
