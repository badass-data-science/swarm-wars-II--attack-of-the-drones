#!/usr/bin/env python3
"""Tenth batch: how the fight begins (start order × raider arrival), and swarm-trigger hysteresis at scale.

Usage: python3 analysis/followups_s10.py {s10a|s10b|all} DIR

  s10a   hold effects by start order × raider delay; mode 4
  s10b   hysteresis non-inferiority (pooled with S9f if DIR/../s9 exists)
  all    both

DIR is .smoke/s10. Pre-registered in docs/PREREGISTRATION.md (tenth batch, 2026-11-30); results in FINDINGS
§38. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. NumPy and
SciPy (statkit.py).
"""

import os
import sys

import labdata
import numpy as np
from labdata import BySeed, J, audit, by_sweep, chattering, fmt_ci, rows

from statkit import Z975, Interval, count, mean, sd


def compare(label: str, A: BySeed, B: BySeed) -> Interval | None:
    """Print the paired comparison A − B (labdata.compare, with identical pairs); return the ΔJ interval."""
    return labdata.compare(label, A, B, width=40, identical=True)


def cell(d: str, so: int, dl: int, mode: int) -> dict[float, BySeed]:
    """Return one S10a cell's rows by sweep value (the opening hold, s) and seed.

    A cell is a start order so (0 defend, 1 form up), a raider delay dl (s) and a hold mode (2 plain,
    4 escort).
    """
    return by_sweep(rows(d, f"s10a_so{so}_d{dl}_m{mode}_"))


def s10a(d: str) -> None:
    """Print study S10a: the hold effect by start order × raider delay (3 raiders, skill 0.37), and mode 4.

    The hold effect ΔJ = J(hold 6 s, mode 2) − J(none) is estimated per cell; the primary is the start-order
    main effect (form up − defend, averaged over the two delays) with a 95% normal interval, combining
    independent cells (variance Σ (w·se)²). Confirmed if its lower bound is above 0.
    """
    print(
        "S10a. Raiders only (3, skill 0.37), 8 drones; start order × raider delay; seeds 46001–46400 per cell"
    )
    eff: dict[tuple[int, int], list[float]] = {}  # (start order, delay) → per-seed hold effects
    for so, son in ((0, "defend"), (1, "form up")):
        for dl in (0, 3):
            C2, C4 = cell(d, so, dl, 2), cell(d, so, dl, 4)
            none, h2, h4 = C2.get(0, {}), C2.get(6, {}), C4.get(6, {})
            if none:
                rs = list(none.values())
                # The automation's first order change in each no-hold fight ("—" if it made none).
                first = [r["decisions"][0]["to"] if r.get("decisions") else "—" for r in rs]
                print(
                    f"   start {son:<7} delay {dl} s: no-hold J(10) {mean([J(r) for r in rs]):5.1f}"
                    f"  first decision attack in {first.count('attack')}/{len(rs)}"
                )
            compare("   hold (mode 2) − none", h2, none)
            compare("   escort hold (mode 4) − none", h4, none)
            eff[(so, dl)] = [J(h2[s]) - J(none[s]) for s in h2 if s in none]
    if len(eff) == 4 and all(eff.values()):
        m = {k: mean(v) for k, v in eff.items()}
        se = {k: sd(v) / np.sqrt(len(v)) for k, v in eff.items()}

        def contrast(label: str, w: dict[tuple[int, int], float]) -> Interval:
            """Print and return the contrast Σ w·m of the cells' hold effects with a 95% normal interval."""
            wv = np.array(list(w.values()))
            est = float(np.sum(wv * np.array([m[k] for k in w])))
            h = Z975 * np.sqrt(np.sum((wv * np.array([se[k] for k in w])) ** 2))
            print(f"   {label:<58} {est:+.1f} [{est - h:+.1f}, {est + h:+.1f}]")
            return est, est - h, est + h

        prim = contrast(
            "start order: hold effect, form up − defend (PRIMARY)",
            {(1, 0): 0.5, (1, 3): 0.5, (0, 0): -0.5, (0, 3): -0.5},
        )
        contrast(
            "raider delay: hold effect, 3 s − 0 s", {(0, 3): 0.5, (1, 3): 0.5, (0, 0): -0.5, (1, 0): -0.5}
        )
        contrast("interaction (start order × delay)", {(1, 3): 1, (0, 0): 1, (1, 0): -1, (0, 3): -1})
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[1] > 0 else 'not confirmed'}"
        )


def s10b(d: str) -> None:
    """Print study S10b, swarm-trigger hysteresis H = 300 m against 0 on more seeds than S9f.

    As S9f: chatter and ΔJ(10) per scenario; the primary is non-inferiority (upper bound below +3) on the two
    three-axis scenarios pooled. If DIR/../s9 exists, S9f's three-axis fights are pooled in as a secondary.
    """
    print(
        "S10b. Swarm-trigger hysteresis (swarmExit 300 m); three-axis seeds 47001–48000, others 47001–47400"
    )
    pooledA: BySeed = {}
    pooledB: BySeed = {}
    chat_ok: list[bool] = []  # three-axis scenarios: under 5% chattering fights with H = 300
    ok: list[bool] = []  # other scenarios: ΔJ upper bound below +3
    for k, name in (
        ("axes", "three axes"),
        ("stag", "three axes staggered"),
        ("late", "late swarm"),
        ("swarm", "swarm only"),
    ):
        C = by_sweep(rows(d, f"s10b_{k}_"))
        A, B = C.get(300, {}), C.get(0, {})
        audit(f"{name}, H 0", list(B.values()))
        audit(f"{name}, H 300", list(A.values()))
        dj = compare(f"{name}: H 300 − H 0", A, B)
        if k in ("axes", "stag"):
            pooledA.update({(k, s): r for s, r in A.items()})
            pooledB.update({(k, s): r for s, r in B.items()})
            chat_ok.append(bool(A) and count(chattering(r) for r in A.values()) / len(A) < 0.05)
        else:
            ok.append(dj is not None and dj[2] < 3)
    prim = compare("pooled three-axis (PRIMARY, non-inferiority)", pooledA, pooledB)
    s9 = os.path.join(os.path.dirname(d.rstrip("/")), "s9")
    if os.path.isdir(s9):
        for k in ("axes", "stag"):
            C = by_sweep(rows(s9, f"s9f_{k}_"))
            pooledA.update({("s9", k, s): r for s, r in C.get(300, {}).items()})
            pooledB.update({("s9", k, s): r for s, r in C.get(0, {}).items()})
        compare("pooled with S9f (secondary)", pooledA, pooledB)
    if prim:
        print(
            f"  PRIMARY (pre-registered, upper < +3): {fmt_ci(prim)} → {'met' if prim[2] < 3 else 'not met'}"
        )
        adopt = prim[2] < 3 and all(chat_ok) and all(ok)
        print(f"  DECISION RULE: {'ADOPT swarmExit 300' if adopt else 'keep 0'}")


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"s10a": [s10a], "s10b": [s10b], "all": [s10a, s10b]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
