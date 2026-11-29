#!/usr/bin/env python3
"""Order-switching cost × override hold time (stdlib only).

Reads per-trial rows from `LAB_TRIALS=DIR/g_op<o>_tau<τ>.json scripts/lab.sh …`
(sweep = overrideHold) and prints, per simulated operator and re-tasking delay τ:
pilot damage, drones lost, pilot lost, wins, order changes and re-tasking events
by hold time, plus paired differences (same seeds) against the no-operator wing
with the same τ, and the effect of τ at each hold.

  python3 analysis/order_switching.py DIR [LAMBDA]

LAMBDA (default 10) is the value of a drone in pilot damage points for the
combined cost J = damage + λ·drones lost (docs/FINDINGS.md §13).
"""

import json, math, os, sys


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


OPS = {0: 'none', 1: 'panicky', 2: 'random', 3: 'anticipatory'}
T975 = {39: 2.023, 79: 1.990, 119: 1.980}


def ci(ds):
    """Mean of paired differences with a 95% t confidence interval: returns (mean, low, high)."""
    n = len(ds)
    m = sum(ds) / n
    s = math.sqrt(sum((d - m) ** 2 for d in ds) / (n - 1)) if n > 1 else 0
    h = T975.get(n - 1, 1.96) * s / math.sqrt(n)
    return m, m - h, m + h


def mcnemar(b, c):
    """Two-sided exact McNemar p-value for b vs c discordant pairs (binomial, p = 1/2)."""
    n = b + c
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(0, min(b, c) + 1)) / 2**n)


def load(d, op, tau):
    """Merge every seed batch for this (operator, τ): files <prefix>_op<o>_tau<τ>.json."""
    files = [f for f in os.listdir(d) if f.endswith(f'_op{op}_tau{tau}.json') and not f.startswith('lead')]
    if not files:
        return None
    cells = {}
    for f in files:
        for r in read_json(os.path.join(d, f)):
            cells.setdefault(r['sweep'], {})[r['seed']] = r
    return cells


def corr(x, y):
    """Pearson correlation of x and y (NaN if either is constant)."""
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy) if sxx and syy else float('nan')


def main(d, lam=10.0):
    """Order-switching experiment: re-tasking delay τ × override hold × operator type, paired with the
    no-operator wing on the same seeds. Prints per operator and τ the ΔJ of each hold, the effect of τ,
    and the trend of J with hold time. lam: λ in J."""
    taus = sorted(
        {int(f.split('_tau')[1].split('.')[0]) for f in os.listdir(d) if '_op' in f and f.endswith('.json')}
    )
    J = lambda r: r['leaderDamage'] + lam * r['dronesLost']
    lost = lambda r: r['outcome'] == 'loss'
    data = {(op, tau): load(d, op, tau) for op in OPS for tau in taus}
    n0 = len(next(iter(data[(0, taus[0])].values()))) if data.get((0, taus[0])) else 0
    print(
        f'J = pilot damage + {lam:g} × drones lost. Paired vs the no-operator wing at the same τ ({n0} seeds).'
    )
    for op in OPS:
        for tau in taus:
            c = data[(op, tau)]
            if not c:
                continue
            base = data[(0, tau)]
            print(f'\n== operator {OPS[op]}, re-tasking delay τ = {tau} s')
            print(
                '   hold   damage  lost  pilot lost  wins  overrides  order changes  re-tasks    ΔJ vs no operator [95% CI]   pilot lost b/c (p)'
            )
            for hold in sorted(c):
                rows = list(c[hold].values())
                n = len(rows)
                mean = lambda k: sum(r[k] for r in rows) / n
                line = f"   {hold:>4g}  {mean('leaderDamage'):7.1f} {mean('dronesLost'):5.2f}  {sum(map(lost, rows)) / n:9.0%}  {sum(r['outcome'] == 'win' for r in rows) / n:4.0%}  {mean('overrides'):9.1f}  {mean('orderChanges'):13.1f}  {mean('retasks'):8.1f}"
                if op != 0 and base:
                    b0 = next(iter(base.values()))
                    seeds = sorted(set(c[hold]) & set(b0))
                    m, lo, hi = ci([J(c[hold][s]) - J(b0[s]) for s in seeds])
                    bb = sum(lost(c[hold][s]) and not lost(b0[s]) for s in seeds)
                    cc = sum(lost(b0[s]) and not lost(c[hold][s]) for s in seeds)
                    line += f"   {m:+7.1f} [{lo:+6.1f}, {hi:+6.1f}]      {bb}/{cc} ({mcnemar(bb, cc):.3f})"
                print(line)
    # Effect of the switching cost itself: τ vs τ = 0 at each hold, per operator.
    if 0 in taus:
        print('\nEffect of the re-tasking delay: ΔJ(τ) − J(τ = 0), same operator, hold and seeds')
        for op in OPS:
            for tau in taus:
                if tau == 0 or not data[(op, tau)] or not data[(op, 0)]:
                    continue
                parts = []
                for hold in sorted(data[(op, tau)]):
                    A, B = data[(op, 0)][hold], data[(op, tau)][hold]
                    seeds = sorted(set(A) & set(B))
                    m, lo, hi = ci([J(B[s]) - J(A[s]) for s in seeds])
                    parts.append(f"{hold:g}s {m:+5.1f} [{lo:+5.1f},{hi:+5.1f}]")
                print(f"   {OPS[op]:<12} τ={tau}: " + '  '.join(parts))
    # Pairing efficiency: correlation of J between paired cells (same seeds).
    if data.get((0, 0)) and data.get((0, 2)):
        A = next(iter(data[(0, 0)].values()))
        B = next(iter(data[(0, 2)].values()))
        seeds = sorted(set(A) & set(B))
        print(
            f"\nPairing: corr(J) between the no-operator wing at τ = 0 and τ = 2 over {len(seeds)} seeds = {corr([J(A[s]) for s in seeds], [J(B[s]) for s in seeds]):+.2f}"
        )
        for op in (1, 2, 3):
            if data.get((op, 0)):
                C = data[(op, 0)]
                h = sorted(C)
                r1 = corr([J(C[h[0]][s]) for s in seeds], [J(C[h[-1]][s]) for s in seeds])
                r0 = corr([J(A[s]) for s in seeds], [J(C[20][s]) for s in seeds]) if 20 in C else float('nan')
                print(
                    f"   {OPS[op]}: corr(J) hold {h[0]:g} s vs {h[-1]:g} s = {r1:+.2f}; vs no operator (hold 20 s) = {r0:+.2f}"
                )
    # Slope of J in hold time (per operator, τ): least squares over the per-seed values.
    print('\nTrend of J with hold time (OLS slope per 10 s of hold, seed-paired: per-seed slopes then t-CI)')
    for op in OPS:
        if op == 0:
            continue
        for tau in taus:
            c = data[(op, tau)]
            if not c:
                continue
            hs = sorted(c)
            seeds = sorted(set.intersection(*[set(c[h]) for h in hs]))
            mx = sum(hs) / len(hs)
            sxx = sum((h - mx) ** 2 for h in hs)
            slopes = [10 * sum((h - mx) * J(c[h][s]) for h in hs) / sxx for s in seeds]
            m, lo, hi = ci(slopes)
            best = min(hs, key=lambda h: sum(J(r) for r in c[h].values()))
            print(
                f"   {OPS[op]:<12} τ={tau}: {m:+6.1f} [{lo:+6.1f}, {hi:+6.1f}] per 10 s; lowest mean J at hold {best:g} s"
            )


