#!/usr/bin/env python3
"""Ninth batch: lab vs game hold, range-keyed hold, new-axis detector, game dead-time compensation, chatter.

Usage: python3 analysis/followups_s9.py {s9a|s9b|s9c|s9d|s9e|s9f|all} DIR

  s9a   hold × raiders × skill (lab bridge); mode 3 in the game and the lab
  s9b   new-axis replication (and pooled with S8b if DIR/../s8 exists)
  s9c   dead-time compensation in the game's waves (degraded comms, τ = 2 s)
  s9d   chatter audit of the automation's decision logs
  s9e   escort during the hold (mode 4) in the game; Swarm Lab checks
  s9f   swarm-trigger hysteresis (swarmExit 300 m) against chatter
  all   all six

DIR is .smoke/s9. Pre-registered in docs/PREREGISTRATION.md (ninth batch, 2026-11-30); results in FINDINGS
§37. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. NumPy and
SciPy (statkit.py).
"""

import os
import sys
from collections import defaultdict

import labdata
import numpy as np
from labdata import BySeed, J, Row, audit, by_sweep, chattering, fmt_ci, lost, rows

from statkit import Z975, Interval, count, mean, mean_ci, sd


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    The interval is NaN for fewer than two values (the published method of this batch).
    """
    return mean_ci(x)


def compare(label: str, A: BySeed, B: BySeed) -> Interval | None:
    """Print the paired comparison A − B (labdata.compare, this batch's label width); return ΔJ."""
    return labdata.compare(label, A, B, width=40, identical=True)


def game_arm(name: str, rs: list[Row]) -> None:
    """Print one game-wave arm's totals: J(10), pilot lost, wave 3 cleared, hold episodes per run."""
    print(
        f"   {name:<22} J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
        f"  cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}"
        f"  holds per run {mean([r['holds'] for r in rs]):.2f}  (n {len(rs)})"
    )


def lab_checks(d: str, prefix: str, new: float, old: float) -> list[bool]:
    """Print the two Swarm Lab checks (late swarm, raiders only) of sweep value new − old; return pass flags.

    A check passes if the ΔJ upper bound is below +3, or if the change made no difference at all (an all-zero
    interval: the setting never applied in that scenario).
    """
    ok = []
    for k, name in (("late", "late swarm"), ("raid", "raiders only")):
        C = by_sweep(rows(d, f"{prefix}{k}_"))
        dj = compare(name, C.get(new, {}), C.get(old, {}))
        ok.append(dj is not None and (dj[2] < 3 or all(x == 0 for x in dj)))
    return ok


def s9a(d: str) -> None:
    """Print study S9a: the lab bridge (raiders × skill × hold) and the range-keyed hold, mode 3.

    Part 1 asks why the opening hold helps in the Swarm Lab but not in the game, by varying the two ways the
    game's raids differ: raider count (3, 6) and skill (0.37, 0.6). The hold effect ΔJ = J(hold 6 s) − J(none)
    is estimated per cell, then combined into main effects and the interaction (linear contrasts with
    independent-cell standard errors). Part 2 tests mode 3 (hold only while no raider is within 1000 m) in
    the game's waves; it is adopted only if its primary is confirmed and both lab checks pass.
    """
    print(
        "S9a part 1. Raiders only, 8 drones: hold 6 s − none by raider count and skill; "
        "seeds 39001–39200 per cell"
    )
    diffs: dict[tuple[int, str], list[float]] = {}  # (raiders, skill) → per-seed hold effects
    for R in (3, 6):
        for K in ("0.37", "0.6"):
            C = by_sweep(rows(d, f"s9a_bridge_r{R}_k{K}_"))
            A, B = C.get(6, {}), C.get(0, {})
            if B:
                rs = list(B.values())
                print(
                    f"   {R} raiders, skill {K}: no-hold J(10) {mean([J(r) for r in rs]):6.1f},"
                    f" pilot lost {mean([lost(r) for r in rs]):5.1%}"
                )
            compare(f"   hold 6 − none ({R} raiders, skill {K})", A, B)
            diffs[(R, K)] = [J(A[s]) - J(B[s]) for s in A if s in B]
    if all(diffs.get(k) for k in diffs) and len(diffs) == 4:
        m = {k: mean(v) for k, v in diffs.items()}
        se = {k: sd(v) / np.sqrt(len(v)) for k, v in diffs.items()}

        def contrast(label: str, w: dict[tuple[int, str], float]) -> None:
            """Print the contrast Σ w·m of the four cells' hold effects with a 95% normal interval.

            The cells are independent seed sets, so the variance of the estimate is Σ (w·se)².
            """
            wv = np.array(list(w.values()))
            est = float(np.sum(wv * np.array([m[k] for k in w])))
            h = Z975 * np.sqrt(np.sum((wv * np.array([se[k] for k in w])) ** 2))
            print(f"   {label:<44} {est:+.1f} [{est - h:+.1f}, {est + h:+.1f}]")

        contrast(
            "main effect of raiders (6 − 3)",
            {(6, "0.37"): 0.5, (6, "0.6"): 0.5, (3, "0.37"): -0.5, (3, "0.6"): -0.5},
        )
        contrast(
            "main effect of skill (0.6 − 0.37)",
            {(3, "0.6"): 0.5, (6, "0.6"): 0.5, (3, "0.37"): -0.5, (6, "0.37"): -0.5},
        )
        contrast("interaction", {(6, "0.6"): 1, (3, "0.37"): 1, (6, "0.37"): -1, (3, "0.6"): -1})
    G: dict[tuple[float, int], BySeed] = defaultdict(dict)  # (hold, mode) → {seed: row}
    for r in rows(d, "s9a_game_"):
        G[(r["h"], r["mode"])][r["seed"]] = r
    none, m1, m3 = G.get((0, 0), {}), G.get((6, 1), {}), G.get((6, 3), {})
    print(
        "S9a part 2. Range-keyed hold (mode 3, raider within 1000 m) in the game's waves; seeds 42001–42400"
    )
    for name, arm_rows in (("no hold", none), ("6 s, mode 1 (default)", m1), ("6 s, mode 3", m3)):
        if arm_rows:
            game_arm(name, list(arm_rows.values()))
    prim = compare("mode 3 − mode 1 (PRIMARY)", m3, m1)
    compare("mode 3 − no hold", m3, none)
    compare("mode 1 − no hold", m1, none)
    print("  Swarm Lab checks (seeds 42401–42600), mode 3 − mode 1:")
    ok = lab_checks(d, "s9a_lab_", 3, 1)
    if prim:
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )
        print(f"  DECISION RULE: {'ADOPT mode 3' if prim[2] < 0 and all(ok) else 'keep mode 1'}")


