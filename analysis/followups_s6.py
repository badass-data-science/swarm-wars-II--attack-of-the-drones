#!/usr/bin/env python3
"""Sixth batch: a 6 s opening hold, counters to the early split, removing the tempo cost of leaving defend.

  python3 analysis/followups_s6.py s6a DIR    opening hold 6 s (mode 1), generalisation, decision rule, mechanism
  python3 analysis/followups_s6.py s6b DIR    early split under each counter (four axes, reserve) and at other ranges
  python3 analysis/followups_s6.py s6c DIR    forward escort and earlier trigger from defend (C1, C2), C1 tempo cost
  python3 analysis/followups_s6.py all DIR

DIR is .smoke/s6. Pre-registered in docs/PREREGISTRATION.md (sixth batch, 2026-11-30); results in FINDINGS §34.
J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. Stdlib only.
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
    """All rows of DIR/<prefix>*.json (non-empty files) as one list."""
    out: list[Row] = []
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


def by_sweep(rs: list[Row]) -> dict[float, dict[Any, Row]]:
    """{sweep value: {seed: row}}."""
    out: dict[float, dict[Any, Row]] = defaultdict(dict)
    for r in rs:
        out[r['sweep']][r['seed']] = r
    return out


def compare(label: str, A: dict[Any, Row], B: dict[Any, Row]) -> Interval | None:
    """Print ΔJ(10), Δdamage, Δdrones lost and pilots saved/lost for matched rows a − b; return the ΔJ interval."""
    pr = [(A[k], B[k]) for k in A if k in B]
    if not pr:
        print(f"   {label:<46} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a['leaderDamage'] - b['leaderDamage'] for a, b in pr])
    dL = ci([a['dronesLost'] - b['dronesLost'] for a, b in pr])
    s = sum(lost(b) and not lost(a) for a, b in pr)
    k = sum(lost(a) and not lost(b) for a, b in pr)
    print(
        f"   {label:<46} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}"
        f"  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})"
    )
    return dJ


def identical(A: dict[Any, Row], B: dict[Any, Row]) -> str:
    """'k/n identical' for matched rows (same J, time and outcome)."""
    ks = [k for k in A if k in B]
    same = sum((J(A[k]), A[k]['time'], A[k]['outcome']) == (J(B[k]), B[k]['time'], B[k]['outcome']) for k in ks)
    return f"{same}/{len(ks)} identical"


def mech(label: str, R: dict[Any, Row]) -> None:
    """Where and when raiders die, and the pilot's damage by source, averaged over the fights in R."""
    first, dist, byDrone, early, dmgR, dmgO = [], [], [], [], [], []
    for r in R.values():
        rd = r.get('raiderDeaths') or []
        if rd:
            first.append(rd[0]['t'])
        dist += [x['d'] for x in rd if x['drone']]
        byDrone.append(sum(x['drone'] for x in rd) / len(rd) if rd else 0)
        early.append(sum(x['t'] < 25 for x in rd))
        if r.get('diag'):
            dmgR.append(r['diag']['dmgRaider'])
            dmgO.append(r['diag']['dmgOther'])
    parts = [
        f"first raider kill {st.median(first):.1f} s (median)" if first else "no raider kills",
        f"drone kills at {st.median(dist):.0f} m from the pilot (median)" if dist else "",
        f"raiders killed before 25 s {st.mean(early):.2f}",
        f"share killed by drones {st.mean(byDrone):.0%}",
    ]
    if dmgR:
        parts.append(f"pilot damage from raiders {st.mean(dmgR):.1f}, from locusts/other {st.mean(dmgO):.1f}")
    print(f"   {label:<14} " + '; '.join(p for p in parts if p))


def s6a(d: str) -> None:
    """6 s opening hold (mode 1): primary, mode-0 identity, generalisation, decision rule, mechanism."""
    C = by_sweep(rows(d, 's6a_b'))
    print("S6a. Opening hold 6 s, mode 1 (only while no locust within track range); late swarm, seeds 31001–31400")
    prim = compare('h = 6 s − h = 0 (PRIMARY)', C.get(6, {}), C.get(0, {}))
    if prim:
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
    m0 = by_sweep(rows(d, 's6a_m0_')).get(6, {})
    if m0:
        print(f"   mode 0 vs mode 1 at h = 6 (seeds 31001–31040): {identical(m0, C.get(6, {}))}")
    print("  Mechanism (late swarm):")
    mech('h = 0', C.get(0, {}))
    mech('h = 6 s', C.get(6, {}))
    print("  Generalisation (seeds 31401–31600), h = 6 − 0:")
    ok = True
    for g, name in (('g1', 'G1 raiders only'), ('g2', 'G2 swarm from the start'), ('g3', 'G3 three directions')):
        for m in (1, 0):
            G = by_sweep(rows(d, f's6a_{g}_m{m}_'))
            dj = compare(f'{name}, mode {m}', G.get(6, {}), G.get(0, {}))
            if m == 1:
                ok = ok and dj is not None and (dj[2] < 3 or (dj[0] == 0 and dj[1] == 0 and dj[2] == 0))
                if g != 'g1':
                    print(f"      mode 1: {identical(G.get(6, {}), G.get(0, {}))} with no hold")
            if g == 'g1' and m == 1:
                mech('  G1 h = 0', G.get(0, {}))
                mech('  G1 h = 6 s', G.get(6, {}))
    if prim:
        adopt = prim[2] < 0 and ok
        print(f"  DECISION RULE (primary confirmed and every G upper bound < +3, mode 1): {'ADOPT h = 6 s, mode 1' if adopt else 'keep default 0'}")


