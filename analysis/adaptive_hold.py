#!/usr/bin/env python3
"""Adaptive override hold vs fixed holds (NumPy, SciPy).

Usage: python3 analysis/adaptive_hold.py FIXED_DIR ADAPTIVE_DIR [LAMBDA] [START_HOLD]

FIXED_DIR: per-trial rows of the fixed-hold grid (`*_op<o>_tau<τ>.json`, sweep = hold, docs/FINDINGS.md §15).
ADAPTIVE_DIR: `ad_*_op<o>.json` (sweep = τ, adaptive hold on, starting at START_HOLD s, default 20). Same
seeds, so every comparison is paired. J = pilot damage + λ × drones lost (λ = 10 by default).

The override hold is how long the automation keeps a simulated operator's override before reverting to its
own recommendation; the operator types (panicky, erratic, anticipatory) are the simulated operators of the
Swarm Lab, and τ is the drones' re-tasking delay (s). The adaptive hold (FINDINGS §16) starts at START_HOLD
and adapts after each reversion: if the operator re-issues the order within 10 s (insists), the hold doubles,
up to 20 s; if not, it halves, down to 2.5 s.
"""

import os
import sys
from collections import defaultdict
from typing import Any

from labdata import BySeed, Row, read_json

from statkit import Interval, count, mean, mean_ci, sign_p, t975

OPS = {1: "panicky", 2: "erratic", 3: "anticipatory"}
"""Simulated operator types by their Swarm Lab code (0 would be no operator)."""
TAUS = (0, 2, 5)
"""Re-tasking delays τ (s) of the grid."""
HOLDS = (2.5, 5, 10, 20, 40)
"""Fixed override holds (s) of the grid."""


def ci(ds: list[float]) -> Interval:
    """Return the mean of paired differences with a 95% interval: (mean, low, high).

    The critical value is t's with n − 1 degrees of freedom (SciPy; until 2026-12-18 the rounded 2.02 for
    n ≤ 100 and 1.98 above); a single difference gives the point itself as its interval (this study's
    published method).
    """
    return mean_ci(ds, t975, single="zero")


def cells(d: str, match: Any) -> dict[Any, BySeed]:
    """Return the rows of the files in d whose name satisfies match(name), as {sweep: {seed: row}}.

    Files are read in name order, so a later file's row replaces an earlier one with the same (sweep, seed).
    """
    out: dict[Any, BySeed] = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if match(f):
            for r in read_json(os.path.join(d, f)):
                out[r["sweep"]][r["seed"]] = r
    return out


def fixed(d: str, op: int, tau: int) -> dict[Any, BySeed]:
    """Return the fixed-hold trials of one operator type and re-tasking delay τ: {hold (s): {seed: row}}.

    The lead-speed files of the same directory (lead*) belong to another study and are skipped.
    """
    return cells(d, lambda f: f.endswith(f"_op{op}_tau{tau}.json") and not f.startswith("lead"))


def adaptive(d: str, op: int) -> dict[Any, BySeed]:
    """Return the adaptive-hold trials of one operator type: {τ (s): {seed: row}}."""
    return cells(d, lambda f: f.startswith("ad_") and f.endswith(f"_op{op}.json"))


