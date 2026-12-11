#!/usr/bin/env python3
"""Adaptive override hold vs fixed holds (NumPy, SciPy).

  python3 analysis/adaptive_hold.py FIXED_DIR ADAPTIVE_DIR [LAMBDA] [START_HOLD]

FIXED_DIR: per-trial rows of the fixed-hold grid (`*_op<o>_tau<τ>.json`, sweep =
hold, docs/FINDINGS.md §15). ADAPTIVE_DIR: `ad_*_op<o>.json` (sweep = τ, adaptive
hold on, starting at START_HOLD s, default 20). Same seeds, so every comparison is paired.
J = pilot damage + λ × drones lost (λ = 10 by default).
"""

import json
import os
import sys
from collections import defaultdict

from statkit import mean, mean_ci, sign_p


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


OPS = {1: "panicky", 2: "erratic", 3: "anticipatory"}
TAUS = (0, 2, 5)
HOLDS = (2.5, 5, 10, 20, 40)


def ci(ds):
    """Mean of paired differences with a 95% t confidence interval: returns (mean, low, high)."""
    return mean_ci(ds, lambda n: 1.98 if n > 100 else 2.02, single="zero")


def fixed(d, op, tau):
    """Fixed-hold trials for one operator type and re-tasking delay τ: {hold (s): {seed: row}}."""
    cells = defaultdict(dict)
    for f in os.listdir(d):
        if f.endswith(f"_op{op}_tau{tau}.json") and not f.startswith("lead"):
            for r in read_json(os.path.join(d, f)):
                cells[r["sweep"]][r["seed"]] = r
    return cells


def adaptive(d, op):
    """Adaptive-hold trials for one operator type: {sweep value (τ): {seed: row}}."""
    cells = defaultdict(dict)
    for f in os.listdir(d):
        if f.startswith("ad_") and f.endswith(f"_op{op}.json"):
            for r in read_json(os.path.join(d, f)):
                cells[r["sweep"]][r["seed"]] = r
    return cells


def main(fd, ad, lam=10.0, start=20.0):
    """Compare the adaptive override hold with every fixed hold, per operator type and τ, on paired seeds.

    Prints, per operator, ΔJ (adaptive − fixed) with 95% CIs and pilot-loss McNemar tests, then the
    pooled comparison over the three operators and all τ. lam: λ in J; start: the adaptive hold's
    starting value (s).
    """

    def J(r):
        return r["leaderDamage"] + lam * r["dronesLost"]

    def lost(r):
        return r["outcome"] == "loss"

    pooled = defaultdict(list)
    pooled_s = defaultdict(lambda: [0, 0])
    print(
        f"J = pilot damage + {lam:g} × drones lost; adaptive hold starts at {start:g} s, range 2.5–20 s, ×/÷2, 10 s window."
    )
    for op in OPS:
        A = adaptive(ad, op)
        print(f"\n== {OPS[op]} operator")
        print(
            "   τ   adaptive J   final hold (mean)  insist/noise   best fixed (J)      ΔJ vs fixed 20 s       ΔJ vs fixed 2.5 s      regret vs best fixed   pilot lost vs 20 s b/c (p)"
        )
        for tau in TAUS:
            F = fixed(fd, op, tau)
            a = A[tau]
            seeds = sorted(set(a) & set(F[20]))
            ja = mean([J(a[s]) for s in seeds])
            fj = {h: mean([J(F[h][s]) for s in seeds]) for h in HOLDS}
            best = min(fj, key=fj.get)
            d20 = ci([J(a[s]) - J(F[20][s]) for s in seeds])
            d25 = ci([J(a[s]) - J(F[2.5][s]) for s in seeds])
            db = ci([J(a[s]) - J(F[best][s]) for s in seeds])
            b = sum(lost(a[s]) and not lost(F[20][s]) for s in seeds)
            c = sum(lost(F[20][s]) and not lost(a[s]) for s in seeds)
            hend = mean([a[s]["holdEnd"] for s in seeds])
            ins = mean([a[s]["holdInsist"] for s in seeds])
            noi = mean([a[s]["holdNoise"] for s in seeds])

            def f(x):
                return f"{x[0]:+6.1f} [{x[1]:+6.1f}, {x[2]:+6.1f}]"

            print(
                f"   {tau}   {ja:9.1f}   {hend:10.1f} s        {ins:4.2f}/{noi:4.2f}    {best:>4g} s ({fj[best]:6.1f})   {f(d20)}   {f(d25)}   {f(db)}   {b}/{c} ({sign_p(b, c):.3f})"
            )
            for h in HOLDS:
                ds = [J(a[s]) - J(F[h][s]) for s in seeds]
                pooled[(h, "all")] += ds
                pooled[(h, op)] += ds
                pb = sum(lost(a[s]) and not lost(F[h][s]) for s in seeds)
                pc = sum(lost(F[h][s]) and not lost(a[s]) for s in seeds)
                pooled_s[(h, "all")][0] += pb
                pooled_s[(h, "all")][1] += pc
    print("\nAdaptive minus fixed hold, pooled over the three operators and τ (n = 1080 paired fights):")
    for h in HOLDS:
        m, lo, hi = ci(pooled[(h, "all")])
        b, c = pooled_s[(h, "all")]
        per = "  ".join(f"{OPS[o]} {ci(pooled[(h, o)])[0]:+5.1f}" for o in OPS)
        print(
            f"   vs {h:>4g} s: ΔJ {m:+6.1f} [{lo:+6.1f}, {hi:+6.1f}]   pilot lost b/c {b}/{c} (p = {sign_p(b, c):.3f})   by operator: {per}"
        )


if __name__ == "__main__":
    main(
        sys.argv[1],
        sys.argv[2],
        float(sys.argv[3]) if len(sys.argv) > 3 else 10.0,
        float(sys.argv[4]) if len(sys.argv) > 4 else 20.0,
    )
