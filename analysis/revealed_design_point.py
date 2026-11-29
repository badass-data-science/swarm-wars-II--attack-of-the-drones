#!/usr/bin/env python3
"""A new design point for the revealed drone-value study, between λ = 12.75 and 20.75 (stdlib only).

  python3 analysis/revealed_design_point.py candidates DIR   expected outcomes and break-evens of each candidate
  python3 analysis/revealed_design_point.py choose DIR       print "name drones locusts set" of the chosen one (or "none")
  python3 analysis/revealed_design_point.py replicate DIR    break-even of the chosen attack on fresh seeds, bootstrap CI

Candidates whose files are not in DIR are skipped, so the same script serves later batches (E9: .smoke/s4).

DIR holds the Swarm Lab rows from .smoke/mrs/queue.sh: dp_<name>_b{1000,2000}.json (the design's seeds
1001–1040 and 2001–2040) and rep_<name>_b*.json (seeds 18001–18160); sweep = splitRule (4 urgency,
3 threat-aware, 0 single). Pre-registered in docs/PREREGISTRATION.md (2026-11-29, S3a): choose the
candidate whose break-even into the single screen lies in [13, 20.75], closest to 16.75. E8 and E are
controls that must reproduce analysis/revealed_design.json.
"""

import json
import os
import random
import sys
from collections import defaultdict
from collections.abc import Callable

POLICY = {4: 'urgency', 3: 'threat', 0: 'single'}
# name: (drones, locusts, Swarm Lab `set` string, condition fields for the design)
CANDIDATES = {
    'E9': (9, 48, 'swarmAxes:3,swarmMainShare:0.5', {'axes': 3, 'locusts': 48, 'mainShare': 0.5}),
    'E10': (10, 48, 'swarmAxes:3,swarmMainShare:0.5', {'axes': 3, 'locusts': 48, 'mainShare': 0.5}),
    'E40': (12, 40, 'swarmAxes:3,swarmMainShare:0.5', {'axes': 3, 'locusts': 40, 'mainShare': 0.5}),
    'A10': (10, 48, 'swarmAxes:3', {'axes': 3, 'locusts': 48}),
}
CONTROLS = ('E8', 'E')
WINDOW, TARGET = (13.0, 20.75), 16.75
LAM = [x / 4 for x in range(0, 401)]


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def load(d, prefix):
    """Rows of DIR/<prefix>*.json as {policy name: {seed: row}}."""
    cells = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                cells[POLICY[r['sweep']]][r['seed']] = r
    return cells


def expected(cells, seeds=None):
    """{policy: [mean pilot damage, mean drones lost]} over the given seeds (default: all)."""
    out = {}
    for k in ('urgency', 'threat', 'single'):
        rows = [cells[k][x] for x in (seeds or cells[k])]
        out[k] = [sum(r['leaderDamage'] for r in rows) / len(rows), sum(r['dronesLost'] for r in rows) / len(rows)]
    return out


def rounded(exp):
    """Expected values rounded as in the design file: damage to whole points, drones lost to 0.1."""
    return {k: [round(v[0]), round(v[1], 1)] for k, v in exp.items()}


def segments(exp):
    """[(λ from, best policy)] for λ on the grid 0–100: where the J-optimal policy changes."""
    segs, prev = [], None
    for lam in LAM:
        best = min(exp, key=lambda p: exp[p][0] + lam * exp[p][1])
        if best != prev:
            segs.append((lam, best))
            prev = best
    return segs


def to_single(exp):
    """The λ from which the single screen is J-optimal (None if it never is on 0–100)."""
    return next((lam for lam, p in segments(exp) if p == 'single'), None)


def describe(name, exp):
    """One line: expected damage / drones lost per policy and the break-evens."""
    segs = ', '.join(f"{p} from λ={lam:g}" for lam, p in segments(exp))
    cells = '   '.join(f"{k} {v[0]:.0f}/{v[1]:.1f}" for k, v in exp.items())
    return f"   {name:<5} {cells}    best: {segs}"


def candidates(d, quiet=False):
    """Print controls (vs the design file) and candidates with their break-evens; return {name: rounded exp}."""
    design = {c['id']: c['expected'] for c in read_json(os.path.join(os.path.dirname(__file__), 'revealed_design.json'))['conditions']}
    out = {}
    if not quiet:
        print("Controls (must match analysis/revealed_design.json), seeds 1001–1040 and 2001–2040:")
    for n in CONTROLS:
        c = load(d, f'dp_{n}_')
        if not all(c.get(k) for k in ('urgency', 'threat', 'single')):
            continue   # controls not run in this directory
        e = rounded(expected(c))
        if not quiet:
            print(describe(n, e) + f"    design file: {design.get(n)}  {'MATCH' if design.get(n) == e else 'DIFFERS'}")
    if not quiet:
        print("Candidates:")
    for n in CANDIDATES:
        c = load(d, f'dp_{n}_')
        if not all(c.get(k) for k in ('urgency', 'threat', 'single')):
            continue
        e = rounded(expected(c))
        out[n] = e
        if not quiet:
            print(describe(n, e) + f"    → single from λ = {to_single(e)}")
    return out


def choose(d, quiet=False):
    """Apply the pre-registered selection rule; print 'name drones locusts set' or 'none'."""
    c = candidates(d, quiet=True)
    ok = {n: to_single(e) for n, e in c.items() if to_single(e) is not None and WINDOW[0] <= to_single(e) <= WINDOW[1]}
    best = min(ok, key=lambda n: abs(ok[n] - TARGET)) if ok else None
    if not quiet:
        print(f"{best} {CANDIDATES[best][0]} {CANDIDATES[best][1]} {CANDIDATES[best][2]}" if best else "none")
    return best


def replicate(d):
    """Break-even into the single screen for the chosen attack on fresh seeds, with a 95% bootstrap interval."""
    best = choose(d, quiet=True)
    if not best:
        print('no candidate qualified')
        return
    c = load(d, f'rep_{best}_')
    seeds = sorted(set(c['urgency']) & set(c['threat']) & set(c['single']))
    e = expected(c, seeds)
    rng = random.Random(11)
    boot = []
    for _ in range(2000):
        s = [rng.choice(seeds) for _ in seeds]
        b = to_single(expected(c, s))
        boot.append(b if b is not None else 100.0)
    boot.sort()
    lo, hi = boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot)) - 1]
    print(f"Replication of {best}, seeds 18001–18160 (n = {len(seeds)}):")
    print(describe(best, e))
    print(f"   break-even into single: λ = {to_single(e)} (95% bootstrap interval {lo:g}–{hi:g});"
          f" design-seed value {to_single(candidates(d, quiet=True)[best])}")


if __name__ == '__main__':
    args = sys.argv[1:]
    cmds: dict[str, Callable[..., object]] = {'candidates': candidates, 'choose': choose, 'replicate': replicate}
    if len(args) == 2 and args[0] in cmds:
        cmds[args[0]](args[1])
    else:
        print(__doc__)
