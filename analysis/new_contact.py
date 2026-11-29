#!/usr/bin/env python3
"""New-contact split for staggered attacks (stdlib only).

  python3 analysis/new_contact.py DIR             pre-registered test and replication (lab spawn distance)
  python3 analysis/new_contact.py robust DIR      grace × contact range at game spawn distances (training)
  python3 analysis/new_contact.py choose DIR      print "G C" of the chosen variant
  python3 analysis/new_contact.py test2 DIR       test of the chosen variant on fresh seeds

Rule: timing only (overlap 6 s, horizon 15 s, no size filter; FINDINGS §21) plus new contact:
a group at least half of whose locusts were first seen more than G = 2 s after the fight's
first contact gets its own disk at once. G was fixed before running; there is no training step.
DIR holds fix_<scen>_b*.json (splitRule 0 single, 3 threat-aware, 4 urgency split),
nc_<scen>_b*.json (splitFilter 6; sweep G = 0 timing only, 2 new contact) and
nct_<scen>_b*.json (splitFilter 7 = threat-aware, G = 2). Seeds 9001–9160.
Pre-registered primary: new contact − timing only, ΔJ(10), pooled over the staggered
scenarios (5, 10, 15, 20 s). J(λ) = pilot damage + λ·drones lost.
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


SCEN = ['A8', 'A12', 'A18', 'E', 'C', 'D', 'S5', 'B', 'S15', 'S20']
STAG = ('S5', 'B', 'S15', 'S20')
SIMUL = ('A8', 'A12', 'A18', 'E', 'C', 'D')
STAGGER = {'A12': 0, 'S5': 5, 'B': 10, 'S15': 15, 'S20': 20}


def load(d, prefix):
    """Load per-trial rows from DIR/<prefix>*.json (non-empty files) as {sweep value: {seed: row}}, so two policies can be paired by seed."""
    c = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                c[r['sweep']][r['seed']] = r
    return c


def J(r, lam=10):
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


def main(d):
    """Pre-registered test and replication of the new-contact split at the lab spawn distance.

    Builds P = {policy: {scenario: {seed: row}}} for the fixed policies, timing only and new contact,
    and prints per-scenario pilot damage / drones lost, the primary paired comparison (new contact −
    timing only, staggered scenarios) and the secondary ones."""
    P = defaultdict(dict)
    for s in SCEN:
        fx, nc, nt = load(d, f'fix_{s}_'), load(d, f'nc_{s}_'), load(d, f'nct_{s}_')
        for k, n in ((0, 'single'), (3, 'threat-aware'), (4, 'urgency split')):
            if k in fx:
                P[n][s] = fx[k]
        if 0 in nc:
            P['timing only'][s] = nc[0]
        if 2 in nc:
            P['new contact'][s] = nc[2]
        if 2 in nt:
            P['threat-aware + new contact'][s] = nt[2]
    P = {k: v for k, v in P.items() if all(s in v for s in SCEN)}
    names = [
        'single',
        'urgency split',
        'threat-aware',
        'timing only',
        'new contact',
        'threat-aware + new contact',
    ]
    if 'new contact' not in P:
        print('incomplete')
        return
    print(
        f"New-contact split, seeds 9001–9160 ({len(P['new contact']['A12'])} per scenario). Pilot damage / drones lost; J(10) pooled"
    )
    print(
        f"   {'policy':<28}"
        + ''.join(f"{s:>15}" for s in SCEN)
        + f"{'staggered':>15}{'simult.':>15}{'J10 stag':>9}{'J10 all':>9}"
    )
    for k in names:
        if k not in P:
            continue
        cell = lambda ss: [r for s in ss for r in P[k][s].values()]
        f = (
            lambda rs: f"{st.mean(r['leaderDamage'] for r in rs):>8.1f} /{st.mean(r['dronesLost'] for r in rs):5.2f}"
        )
        print(
            f"   {k:<28}"
            + ''.join(f(list(P[k][s].values())) for s in SCEN)
            + f(cell(STAG))
            + f(cell(SIMUL))
            + f"{st.mean(J(r) for r in cell(STAG)):>9.1f}{st.mean(J(r) for r in cell(SCEN)):>9.1f}"
        )

    def cmp(a, b, ss, label):
        """Print one paired comparison a − b over scenarios ss: Δdamage, Δdrones lost, ΔJ(10) with 95% CIs and pilots saved / lost with a sign test."""
        units = [(s, x) for s in ss for x in P[a][s] if x in P[b][s]]
        dD = ci([P[a][s][x]['leaderDamage'] - P[b][s][x]['leaderDamage'] for s, x in units])
        dL = ci([P[a][s][x]['dronesLost'] - P[b][s][x]['dronesLost'] for s, x in units])
        dJ = ci([J(P[a][s][x]) - J(P[b][s][x]) for s, x in units])
        sa = sum(bool(lost(P[b][s][x])) and not lost(P[a][s][x]) for s, x in units)
        sb = sum(bool(lost(P[a][s][x])) and not lost(P[b][s][x]) for s, x in units)
        print(
            f"   {label:<52} n = {len(units):4}  Δdamage {fmt(dD)}  Δdrones lost {fmt(dL, 2)}  ΔJ(10) {fmt(dJ)}  pilot saved/lost {sa}/{sb} (p = {sign_p(sa, sb):.3f})"
        )

    print('\nPrimary (pre-registered): new contact − timing only, staggered scenarios')
    cmp('new contact', 'timing only', STAG, 'new contact − timing only, staggered')
    print('Secondary:')
    same = sum(
        (
            P['new contact'][s][x]['leaderDamage'],
            P['new contact'][s][x]['dronesLost'],
            P['new contact'][s][x]['time'],
        )
        == (
            P['timing only'][s][x]['leaderDamage'],
            P['timing only'][s][x]['dronesLost'],
            P['timing only'][s][x]['time'],
        )
        for s in SIMUL
        for x in P['new contact'][s]
    )
    print(
        f"   simultaneous scenarios: new contact identical to timing only in {same}/{sum(len(P['new contact'][s]) for s in SIMUL)} engagements"
    )
    cmp('new contact', 'timing only', SIMUL, 'new contact − timing only, simultaneous')
    cmp('new contact', 'urgency split', STAG, 'new contact − urgency split, staggered')
    cmp('new contact', 'urgency split', SCEN, 'new contact − urgency split, all')
    cmp('new contact', 'threat-aware', SCEN, 'new contact − threat-aware, all')
    cmp(
        'threat-aware + new contact',
        'threat-aware',
        STAG,
        'threat-aware + new contact − threat-aware, staggered',
    )
    cmp('timing only', 'urgency split', STAG, 'timing only − urgency split, staggered')
    print('\nPer staggered scenario, new contact − timing only:')
    for s in STAG:
        cmp('new contact', 'timing only', (s,), f"   stagger {STAGGER[s]} s")
    print('\nStagger curve (3 groups, 12 drones): pilot damage / drones lost / pilot lost')
    for k in names:
        if k in P:
            print(
                f"   {k:<28}"
                + ''.join(
                    f"   {STAGGER[s]:>2} s: {st.mean(r['leaderDamage'] for r in P[k][s].values()):5.1f} / {st.mean(r['dronesLost'] for r in P[k][s].values()):4.2f} / {st.mean(lost(r) for r in P[k][s].values()):3.0%}"
                    for s in ('A12', 'S5', 'B', 'S15', 'S20')
                )
            )
    print('\nBest policy by J(λ), staggered pooled vs simultaneous pooled:')
    for lam in (0, 5, 10, 20, 40):
        for grp, ss in (('staggered', STAG), ('simultaneous', SIMUL)):
            js = {k: st.mean(J(r, lam) for s in ss for r in P[k][s].values()) for k in names if k in P}
            b = min(js, key=js.get)
            print(
                f"   λ = {lam:>2}, {grp:<12} best {b:<28} J {js[b]:6.1f}   (new contact {js['new contact']:6.1f}, timing only {js['timing only']:6.1f}, urgency {js['urgency split']:6.1f})"
            )

    # Replication on seeds 10001–10160 (staggered scenarios only; rep_nc_ / rep_nct_, sweep G = 0 / 2).
    R = defaultdict(dict)
    for s in STAG:
        a, b = load(d, f'rep_nc_{s}_'), load(d, f'rep_nct_{s}_')
        if 0 in a and 2 in a:
            R['timing only'][s], R['new contact'][s] = a[0], a[2]
        if 0 in b and 2 in b:
            R['threat-aware'][s], R['threat-aware + new contact'][s] = b[0], b[2]
    if all(
        len(R[k]) == len(STAG)
        for k in ('timing only', 'new contact', 'threat-aware', 'threat-aware + new contact')
    ):
        P.clear()
        P.update(R)
        print(
            f"\nReplication, seeds 10001–10160, staggered scenarios ({len(R['new contact']['B'])} per scenario):"
        )
        cmp('new contact', 'timing only', STAG, 'new contact − timing only, staggered')
        cmp(
            'threat-aware + new contact',
            'threat-aware',
            STAG,
            'threat-aware + new contact − threat-aware, staggered',
        )
        for s in STAG:
            cmp('new contact', 'timing only', (s,), f"   stagger {STAGGER[s]} s")


# ---- Robustness at game spawn distances (FINDINGS §24, follow-up) ----
# DIR holds r<R>_<scen>_b*.json (threat-aware base, sweep G = 0 off / 2, contact range 2500),
# g_r<R>_c<C>_<scen>_b*.json (sweep G; contact range C), seeds 11001–11080 (training), and
# t_r<R>_<scen>_b*.json (sweep 0 / chosen G at the chosen C), seeds 12001–12160 (test).
SPAWN = (2200, 2600)
VARIANTS = [(2, 2500), (4, 2500), (6, 2500), (2, 4000), (4, 4000), (6, 4000)]


def robust_cells(d):
    """{(R, variant or 'off'): {scen: {seed: row}}}"""
    C = defaultdict(dict)
    for R in SPAWN:
        for s in SCEN:
            a = load(d, f'r{R}_{s}_')
            if 0 in a:
                C[(R, 'off')][s] = a[0]
            if 2 in a:
                C[(R, (2, 2500))][s] = a[2]
            for c in (2500, 4000):
                g = load(d, f'g_r{R}_c{c}_{s}_')
                for G, rows in g.items():
                    C[(R, (G, c))][s] = rows
    return {k: v for k, v in C.items() if all(s in v for s in SCEN)}


def choose(d, quiet=False):
    """Pick the variant (grace G, contact range) with the lowest pooled J(10) on the training seeds; prints 'G C' unless quiet. Returns (best variant, {variant: pooled J})."""
    C = robust_cells(d)
    pooled = {
        v: st.mean(J(r) for R in SPAWN for s in SCEN for r in C[(R, v)][s].values())
        for v in VARIANTS
        if all((R, v) in C for R in SPAWN)
    }
    best = min(pooled, key=pooled.get)
    if not quiet:
        print(best[0], best[1])
    return best, pooled


def robust(d):
    """Print the training grid of grace × contact range at longer spawn distances and the chosen variant."""
    C = robust_cells(d)
    best, pooled = choose(d, quiet=True)
    off = st.mean(J(r) for R in SPAWN for s in SCEN for r in C[(R, 'off')][s].values())
    print(
        f"Robustness at game spawn distances (threat-aware base; training seeds 11001–11080). Pooled J(10): off {off:.1f}"
    )
    for v in VARIANTS:
        if v not in pooled:
            continue
        parts = []
        for R in SPAWN:
            for grp, ss in (('simult.', SIMUL), ('stagg.', STAG)):
                units = [(s, x) for s in ss for x in C[(R, v)][s] if x in C[(R, 'off')][s]]
                dj = ci([J(C[(R, v)][s][x]) - J(C[(R, 'off')][s][x]) for s, x in units])
                parts.append(f"{R} m {grp} {fmt(dj)}")
        print(
            f"   G {v[0]} s, contact range {v[1]} m: pooled J(10) {pooled[v]:.1f};  ΔJ(10) vs off: "
            + ';  '.join(parts)
        )
    print(f"   chosen: G {best[0]} s, contact range {best[1]} m")


def test2(d):
    """Test of the chosen variant on fresh seeds (12001–12160) at each spawn distance, plus the pre-registered primary result pooled over the two far distances."""
    ch = read_text(os.path.join(d, 'choice.txt')).split()
    G, Cr = int(ch[0]), int(ch[1])
    print(f"Test, seeds 12001–12160: new contact (G {G} s, contact range {Cr} m) − off, threat-aware base")
    for R in (1500, 2200, 2600):
        T = {s: load(d, f't_r{R}_{s}_') for s in SCEN}
        if not all(0 in T[s] and G in T[s] for s in SCEN):
            print(f"   {R} m incomplete")
            continue
        for grp, ss in (('all', SCEN), ('simultaneous', SIMUL), ('staggered', STAG)):
            units = [(s, x) for s in ss for x in T[s][G] if x in T[s][0]]
            dD = ci([T[s][G][x]['leaderDamage'] - T[s][0][x]['leaderDamage'] for s, x in units])
            dL = ci([T[s][G][x]['dronesLost'] - T[s][0][x]['dronesLost'] for s, x in units])
            dJ = ci([J(T[s][G][x]) - J(T[s][0][x]) for s, x in units])
            same = sum(
                (T[s][G][x]['leaderDamage'], T[s][G][x]['time'])
                == (T[s][0][x]['leaderDamage'], T[s][0][x]['time'])
                for s, x in units
            )
            sa = sum(bool(lost(T[s][0][x])) and not lost(T[s][G][x]) for s, x in units)
            sb = sum(bool(lost(T[s][G][x])) and not lost(T[s][0][x]) for s, x in units)
            print(
                f"   spawn {R} m, {grp:<12} n = {len(units):4}  Δdamage {fmt(dD)}  Δdrones lost {fmt(dL, 2)}  ΔJ(10) {fmt(dJ)}  identical {same}  pilot saved/lost {sa}/{sb} (p = {sign_p(sa, sb):.3f})"
            )
    units = [(R, s, x) for R in SPAWN for s in SCEN for x in load(d, f't_r{R}_{s}_').get(G, {})]
    TT = {(R, s): load(d, f't_r{R}_{s}_') for R in SPAWN for s in SCEN}
    dJ = ci([J(TT[(R, s)][G][x]) - J(TT[(R, s)][0][x]) for R, s, x in units])
    print(
        f"   PRIMARY (pre-registered): pooled over 2200 and 2600 m, all scenarios, n = {len(units)}: ΔJ(10) {fmt(dJ)}"
    )


if __name__ == '__main__':
    a = sys.argv[1:]
    cmds: dict[str, Callable[..., object]] = {'choose': choose, 'robust': robust, 'test2': test2}
    if a and a[0] in cmds:
        cmds[a[0]](*a[1:])
    elif a:
        main(a[0])
    else:
        print(__doc__)
