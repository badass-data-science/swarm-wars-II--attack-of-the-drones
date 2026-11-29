#!/usr/bin/env python3
"""Swarm-size scaling with flak (stdlib only).

  python3 analysis/swarm_scaling.py DIR

DIR holds b_d<drones>_b<base>.json (Swarm Lab, autoScreen, 2 raiders, one attack axis,
flak on; sweep = locusts 8–48; seeds 6001–6080). Rows carry the wing's mean order
parameters (polarization, milling, dispersion, nearest-neighbour distance; 1 Hz samples
of the surviving drones).

Reports, per (drones, locusts): win / pilot-lost rates, pilot damage, drones lost, time,
wing polarization; marginal effect of +4 drones (paired by seed); where the win rate
crosses 50% and how steeply; whether outcomes depend only on the drone:locust ratio
(diagonal cells); and the wing size that minimises J(λ) = damage + λ·drones lost.
"""

import json, math, os, statistics as st, sys
from collections import defaultdict


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def load(d):
    """Scaling-grid rows (DIR/b_d*.json) as {(drones, locusts): {seed: row}}."""
    c = defaultdict(dict)  # (drones, locusts) → {seed: row}
    for f in sorted(os.listdir(d)):
        if f.startswith('b_d') and f.endswith('.json') and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                c[(r['drones'], r['sweep'])][r['seed']] = r
    return c


def ci(x):
    """Mean with a 95% normal-approximation confidence interval (±1.96 SE): returns (mean, low, high)."""
    m = st.mean(x)
    h = 1.96 * st.stdev(x) / math.sqrt(len(x)) if len(x) > 1 else 0
    return m, m - h, m + h


def wilson(k, n, z=1.96):
    """Wilson 95% interval for k successes in n trials: returns (low, high)."""
    if not n:
        return (0, 0)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    e = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0, c - e), min(1, c + e)


win = lambda r: 1.0 if r['outcome'] == 'win' else 0.0
lost = lambda r: 1.0 if r['outcome'] == 'loss' else 0.0


def table(c, D, L, name, f, fmt):
    """Print a drones × locusts table titled `name`: f(rows of a cell) formatted with fmt, for drone counts D and swarm sizes L."""
    print(f"\n{name}")
    print('   drones \\ locusts' + ''.join(f"{l:>9}" for l in L))
    for dr in D:
        print(
            f"   {dr:>16} "
            + ''.join(
                f"{fmt(st.mean(f(r) for r in c[(dr, l)].values())) if c.get((dr, l)) else '—':>9}" for l in L
            )
        )


