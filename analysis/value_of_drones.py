#!/usr/bin/env python3
"""Value-of-drones analysis (NumPy, SciPy).

Usage: python3 analysis/value_of_drones.py {calibrate|frontier|envelope} DIR [LAMBDAS]

  calibrate DIR           marginal value of giving a side group its own disk; the λ-rule's n*(λ)
  frontier DIR LAMBDAS    J(λ) of the fixed policies and of the λ-rule run at each λ (comma-separated)
  envelope DIR            the fixed policies only

Objective: J_lambda = E[pilot damage] + lambda * E[drones lost], with lambda in pilot damage points (shield +
hull, 200 in all) per drone. Also the pilot-loss form J_mu = P(pilot lost) + mu * E[drones lost].

Inputs are per-trial JSON files written by `LAB_TRIALS=file scripts/lab.sh …` (rows: sweep, seed, outcome,
leaderDamage, dronesLost, …). DIR holds scen.sh (name drones set), fix_<name>.json (splitRule 0,3,4),
lam_<name>.json (droneValue sweep) and cal_m{4,8,12}.json (splitMinN 1,m+1). Results in FINDINGS §13.
"""

import math
import os
import random
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
from labdata import BySeed, Row, read_json, read_text
from numpy.typing import NDArray

from statkit import Interval, mean, mean_ci, ols

FIXED = ("single", "threat-aware", "urgency split")
"""The fixed screen policies, in tie-break order (splitRule 0, 3, 4)."""
T975 = {39: 2.023, 79: 1.990, 119: 1.980}
"""Two-sided 95% t critical values by degrees of freedom (40, 80 and 120 seeds)."""


def tcrit(df: int) -> float:
    """Return the two-sided 95% t critical value for df (the table, else 1.96 + 2.4/df: fine for df ≥ 20)."""
    if df in T975:
        return T975[df]
    return 1.96 + 2.4 / max(df, 1)  # adequate for df ≥ 20


def load(path: str) -> dict[Any, BySeed]:
    """Return the trials of one file as {sweep value: {seed: row}}."""
    cells: dict[Any, BySeed] = defaultdict(dict)
    for r in read_json(path):
        cells[r["sweep"]][r["seed"]] = r
    return cells


def ci(ds: Iterable[float]) -> Interval:
    """Return the mean of paired differences with a 95% t confidence interval: (mean, low, high).

    A single difference gives the point itself as its interval (this study's published method).
    """
    return mean_ci(ds, lambda n: tcrit(n - 1), single="zero")


def J(r: Row, lam: float) -> float:
    """Return the engagement cost pilot damage + λ · drones lost (damage in shield + hull points)."""
    return float(r["leaderDamage"] + lam * r["dronesLost"])


def lost(r: Row) -> float:
    """Return 1.0 if the pilot was killed in this engagement, else 0.0 (its mean is the loss rate)."""
    return 1.0 if r["outcome"] == "loss" else 0.0


def ols0(xs: Sequence[float], ys: Sequence[float]) -> tuple[float, float]:
    """Fit y = b·x through the origin by least squares; return (b, its standard error)."""
    x, y = np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)
    (b,), res, *_ = np.linalg.lstsq(x[:, None], y, rcond=None)
    s2 = float(((y - b * x) ** 2).sum()) / (len(x) - 1)  # residual variance on n − 1 df
    return float(b), math.sqrt(s2 / float(x @ x))


def envelope(
    stats: Mapping[str, tuple[float, ...]], grid: NDArray[np.float64], policies: Sequence[str] = FIXED
) -> list[list[Any]]:
    """Return the lower envelope of J(λ) = D + λ·L over the policies along the λ grid.

    stats: {policy: (D, L, ...)}, the expected pilot damage and drones lost. The result lists, in λ order,
    [λ where a policy becomes the best, policy]; at equal J the earlier policy wins, as min() did.
    """
    D = np.array([stats[p][0] for p in policies])
    L = np.array([stats[p][1] for p in policies])
    b = (D + grid[:, None] * L).argmin(axis=1)  # first policy wins ties, as min() did
    change = np.flatnonzero(np.concatenate(([True], b[1:] != b[:-1])))  # λ = 0 and each switch
    return [[float(grid[i]), policies[b[i]]] for i in change]


