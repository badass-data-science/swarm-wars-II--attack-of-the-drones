#!/usr/bin/env python3
"""Do independent seed blocks disagree more than chance? (stdlib only)

  python3 analysis/seed_heterogeneity.py HET_DIR [TRUST_DIR FIXED_DIR SET3_DIR]

HET_DIR holds contig_<base>.json and stride_<base>.json (sweep = overrideOperator 0 / 3,
hold 20 s, τ = 0; 40 seeds each) and history_reverse.json. The optional directories add
the earlier seed sets (2001–2080, 1001–1120, 3001–3120) as extra blocks.

Primary (fixed before running): heterogeneity of the paired effect
ΔJ = J(anticipatory operator) − J(no operator) across blocks, by Cochran's Q
(inverse-variance weights) and by a permutation F-test (seeds shuffled between
blocks; robust to heavy tails). Secondary: the same for the no-operator J and
pilot-loss rate.
"""

import json, math, os, random, statistics as st, sys


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


J = lambda r: r['leaderDamage'] + 10 * r['dronesLost']


def load(path):
    """Rows of one Swarm Lab trials file as {sweep value: {seed: row}}."""
    c = {}
    for r in read_json(path):
        c.setdefault(r['sweep'], {})[r['seed']] = r
    return c


def cochran(blocks):
    """Cochran's Q heterogeneity test over blocks of paired differences: returns (Q, df, τ², I²), with inverse-variance weights."""
    ms = [st.mean(b) for b in blocks]
    ws = [len(b) / st.variance(b) for b in blocks]
    mw = sum(w * m for w, m in zip(ws, ms)) / sum(ws)
    Q = sum(w * (m - mw) ** 2 for w, m in zip(ws, ms))
    df = len(blocks) - 1
    tau2 = max(0.0, (Q - df) / (sum(ws) - sum(w * w for w in ws) / sum(ws)))
    return Q, df, tau2, (max(0.0, (Q - df) / Q) if Q > 0 else 0.0)


def chi2_sf(x, k):
    """Survival function of χ²_k (series for the regularised lower gamma)."""
    a, xx = k / 2, x / 2
    if xx <= 0:
        return 1.0
    term = s = 1.0 / a
    n = 1
    while term > 1e-12 * s:
        term *= xx / (a + n)
        s += term
        n += 1
    return max(0.0, 1 - math.exp(-xx + a * math.log(xx) - math.lgamma(a)) * s)


def perm_F(blocks, N=5000, seed=7):
    """Between-block variance of means relative to the pooled within variance; permutation p."""

    def F(bs):
        """One-way ANOVA F statistic (between-block over within-block mean squares)."""
        allv = [v for b in bs for v in b]
        gm = st.mean(allv)
        between = sum(len(b) * (st.mean(b) - gm) ** 2 for b in bs) / (len(bs) - 1)
        within = sum((v - st.mean(b)) ** 2 for b in bs for v in b) / (len(allv) - len(bs))
        return between / within

    obs = F(blocks)
    sizes = [len(b) for b in blocks]
    pool = [v for b in blocks for v in b]
    rng = random.Random(seed)
    hit = 0
    for _ in range(N):
        rng.shuffle(pool)
        i = 0
        bs = []
        for n in sizes:
            bs.append(pool[i : i + n])
            i += n
        hit += F(bs) >= obs
    return obs, (hit + 1) / (N + 1)


def report(name, blocks, labels):
    """Print each block's mean ΔJ with its CI, Cochran's Q / I² and a permutation F test; returns (Q, df)."""
    Q, df, tau2, I2 = cochran(blocks)
    F, pF = perm_F(blocks)
    print(f"\n{name}: {len(blocks)} blocks, {sum(map(len, blocks))} seeds")
    for lab, b in zip(labels, blocks):
        se = st.stdev(b) / math.sqrt(len(b))
        print(
            f"   {lab:<22} {st.mean(b):+7.1f} [{st.mean(b) - 2.02 * se:+7.1f}, {st.mean(b) + 2.02 * se:+7.1f}]"
        )
    print(
        f"   Cochran Q = {Q:.1f} on {df} df (p = {chi2_sf(Q, df):.3f}), I² = {I2:.0%}, between-block SD τ = {math.sqrt(tau2):.1f}; permutation F = {F:.2f} (p = {pF:.3f})"
    )
    return Q, df