def main(d):
    """Swarm-size scaling: loss probability, pilot damage and drones lost over the drones × locusts grid,
    the wing order parameters, the marginal value of 4 more drones, diminishing returns, the win-rate
    threshold per swarm size and its power law, the drones-lost law, and same-ratio comparisons."""
    c = load(d)
    D = sorted({k[0] for k in c})
    L = sorted({k[1] for k in c})
    n = {k: len(v) for k, v in c.items()}
    print(
        f"Swarm-size scaling: drones {D} × locusts {L}; seeds per cell {min(n.values())}–{max(n.values())}. 2 raiders, one attack axis, flak on, auto-screen."
    )
    table(c, D, L, 'Win rate (all raiders and locusts destroyed within 180 s)', win, lambda v: f"{v:.0%}")
    table(c, D, L, 'Pilot lost', lost, lambda v: f"{v:.0%}")
    table(c, D, L, 'Pilot damage (of 200)', lambda r: r['leaderDamage'], lambda v: f"{v:.0f}")
    table(c, D, L, 'Drones lost', lambda r: r['dronesLost'], lambda v: f"{v:.1f}")
    table(
        c,
        D,
        L,
        'Share of the wing lost',
        lambda r: r['dronesLost'] / max(1, r['drones']),
        lambda v: f"{v:.0%}",
    )
    table(
        c, D, L, 'Kills by the drones (locusts + raiders)', lambda r: r['killsByDrones'], lambda v: f"{v:.1f}"
    )
    table(c, D, L, 'Engagement time (s)', lambda r: r['time'], lambda v: f"{v:.0f}")
    has_w = lambda r: r.get('wing') is not None
    print('\nWing polarization (mean over the engagement; 1 = all drones flying the same way)')
    print('   drones \\ locusts' + ''.join(f"{l:>9}" for l in L))
    for dr in D:
        if dr < 2:
            continue
        print(
            f"   {dr:>16} "
            + ''.join(
                f"{st.mean(r['wing']['polarization'] for r in c[(dr, l)].values() if has_w(r)):>9.2f}"
                if any(has_w(r) for r in c[(dr, l)].values())
                else f"{'—':>9}"
                for l in L
            )
        )
    print('\nWing dispersion (RMS distance from the wing centroid, m)')
    for dr in D:
        if dr < 2:
            continue
        print(
            f"   {dr:>16} "
            + ''.join(
                f"{st.mean(r['wing']['dispersion'] for r in c[(dr, l)].values() if has_w(r)):>9.0f}"
                if any(has_w(r) for r in c[(dr, l)].values())
                else f"{'—':>9}"
                for l in L
            )
        )

    # Marginal effect of +4 drones (paired by seed: the same seed fixes the raiders, swarm and pilot streams).
    print('\nMarginal effect of 4 more drones, paired by seed: Δpilot damage [95% CI] / Δwin rate')
    print('   step \\ locusts ' + ''.join(f"{l:>22}" for l in L))
    for a, b in zip(D, D[1:]):
        row = []
        for l in L:
            ss = sorted(set(c.get((a, l), {})) & set(c.get((b, l), {})))
            if len(ss) < 2:
                row.append(f"{'—':>22}")
                continue
            dd = ci([c[(b, l)][s]['leaderDamage'] - c[(a, l)][s]['leaderDamage'] for s in ss])
            dw = st.mean(win(c[(b, l)][s]) - win(c[(a, l)][s]) for s in ss)
            row.append(f"{dd[0]:+6.0f} [{dd[1]:+4.0f},{dd[2]:+4.0f}] {dw:+4.0%}")
        print(f"   {a:>2}→{b:<2}          " + ''.join(f"{x:>22}" for x in row))

    # Diminishing returns: damage remaining as a fraction of the no-drone damage; fit D(N) = D0·exp(−N/N0) + D∞ by a grid over N0.
    print('\nDiminishing returns: pilot damage vs wing size, fitted D(N) = D∞ + (D0 − D∞)·exp(−N/N0)')
    for l in L:
        xs = [dr for dr in D if c.get((dr, l))]
        ys = [st.mean(r['leaderDamage'] for r in c[(dr, l)].values()) for dr in xs]
        best = None
        for N0 in [x / 4 for x in range(2, 241)]:
            e = [math.exp(-x / N0) for x in xs]
            me, my = st.mean(e), st.mean(ys)
            see = sum((v - me) ** 2 for v in e)
            if see == 0:
                continue
            a = sum((v - me) * (y - my) for v, y in zip(e, ys)) / see
            b = my - a * me
            sse = sum((y - b - a * v) ** 2 for v, y in zip(e, ys))
            if best is None or sse < best[0]:
                best = (sse, N0, b, a)
        _, N0, Dinf, A = best
        print(
            f"   {l:>2} locusts: D0 = {Dinf + A:5.1f}, D∞ = {Dinf:5.1f}, N0 = {N0:5.2f} drones (half the avoidable damage gone by {N0 * math.log(2):.1f} drones)"
        )

    # Threshold: where the win rate crosses 50%, and the largest jump between adjacent wing sizes.
    print(
        '\nWin-rate threshold per swarm size: wing size at 50% (linear interpolation) and the steepest step'
    )
    thr = {}
    for l in L:
        xs = [dr for dr in D if c.get((dr, l))]
        ws = [st.mean(win(r) for r in c[(dr, l)].values()) for dr in xs]
        t = None
        for (x0, w0), (x1, w1) in zip(zip(xs, ws), zip(xs[1:], ws[1:])):
            if w0 < 0.5 <= w1:
                t = x0 + (0.5 - w0) * (x1 - x0) / (w1 - w0)
                break
        steps = [(w1 - w0, x0, x1) for (x0, w0), (x1, w1) in zip(zip(xs, ws), zip(xs[1:], ws[1:]))]
        j = max(steps)
        thr[l] = t
        print(
            f"   {l:>2} locusts: 50% win at {('%.1f drones' % t) if t is not None else 'never reached'};  steepest step {j[1]}→{j[2]} drones, +{j[0]:.0%};  max win rate {max(ws):.0%}"
        )
    ts = [(l, t) for l, t in thr.items() if t is not None]
    if len(ts) >= 3:
        lx = [math.log(l) for l, _ in ts]
        ly = [math.log(t) for _, t in ts]
        mx, my = st.mean(lx), st.mean(ly)
        b = sum((x - mx) * (y - my) for x, y in zip(lx, ly)) / sum((x - mx) ** 2 for x in lx)
        print(
            f"   threshold scaling: N_drones(50%) ∝ N_locusts^{b:.2f} (1 = a fixed drone:locust ratio; < 1 = drones scale better than linearly)"
        )

    # Ratio collapse: cells with the same drone:locust ratio.
    print('\nSame drone:locust ratio, different scale (does only the ratio matter?)')
    by_ratio = defaultdict(list)
    for dr, l in c:
        if dr:
            by_ratio[round(dr / l, 3)].append((dr, l))
    for r, ks in sorted(by_ratio.items()):
        if len(ks) < 3:
            continue
        ks.sort()
        print(
            f"   ratio {r:<5} "
            + '   '.join(
                f"{dr}:{l} win {st.mean(win(x) for x in c[(dr, l)].values()):.0%} dmg {st.mean(x['leaderDamage'] for x in c[(dr, l)].values()):.0f} lost {st.mean(x['dronesLost'] / dr for x in c[(dr, l)].values()):.0%}"
                for dr, l in ks
            )
        )

    # Loss law: drones lost L vs swarm M and wing N, power law fitted by OLS on log cell means (wings of ≥ 12, swarms ≥ 16).
    X, Y = [], []
    for (dr, l), rs in c.items():
        L_ = st.mean(r['dronesLost'] for r in rs.values())
        if dr >= 12 and l >= 16 and L_ > 0:
            X.append((1.0, math.log(l), math.log(dr)))
            Y.append(math.log(L_))
    if len(X) > 4:
        A = [
            [sum(x[i] * x[j] for x in X) for j in range(3)] + [1.0 if i == k else 0.0 for k in range(3)]
            for i in range(3)
        ]
        for i in range(3):
            p = A[i][i]
            A[i] = [v / p for v in A[i]]
            for k in range(3):
                if k != i:
                    f = A[k][i]
                    A[k] = [a - f * b for a, b in zip(A[k], A[i])]
        inv = [r[3:] for r in A]
        xty = [sum(x[i] * y for x, y in zip(X, Y)) for i in range(3)]
        b = [sum(inv[i][j] * xty[j] for j in range(3)) for i in range(3)]
        s2 = sum((y - sum(bi * xi for bi, xi in zip(b, x))) ** 2 for x, y in zip(X, Y)) / (len(X) - 3)
        print(
            f"\nLoss law (wings ≥ 12, swarms ≥ 16, {len(X)} cells): drones lost ≈ {math.exp(b[0]):.3f} · locusts^{b[1]:.2f} (±{1.96 * math.sqrt(s2 * inv[1][1]):.2f}) · drones^{b[2]:.2f} (±{1.96 * math.sqrt(s2 * inv[2][2]):.2f})"
            "   [Lanchester square law, small losses: locusts² · drones⁻¹; linear law: independent of the wing size]"
        )

    # Best wing size under a price per drone.
    print(
        '\nWing size minimising J(λ) = pilot damage + λ·drones lost (bringing drones costs only those lost)'
    )
    for lam in (0, 5, 10, 20, 40):
        row = []
        for l in L:
            js = {
                dr: st.mean(r['leaderDamage'] + lam * r['dronesLost'] for r in c[(dr, l)].values())
                for dr in D
                if c.get((dr, l))
            }
            k = min(js, key=js.get)
            row.append(f"{k:>3} ({js[k]:5.1f})")
        print(f"   λ = {lam:>2}: " + '  '.join(f"{l} loc → {x}" for l, x in zip(L, row)))


if __name__ == '__main__':
    main(sys.argv[1]) if len(sys.argv) > 1 else print(__doc__)
