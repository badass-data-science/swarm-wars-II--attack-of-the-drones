#!/usr/bin/env python3
"""New contact across the game's spawn range, detection range and sensor delay (stdlib only).

  python3 analysis/game_range.py a1 DIR     A1: new contact (G 4 s) vs off at 1.8 / 2.2 / 2.6 km (pre-registered)
  python3 analysis/game_range.py a2 DIR     A2: detection (track) range 2500 vs 4000 m at 3.0-3.5 km
  python3 analysis/game_range.py a3 DIR     A3: why waves arriving together hurt less farther out (descriptive)
  python3 analysis/game_range.py a4 DIR     A4: sensor delay 0 / 2 / 5 s at 2.2 km
  python3 analysis/game_range.py all DIR    all four

DIR holds the Swarm Lab trial rows written by .smoke/grs/queue.sh (sweep = splitNewContact, 0 = off,
4 = on): a1_r<R>_<scen>_b*.json, a2_r<R>_T<range>_<scen>_b*.json, a4_s<delay>_<scen>_b*.json. Designs,
seeds and primary tests are in docs/PREREGISTRATION.md (2026-11-29). Distance from the pilot is about
swarmRange + 800 m. J(10) = pilot damage + 10 * drones lost; negative differences favour new contact.
"""

import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

SCEN = ['A8', 'A12', 'A18', 'E', 'C', 'D', 'S5', 'B', 'S15', 'S20']
STAG = ('S5', 'B', 'S15', 'S20')
SIMUL = ('A8', 'A12', 'A18', 'E', 'C', 'D')
GROUPS = (('staggered', STAG), ('simultaneous', SIMUL))
OFF, ON = 0, 4
LAM = 10


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def load(d, prefix):
    """Rows of DIR/<prefix>*.json (non-empty files) as {sweep value: {seed: row}}."""
    cells = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                cells[r['sweep']][r['seed']] = r
    return cells


def J(r):
    """Engagement cost J(10) = pilot damage + 10 * drones lost."""
    return r['leaderDamage'] + LAM * r['dronesLost']


def lost(r):
    """True if the pilot was killed."""
    return r['outcome'] == 'loss'


def ci(x):
    """Mean with a 95% normal-approximation interval: (mean, low, high); NaNs for an empty list."""
    if not x:
        return (float('nan'),) * 3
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


def pairs(cells_by_scen, scens):
    """(on row, off row) for every scenario in scens and seed run both ways."""
    out = []
    for s in scens:
        c = cells_by_scen.get(s, {})
        on, off = c.get(ON, {}), c.get(OFF, {})
        out += [(on[x], off[x]) for x in on if x in off]
    return out


