#!/usr/bin/env python3
"""Whether independent seed blocks disagree more than chance (NumPy, SciPy).

Usage: python3 analysis/seed_heterogeneity.py HET_DIR [TRUST_DIR FIXED_DIR SET3_DIR]

HET_DIR holds contig_<base>.json and stride_<base>.json (sweep = overrideOperator 0 / 3,
hold 20 s, τ = 0; 40 seeds each), low_<base>.json, conf_low_<base>.json, conf_high_<base>.json and
history_reverse.json (with, for NumPy-era data, history_forward.json). The optional directories add
the earlier seed sets (2001–2080, 1001–1120, 3001–3120) as extra blocks.

Primary (fixed before running): heterogeneity of the paired effect
ΔJ = J(anticipatory operator) − J(no operator) across blocks, by Cochran's Q
(inverse-variance weights) and by a permutation F-test (seeds shuffled between
blocks; robust to heavy tails). Secondary: the same for the no-operator J and
pilot-loss rate. A history test checks that a fight does not depend on the seeds run before it in the
same batch (the seeds run in reverse order must reproduce the forward runs exactly). Results in FINDINGS §18.
"""

import os
import sys
from typing import Any

import numpy as np
from labdata import BySeed, J, read_json
from scipy import stats

from statkit import as_array, count, mean, sd, t975, var


def load(path: str) -> dict[Any, BySeed]:
    """Return the rows of one Swarm Lab trials file as {sweep value: {seed: row}}."""
    c: dict[Any, BySeed] = {}
    for r in read_json(path):
        c.setdefault(r["sweep"], {})[r["seed"]] = r
    return c


def cochran(blocks: list[list[float]]) -> tuple[float, int, float, float]:
    """Return Cochran's Q heterogeneity test over blocks of paired differences: (Q, df, τ², I²).

    Each block's mean m_i gets the inverse-variance weight w_i = n_i / s_i². Q = Σ w_i (m_i − m̄_w)² on
    k − 1 df; τ² is the DerSimonian–Laird between-block variance, max(0, (Q − df) / (Σw − Σw² / Σw)); and
    I² = max(0, (Q − df) / Q), the share of the spread beyond chance.
    """
    ms = np.array([mean(b) for b in blocks])
    ws = np.array([len(b) / var(b) for b in blocks])
    mw = (ws * ms).sum() / ws.sum()
    Q = float((ws * (ms - mw) ** 2).sum())
    df = len(blocks) - 1
    tau2 = max(0.0, (Q - df) / (ws.sum() - (ws * ws).sum() / ws.sum()))
    return Q, df, tau2, (max(0.0, (Q - df) / Q) if Q > 0 else 0.0)


def chi2_sf(x: float, k: int) -> float:
    """Return the survival function P(χ²_k ≥ x)."""
    return float(stats.chi2.sf(x, k))


def perm_F(blocks: list[list[float]], N: int = 5000, seed: int = 7) -> tuple[float, float]:
    """Return the one-way ANOVA F of the blocks and its permutation p-value: (F, p).

    F is the between-block variance of means relative to the pooled within variance; p = (hits + 1) / (N + 1),
    where hits counts permutations with F at least the observed one.

    The N permutations of the pooled seeds come from a seeded NumPy generator (default_rng(seed)); their F
    statistics are computed together, one row per arrangement.
    """
    sizes = np.array([len(b) for b in blocks])
    pool = np.concatenate([as_array(b) for b in blocks])
    starts = np.concatenate(([0], np.cumsum(sizes)[:-1]))

    def F(X: np.ndarray) -> np.ndarray:
        """One-way ANOVA F statistic (between-block over within-block mean squares) of each row of X."""
        means = np.add.reduceat(X, starts, axis=1) / sizes
        gm = X.mean(axis=1, keepdims=True)
        between = (sizes * (means - gm) ** 2).sum(axis=1) / (len(sizes) - 1)
        within = ((X - np.repeat(means, sizes, axis=1)) ** 2).sum(axis=1) / (pool.size - len(sizes))
        return between / within

    perms = np.random.default_rng(seed).permuted(np.tile(np.arange(pool.size), (N, 1)), axis=1)
    obs = float(F(pool[None, :])[0])
    hit = int((F(pool[perms]) >= obs).sum())
    return obs, (hit + 1) / (N + 1)