def main(fd: str, ad: str, lam: float = 10.0, start: float = 20.0) -> None:
    """Compare the adaptive override hold with every fixed hold, per operator type and τ, on paired seeds.

    Prints, per operator and τ: the adaptive arm's J, its final hold and insist/noise rates, the best fixed
    hold, ΔJ against holds of 20 s, 2.5 s and the best fixed hold (95% intervals), and the discordant pilot
    losses against 20 s with an exact sign (McNemar) test. Then ΔJ against each fixed hold, pooled over the
    three operators and all τ. lam: λ in J; start: the adaptive hold's starting value (s).
    """

    def J(r: Row) -> float:
        """Return the cost of one trial with this run's λ: pilot damage + λ · drones lost."""
        return float(r["leaderDamage"] + lam * r["dronesLost"])

    def lost(r: Row) -> bool:
        """Return whether the pilot was killed in this trial."""
        return bool(r["outcome"] == "loss")

    def f(x: Interval) -> str:
        """Format (mean, low, high) as '+m [+lo, +hi]' with one decimal, aligned for the table."""
        return f"{x[0]:+6.1f} [{x[1]:+6.1f}, {x[2]:+6.1f}]"

    pooled: dict[tuple[float, Any], list[float]] = defaultdict(list)  # (hold, operator or "all") → ΔJ
    pooled_s: dict[tuple[float, Any], list[int]] = defaultdict(lambda: [0, 0])  # → [b, c] discordant losses
    print(
        f"J = pilot damage + {lam:g} × drones lost; adaptive hold starts at {start:g} s, range 2.5–20 s, "
        "×/÷2, "
        "10 s window."
    )
    for op in OPS:
        A = adaptive(ad, op)
        print(f"\n== {OPS[op]} operator")
        print(
            "   τ   adaptive J   final hold (mean)  insist/noise   best fixed (J)      ΔJ vs fixed 20 s"
            "       ΔJ vs fixed 2.5 s      regret vs best fixed   pilot lost vs 20 s b/c (p)"
        )
        for tau in TAUS:
            F = fixed(fd, op, tau)
            a = A[tau]
            seeds = sorted(set(a) & set(F[20]))
            ja = mean([J(a[s]) for s in seeds])
            fj = {h: mean([J(F[h][s]) for s in seeds]) for h in HOLDS}
            best = min(fj, key=lambda h: fj[h])
            d20 = ci([J(a[s]) - J(F[20][s]) for s in seeds])
            d25 = ci([J(a[s]) - J(F[2.5][s]) for s in seeds])
            db = ci([J(a[s]) - J(F[best][s]) for s in seeds])  # regret against the best fixed hold
            # Discordant pilot losses: b = lost only with the adaptive hold, c = lost only with 20 s.
            b = count(lost(a[s]) and not lost(F[20][s]) for s in seeds)
            c = count(lost(F[20][s]) and not lost(a[s]) for s in seeds)
            hend = mean([a[s]["holdEnd"] for s in seeds])
            ins = mean([a[s]["holdInsist"] for s in seeds])
            noi = mean([a[s]["holdNoise"] for s in seeds])
            print(
                f"   {tau}   {ja:9.1f}   {hend:10.1f} s        {ins:4.2f}/{noi:4.2f}    {best:>4g} s"
                f" ({fj[best]:6.1f})   {f(d20)}   {f(d25)}   {f(db)}   {b}/{c} ({sign_p(b, c):.3f})"
            )
            for h in HOLDS:
                ds = [J(a[s]) - J(F[h][s]) for s in seeds]
                pooled[(h, "all")] += ds
                pooled[(h, op)] += ds
                pb = count(lost(a[s]) and not lost(F[h][s]) for s in seeds)
                pc = count(lost(F[h][s]) and not lost(a[s]) for s in seeds)
                pooled_s[(h, "all")][0] += pb
                pooled_s[(h, "all")][1] += pc
    print("\nAdaptive minus fixed hold, pooled over the three operators and τ (n = 1080 paired fights):")
    for h in HOLDS:
        m, lo, hi = ci(pooled[(h, "all")])
        b, c = pooled_s[(h, "all")]
        per = "  ".join(f"{OPS[o]} {ci(pooled[(h, o)])[0]:+5.1f}" for o in OPS)
        print(
            f"   vs {h:>4g} s: ΔJ {m:+6.1f} [{lo:+6.1f}, {hi:+6.1f}]"
            f"   pilot lost b/c {b}/{c} (p = {sign_p(b, c):.3f})   by operator: {per}"
        )


if __name__ == "__main__":
    main(
        sys.argv[1],
        sys.argv[2],
        float(sys.argv[3]) if len(sys.argv) > 3 else 10.0,
        float(sys.argv[4]) if len(sys.argv) > 4 else 20.0,
    )