def compare(label, pr):
    """Print one paired comparison (on − off): ΔJ, Δdamage, Δdrones lost, identical fights, pilot saved/lost."""
    if not pr:
        print(f"   {label:<44} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a['leaderDamage'] - b['leaderDamage'] for a, b in pr])
    dL = ci([a['dronesLost'] - b['dronesLost'] for a, b in pr])
    same = sum((a['leaderDamage'], a['time']) == (b['leaderDamage'], b['time']) for a, b in pr)
    saved = sum(lost(b) and not lost(a) for a, b in pr)
    killed = sum(lost(a) and not lost(b) for a, b in pr)
    print(
        f"   {label:<44} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}"
        f"  identical {same:4}  pilot saved/lost {saved}/{killed} (p = {sign_p(saved, killed):.3f})"
    )
    return dJ


def a1(d):
    """A1: new contact vs off across the game's spawn range; prints the pre-registered primary and secondaries."""
    R = (1000, 1400, 1800)
    C = {r: {s: load(d, f'a1_r{r}_{s}_') for s in SCEN} for r in R}
    n = len(C[1400]['A12'].get(OFF, {}))
    print(f"A1. New contact (G 4 s) − off, threat-aware base, seeds 13001–13160 ({n} per cell so far)")
    for r in R:
        print(f"  spawn {(r + 800) / 1000:.1f} km from the pilot (swarmRange {r})")
        for g, ss in GROUPS:
            compare(g, pairs(C[r], ss))
    print("  PRIMARY (pre-registered): staggered, pooled over 1.8 / 2.2 / 2.6 km")
    compare('staggered, pooled', [p for r in R for p in pairs(C[r], STAG)])
    print("  Secondary: simultaneous, pooled (no harm if the upper limit is below +2)")
    compare('simultaneous, pooled', [p for r in R for p in pairs(C[r], SIMUL)])
    print("  Per staggered scenario, pooled over distance:")
    for s in STAG:
        compare(s, [p for r in R for p in pairs(C[r], (s,))])


def a2(d):
    """A2: detection range 2500 vs 4000 m beyond the game's range; the pre-registered interaction and main effects."""
    R, T = (2200, 2600), (2500, 4000)
    C = {(r, t): {s: load(d, f'a2_r{r}_T{t}_{s}_') for s in SCEN} for r in R for t in T}
    print("A2. Detection (track + contact) range 2500 vs 4000 m, seeds 14001–14080")
    for r in R:
        for t in T:
            print(f"  {(r + 800) / 1000:.1f} km, track range {t} m: new contact − off")
            for g, ss in GROUPS:
                compare(g, pairs(C[(r, t)], ss))

    def gain(r, t, s, x):
        c = C[(r, t)][s]
        return J(c[ON][x]) - J(c[OFF][x])

    def seeds(r, s):
        return [x for x in C[(r, 2500)][s].get(ON, {}) if all(x in C[(r, t)][s].get(v, {}) for t in T for v in (ON, OFF))]

    for g, ss in GROUPS:
        inter = [gain(r, 4000, s, x) - gain(r, 2500, s, x) for r in R for s in ss for x in seeds(r, s)]
        main = [J(C[(r, 4000)][s][OFF][x]) - J(C[(r, 2500)][s][OFF][x]) for r in R for s in ss for x in seeds(r, s)]
        tag = 'PRIMARY (pre-registered) ' if g == 'staggered' else ''
        print(f"  {tag}{g}: interaction [gain at 4000 m] − [gain at 2500 m], n = {len(inter)}: {fmt(ci(inter))}")
        print(f"     {g}: effect of the 4000 m range itself (rule off), ΔJ(10) {fmt(ci(main))}")


def a3(d):
    """A3: for waves arriving together, pilot damage by source and the groups' arrival timing, by distance."""
    rows = {}
    for r in (1000, 1400, 1800):
        rows[r + 800] = [x for s in SIMUL for x in load(d, f'a1_r{r}_{s}_').get(OFF, {}).values()]
    for r in (2200, 2600):
        rows[r + 800] = [x for s in SIMUL for x in load(d, f'a2_r{r}_T2500_{s}_').get(OFF, {}).values()]
    print("A3. Waves arriving together (6 scenarios), rule off: why do they hurt less farther out?")
    print(
        f"   {'distance':>9} {'n':>5} {'damage':>7} {'raiders':>8} {'locusts':>8} {'arrive':>7}"
        f" {'arrival spread':>15} {'first arrival':>14} {'cover at arr.':>14} {'pilot travel':>13}"
    )
    for dist in sorted(rows):
        R = [x for x in rows[dist] if x.get('diag')]
        if not R:
            continue
        groups = [g for x in R for g in x['diag']['groups']]
        arrived = [g for g in groups if g['arriveT'] is not None]
        spread = [
            max(g['arriveT'] for g in x['diag']['groups'] if g['arriveT'] is not None)
            - min(g['arriveT'] for g in x['diag']['groups'] if g['arriveT'] is not None)
            for x in R
            if sum(g['arriveT'] is not None for g in x['diag']['groups']) >= 2
        ]
        first = [min(g['arriveT'] for g in x['diag']['groups'] if g['arriveT'] is not None) for x in R if any(g['arriveT'] is not None for g in x['diag']['groups'])]
        print(
            f"   {dist / 1000:8.1f}k {len(R):5} {st.mean(x['leaderDamage'] for x in R):7.1f}"
            f" {st.mean(x['diag']['dmgRaider'] for x in R):8.1f} {st.mean(sum(g['dmg'] for g in x['diag']['groups']) for x in R):8.1f}"
            f" {len(arrived) / max(1, len(groups)):7.0%} {st.mean(spread) if spread else float('nan'):14.1f}s"
            f" {st.mean(first) if first else float('nan'):13.1f}s {st.mean(g['coverArrive'] for g in arrived) if arrived else float('nan'):14.1f}"
            f" {st.mean(g['travel'] for g in arrived if g['travel'] is not None) if arrived else float('nan'):12.0f}m"
        )


def a4(d):
    """A4: sensor delay (parts of a known group detected late); the pre-registered no-harm test at 5 s."""
    S = (0, 2, 5)
    C = {sd: {s: load(d, f'a4_s{sd}_{s}_') for s in SCEN} for sd in S}
    print("A4. Sensor delay (mean exponential detection delay per locust), 2.2 km, seeds 15001–15080: new contact − off")
    for sd in S:
        print(f"  mean delay {sd} s")
        for g, ss in GROUPS:
            dj = compare(g, pairs(C[sd], ss))
            if sd == 5 and g == 'simultaneous' and dj:
                print(f"      PRIMARY (pre-registered): no harm if the upper limit {dj[2]:+.1f} < +2 → {'met' if dj[2] < 2 else 'NOT met'}")
    print("  Effect of the delay itself (rule off), ΔJ(10) vs no delay:")
    for sd in (2, 5):
        for g, ss in GROUPS:
            pr = [(C[sd][s][OFF][x], C[0][s][OFF][x]) for s in ss for x in C[sd][s].get(OFF, {}) if x in C[0][s].get(OFF, {})]
            print(f"     {sd} s, {g:<13} n = {len(pr):4}  {fmt(ci([J(a) - J(b) for a, b in pr]))}")


if __name__ == '__main__':
    args = sys.argv[1:]
    cmds = {'a1': [a1], 'a2': [a2], 'a3': [a3], 'a4': [a4], 'all': [a1, a2, a3, a4]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