def report(name: str, blocks: list[list[float]], labels: list[str]) -> tuple[float, int]:
    """Print each block's mean with a 95% interval, Cochran's Q / I² and a permutation F test; return (Q, df).

    The block intervals use t's critical value with n − 1 degrees of freedom (SciPy; until 2026-12-18 the
    rounded 2.02 of blocks of 40 seeds).
    """
    Q, df, tau2, I2 = cochran(blocks)
    F, pF = perm_F(blocks)
    print(f"\n{name}: {len(blocks)} blocks, {int(np.sum([len(b) for b in blocks]))} seeds")
    for lab, b in zip(labels, blocks):
        h = t975(len(b)) * sd(b) / np.sqrt(len(b))
        print(f"   {lab:<22} {mean(b):+7.1f} [{mean(b) - h:+7.1f}, {mean(b) + h:+7.1f}]")
    print(
        f"   Cochran Q = {Q:.1f} on {df} df (p = {chi2_sf(Q, df):.3f}), I² = {I2:.0%},"
        f" between-block SD τ = {np.sqrt(tau2):.1f}; permutation F = {F:.2f} (p = {pF:.3f})"
    )
    return Q, df


def unselected(hd: str, groups: dict[str, list[tuple[str, dict[Any, BySeed]]]]) -> None:
    """Print the pooled tests over every block not picked for its value (HET_DIR's 31 blocks).

    The blocks are the contiguous and strided ones (groups) plus low_<base>.json (seeds below 5,000) and the
    pre-registered conf_low_<base>.json / conf_high_<base>.json. Prints Cochran's Q over them, the pooled ΔJ
    with a 95% t-interval, the discordant pilot losses (lost only with / only without the operator; exact
    two-sided sign test) and conf low vs conf high (Welch's t-test). Prints nothing without low_ or conf_
    files.
    """
    extra: list[tuple[str, dict[Any, BySeed]]] = []
    for f in sorted(os.listdir(hd)):
        if f.endswith(".json") and (f.startswith("low_") or f.startswith("conf_")):
            extra.append((f[: -len(".json")], load(os.path.join(hd, f))))
    if not extra:
        return
    items = [it for g in groups.values() for it in g] + extra
    bs = [[J(c[3][s]) - J(c[0][s]) for s in sorted(c[0])] for _, c in items]
    Q, df, _, I2 = cochran(bs)
    F, pF = perm_F(bs)
    pooled = np.concatenate([as_array(b) for b in bs])
    m = mean(pooled)
    half = t975(pooled.size) * sd(pooled) / np.sqrt(pooled.size)
    only_op = count(
        c[3][s]["outcome"] == "loss" and c[0][s]["outcome"] != "loss" for _, c in items for s in c[0]
    )
    only_no = count(
        c[0][s]["outcome"] == "loss" and c[3][s]["outcome"] != "loss" for _, c in items for s in c[0]
    )
    p_sign = float(stats.binomtest(only_op, only_op + only_no).pvalue)
    print(f"\nAll unselected blocks: {len(bs)} blocks, {pooled.size} seeds")
    print(
        f"   Cochran Q = {Q:.1f} on {df} df (p = {chi2_sf(Q, df):.3f}), I² = {I2:.0%};"
        f" permutation F = {F:.2f} (p = {pF:.3f})"
    )
    print(f"   pooled ΔJ {m:+.1f} [{m - half:+.1f}, {m + half:+.1f}], per-seed SD {sd(pooled):.1f}")
    print(
        f"   pilot lost only with the operator {only_op}, only without {only_no} (sign test p = {p_sign:.3f})"
    )
    lo = [b for (n, _), b in zip(items, bs) if n.startswith("conf_low")]
    hi = [b for (n, _), b in zip(items, bs) if n.startswith("conf_high")]
    if lo and hi:
        lov = np.concatenate([as_array(b) for b in lo])
        hiv = np.concatenate([as_array(b) for b in hi])
        w = stats.ttest_ind(lov, hiv, equal_var=False)
        print(
            f"   confirmation blocks: low seeds {mean(lov):+.1f}, high seeds {mean(hiv):+.1f}"
            f" (Welch p = {float(w.pvalue):.3f})"
        )


