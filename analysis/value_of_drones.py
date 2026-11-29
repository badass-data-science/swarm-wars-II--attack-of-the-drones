#!/usr/bin/env python3
"""Value-of-drones analysis (stdlib only).

Objective: J_lambda = E[pilot damage] + lambda * E[drones lost], with lambda in
pilot damage points (shield + hull, 200 in all) per drone. Also the
pilot-loss form J_mu = P(pilot lost) + mu * E[drones lost].

Inputs are per-trial JSON files written by `LAB_TRIALS=file scripts/lab.sh …`
(rows: sweep, seed, outcome, leaderDamage, dronesLost, …).

  python3 analysis/value_of_drones.py calibrate DIR
  python3 analysis/value_of_drones.py frontier DIR LAMBDAS
  python3 analysis/value_of_drones.py envelope DIR      (fixed policies only)

DIR holds scen.sh (name drones set), fix_<name>.json (splitRule 0,3,4),
lam_<name>.json (droneValue sweep) and cal_m{4,8,12}.json (splitMinN 1,m+1).
"""

import json, math, os, sys
from collections import defaultdict


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def read_text(path):
    """The text of the file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return fh.read()


T975 = {39: 2.023, 79: 1.990, 119: 1.980}


def tcrit(df):
    """Two-sided 95% t critical value for df (table, then a 1.96 + 2.4/df approximation)."""
    if df in T975:
        return T975[df]
    return 1.96 + 2.4 / max(df, 1)  # adequate for df ≥ 20


def load(path):
    """sweep value → {seed: row}"""
    cells = defaultdict(dict)
    for r in read_json(path):
        cells[r['sweep']][r['seed']] = r
    return cells


def mean(xs):
    """Arithmetic mean of xs."""
    return sum(xs) / len(xs)


def ci(ds):
    """Mean of paired differences with a 95% t confidence interval: returns (mean, low, high)."""
    n = len(ds)
    m = mean(ds)
    s = math.sqrt(sum((d - m) ** 2 for d in ds) / (n - 1)) if n > 1 else 0
    h = tcrit(n - 1) * s / math.sqrt(n)
    return m, m - h, m + h


def J(r, lam):
    """Engagement cost J(λ) = pilot damage + λ · drones lost (damage in shield + hull points)."""
    return r['leaderDamage'] + lam * r['dronesLost']


def lost(r):
    """1 if the pilot was killed in this engagement, else 0."""
    return 1.0 if r['outcome'] == 'loss' else 0.0


def ols(xs, ys):
    """y = b0 + b1 x; returns (b0, b1, se0, se1)."""
    n = len(xs)
    mx = mean(xs)
    my = mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    b1 = sxy / sxx
    b0 = my - b1 * mx
    res = [y - b0 - b1 * x for x, y in zip(xs, ys)]
    s2 = sum(e * e for e in res) / (n - 2)
    return b0, b1, math.sqrt(s2 * (1 / n + mx * mx / sxx)), math.sqrt(s2 / sxx)


def ols0(xs, ys):
    """y = b x (through the origin); returns (b, se)."""
    sxx = sum(x * x for x in xs)
    b = sum(x * y for x, y in zip(xs, ys)) / sxx
    s2 = sum((y - b * x) ** 2 for x, y in zip(xs, ys)) / (len(xs) - 1)
    return b, math.sqrt(s2 / sxx)


def calibrate(d):
    """Marginal value of a disk for a side group of m locusts: cover all (n* = 1)
    vs leave the side group uncovered (n* = m + 1). Per-seed paired differences."""
    X, dD, dL, rows = [], [], [], []
    for m in (4, 8, 12):
        c = load(os.path.join(d, f'cal_m{m}.json'))
        cover, skip = c[1], c[m + 1]
        seeds = sorted(set(cover) & set(skip))
        ddam = [
            skip[s]['leaderDamage'] - cover[s]['leaderDamage'] for s in seeds
        ]  # damage avoided by covering
        dlos = [
            cover[s]['dronesLost'] - skip[s]['dronesLost'] for s in seeds
        ]  # extra drones lost by covering
        dsurv = sum(lost(skip[s]) - lost(cover[s]) for s in seeds)
        X += [m] * len(seeds)
        dD += ddam
        dL += dlos
        rows.append((m, ci(ddam), ci(dlos), dsurv, len(seeds)))
    print(
        'Calibration: give a side group of m locusts its own disk (cover) vs not (skip); 12 drones, 3 groups, seeds 2001–2040'
    )
    print(
        f"{'m':>3} {'ΔD avoided':>26} {'ΔL extra drones lost':>26} {'pilot saved (net)':>18}  implied λ = ΔD/ΔL"
    )
    for m, a, b, s, n in rows:
        lam = a[0] / b[0] if b[0] > 0 else float('inf')
        print(
            f"{m:>3} {a[0]:+8.1f} [{a[1]:+6.1f},{a[2]:+6.1f}]   {b[0]:+8.2f} [{b[1]:+5.2f},{b[2]:+5.2f}]   {s:>+10.0f}/{n}        {lam:6.1f}"
        )
    a, sa = ols0(X, dD)
    a0, a1, sa0, sa1 = ols(X, dD)
    c0, c1, s0, s1 = ols(X, dL)
    print(
        f"fit ΔD = a·n:          a  = {a:.3f} ± {sa:.3f}  (with intercept: {a0:+.2f} ± {sa0:.2f} + {a1:.3f} ± {sa1:.3f}·n)"
    )
    print(f"fit ΔL = c0 + c1·n:    c0 = {c0:.3f} ± {s0:.3f}, c1 = {c1:.4f} ± {s1:.4f}")
    print(
        f"λ-rule: cover iff n ≥ n*(λ) = λ·c0 / (a − λ·c1); never above λ = a/c1 = {a / c1 if c1 > 0 else float('inf'):.1f}"
    )
    if abs(c1) < 2 * s1:  # c1 not distinguishable from 0: constant cost per disk
        c0, sc0 = mean(dL), ci(dL)
        c1 = 0.0
        print(
            f"c1 within 2 SE of 0 → constrained model ΔL = c0: c0 = {c0:.3f} [{sc0[1]:.2f}, {sc0[2]:.2f}]; n*(λ) = λ·c0/a = {c0 / a:.2f}·λ"
        )
        print(
            f"with the intercept model ΔD = a0 + a·n: n*(λ) = (λ·c0 − a0)/a = {-a0 / a1:.2f} + {c0 / a1:.3f}·λ"
        )
        for lam in (0, 5, 10, 20, 40, 80, 160):
            print(f"   λ = {lam:>3}: n* = {max(1, (lam * c0 - a0) / a1):.1f}")
    for lam in (0, 2, 5, 10, 15, 20, 30):
        ns = float('inf') if a <= lam * c1 else max(1, lam * c0 / (a - lam * c1))
        print(f"   λ = {lam:>3}: n* = {ns:.1f}")
    return a, c0, c1


def frontier(d, lams):
    """Per scenario: J(λ) for the fixed policies and the λ-rule run at each λ."""
    scen = [
        l.split()
        for l in read_text(os.path.join(d, 'scen.sh')).splitlines()
        if l.strip() and not l.startswith('#')
    ]
    names = {0: 'single', 3: 'threat-aware', 4: 'urgency split'}
    pooled = defaultdict(list)  # (rule λ, policy) → per-seed ΔJ pooled over scenarios
    regret = defaultdict(list)
    summary = []
    allstats, allpol = {}, {}
    for n, *_ in scen:
        fx = load(os.path.join(d, f'fix_{n}.json'))
        lv = load(os.path.join(d, f'lam_{n}.json')) if lams else {}
        pol = {names[k]: fx[k] for k in (0, 3, 4)}
        for lam in lams:
            pol[f'λ-rule {lam:g}'] = lv[lam]
        stats = {
            p: (
                mean([r['leaderDamage'] for r in c.values()]),
                mean([r['dronesLost'] for r in c.values()]),
                mean([lost(r) for r in c.values()]),
                mean([r['outcome'] == 'win' for r in c.values()]),
            )
            for p, c in pol.items()
        }
        allstats[n] = stats
        allpol[n] = pol
        print(f"\n== {n}: pilot damage / drones lost / pilot lost / wins")
        for p, (D, L, P, W) in stats.items():
            print(f"   {p:<16} {D:6.1f} / {L:4.2f} / {P:4.0%} / {W:4.0%}")
        # Lower envelope over the three fixed policies: which is best for which λ.
        grid = [x / 2 for x in range(0, 201)]
        best = [
            min(('single', 'threat-aware', 'urgency split'), key=lambda p: stats[p][0] + g * stats[p][1])
            for g in grid
        ]
        segs = []
        for g, b in zip(grid, best):
            if not segs or segs[-1][1] != b:
                segs.append([g, b])
        print('   best fixed policy by λ: ' + ', '.join(f"{b} from λ={g:g}" for g, b in segs))
        for lam in lams:
            rule = lv[lam]
            row = [n, lam]
            for p in ('single', 'threat-aware', 'urgency split'):
                c = pol[p]
                seeds = sorted(set(c) & set(rule))
                ds = [J(rule[s], lam) - J(c[s], lam) for s in seeds]
                pooled[(lam, p)] += ds
                row.append(ci(ds))
            Jr = stats[f'λ-rule {lam:g}'][0] + lam * stats[f'λ-rule {lam:g}'][1]
            Jbest = min(stats[p][0] + lam * stats[p][1] for p in ('single', 'threat-aware', 'urgency split'))
            regret[lam].append(Jr - Jbest)
            row.append(Jr - Jbest)
            summary.append(row)
    print(
        '\nΔJ(λ) = J(λ-rule at λ) − J(fixed policy), paired, 95% t-CI; regret vs best fixed policy for that scenario'
    )
    for n, lam, a, b, c, rg in summary:
        f = lambda x: f"{x[0]:+6.1f} [{x[1]:+6.1f},{x[2]:+6.1f}]"
        print(
            f"   {n:<4} λ={lam:<4g} vs single {f(a)}  vs threat {f(b)}  vs urgency {f(c)}  regret {rg:+6.1f}"
        )
    if not lams:
        print('\n(no λ-rule cells: fixed-policy envelope only)')
    print('\nPooled over scenarios (seed-level, n = 40 × scenarios):')
    for lam in lams:
        parts = []
        for p in ('single', 'threat-aware', 'urgency split'):
            m, lo, hi = ci(pooled[(lam, p)])
            parts.append(f"vs {p} {m:+5.1f} [{lo:+5.1f},{hi:+5.1f}]")
        print(
            f"   λ={lam:<4g} "
            + '  '.join(parts)
            + f"  mean regret {mean(regret[lam]):+5.1f}, max {max(regret[lam]):+5.1f}"
        )
    # Scenario-pooled means (each scenario weighted equally).
    pols = list(next(iter(allstats.values())).keys())
    P = {p: tuple(mean([allstats[n][p][i] for n in allstats]) for i in range(4)) for p in pols}
    print(
        '\nPooled over scenarios: pilot damage / drones lost / pilot lost / wins; J(λ) at the rule λ values'
    )
    for p in pols:
        D, L, Pl, W = P[p]
        print(
            f"   {p:<16} {D:6.1f} / {L:4.2f} / {Pl:5.1%} / {W:4.0%}   "
            + ' '.join(f"J({l:g})={D + l * L:6.1f}" for l in lams)
        )
    fixed = ('single', 'threat-aware', 'urgency split')
    grid = [x / 4 for x in range(0, 801)]
    segs = []
    for g in grid:
        b = min(fixed, key=lambda p: P[p][0] + g * P[p][1])
        if not segs or segs[-1][1] != b:
            segs.append([g, b])
    print('   pooled best fixed policy by λ: ' + ', '.join(f"{b} from λ={g:g}" for g, b in segs))
    # Break-even λ* = ΔD/ΔL between adjacent fixed policies, pooled over scenarios, with a
    # paired bootstrap over seeds (resampled within each scenario; 2000 draws, fixed RNG seed).
    import random

    rng = random.Random(1)

    def ratio(a, b, pick):
        """Pooled break-even λ between policies a and b: summed Δdamage over summed drones saved, over each scenario's seeds pick[n] (∞ if a saves none)."""
        dD = dL = 0.0
        for n in allpol:
            A, B = allpol[n][a], allpol[n][b]
            ss = pick[n]
            dD += mean([A[x]['leaderDamage'] - B[x]['leaderDamage'] for x in ss])
            dL += mean([B[x]['dronesLost'] - A[x]['dronesLost'] for x in ss])
        return dD / dL if dL > 0 else float('inf')

    base = {
        n: sorted(set(allpol[n]['single']) & set(allpol[n]['threat-aware']) & set(allpol[n]['urgency split']))
        for n in allpol
    }
    for a, b in (('threat-aware', 'urgency split'), ('single', 'threat-aware'), ('single', 'urgency split')):
        est = ratio(a, b, base)
        bs = sorted(
            ratio(a, b, {n: [rng.choice(v) for _ in v] for n, v in base.items()}) for _ in range(2000)
        )
        print(
            f"   break-even λ* ({b} vs {a}) = {est:.1f} damage points per drone, bootstrap 95% [{bs[50]:.1f}, {bs[1949]:.1f}]"
        )
    print(
        '   pilot-loss form J = P(lost) + μ·drones lost; break-even drones per pilot life (ΔL / ΔP), pooled:'
    )
    for a, b in (('single', 'threat-aware'), ('single', 'urgency split'), ('threat-aware', 'urgency split')):
        dP = P[a][2] - P[b][2]
        dL = P[b][1] - P[a][1]
        print(
            f"     {b} vs {a}: {dP:+.1%} pilot-loss risk for {dL:+.2f} drones → {dL / dP if dP > 0 else float('inf'):.0f} drones per pilot life"
        )


if __name__ == '__main__':
    cmd, d = sys.argv[1], sys.argv[2]
    if cmd == 'calibrate':
        calibrate(d)
    elif cmd == 'frontier':
        frontier(d, [float(x) for x in sys.argv[3].split(',')])
    elif cmd == 'envelope':
        frontier(d, [])
