#!/usr/bin/env python3
"""Do independent seed blocks disagree more than chance? (NumPy, SciPy)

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

import json
import math
import os
import random
import sys

import numpy as np
from scipy import stats

from statkit import as_array, mean, sd, var


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def J(r):
    return r["leaderDamage"] + 10 * r["dronesLost"]


def load(path):
    """Rows of one Swarm Lab trials file as {sweep value: {seed: row}}."""
    c = {}
    for r in read_json(path):
        c.setdefault(r["sweep"], {})[r["seed"]] = r
    return c


def cochran(blocks):
    """Cochran's Q heterogeneity test over blocks of paired differences: returns (Q, df, τ², I²), with inverse-variance weights."""
    ms = np.array([mean(b) for b in blocks])
    ws = np.array([len(b) / var(b) for b in blocks])
    mw = (ws * ms).sum() / ws.sum()
    Q = float((ws * (ms - mw) ** 2).sum())
    df = len(blocks) - 1
    tau2 = max(0.0, (Q - df) / (ws.sum() - (ws * ws).sum() / ws.sum()))
    return Q, df, tau2, (max(0.0, (Q - df) / Q) if Q > 0 else 0.0)


def chi2_sf(x, k):
    """Survival function of χ²_k."""
    return float(stats.chi2.sf(x, k))


def perm_F(blocks, N=5000, seed=7):
    """Between-block variance of means relative to the pooled within variance; permutation p.

    The N permutations come from the seeded shuffles the published p-values used (random.Random(seed)
    shuffling the pooled seeds again and again); shuffling an index list makes the same swaps. Their F
    statistics are computed together, one row per arrangement.
    """
    sizes = np.array([len(b) for b in blocks])
    pool = np.concatenate([as_array(b) for b in blocks])
    starts = np.concatenate(([0], np.cumsum(sizes)[:-1]))

    def F(X):
        """One-way ANOVA F statistic (between-block over within-block mean squares) of each row of X."""
        means = np.add.reduceat(X, starts, axis=1) / sizes
        gm = X.mean(axis=1, keepdims=True)
        between = (sizes * (means - gm) ** 2).sum(axis=1) / (len(sizes) - 1)
        within = ((X - np.repeat(means, sizes, axis=1)) ** 2).sum(axis=1) / (pool.size - len(sizes))
        return between / within

    rng = random.Random(seed)
    idx = list(range(pool.size))
    perms = np.empty((N, pool.size), dtype=np.intp)
    for i in range(N):
        rng.shuffle(idx)
        perms[i] = idx
    obs = float(F(pool[None, :])[0])
    hit = int((F(pool[perms]) >= obs).sum())
    return obs, (hit + 1) / (N + 1)


def report(name, blocks, labels):
    """Print each block's mean ΔJ with its CI, Cochran's Q / I² and a permutation F test; returns (Q, df)."""
    Q, df, tau2, I2 = cochran(blocks)
    F, pF = perm_F(blocks)
    print(f"\n{name}: {len(blocks)} blocks, {sum(map(len, blocks))} seeds")
    for lab, b in zip(labels, blocks):
        se = sd(b) / math.sqrt(len(b))
        print(f"   {lab:<22} {mean(b):+7.1f} [{mean(b) - 2.02 * se:+7.1f}, {mean(b) + 2.02 * se:+7.1f}]")
    print(
        f"   Cochran Q = {Q:.1f} on {df} df (p = {chi2_sf(Q, df):.3f}), I² = {I2:.0%}, between-block SD τ = {math.sqrt(tau2):.1f}; permutation F = {F:.2f} (p = {pF:.3f})"
    )
    return Q, df