def lead(d, lam=10.0):
    """Dead-time compensation: files lead_<batch>_tau<τ>.json (sweep = lead speed), no operator."""
    J = lambda r: r['leaderDamage'] + lam * r['dronesLost']
    lost = lambda r: r['outcome'] == 'loss'
    base0 = next(iter(load(d, 0, 0).values()))
    print(
        '\nDead-time compensation (no operator): screen a swarm lead·τ m earlier. Baselines: same τ without lead, and τ = 0.'
    )
    print(
        '   τ   lead m/s  trigger km   damage  lost  pilot lost  wins    ΔJ vs no lead [95% CI]   lost b/c (p)    ΔJ vs τ = 0 [95% CI]   lost b/c (p)'
    )
    for tau in (2, 5):
        cells = {}
        for f in os.listdir(d):
            if f.startswith('lead_') and f.endswith(f'_tau{tau}.json'):
                for r in read_json(os.path.join(d, f)):
                    cells.setdefault(r['sweep'], {})[r['seed']] = r
        nolead = next(iter(load(d, 0, tau).values()))
        for v in [0] + sorted(cells):
            C = nolead if v == 0 else cells[v]
            seeds = sorted(set(C) & set(nolead) & set(base0))
            rows = [C[s] for s in seeds]
            n = len(rows)
            line = f"   {tau}   {v:>6g}     {(1800 + v * tau) / 1000:5.2f}    {sum(r['leaderDamage'] for r in rows) / n:6.1f} {sum(r['dronesLost'] for r in rows) / n:5.2f}  {sum(map(lost, rows)) / n:9.0%}  {sum(r['outcome'] == 'win' for r in rows) / n:4.0%}"
            if not v:
                line += '   ' + '—'.center(40)
            for ref in ((nolead,) if v else ()) + (base0,):
                m, lo, hi = ci([J(C[s]) - J(ref[s]) for s in seeds])
                b = sum(lost(C[s]) and not lost(ref[s]) for s in seeds)
                c = sum(lost(ref[s]) and not lost(C[s]) for s in seeds)
                line += f"   {m:+6.1f} [{lo:+6.1f}, {hi:+6.1f}]   {b:>2}/{c:<2} ({mcnemar(b, c):.3f})"
            print(line)


if __name__ == '__main__':
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
    if any(f.startswith('lead_') for f in os.listdir(sys.argv[1])):
        lead(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
