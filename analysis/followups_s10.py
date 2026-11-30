#!/usr/bin/env python3
"""Tenth batch: how the fight begins (start order × raider arrival) and a larger test of swarm-trigger hysteresis.

  python3 analysis/followups_s10.py s10a DIR    hold effects by start order × raider delay; mode 4
  python3 analysis/followups_s10.py s10b DIR    hysteresis non-inferiority (pooled with S9f if DIR/../s9 exists)
  python3 analysis/followups_s10.py all DIR

DIR is .smoke/s10. Pre-registered in docs/PREREGISTRATION.md (tenth batch, 2026-11-30); results in FINDINGS
§38. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. Stdlib only.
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
    """All rows of DIR/<prefix>*.json (non-empty files holding a list) as one list."""
    out: list[Row] = []
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            data = read_json(os.path.join(d, f))
            if isinstance(data, list):
                out += data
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
        print(f"   {label:<40} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a['leaderDamage'] - b['leaderDamage'] for a, b in pr])
    dL = ci([a['dronesLost'] - b['dronesLost'] for a, b in pr])
    s = sum(lost(b) and not lost(a) for a, b in pr)
    k = sum(lost(a) and not lost(b) for a, b in pr)
    same = sum(J(a) == J(b) and a['time'] == b['time'] for a, b in pr)
    print(
        f"   {label:<40} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}"
        f"  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})  identical {same}"
    )
    return dJ


def by_sweep(rs: list[Row]) -> dict[float, dict[Any, Row]]:
    """{sweep value: {seed: row}}."""
    out: dict[float, dict[Any, Row]] = defaultdict(dict)
    for r in rs:
        out[r['sweep']][r['seed']] = r
    return out


def flipflops(dec: list[Row], window: float = 5.0) -> list[tuple[str, str]]:
    """The flip-flops in a decision log: each a → b followed by b → a within `window` s, as (a, b)."""
    out = []
    for x, y in zip(dec, dec[1:]):
        if y['from'] == x['to'] and y['to'] == x['from'] and y['t'] - x['t'] <= window:
            out.append((x['from'], x['to']))
    return out


def audit(label: str, rs: list[Row]) -> None:
    """Print order changes per fight, the share of chattering fights (≥ 3 flip-flops) and the transitions."""
    if not rs:
        print(f"   {label:<34} no data")
        return
    ff = [flipflops(r.get('decisions') or []) for r in rs]
    chat = sum(len(f) >= 3 for f in ff)
    kinds: dict[tuple[str, str], int] = defaultdict(int)
    for f in ff:
        for a, b in f:
            kinds[tuple(sorted((a, b)))] += 1  # type: ignore[index]
    top = ', '.join(f"{a}↔{b} {n}" for (a, b), n in sorted(kinds.items(), key=lambda t: -t[1])[:3]) or '—'
    nd = [len(r.get('decisions') or []) for r in rs]
    print(f"   {label:<34} n {len(rs):4}  decisions/fight {st.mean(nd):5.1f} (max {max(nd):3})  flip-flops/fight {st.mean(len(f) for f in ff):4.2f}"
          f"  chattering {chat / len(rs):5.1%}{'  ← CHATTERS' if chat / len(rs) >= 0.05 else ''}  [{top}]")


def cell(d: str, so: int, dl: int, mode: int) -> dict[float, dict[Any, Row]]:
    """Rows of one S10a cell (start order, raider delay, hold mode) by sweep value (openingHold) and seed."""
    return by_sweep(rows(d, f's10a_so{so}_d{dl}_m{mode}_'))


def s10a(d: str) -> None:
    """Hold effects by start order × raider delay (3 raiders, skill 0.37); interaction primary; mode 4."""
    print("S10a. Raiders only (3, skill 0.37), 8 drones; start order × raider delay; seeds 46001–46400 per cell")
    eff: dict[tuple[int, int], list[float]] = {}
    for so, son in ((0, 'defend'), (1, 'form up')):
        for dl in (0, 3):
            C2, C4 = cell(d, so, dl, 2), cell(d, so, dl, 4)
            none, h2, h4 = C2.get(0, {}), C2.get(6, {}), C4.get(6, {})
            if none:
                rs = list(none.values())
                first = [r['decisions'][0]['to'] if r.get('decisions') else '—' for r in rs]
                print(f"   start {son:<7} delay {dl} s: no-hold J(10) {st.mean(J(r) for r in rs):5.1f}"
                      f"  first decision attack in {first.count('attack')}/{len(rs)}")
            compare('   hold (mode 2) − none', h2, none)
            compare('   escort hold (mode 4) − none', h4, none)
            eff[(so, dl)] = [J(h2[s]) - J(none[s]) for s in h2 if s in none]
    if len(eff) == 4 and all(eff.values()):
        m = {k: st.mean(v) for k, v in eff.items()}
        se = {k: st.stdev(v) / math.sqrt(len(v)) for k, v in eff.items()}

        def contrast(label: str, w: dict[tuple[int, int], float]) -> Interval:
            """Print and return a linear contrast of the four cells' hold effects with a 95% interval."""
            est = sum(w[k] * m[k] for k in w)
            h = 1.96 * math.sqrt(sum((w[k] * se[k]) ** 2 for k in w))
            print(f"   {label:<58} {est:+.1f} [{est - h:+.1f}, {est + h:+.1f}]")
            return est, est - h, est + h
        prim = contrast('start order: hold effect, form up − defend (PRIMARY)', {(1, 0): .5, (1, 3): .5, (0, 0): -.5, (0, 3): -.5})
        contrast('raider delay: hold effect, 3 s − 0 s', {(0, 3): .5, (1, 3): .5, (0, 0): -.5, (1, 0): -.5})
        contrast('interaction (start order × delay)', {(1, 3): 1, (0, 0): 1, (1, 0): -1, (0, 3): -1})
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[1] > 0 else 'not confirmed'}")