def main(hd, td=None, fd=None, s3=None):
    """Are seed blocks heterogeneous?

    Compares contiguous and strided seed blocks (HET_DIR) and, if given, the three earlier seed sets
    (TRUST_DIR, FIXED_DIR, SET3_DIR) for the same paired ΔJ.
    """
    groups = {"contiguous": [], "strided": []}
    for f in sorted(os.listdir(hd)):
        if f.endswith(".json") and (f.startswith("contig_") or f.startswith("stride_")):
            c = load(os.path.join(hd, f))
            base = int(f.split("_")[1].split(".")[0])
            g = "contiguous" if f.startswith("contig_") else "strided"
            groups[g].append((f"{g[:6]} {base}", c))
    print("Paired ΔJ = J(anticipatory, 20 s hold) − J(no operator), τ = 0 (J = damage + 10 × drones lost)")
    allb, alll = [], []
    for g, items in groups.items():
        if not items:
            continue
        bs = [[J(c[3][s]) - J(c[0][s]) for s in sorted(c[0])] for _, c in items]
        report(f"Primary, {g} blocks", bs, [label for label, _ in items])
        allb += bs
        alll += [label for label, _ in items]
    if allb:
        report("All new blocks", allb, alll)
    # Secondary: baseline J and pilot loss across blocks
    base = [[J(c[0][s]) for s in sorted(c[0])] for g in groups.values() for _, c in g]
    if base:
        report("Secondary, no-operator J", base, alll)
    lossb = [
        [1.0 if c[0][s]["outcome"] == "loss" else 0.0 for s in sorted(c[0])]
        for g in groups.values()
        for _, c in g
    ]
    if lossb:
        p = [mean(b) for b in lossb]
        pbar = mean(p)
        n = len(lossb[0])
        X2 = float((n * (np.array(p) - pbar) ** 2).sum()) / (pbar * (1 - pbar)) if 0 < pbar < 1 else 0
        print(
            f"\nSecondary, no-operator pilot-loss rate by block: {', '.join(f'{x:.0%}' for x in p)}; χ² = {X2:.1f} on {len(p) - 1} df (p = {chi2_sf(X2, len(p) - 1):.3f})"
        )
    # History test
    hp = os.path.join(hd, "history_reverse.json")
    if os.path.exists(hp) and td:
        rev = load(hp)
        fwd0 = next(iter(load(os.path.join(td, "pol_tau0_op0.json")).values()))
        fwd3 = load(os.path.join(td, "pol_tau0_op3.json"))[20]
        same = sum(
            (rev[0][s]["leaderDamage"], rev[0][s]["time"], rev[0][s]["dronesLost"])
            == (fwd0[s]["leaderDamage"], fwd0[s]["time"], fwd0[s]["dronesLost"])
            and (rev[3][s]["leaderDamage"], rev[3][s]["time"], rev[3][s]["dronesLost"])
            == (fwd3[s]["leaderDamage"], fwd3[s]["time"], fwd3[s]["dronesLost"])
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
                if f.endswith(f"_op{op}_tau0.json") and not f.startswith("lead"):
                    for r in read_json(os.path.join(fd, f)):
                        if r["sweep"] == 20:
                            c[r["seed"]] = r
            return c

        def s3load(op):
            """Third-seed-set rows at hold 20 s for operator op: {seed: row}."""
            c = {}
            for f in os.listdir(s3):
                if f.startswith(f"op{op}_"):
                    for r in read_json(os.path.join(s3, f)):
                        if r["sweep"] == 20:
                            c[r["seed"]] = r
            return c

        tr0 = next(iter(load(os.path.join(td, "pol_tau0_op0.json")).values()))
        tr3 = load(os.path.join(td, "pol_tau0_op3.json"))[20]
        for A, B, lo, hi in (
            (grid(3), grid(0), 1001, 1121),
            (tr3, tr0, 2001, 2081),
            (s3load(3), s3load(0), 3001, 3121),
        ):
            for b0 in range(lo, hi, 40):
                ss = [s for s in range(b0, b0 + 40) if s in B]
                old.append(([J(A[s]) - J(B[s]) for s in ss], f"earlier {b0}"))
        report("Earlier seed sets as 40-seed blocks", [b for b, _ in old], [label for _, label in old])
        report(
            "Everything (earlier + new blocks)",
            [b for b, _ in old] + allb,
            [label for _, label in old] + alll,
        )


if __name__ == "__main__":
    a = sys.argv[1:]
    main(*a)
