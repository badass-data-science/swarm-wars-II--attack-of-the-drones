#!/usr/bin/env python3
"""Confirmation of the drones-per-disk gate against three attack directions (NumPy, SciPy).

Usage: python3 analysis/gate_confirm.py DIR

DIR holds c1_w<wing>_b*.json from .smoke/grs/queue.sh: 3 attack directions, 48 locusts, 2 raiders,
autoScreen, wings of 8 / 12 / 18 drones, sweep = splitGate (−1 single screen, 0 always split, 4 split
only if every disk gets at least 4 drones), seeds 16001–16320. Pre-registered in docs/PREREGISTRATION.md
(2026-11-29): the primary test is pilot-loss discordance, gate 4 vs single screen, pooled over the three
wing sizes (FINDINGS §11 found 12 vs 3, p = 0.035, uncorrected for five gate values).
J(10) = pilot damage + 10 * drones lost.
"""

import sys

import numpy as np
from labdata import J, Row, fmt_ci, load_by_sweep, lost

from statkit import Interval, count, mean, mean_ci, sign_p

WINGS = (8, 12, 18)
"""Wing sizes (drones)."""
SINGLE, ALWAYS, GATE4 = -1, 0, 4
"""splitGate values: one screen, split against every direction, split only with ≥ 4 drones per disk."""
NAME = {SINGLE: "single screen", ALWAYS: "always split", GATE4: "gate 4"}


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    A single value gives the point itself as its interval (this study's published method).
    """
    return mean_ci(x, single="zero")


def compare(label: str, pr: list[tuple[Row, Row]]) -> tuple[int, int]:
    """Print a paired comparison (policy − single screen) and return (pilots saved, pilots lost).

    Printed: Δpilot damage, Δdrones lost and ΔJ(10) with 95% intervals, the discordant pilot outcomes with an
    exact sign test, and the wins of each arm. Saved: lost with the single screen only; lost: the reverse.
    """
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    dJ = ci([J(a) - J(b) for a, b in pr])
    saved = int(np.count_nonzero([lost(b) and not lost(a) for a, b in pr]))
    killed = int(np.count_nonzero([lost(a) and not lost(b) for a, b in pr]))
    wins = (
        int(np.count_nonzero([a["outcome"] == "win" for a, _ in pr])),
        int(np.count_nonzero([b["outcome"] == "win" for _, b in pr])),
    )
    print(
        f"   {label:<30} n = {len(pr):4}  Δdamage {fmt_ci(dD)}  Δdrones lost {fmt_ci(dL, 2)}  ΔJ(10) "
        f"{fmt_ci(dJ)}"
        f"  pilot saved/lost {saved}/{killed} (p = {sign_p(saved, killed):.3f})  wins {wins[0]} vs {wins[1]}"
    )
    return saved, killed


def main(d: str) -> None:
    """Print per-wing summaries, the paired comparisons against the single screen and the primary test.

    The primary is confirmed if gate 4 saves more pilots than it loses against the single screen, pooled over
    the wing sizes, with an exact two-sided sign test p < 0.05.
    """
    C = {w: load_by_sweep(d, f"c1_w{w}_") for w in WINGS}
    print("Gate confirmation: 3 directions, 48 locusts, seeds 16001–16320")
    print("  pilot damage / drones lost / wins / pilot lost, per wing size")
    for k in (SINGLE, ALWAYS, GATE4):
        cells = []
        for w in WINGS:
            rows = list(C[w].get(k, {}).values())
            if rows:
                cells.append(
                    f"{mean([r['leaderDamage'] for r in rows]):5.0f} / "
                    f"{mean([r['dronesLost'] for r in rows]):3.1f}"
                    f" / {mean([r['outcome'] == 'win' for r in rows]):3.0%} / "
                    f"{mean([lost(r) for r in rows]):3.0%}"
                )
            else:
                cells.append("—")
        print(f"   {NAME[k]:<14} " + "   ".join(f"{w:>2} drones: {c}" for w, c in zip(WINGS, cells)))
    pooled: dict[int, list[tuple[Row, Row]]] = {ALWAYS: [], GATE4: []}  # policy → (policy, single) pairs
    for k in (ALWAYS, GATE4):
        print(f"\n  {NAME[k]} − single screen")
        for w in WINGS:
            a, b = C[w].get(k, {}), C[w].get(SINGLE, {})
            pr = [(a[x], b[x]) for x in a if x in b]
            if pr:
                compare(f"{w} drones", pr)
                pooled[k] += pr
        if pooled[k]:
            compare("pooled over wing sizes", pooled[k])
    if pooled[GATE4]:
        s = count(lost(b) and not lost(a) for a, b in pooled[GATE4])
        k = count(lost(a) and not lost(b) for a, b in pooled[GATE4])
        verdict = "confirmed" if s > k and sign_p(s, k) < 0.05 else "not confirmed"
        print(
            f"\n  PRIMARY (pre-registered): gate 4 vs single, pilot saved/lost {s}/{k}, p = "
            f"{sign_p(s, k):.3f}"
            f" → {verdict}"
        )


if __name__ == "__main__":
    if len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        print(__doc__)