def main(hd, td=None, fd=None, s3=None):
    """Are seed blocks heterogeneous? Compares contiguous and strided seed blocks (HET_DIR) and, if given,
    the three earlier seed sets (TRUST_DIR, FIXED_DIR, SET3_DIR) for the same paired ΔJ."""
    groups = {'contiguous': [], 'strided': []}
    for f in sorted(os.listdir(hd)):
        if f.endswith('.json') and (f.startswith('contig_') or f.startswith('stride_')):
            c = load(os.path.join(hd, f))
            base = int(f.split('_')[1].split('.')[0])
            g = 'contiguous' if f.startswith('contig_') else 'strided'
            groups[g].append((f"{g[:6]} {base}", c))
    print('Paired ΔJ = J(anticipatory, 20 s hold) − J(no operator), τ = 0 (J = damage + 10 × drones lost)')
    allb, alll = [], []
    for g, items in groups.items():
        if not items:
            continue
        bs = [[J(c[3][s]) - J(c[0][s]) for s in sorted(c[0])] for _, c in items]
        report(f'Primary, {g} blocks', bs, [l for l, _ in items])
        allb += bs
        alll += [l for l, _ in items]
    if allb:
        report('All new blocks', allb, alll)
    # Secondary: baseline J and pilot loss across blocks
    base = [[J(c[0][s]) for s in sorted(c[0])] for g in groups.values() for _, c in g]
    if base:
        report('Secondary, no-operator J', base, alll)
    lossb = [
        [1.0 if c[0][s]['outcome'] == 'loss' else 0.0 for s in sorted(c[0])]
        for g in groups.values()
        for _, c in g
    ]
    if lossb:
        p = [st.mean(b) for b in lossb]
        pbar = st.mean(p)
        n = len(lossb[0])
        X2 = sum(n * (pi - pbar) ** 2 for pi in p) / (pbar * (1 - pbar)) if 0 < pbar < 1 else 0
        print(
            f"\nSecondary, no-operator pilot-loss rate by block: {', '.join(f'{x:.0%}' for x in p)}; χ² = {X2:.1f} on {len(p) - 1} df (p = {chi2_sf(X2, len(p) - 1):.3f})"
        )
    # History test
    hp = os.path.join(hd, 'history_reverse.json')
    if os.path.exists(hp) and td:
        rev = load(hp)
        fwd0 = next(iter(load(os.path.join(td, 'pol_tau0_op0.json')).values()))
        fwd3 = load(os.path.join(td, 'pol_tau0_op3.json'))[20]
        same = sum(
            (rev[0][s]['leaderDamage'], rev[0][s]['time'], rev[0][s]['dronesLost'])
            == (fwd0[s]['leaderDamage'], fwd0[s]['time'], fwd0[s]['dronesLost'])
            and (rev[3][s]['leaderDamage'], rev[3][s]['time'], rev[3][s]['dronesLost'])
            == (fwd3[s]['leaderDamage'], fwd3[s]['time'], fwd3[s]['dronesLost'])
            for s in rev[0]
        )
        print(
            f"\nHistory test: seeds run in reverse order identical to forward runs for {same}/{len(rev[0])} seeds (both conditions)"
        )
    # Earlier sets as extra blocks (40 seeds each)
    if td and fd and s3:
        old = []

        def grid(op):
            """Fixed-grid rows at hold 20 s and τ = 0 for operator op: {seed: row}."""
            c = {}
            for f in os.listdir(fd):
                if f.endswith(f'_op{op}_tau0.json') and not f.startswith('lead'):
                    for r in read_json(os.path.join(fd, f)):
                        if r['sweep'] == 20:
                            c[r['seed']] = r
            return c

        def s3load(op):
            """Third-seed-set rows at hold 20 s for operator op: {seed: row}."""
            c = {}
            for f in os.listdir(s3):
                if f.startswith(f'op{op}_'):
                    for r in read_json(os.path.join(s3, f)):
                        if r['sweep'] == 20:
                            c[r['seed']] = r
            return c

        tr0 = next(iter(load(os.path.join(td, 'pol_tau0_op0.json')).values()))
        tr3 = load(os.path.join(td, 'pol_tau0_op3.json'))[20]
        for A, B, lo, hi in (
            (grid(3), grid(0), 1001, 1121),
            (tr3, tr0, 2001, 2081),
            (s3load(3), s3load(0), 3001, 3121),
        ):
            for b0 in range(lo, hi, 40):
                ss = [s for s in range(b0, b0 + 40) if s in B]
                old.append(([J(A[s]) - J(B[s]) for s in ss], f'earlier {b0}'))
        report('Earlier seed sets as 40-seed blocks', [b for b, _ in old], [l for _, l in old])
        report('Everything (earlier + new blocks)', [b for b, _ in old] + allb, [l for _, l in old] + alll)


if __name__ == '__main__':
    a = sys.argv[1:]
    main(*a)