def calibrate(d: str) -> tuple[float, float, float]:
    """Print the marginal value of a disk for a side group of m locusts; return (a, c0, c1).

    Compares covering every group (splitMinN n* = 1) with leaving the side group uncovered (n* = m + 1),
    with per-seed paired differences: ΔD, the pilot damage avoided by covering, and ΔL, the extra drones lost
    by covering. Fits ΔD = a·n (through the origin, and with an intercept) and ΔL = c0 + c1·n, and derives the
    λ-rule: cover a group of n locusts iff a·n ≥ λ·(c0 + c1·n), i.e. n ≥ n*(λ) = λ·c0 / (a − λ·c1). If c1 is
    within 2 SE of 0, the constant-cost model ΔL = c0 is also printed.
    """
    X: list[float] = []  # side-group size m of each paired seed
    dD: list[float] = []  # damage avoided by covering
    dL: list[float] = []  # extra drones lost by covering
    rows = []  # per m: (m, ΔD interval, ΔL interval, net pilots saved, n)
    for m in (4, 8, 12):
        c = load(os.path.join(d, f"cal_m{m}.json"))
        cover, skip = c[1], c[m + 1]
        seeds = sorted(set(cover) & set(skip))
        ddam = [
            skip[s]["leaderDamage"] - cover[s]["leaderDamage"] for s in seeds
        ]  # damage avoided by covering
        dlos = [
            cover[s]["dronesLost"] - skip[s]["dronesLost"] for s in seeds
        ]  # extra drones lost by covering
        dsurv = sum(lost(skip[s]) - lost(cover[s]) for s in seeds)
        X += [m] * len(seeds)
        dD += ddam
        dL += dlos
        rows.append((m, ci(ddam), ci(dlos), dsurv, len(seeds)))
    print(
        "Calibration: give a side group of m locusts its own disk (cover) vs not (skip); 12 drones, 3 groups,"
        " seeds 2001–2040"
    )
    print(
        f"{'m':>3} {'ΔD avoided':>26} {'ΔL extra drones lost':>26} {'pilot saved (net)':>18}"
        "  implied λ = ΔD/ΔL"
    )
    for m, a_, b_, s, n in rows:
        lam = a_[0] / b_[0] if b_[0] > 0 else float("inf")
        print(
            f"{m:>3} {a_[0]:+8.1f} [{a_[1]:+6.1f},{a_[2]:+6.1f}]"
            f"   {b_[0]:+8.2f} [{b_[1]:+5.2f},{b_[2]:+5.2f}]"
            f"   {s:>+10.0f}/{n}        {lam:6.1f}"
        )
    a, sa = ols0(X, dD)
    a0, a1, sa0, sa1 = ols(X, dD)
    c0, c1, s0, s1 = ols(X, dL)
    print(
        f"fit ΔD = a·n:          a  = {a:.3f} ± {sa:.3f}"
        f"  (with intercept: {a0:+.2f} ± {sa0:.2f} + {a1:.3f} ± {sa1:.3f}·n)"
    )
    print(f"fit ΔL = c0 + c1·n:    c0 = {c0:.3f} ± {s0:.3f}, c1 = {c1:.4f} ± {s1:.4f}")
    print(
        "λ-rule: cover iff n ≥ n*(λ) = λ·c0 / (a − λ·c1);"
        f" never above λ = a/c1 = {a / c1 if c1 > 0 else float('inf'):.1f}"
    )
    if abs(c1) < 2 * s1:  # c1 not distinguishable from 0: constant cost per disk
        c0, sc0 = mean(dL), ci(dL)
        c1 = 0.0
        print(
            f"c1 within 2 SE of 0 → constrained model ΔL = c0: c0 = {c0:.3f} [{sc0[1]:.2f}, {sc0[2]:.2f}];"
            f" n*(λ) = λ·c0/a = {c0 / a:.2f}·λ"
        )
        print(
            "with the intercept model ΔD = a0 + a·n:"
            f" n*(λ) = (λ·c0 − a0)/a = {-a0 / a1:.2f} + {c0 / a1:.3f}·λ"
        )
        for lam in (0, 5, 10, 20, 40, 80, 160):
            print(f"   λ = {lam:>3}: n* = {max(1, (lam * c0 - a0) / a1):.1f}")
    for lam in (0, 2, 5, 10, 15, 20, 30):
        ns = float("inf") if a <= lam * c1 else max(1, lam * c0 / (a - lam * c1))
        print(f"   λ = {lam:>3}: n* = {ns:.1f}")
    return a, c0, c1