def main(hd: str, td: str | None = None, fd: str | None = None, s3: str | None = None) -> None:
    """Print the seed-heterogeneity tests.

    Compares contiguous and strided seed blocks (HET_DIR) and, if given, the three earlier seed sets
    (TRUST_DIR, FIXED_DIR, SET3_DIR) for the same paired ΔJ. Sweep 0 is the no-operator wing and sweep 3 the
    anticipatory operator.
    """
    # group → [(block label, {sweep: {seed: row}})]; contig_<base> holds 40 consecutive seeds from base,
    # stride_<base> 40 seeds 7,919 apart (Swarm Lab seedStride), so neighbouring seeds cannot be related.
    groups: dict[str, list[tuple[str, dict[Any, BySeed]]]] = {"contiguous": [], "strided": []}
    for f in sorted(os.listdir(hd)):
        if f.endswith(".json") and (f.startswith("contig_") or f.startswith("stride_")):
            c = load(os.path.join(hd, f))
            base = int(f.split("_")[1].split(".")[0])
            g = "contiguous" if f.startswith("contig_") else "strided"
            groups[g].append((f"{g[:6]} {base}", c))
    print("Paired ΔJ = J(anticipatory, 20 s hold) − J(no operator), τ = 0 (J = damage + 10 × drones lost)")
    allb: list[list[float]] = []  # every new block's ΔJ values
    alll: list[str] = []  # their labels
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
    base_j = [[J(c[0][s]) for s in sorted(c[0])] for g in groups.values() for _, c in g]
    if base_j:
        report("Secondary, no-operator J", base_j, alll)
    lossb = [
        [1.0 if c[0][s]["outcome"] == "loss" else 0.0 for s in sorted(c[0])]
        for g in groups.values()
        for _, c in g
    ]
    if lossb:
        # χ² test of equal loss rates across blocks of equal size n: Σ n (p_i − p̄)² / (p̄ (1 − p̄)).
        p = [mean(b) for b in lossb]
        pbar = mean(p)
        n = len(lossb[0])
        X2 = float((n * (np.array(p) - pbar) ** 2).sum()) / (pbar * (1 - pbar)) if 0 < pbar < 1 else 0
        print(
            f"\nSecondary, no-operator pilot-loss rate by block: {', '.join(f'{x:.0%}' for x in p)};"
            f" χ² = {X2:.1f} on {len(p) - 1} df (p = {chi2_sf(X2, len(p) - 1):.3f})"
        )
    unselected(hd, groups)
    # History test: the reversed batch must match the forward one in damage, duration and drones lost. The
    # forward runs are TRUST_DIR's pol_tau0 files (browser data) or, without it, HET_DIR's
    # history_forward.json (the history job run forward: lab/queries/het_forward.tsv).
    hp = os.path.join(hd, "history_reverse.json")
    hf = os.path.join(hd, "history_forward.json")
    if os.path.exists(hp) and (td or os.path.exists(hf)):
        rev = load(hp)
        if td:
            fwd0 = next(iter(load(os.path.join(td, "pol_tau0_op0.json")).values()))
            fwd3 = load(os.path.join(td, "pol_tau0_op3.json"))[20]
        else:
            fwd = load(hf)
            fwd0, fwd3 = fwd[0], fwd[3]
        same = count(
            (rev[0][s]["leaderDamage"], rev[0][s]["time"], rev[0][s]["dronesLost"])
            == (fwd0[s]["leaderDamage"], fwd0[s]["time"], fwd0[s]["dronesLost"])
            and (rev[3][s]["leaderDamage"], rev[3][s]["time"], rev[3][s]["dronesLost"])
            == (fwd3[s]["leaderDamage"], fwd3[s]["time"], fwd3[s]["dronesLost"])
            for s in rev[0]
        )
        print(
            f"\nHistory test: seeds run in reverse order identical to forward runs for {same}/{len(rev[0])} "
            "seeds"
            " (both conditions)"
        )
    # Earlier sets as extra blocks (40 seeds each)
    if td and fd and s3:
        old: list[tuple[list[float], str]] = []  # (block's ΔJ values, label)

        def grid(op: int) -> BySeed:
            """Fixed-grid rows at hold 20 s and τ = 0 for operator op: {seed: row}."""
            c: BySeed = {}
            for f in os.listdir(fd):
                if f.endswith(f"_op{op}_tau0.json") and not f.startswith("lead"):
                    for r in read_json(os.path.join(fd, f)):
                        if r["sweep"] == 20:
                            c[r["seed"]] = r
            return c

        def s3load(op: int) -> BySeed:
            """Third-seed-set rows at hold 20 s for operator op: {seed: row}."""
            c: BySeed = {}
            for f in os.listdir(s3):
                if f.startswith(f"op{op}_"):
                    for r in read_json(os.path.join(s3, f)):
                        if r["sweep"] == 20:
                            c[r["seed"]] = r
            return c

        tr0 = next(iter(load(os.path.join(td, "pol_tau0_op0.json")).values()))
        tr3 = load(os.path.join(td, "pol_tau0_op3.json"))[20]
        # (anticipatory rows, no-operator rows, first seed, end seed) of each earlier set, in 40-seed blocks.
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
