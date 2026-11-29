#!/usr/bin/env python3
"""Confirmation of the drones-per-disk gate against three attack directions (stdlib only).

  python3 analysis/gate_confirm.py DIR

DIR holds c1_w<wing>_b*.json from .smoke/grs/queue.sh: 3 attack directions, 48 locusts, 2 raiders,
autoScreen, wings of 8 / 12 / 18 drones, sweep = splitGate (−1 single screen, 0 always split, 4 split
only if every disk gets at least 4 drones), seeds 16001–16320. Pre-registered in docs/PREREGISTRATION.md
(2026-11-29): the primary test is pilot-loss discordance, gate 4 vs single screen, pooled over the three
wing sizes (FINDINGS §11 found 12 vs 3, p = 0.035, uncorrected for five gate values).
J(10) = pilot damage + 10 * drones lost.
"""

import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

WINGS = (8, 12, 18)
SINGLE, ALWAYS, GATE4 = -1, 0, 4
NAME = {SINGLE: 'single screen', ALWAYS: 'always split', GATE4: 'gate 4'}


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def load(d, wing):
    """Rows for one wing size as {splitGate value: {seed: row}}."""
    cells = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.startswith(f'c1_w{wing}_') and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                cells[r['sweep']][r['seed']] = r
    return cells


def J(r):
    """Engagement cost J(10) = pilot damage + 10 * drones lost."""
    return r['leaderDamage'] + 10 * r['dronesLost']


def lost(r):
    """True if the pilot was killed."""
    return r['outcome'] == 'loss'


def ci(x):
    """Mean with a 95% normal-approximation interval: (mean, low, high)."""
    m = st.mean(x)
    h = 1.96 * st.stdev(x) / math.sqrt(len(x)) if len(x) > 1 else 0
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


def compare(label, pr):
    """Print a paired comparison (policy − single screen) and return (pilots saved, pilots lost)."""
    dD = ci([a['leaderDamage'] - b['leaderDamage'] for a, b in pr])
    dL = ci([a['dronesLost'] - b['dronesLost'] for a, b in pr])
    dJ = ci([J(a) - J(b) for a, b in pr])
    saved = sum(lost(b) and not lost(a) for a, b in pr)
    killed = sum(lost(a) and not lost(b) for a, b in pr)
    wins = (sum(a['outcome'] == 'win' for a, _ in pr), sum(b['outcome'] == 'win' for _, b in pr))
    print(
        f"   {label:<30} n = {len(pr):4}  Δdamage {fmt(dD)}  Δdrones lost {fmt(dL, 2)}  ΔJ(10) {fmt(dJ)}"
        f"  pilot saved/lost {saved}/{killed} (p = {sign_p(saved, killed):.3f})  wins {wins[0]} vs {wins[1]}"
    )
    return saved, killed


def main(d):
    """Print per-wing summaries, the paired comparisons against the single screen and the primary test."""
    C = {w: load(d, w) for w in WINGS}
    print("Gate confirmation: 3 directions, 48 locusts, seeds 16001–16320")
    print("  pilot damage / drones lost / wins / pilot lost, per wing size")
    for k in (SINGLE, ALWAYS, GATE4):
        cells = []
        for w in WINGS:
            rows = list(C[w].get(k, {}).values())
            if rows:
                cells.append(
                    f"{st.mean(r['leaderDamage'] for r in rows):5.0f} / {st.mean(r['dronesLost'] for r in rows):3.1f}"
                    f" / {st.mean(r['outcome'] == 'win' for r in rows):3.0%} / {st.mean(lost(r) for r in rows):3.0%}"
                )
            else:
                cells.append('—')
        print(f"   {NAME[k]:<14} " + '   '.join(f"{w:>2} drones: {c}" for w, c in zip(WINGS, cells)))
    pooled = {ALWAYS: [], GATE4: []}
    for k in (ALWAYS, GATE4):
        print(f"\n  {NAME[k]} − single screen")
        for w in WINGS:
            a, b = C[w].get(k, {}), C[w].get(SINGLE, {})
            pr = [(a[x], b[x]) for x in a if x in b]
            if pr:
                compare(f"{w} drones", pr)
                pooled[k] += pr
        if pooled[k]:
            compare('pooled over wing sizes', pooled[k])
    if pooled[GATE4]:
        s, k = sum(lost(b) and not lost(a) for a, b in pooled[GATE4]), sum(lost(a) and not lost(b) for a, b in pooled[GATE4])
        verdict = 'confirmed' if s > k and sign_p(s, k) < 0.05 else 'not confirmed'
        print(f"\n  PRIMARY (pre-registered): gate 4 vs single, pilot saved/lost {s}/{k}, p = {sign_p(s, k):.3f} → {verdict}")


if __name__ == '__main__':
    if len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        print(__doc__)