def breakevens(allpol: dict[str, dict[str, BySeed]], P: Mapping[str, tuple[float, ...]]) -> None:
    """Print the pooled break-even λ* = ΔD/ΔL between the fixed policies, with bootstrap intervals.

    ΔD and ΔL are summed over scenarios (each scenario's mean over its seeds run under all three policies).
    The 95% interval is the 2.5% / 97.5% order statistics (50th and 1950th of 2000) of a paired bootstrap
    over seeds, resampled within each scenario from random.Random(1) in the published order. Then the
    pilot-loss form: drones per pilot life, ΔL / ΔP, from the scenario-pooled means P.
    """
    rng = random.Random(1)
    # Per scenario, the seeds run under all three fixed policies.
    base = {
        n: sorted(set(allpol[n]["single"]) & set(allpol[n]["threat-aware"]) & set(allpol[n]["urgency split"]))
        for n in allpol
    }

    def ratio(a: str, b: str, pick: dict[str, NDArray[np.intp]]) -> NDArray[np.float64]:
        """Return the pooled break-even λ of policies a and b per resample: Σ Δdamage / Σ drones saved.

        pick[n] holds, per row (resample), the positions in base[n] of the seeds drawn in scenario n. The
        ratio is ∞ where a saves no drones.
        """
        dD: NDArray[np.float64] | float = 0.0
        dL: NDArray[np.float64] | float = 0.0
        for n in allpol:
            A, B = allpol[n][a], allpol[n][b]
            dam = np.array([A[x]["leaderDamage"] - B[x]["leaderDamage"] for x in base[n]])
            los = np.array([B[x]["dronesLost"] - A[x]["dronesLost"] for x in base[n]])
            dD = dD + dam[pick[n]].mean(axis=1)
            dL = dL + los[pick[n]].mean(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(np.greater(dL, 0), np.divide(dD, np.where(np.greater(dL, 0), dL, 1)), np.inf)

    every = {n: np.arange(len(v))[None, :] for n, v in base.items()}  # one "resample": every seed once
    for a, b in (("threat-aware", "urgency split"), ("single", "threat-aware"), ("single", "urgency split")):
        est = float(ratio(a, b, every)[0])
        # 2000 resamples drawn one seed at a time from the seeded stream, in the published order
        draws = [{n: [rng.randrange(len(v)) for _ in v] for n, v in base.items()} for _ in range(2000)]
        bs = np.sort(ratio(a, b, {n: np.array([dr[n] for dr in draws]) for n in base}))
        print(
            f"   break-even λ* ({b} vs {a}) = {est:.1f} damage points per drone,"
            f" bootstrap 95% [{bs[50]:.1f}, {bs[1949]:.1f}]"
        )
    print(
        "   pilot-loss form J = P(lost) + μ·drones lost; break-even drones per pilot life (ΔL / ΔP), pooled:"
    )
    for a, b in (("single", "threat-aware"), ("single", "urgency split"), ("threat-aware", "urgency split")):
        dP = P[a][2] - P[b][2]  # pilot-loss risk removed by b
        dL = P[b][1] - P[a][1]  # extra drones b loses
        print(
            f"     {b} vs {a}: {dP:+.1%} pilot-loss risk for {dL:+.2f} drones"
            f" → {dL / dP if dP > 0 else float('inf'):.0f} drones per pilot life"
        )


def frontier(d: str, lams: list[float]) -> None:
    """Print, per scenario and pooled, J(λ) of the fixed policies and of the λ-rule run at each λ in lams.

    Per scenario: outcomes of each policy, the best fixed policy by λ, and the λ-rule's paired ΔJ(λ) against
    each fixed policy with its regret against the best one. Pooled over scenarios (each weighted equally):
    the same, the pooled envelope and the break-even λ* between the fixed policies. With no lams (envelope),
    only the fixed policies.
    """
    # scen.sh lines: "name drones set" (comments and blank lines skipped).
    scen = [
        line.split()
        for line in read_text(os.path.join(d, "scen.sh")).splitlines()
        if line.strip() and not line.startswith("#")
    ]
    names = {0: "single", 3: "threat-aware", 4: "urgency split"}
    pooled: dict[tuple[float, str], list[float]] = defaultdict(list)  # (rule λ, policy) → per-seed ΔJ pooled
    regret: dict[float, list[float]] = defaultdict(list)  # rule λ → regret per scenario
    # (scenario, λ, ΔJ vs single, vs threat-aware, vs urgency split, regret)
    summary: list[tuple[str, float, Interval, Interval, Interval, float]] = []
    allstats: dict[
        str, dict[str, tuple[float, float, float, float]]
    ] = {}  # scenario → policy → (D, L, P(lost), P(win))
    allpol: dict[str, dict[str, BySeed]] = {}  # scenario → policy → {seed: row}
    for n, *_ in scen:
        fx = load(os.path.join(d, f"fix_{n}.json"))
        lv = load(os.path.join(d, f"lam_{n}.json")) if lams else {}
        pol = {names[k]: fx[k] for k in (0, 3, 4)}
        for lam in lams:
            pol[f"λ-rule {lam:g}"] = lv[lam]
        stats = {
            p: (
                mean([r["leaderDamage"] for r in c.values()]),
                mean([r["dronesLost"] for r in c.values()]),
                mean([lost(r) for r in c.values()]),
                mean([r["outcome"] == "win" for r in c.values()]),
            )
            for p, c in pol.items()
        }
        allstats[n] = stats
        allpol[n] = pol
        print(f"\n== {n}: pilot damage / drones lost / pilot lost / wins")
        for p, (D, L, Pl, W) in stats.items():
            print(f"   {p:<16} {D:6.1f} / {L:4.2f} / {Pl:4.0%} / {W:4.0%}")
        # Lower envelope over the three fixed policies: which is best for which λ.
        segs = envelope(stats, np.arange(201) / 2)
        print("   best fixed policy by λ: " + ", ".join(f"{b} from λ={g:g}" for g, b in segs))
        for lam in lams:
            rule = lv[lam]
            deltas = []
            for p in FIXED:
                c = pol[p]
                seeds = sorted(set(c) & set(rule))
                ds = [J(rule[s], lam) - J(c[s], lam) for s in seeds]
                pooled[(lam, p)] += ds
                deltas.append(ci(ds))
            Jr = stats[f"λ-rule {lam:g}"][0] + lam * stats[f"λ-rule {lam:g}"][1]
            Jbest = min(stats[p][0] + lam * stats[p][1] for p in FIXED)
            regret[lam].append(Jr - Jbest)
            summary.append((n, lam, deltas[0], deltas[1], deltas[2], Jr - Jbest))
    print(
        "\nΔJ(λ) = J(λ-rule at λ) − J(fixed policy), paired, 95% t-CI;"
        " regret vs best fixed policy for that scenario"
    )

    def f(x: Interval) -> str:
        """Format (mean, low, high) as '+m [+lo,+hi]', aligned for the table."""
        return f"{x[0]:+6.1f} [{x[1]:+6.1f},{x[2]:+6.1f}]"

    for sn, lam, vs_s, vs_t, vs_u, rg in summary:
        print(
            f"   {sn:<4} λ={lam:<4g} vs single {f(vs_s)}  vs threat {f(vs_t)}  vs urgency {f(vs_u)}"
            f"  regret {rg:+6.1f}"
        )
    if not lams:
        print("\n(no λ-rule cells: fixed-policy envelope only)")
    print("\nPooled over scenarios (seed-level, n = 40 × scenarios):")
    for lam in lams:
        parts = []
        for p in FIXED:
            m, lo, hi = ci(pooled[(lam, p)])
            parts.append(f"vs {p} {m:+5.1f} [{lo:+5.1f},{hi:+5.1f}]")
        print(
            f"   λ={lam:<4g} "
            + "  ".join(parts)
            + f"  mean regret {mean(regret[lam]):+5.1f}, max {max(regret[lam]):+5.1f}"
        )
    # Scenario-pooled means (each scenario weighted equally).
    pols = list(next(iter(allstats.values())).keys())
    P = {p: tuple(mean([allstats[n][p][i] for n in allstats]) for i in range(4)) for p in pols}
    print(
        "\nPooled over scenarios: pilot damage / drones lost / pilot lost / wins; J(λ) at the rule λ values"
    )
    for p in pols:
        D, L, Pl, W = P[p]
        print(
            f"   {p:<16} {D:6.1f} / {L:4.2f} / {Pl:5.1%} / {W:4.0%}   "
            + " ".join(f"J({lam:g})={D + lam * L:6.1f}" for lam in lams)
        )
    segs = envelope(P, np.arange(801) / 4)
    print("   pooled best fixed policy by λ: " + ", ".join(f"{b} from λ={g:g}" for g, b in segs))
    breakevens(allpol, P)


if __name__ == "__main__":
    cmd, d = sys.argv[1], sys.argv[2]
    if cmd == "calibrate":
        calibrate(d)
    elif cmd == "frontier":
        frontier(d, [float(x) for x in sys.argv[3].split(",")])
    elif cmd == "envelope":
        frontier(d, [])
