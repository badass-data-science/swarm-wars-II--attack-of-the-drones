#!/usr/bin/env python3
"""Late release for staggered attacks (stdlib only).

  python3 analysis/staggered_split.py train DIR     training grid (seeds 4001–4080)
  python3 analysis/staggered_split.py choose DIR    print "H L" of the rule with the lowest pooled J(10)
  python3 analysis/staggered_split.py test DIR      pre-registered test (seeds 8001–8160)

Rule: urgency allocation with the overlap filter (a group gets a disk if it arrives within
W = 6 s of the first) and a horizon H, plus late release: a later group also gets a disk once
it is within L s of arriving. Size filter off. L = 0: timing only (H = 15 s is FINDINGS §21's
"timing only"); L = H: horizon only. DIR holds fix_<scen>_b*.json (splitRule 0 single,
3 threat-aware, 4 urgency split), g<H>_<scen>_b*.json (sweep = L) for training and
tfix_ / ttim_ (splitFilter 6) / tnew_ (chosen rule) for the test. Scenarios: the seven of
FINDINGS §12 plus 3-group attacks staggered 5 s (S5) and 20 s (S20).
J(λ) = pilot damage + λ·drones lost; the pre-registered λ is 10.
"""

import json, math, os, statistics as st, sys
from collections import defaultdict
from collections.abc import Callable


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def read_text(path):
    """The text of the file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return fh.read()


SCEN = ['A8', 'A12', 'A18', 'E', 'C', 'D', 'S5', 'B', 'S20']
LABEL = {
    'A8': '3 groups, 8 drones',
    'A12': '3 groups, 12 drones',
    'A18': '3 groups, 18 drones',
    'E': 'uneven 50/25/25',
    'C': 'main 70% + 2 small',
    'D': '2 groups',
    'S5': 'staggered 5 s',
    'B': 'staggered 10 s',
    'S20': 'staggered 20 s',
}
STAG = ('S5', 'B', 'S20')
SIMUL = ('A8', 'A12', 'A18', 'E', 'C', 'D')
GRID = [
    (15, 0),
    (15, 10),
    (15, 15),
    (25, 0),
    (25, 10),
    (25, 15),
    (25, 25),
    (40, 0),
    (40, 10),
    (40, 15),
    (40, 25),
    (40, 40),
]
LAM = 10


def load(d, prefix):
    """Load per-trial rows from DIR/<prefix>*.json (non-empty files) as {sweep value: {seed: row}}, so two policies can be paired by seed."""
    c = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                c[r['sweep']][r['seed']] = r
    return c


def J(r, lam=LAM):
    """Engagement cost J(λ) = pilot damage + λ · drones lost (damage in shield + hull points)."""
    return r['leaderDamage'] + lam * r['dronesLost']


def lost(r):
    """1 if the pilot was killed in this engagement, else 0."""
    return 1.0 if r['outcome'] == 'loss' else 0.0


def ci(x):
    """Mean with a 95% normal-approximation confidence interval (±1.96 SE): returns (mean, low, high)."""
    m = st.mean(x)
    h = 1.96 * st.stdev(x) / math.sqrt(len(x)) if len(x) > 1 else 0
    return m, m - h, m + h


def fmt(t, p=1):
    """Format a (mean, low, high) triple as '+m [+lo, +hi]' with p decimals."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def sign_p(a, b):
    """Two-sided exact sign (McNemar) test p-value for a vs b discordant pairs."""
    n = a + b
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2**n)


def policies(d, test=False):
    """{policy name: {scen: {seed: row}}}"""
    P = defaultdict(dict)
    for s in SCEN:
        fx = load(d, ('tfix_' if test else 'fix_') + s + '_')
        for k, n in ((0, 'single'), (3, 'threat-aware'), (4, 'urgency split')):
            if k in fx:
                P[n][s] = fx[k]
        if test:
            t = load(d, f'ttim_{s}_')
            if 6 in t:
                P['timing only'][s] = t[6]
            nw = load(d, f'tnew_{s}_')
            for L, rows in nw.items():
                P['late release'][s] = rows
        else:
            for H in (15, 25, 40):
                g = load(d, f'g{H}_{s}_')
                for L, rows in g.items():
                    P[(H, L)][s] = rows
    return {k: v for k, v in P.items() if all(s in v for s in SCEN)}


def name(k):
    """Display name of a policy key: a string as is, or (H, L) as 'H 25, L 10' with timing/horizon-only tags."""
    return (
        k
        if isinstance(k, str)
        else (
            f"H {k[0]}, L {k[1]}"
            + (' (timing only)' if k == (15, 0) else ' (horizon only)' if k[0] == k[1] else '')
        )
    )


def summary(P, keys):
    """Print pilot damage / drones lost per scenario and pooled, and pooled J(10), for each policy in keys."""
    print(f"   {'policy':<30}" + ''.join(f"{s:>16}" for s in SCEN) + f"{'pooled':>16}{'J(10)':>8}")
    for k in keys:
        if k not in P:
            continue
        cells = [P[k][s].values() for s in SCEN]
        allr = [r for c in cells for r in c]
        print(
            f"   {name(k):<30}"
            + ''.join(
                f"{st.mean(r['leaderDamage'] for r in c):>9.1f} / {st.mean(r['dronesLost'] for r in c):4.2f}"
                for c in cells
            )
            + f"{st.mean(r['leaderDamage'] for r in allr):>9.1f} / {st.mean(r['dronesLost'] for r in allr):4.2f}{st.mean(J(r) for r in allr):>8.1f}"
        )