def s9b(d: str) -> None:
    """Print study S9b, the new-axis detector replicated against the early split, with misfire checks.

    Same design as S8b on fresh seeds; if DIR/../s8 exists, the two seed sets are also pooled (keys tagged
    with their batch so seeds cannot collide).
    """

    def arm(dd: str, prefix: str, v: float) -> BySeed:
        """Return the rows of one file group in directory dd at one sweep value, by seed."""
        return by_sweep(rows(dd, prefix)).get(v, {})

    A, B = arm(d, "s9b_split_ax4_", 45), arm(d, "s9b_split_def_", 0)
    print("S9b. New-axis detector replication against the early split; seeds 38001–38960")
    print(f"   rule fired in {count(bool(r.get('newAxisUpdates')) for r in A.values())}/{len(A)}")
    prim = compare("new axis + 4 axes − default (PRIMARY)", A, B)
    ok = []  # misfire checks: ΔJ upper bound below +3
    for k, name in (("sim", "misfire: no feint"), ("stag", "misfire: staggered 5 s")):
        dj = compare(name, arm(d, f"s9b_{k}_ax4_", 45), arm(d, f"s9b_{k}_def_", 0))
        ok.append(dj is not None and dj[2] < 3)
    s8 = os.path.join(os.path.dirname(d.rstrip("/")), "s8")
    if os.path.isdir(s8):
        A8, B8 = arm(s8, "s8b_split_ax4_", 45), arm(s8, "s8b_split_def_", 0)
        pooled = {**{("s8", k): v for k, v in A8.items()}, **{("s9", k): v for k, v in A.items()}}
        pooledB = {**{("s8", k): v for k, v in B8.items()}, **{("s9", k): v for k, v in B.items()}}
        compare("pooled with S8b (secondary)", pooled, pooledB)
    if prim:
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )
        adopt = prim[2] < 0 and all(ok)
        print(f"  DECISION RULE: {'ADOPT in the threat-aware defaults' if adopt else 'keep off'}")


def s9c(d: str) -> None:
    """Print study S9c, dead-time compensation in the game's waves (degraded comms, τ = 2 s): lead 230 − 0.

    Rows carry the lead speed (m/s); the trigger moves out by lead · τ. Also printed per arm: re-tasks and
    automation decisions per run.
    """
    G: dict[float, BySeed] = defaultdict(dict)  # lead speed → {seed: row}
    for r in rows(d, "s9c_game_"):
        G[r["lead"]][r["seed"]] = r
    print("S9c. Game waves, degraded comms, τ = 2 s, default hold; lead 0 vs 230 m/s; seeds 40001–40400")
    for v in sorted(G):
        rs = list(G[v].values())
        print(
            f"   lead {v:3g} m/s  J(10) {mean([J(r) for r in rs]):6.1f}"
            f"  pilot lost {mean([lost(r) for r in rs]):5.1%}"
            f"  wave 3 cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}"
            f"  re-tasks/run {mean([r['retasks'] for r in rs]):.1f}"
            f"  decisions/run {mean([len(r['decisions']) for r in rs]):.1f}  (n {len(rs)})"
        )
    prim = compare("lead 230 − lead 0 (PRIMARY)", G.get(230, {}), G.get(0, {}))
    if prim:
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )
        print(f"  DECISION RULE: {'set CONFIG.retask.leadSpeed = 230' if prim[2] < 0 else 'keep 0'}")