def s6b(d: str) -> None:
    """Early split: its cost under each counter, the pre-registered interaction, and its cost against range."""
    print("S6b. The early split (feintMode 3) against counters; 3 directions, 12 drones, seeds 32001–32160")
    arms = {k: by_sweep(rows(d, f's6b_{k}_')) for k in ('base', 'ax4', 'res2', 'at03', 'at08')}
    names = {'base': 'no counter (3 axes)', 'ax4': 'four axes', 'res2': 'reserve of 2', 'at03': 'split at 0.3', 'at08': 'split at 0.8'}
    cost: dict[str, dict[Any, float]] = {}
    for k, C in arms.items():
        A, B = C.get(0, {}), C.get(-1, {})
        compare(f'split early − none, {names[k]}', A, B)
        cost[k] = {s: J(A[s]) - J(B[s]) for s in A if s in B}

    def inter(k: str) -> Interval:
        """[split − none with counter k] − [split − none without a counter], matched by seed."""
        return ci([cost[k][s] - cost['base'][s] for s in cost[k] if s in cost['base']])

    print(f"  PRIMARY (pre-registered): four axes − no counter, interaction {fmt(inter('ax4'))}")
    print(f"  Secondary: reserve − no counter, interaction {fmt(inter('res2'))}")
    print("  Each counter's own cost, no feint (counter − baseline):")
    for k in ('ax4', 'res2'):
        compare(f'{names[k]} − 3 axes, no feint', arms[k].get(-1, {}), arms['base'].get(-1, {}))
    print("  The split's range (no counter; 0.6 is section 33's):")
    for k in ('at03', 'base', 'at08'):
        c = list(cost[k].values())
        print(f"   {names[k] if k != 'base' else 'split at 0.6':<18} ΔJ(10) {fmt(ci(c))}")


def first_screen_from(r: Row) -> str | None:
    """The order the first screen decision of a fight replaced (None if the wing never screened or no log)."""
    for x in r.get('decisions') or []:
        if x['to'] == 'screen':
            return x['from']
    return None


def s6c(d: str) -> None:
    """Forward escort and earlier trigger vs none in C1 (primary) and C2 (by origin), and C1's tempo cost."""
    print("S6c. Leaving defend for the screen: forward escort (0.5) and earlier trigger (+700 m) vs none")
    for c, seeds in (('c1', '33001–33400, swarm only'), ('c2', '33401–33800, late swarm with raiders')):
        F, T = by_sweep(rows(d, f's6c_{c}_fwd_')), by_sweep(rows(d, f's6c_{c}_trig_'))
        none = F.get(0, {})
        print(f"  {c.upper()} (seeds {seeds}); fights with a forward escort out: "
              f"{sum((r.get('forwardUpdates') or 0) > 0 for r in F.get(0.5, {}).values())}/{len(F.get(0.5, {}))}")
        prim = compare('forward escort − none', F.get(0.5, {}), none)
        compare('earlier trigger − none', T.get(700, {}), none)
        if c == 'c1' and prim:
            print(f"  PRIMARY (pre-registered, C1): forward escort − none {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
        if c == 'c2':
            for origin in ('defend', 'attack'):
                keep = {s for s, r in none.items() if first_screen_from(r) == origin}
                print(f"   first screen replaced {origin} ({len(keep)} fights):")
                compare('  forward escort − none', {s: r for s, r in F.get(0.5, {}).items() if s in keep}, {s: none[s] for s in keep})
                compare('  earlier trigger − none', {s: r for s, r in T.get(700, {}).items() if s in keep}, {s: none[s] for s in keep})
    by: dict[Any, dict[Any, Row]] = defaultdict(dict)
    for r in rows(d, 's6c_c1_tempo_'):
        by[r['seed']][r['dt']] = r
    ss = [s for s, v in by.items() if all(k in v for k in (None, 0, 3))]
    if ss:
        same = sum((J(by[s][0]), by[s][0]['time']) == (J(by[s][None]), by[s][None]['time']) for s in ss)
        print(f"  C1 tempo cost (seeds 33001–33200, {len(ss)} fights; Δt = 0 reproduces {same}):")
        compare('first screen +3 s − 0', {s: by[s][3] for s in ss}, {s: by[s][0] for s in ss})


if __name__ == '__main__':
    args = sys.argv[1:]
    cmds = {'s6a': [s6a], 's6b': [s6b], 's6c': [s6c], 'all': [s6a, s6b, s6c]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
