#!/usr/bin/env python3
"""Why the new-contact gain vanishes at game spawn distances: per-group diagnostic (stdlib only).

  python3 analysis/staggered_diag.py DIR [PREFIX SPAWNS]

PREFIX and SPAWNS (comma-separated swarmRange values) select other runs with the same layout, e.g.
`.smoke/grs a1_r 1000,1400,1800` for the game-range study A1 (FINDINGS §25, §29).

DIR holds d_r<R>_<scen>_b*.json: the new-contact test (seeds 12001–12160, threat-aware base,
sweep splitNewContact 0 = off, 4 = on), rerun with the Swarm Lab's read-only per-group logging
(row['diag']). Groups: k = 0 launches at t = 0, k = 1 and 2 launch k·stagger s later, each
swarmRange m from where the pilot is at launch. Per group: spawn, first-seen (a locust within
2500 m), first-covered (≥ 3 screening drones with their axis within 45° of its bearing) and
arrival (a locust within 300 m of the pilot) times; screening drones on its bearing at
arrival; the angle between its bearing at arrival and group 0's (offAxis); pilot damage it did.
"""

import json, math, os, statistics as st, sys
from collections import defaultdict


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


SCEN = [('A12', 0), ('S5', 5), ('B', 10), ('S15', 15), ('S20', 20)]
SPAWN: tuple[int, ...] = (1500, 2200, 2600)
PREFIX = 'd_r'   # file prefix before the swarmRange value (set from the command line)
LAM = 10


def load(d, R, s):
    """Per-trial rows for spawn setting R and scenario s: {sweep (new contact 0 or 4): {seed: row}}."""
    c = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.startswith(f'{PREFIX}{R}_{s}_') and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                c[r['sweep']][r['seed']] = r
    return c


def J(r):
    """Engagement cost J(10) = pilot damage + 10 · drones lost."""
    return r['leaderDamage'] + LAM * r['dronesLost']


def ci(x):
    """Mean with a 95% normal-approximation confidence interval (±1.96 SE): returns (mean, low, high). NaNs for an empty list."""
    if not x:
        return (float('nan'),) * 3
    m = st.mean(x)
    h = 1.96 * st.stdev(x) / math.sqrt(len(x)) if len(x) > 1 else 0
    return m, m - h, m + h