def s9d(d: str) -> None:
    """Print study S9d, the chatter audit over eight Swarm Lab scenarios and the game runs of S8a, S9a, S9c.

    The game runs of S8a are read from DIR/../s8 when that directory exists.
    """
    print(
        "S9d. Chatter audit (flip-flop: a → b → a within 5 s; chattering fight: ≥ 3 flip-flops); "
        "seeds 41001–41200"
    )
    for k, name in (
        ("late", "late swarm"),
        ("swarm", "swarm only"),
        ("raid", "raiders only"),
        ("axes", "three axes"),
        ("stag", "three axes staggered"),
        ("degr", "late swarm, degraded comms"),
        ("trk", "late swarm, tracks 2 s"),
        ("lead", "degraded, τ 2 s, lead 230"),
    ):
        audit(name, rows(d, f"s9d_{k}_"))
    s8 = os.path.join(os.path.dirname(d.rstrip("/")), "s8")
    if os.path.isdir(s8):
        audit("game, no hold (S8a)", [r for r in rows(s8, "s8a_game_") if r["h"] == 0])
    audit("game, mode 1 / mode 3 (S9a)", [r for r in rows(d, "s9a_game_") if r["h"]])
    audit("game, degraded, τ 2 s (S9c)", rows(d, "s9c_game_"))


def s9e(d: str) -> None:
    """Print study S9e, escort during the hold (mode 4) in the game's waves, and its Swarm Lab checks.

    Primary: mode 4 − no hold. Mode 4 is adopted only if the primary is confirmed and both lab checks pass.
    """
    G: dict[tuple[float, int], BySeed] = defaultdict(dict)  # (hold, mode) → {seed: row}
    for r in rows(d, "s9e_game_"):
        G[(r["h"], r["mode"])][r["seed"]] = r
    none, m2, m4 = G.get((0, 0), {}), G.get((6, 2), {}), G.get((6, 4), {})
    print("S9e. Escort during the hold (mode 4) in the game's waves; seeds 43001–43400")
    for name, arm_rows in (("no hold", none), ("6 s, mode 2", m2), ("6 s, mode 4 (escort)", m4)):
        if arm_rows:
            game_arm(name, list(arm_rows.values()))
    prim = compare("mode 4 − no hold (PRIMARY)", m4, none)
    compare("mode 4 − mode 2", m4, m2)
    compare("mode 2 − no hold", m2, none)
    print("  Swarm Lab checks (seeds 43401–43600), mode 4 − mode 1:")
    ok = lab_checks(d, "s9e_lab_", 4, 1)
    if prim:
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )
        print(f"  DECISION RULE: {'ADOPT mode 4' if prim[2] < 0 and all(ok) else 'keep mode 1'}")


def s9f(d: str) -> None:
    """Print study S9f, swarm-trigger hysteresis H = 300 m against 0: chatter and ΔJ(10) per scenario.

    The swarm trigger, once on, turns off only when the swarm is H m beyond the on distance (sweep = H). The
    primary is a non-inferiority test on the two three-axis scenarios pooled (upper bound below +3). Adoption
    also needs the three-axis scenarios to stop chattering (under 5% of fights) and the other scenarios'
    upper bounds below +3.
    """
    print("S9f. Swarm-trigger hysteresis (swarmExit 300 m); seeds 44001–44200")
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
        C = by_sweep(rows(d, f"s9f_{k}_"))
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
    if prim:
        print(
            f"  PRIMARY (pre-registered, upper < +3): {fmt_ci(prim)} → {'met' if prim[2] < 3 else 'not met'}"
        )
        adopt = prim[2] < 3 and all(chat_ok) and all(ok)
        print(f"  DECISION RULE: {'ADOPT swarmExit 300' if adopt else 'keep 0'}")


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {
        "s9a": [s9a],
        "s9b": [s9b],
        "s9c": [s9c],
        "s9d": [s9d],
        "s9e": [s9e],
        "s9f": [s9f],
        "all": [s9a, s9b, s9c, s9d, s9e, s9f],
    }
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