def train(d):
    """Print the training grid of horizon H × late release L, the chosen rule, and each rule against timing only."""
    P = policies(d)
    print(
        f"Training seeds: pilot damage / drones lost per scenario; {len(next(iter(P.values()))['A12'])} seeds per scenario"
    )
    summary(P, ['single', 'urgency split', 'threat-aware'] + GRID)
    best = choose(d, quiet=True)
    print(f"\n   Chosen (lowest pooled J(10)): {name(best)}")
    base = (15, 0)
    for k in GRID:
        if k == base or k not in P:
            continue
        for grp, ss in (('staggered', STAG), ('simultaneous', SIMUL)):
            units = [(s, x) for s in ss for x in P[k][s] if x in P[base][s]]
            dD = ci([P[k][s][x]['leaderDamage'] - P[base][s][x]['leaderDamage'] for s, x in units])
            dL = ci([P[k][s][x]['dronesLost'] - P[base][s][x]['dronesLost'] for s, x in units])
            print(
                f"      {name(k):<26} − timing only, {grp:<12} Δdamage {fmt(dD)}   Δdrones lost {fmt(dL, 2)}"
            )


def choose(d, quiet=False):
    """Rule (H, L) with the lowest pooled J(10) on the training seeds; prints 'H L' unless quiet."""
    P = policies(d)
    pooled = {k: st.mean(J(r) for s in SCEN for r in P[k][s].values()) for k in GRID if k in P}
    best = min(pooled, key=pooled.get)
    if not quiet:
        print(best[0], best[1])
    return best


def test(d):
    """Pre-registered test on fresh seeds: late release against timing only (primary) and the other policies, the stagger curve, and per-scenario ΔJ(10)."""
    P = policies(d, test=True)
    if 'late release' not in P:
        print('test incomplete')
        return
    ch = read_text(os.path.join(d, 'choice.txt')).split()
    print(
        f"Pre-registered test, seeds 8001–8160: late release = H {ch[0]}, L {ch[1]} (chosen on training seeds); {len(P['late release']['A12'])} seeds per scenario"
    )
    summary(P, ['single', 'urgency split', 'threat-aware', 'timing only', 'late release'])

    def cmp(a, b, ss, label):
        """Print one paired comparison a − b over scenarios ss: Δdamage, Δdrones lost, ΔJ(10) with 95% CIs and pilots saved / lost with a sign test."""
        units = [(s, x) for s in ss for x in P[a][s] if x in P[b][s]]
        dD = ci([P[a][s][x]['leaderDamage'] - P[b][s][x]['leaderDamage'] for s, x in units])
        dL = ci([P[a][s][x]['dronesLost'] - P[b][s][x]['dronesLost'] for s, x in units])
        dJ = ci([J(P[a][s][x]) - J(P[b][s][x]) for s, x in units])
        sa = sum(bool(lost(P[b][s][x])) and not lost(P[a][s][x]) for s, x in units)
        sb = sum(bool(lost(P[a][s][x])) and not lost(P[b][s][x]) for s, x in units)
        print(
            f"   {label:<58} n = {len(units):4}  Δdamage {fmt(dD)}  Δdrones lost {fmt(dL, 2)}  ΔJ(10) {fmt(dJ)}  pilot saved/lost {sa}/{sb} (p = {sign_p(sa, sb):.3f})"
        )

    print('\n   Primary: late release − timing only, all nine scenarios')
    cmp('late release', 'timing only', SCEN, 'late release − timing only, pooled')
    print('   Secondary:')
    cmp('late release', 'timing only', STAG, 'late release − timing only, staggered (5, 10, 20 s)')
    cmp('late release', 'timing only', SIMUL, 'late release − timing only, simultaneous')
    cmp('late release', 'threat-aware', SCEN, 'late release − threat-aware, pooled')
    cmp('late release', 'urgency split', SCEN, 'late release − urgency split, pooled')
    cmp('timing only', 'urgency split', STAG, 'timing only − urgency split, staggered')
    print(
        '\n   Stagger curve (3 groups, 12 drones): pilot damage / drones lost / pilot lost by arrival stagger'
    )
    for k in ('single', 'urgency split', 'threat-aware', 'timing only', 'late release'):
        print(
            f"      {k:<16}"
            + ''.join(
                f"   Δ {dt:>2} s: {st.mean(r['leaderDamage'] for r in P[k][s].values()):5.1f} / {st.mean(r['dronesLost'] for r in P[k][s].values()):4.2f} / {st.mean(lost(r) for r in P[k][s].values()):4.0%}"
                for s, dt in (('A12', 0), ('S5', 5), ('B', 10), ('S20', 20))
            )
        )
    print(
        '\n   Per scenario, late release − timing only, ΔJ(10):  '
        + '; '.join(
            f"{s} {fmt(ci([J(P['late release'][s][x]) - J(P['timing only'][s][x]) for x in P['late release'][s]]))}"
            for s in SCEN
        )
    )


if __name__ == '__main__':
    a = sys.argv[1:]
    cmds: dict[str, Callable[..., object]] = {'train': train, 'choose': choose, 'test': test}
    cmds.get(a[0] if a else '', lambda *_: print(__doc__))(*a[1:])