def s10b(d: str) -> None:
    """Hysteresis H = 300 m vs 0: chatter and ΔJ(10) per scenario; pooled three-axis non-inferiority primary."""
    print("S10b. Swarm-trigger hysteresis (swarmExit 300 m); three-axis seeds 47001–48000, others 47001–47400")
    pooledA: dict[Any, Row] = {}
    pooledB: dict[Any, Row] = {}
    chat_ok, ok = [], []
    for k, name in (('axes', 'three axes'), ('stag', 'three axes staggered'), ('late', 'late swarm'), ('swarm', 'swarm only')):
        C = by_sweep(rows(d, f's10b_{k}_'))
        A, B = C.get(300, {}), C.get(0, {})
        audit(f'{name}, H 0', list(B.values()))
        audit(f'{name}, H 300', list(A.values()))
        dj = compare(f'{name}: H 300 − H 0', A, B)
        if k in ('axes', 'stag'):
            pooledA.update({(k, s): r for s, r in A.items()})
            pooledB.update({(k, s): r for s, r in B.items()})
            chat_ok.append(bool(A) and sum(len(flipflops(r.get('decisions') or [])) >= 3 for r in A.values()) / len(A) < 0.05)
        else:
            ok.append(dj is not None and dj[2] < 3)
    prim = compare('pooled three-axis (PRIMARY, non-inferiority)', pooledA, pooledB)
    s9 = os.path.join(os.path.dirname(d.rstrip('/')), 's9')
    if os.path.isdir(s9):
        for k in ('axes', 'stag'):
            C = by_sweep(rows(s9, f's9f_{k}_'))
            pooledA.update({('s9', k, s): r for s, r in C.get(300, {}).items()})
            pooledB.update({('s9', k, s): r for s, r in C.get(0, {}).items()})
        compare('pooled with S9f (secondary)', pooledA, pooledB)
    if prim:
        print(f"  PRIMARY (pre-registered, upper < +3): {fmt(prim)} → {'met' if prim[2] < 3 else 'not met'}")
        print(f"  DECISION RULE: {'ADOPT swarmExit 300' if prim[2] < 3 and all(chat_ok) and all(ok) else 'keep 0'}")


if __name__ == '__main__':
    args = sys.argv[1:]
    cmds = {'s10a': [s10a], 's10b': [s10b], 'all': [s10a, s10b]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