def fmt(t, p=1):
    """Format a (mean, low, high) triple as '+m [+lo, +hi]' with p decimals."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def mean(x):
    """Mean of x, or NaN for an empty list."""
    return st.mean(x) if x else float('nan')


def G(r):
    """The per-group diagnostic records of a trial row (empty if the row has none)."""
    return (r.get('diag') or {}).get('groups', [])


def main(d):
    """Print the four diagnostic tables: pilot damage by source; late-group timing; late-group coverage rule on − off; late-group damage by arrival direction."""
    D = {(R, s): load(d, R, s) for R in SPAWN for s, _ in SCEN}
    n = len(D[(SPAWN[-1], 'B')].get(0, {}))
    print(
        f"Per-group diagnostic, files {PREFIX}*, swarmRange {', '.join(map(str, SPAWN))} ({n} per cell), threat-aware base, 12 drones, 48 locusts in 3 groups"
    )

    print("\n1. Where the pilot's damage comes from (rule off): mean pilot damage by source")
    print(
        f"   {'spawn':>6} {'attack':<6} {'total':>6} {'raiders':>8} {'group 0':>8} {'group 1':>8} {'group 2':>8}"
    )
    for R in SPAWN:
        for s, _ in SCEN:
            rows = list(D[(R, s)][0].values())
            gd = [mean([G(r)[k]['dmg'] if len(G(r)) > k else 0 for r in rows]) for k in range(3)]
            print(
                f"   {R:>6} {s:<6} {mean([r['leaderDamage'] for r in rows]):6.1f} {mean([r['diag']['dmgRaider'] for r in rows]):8.1f}"
                + ''.join(f"{x:8.1f}" for x in gd)
            )

    print(
        "\n2. Late groups (k = 1, 2), rule off: timing. Seen delay = first seen − launch; the share already in view at launch"
    )
    print(
        "   'before g0' = share first seen before group 0 has arrived; warning = arrival − first seen; offAxis = angle from group 0's bearing"
    )
    print(
        f"   {'spawn':>6} {'attack':<6} {'seen delay':>10} {'in view':>8} {'before g0':>10} {'arrive':>7} {'warning':>8} {'offAxis':>8} {'>90°':>6}"
    )
    for R in SPAWN:
        for s, dt in SCEN:
            if not dt:
                continue
            L = [
                (r, G(r)[k], G(r)[0])
                for r in D[(R, s)][0].values()
                for k in (1, 2)
                if len(G(r)) > k and G(r)[k]['spawnT'] is not None
            ]
            seen = [g for _, g, _ in L if g['seenT'] is not None]
            arr = [g for g in seen if g['arriveT'] is not None]
            print(
                f"   {R:>6} {s:<6} {mean([g['seenT'] - g['spawnT'] for g in seen]):9.1f}s {mean([g['seenT'] - g['spawnT'] < 0.15 for g in seen]):8.0%}"
                f" {mean([g0['arriveT'] is None or g['seenT'] < g0['arriveT'] for _, g, g0 in L if g['seenT'] is not None]):10.0%}"
                f" {len(arr) / max(1, len(L)):7.0%} {mean([g['arriveT'] - g['seenT'] for g in arr]):7.1f}s"
                f" {mean([g['offAxis'] for g in arr if g['offAxis'] is not None]):7.0f}° {mean([g['offAxis'] > 90 for g in arr if g['offAxis'] is not None]):6.0%}"
            )

    print("\n3. Late groups: coverage, rule on − rule off (paired by seed and group)")
    print(
        "   lead = arrival − first covered (s); cover = mean screening drones on its bearing while inbound; at arrival = drones on its bearing then"
    )
    print(
        f"   {'spawn':>6} {'attack':<6} {'lead off':>9} {'lead on':>8} {'cover off':>10} {'cover on':>9} {'arr. off':>9} {'arr. on':>8} {'Δ late-group dmg':>22} {'Δ group-0 dmg':>20} {'ΔJ(10)':>20}"
    )
    for R in SPAWN:
        for s, dt in SCEN:
            if not dt:
                continue
            off, on = D[(R, s)][0], D[(R, s)].get(4, {})
            xs = [x for x in on if x in off]

            def late(rows, f):
                """f(group) for every late group (k = 1, 2) of the paired seeds that arrived and was covered."""
                return [
                    f(G(rows[x])[k])
                    for x in xs
                    for k in (1, 2)
                    if len(G(rows[x])) > k
                    and G(rows[x])[k]['arriveT'] is not None
                    and G(rows[x])[k]['coverT'] is not None
                ]

            lead = lambda g: g['arriveT'] - g['coverT']
            ld = lambda rows, x: sum(G(rows[x])[k]['dmg'] for k in (1, 2) if len(G(rows[x])) > k)
            print(
                f"   {R:>6} {s:<6} {mean(late(off, lead)):8.1f}s {mean(late(on, lead)):7.1f}s"
                f" {mean([G(off[x])[k]['cover'] for x in xs for k in (1, 2) if len(G(off[x])) > k and G(off[x])[k]['cover'] is not None]):10.1f}"
                f" {mean([G(on[x])[k]['cover'] for x in xs for k in (1, 2) if len(G(on[x])) > k and G(on[x])[k]['cover'] is not None]):9.1f}"
                f" {mean(late(off, lambda g: g['coverArrive'])):9.1f} {mean(late(on, lambda g: g['coverArrive'])):8.1f}"
                f" {fmt(ci([ld(on, x) - ld(off, x) for x in xs])):>22} {fmt(ci([(G(on[x])[0]['dmg'] if G(on[x]) else 0) - (G(off[x])[0]['dmg'] if G(off[x]) else 0) for x in xs])):>20}"
                f" {fmt(ci([J(on[x]) - J(off[x]) for x in xs])):>20}"
            )

    print("\n4. Late-group pilot damage (rule off) by arrival direction relative to group 0")
    print(
        f"   {'spawn':>6} {'≤ 45°':>14} {'45–90°':>14} {'90–135°':>14} {'> 135°':>14}   (mean damage per arriving group, share of groups)"
    )
    for R in SPAWN:
        B = defaultdict(list)
        for s, dt in SCEN:
            if not dt:
                continue
            for r in D[(R, s)][0].values():
                for k in (1, 2):
                    if len(G(r)) > k and G(r)[k]['offAxis'] is not None:
                        a = G(r)[k]['offAxis']
                        B[0 if a <= 45 else 1 if a <= 90 else 2 if a <= 135 else 3].append(G(r)[k]['dmg'])
        tot = sum(len(v) for v in B.values()) or 1
        print(f"   {R:>6}" + ''.join(f"{mean(B[i]):8.1f} ({len(B[i]) / tot:3.0%})" for i in range(4)))


if __name__ == '__main__':
    if len(sys.argv) == 4:
        PREFIX, SPAWN = sys.argv[2], tuple(int(x) for x in sys.argv[3].split(','))
    if len(sys.argv) in (2, 4):
        main(sys.argv[1])
    else:
        print(__doc__)
