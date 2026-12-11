#!/usr/bin/env python3
"""Ninth batch: lab vs game hold, a range-keyed hold, the new-axis detector again, dead-time compensation in the game,
a chatter audit.

  python3 analysis/followups_s9.py s9a DIR    hold × raiders × skill (lab bridge); mode 3 in the game and the lab
  python3 analysis/followups_s9.py s9b DIR    new-axis replication (and pooled with S8b if DIR/../s8 exists)
  python3 analysis/followups_s9.py s9c DIR    dead-time compensation in the game's waves (degraded comms, τ = 2 s)
  python3 analysis/followups_s9.py s9d DIR    chatter audit of the automation's decision logs
  python3 analysis/followups_s9.py s9e DIR    escort during the hold (mode 4) in the game; Swarm Lab checks
  python3 analysis/followups_s9.py s9f DIR    swarm-trigger hysteresis (swarmExit 300 m) against chatter
  python3 analysis/followups_s9.py all DIR

DIR is .smoke/s9. Pre-registered in docs/PREREGISTRATION.md (ninth batch, 2026-11-30); results in FINDINGS
§37. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. NumPy and SciPy (statkit.py).
"""

import json
import math
import os
import sys
from collections import defaultdict
from typing import Any

from statkit import mean, mean_ci, sd, sign_p

Row = dict[str, Any]
Interval = tuple[float, float, float]


def read_json(path: str) -> Any:
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


def rows(d: str, prefix: str) -> list[Row]:
    """All rows of DIR/<prefix>*.json (non-empty files holding a list) as one list."""
    out: list[Row] = []
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            data = read_json(os.path.join(d, f))
            if isinstance(data, list):
                out += data
    return out


def J(r: Row) -> float:
    """Engagement cost J(10) = pilot damage + 10 · drones lost."""
    return r["leaderDamage"] + 10 * r["dronesLost"]


def lost(r: Row) -> bool:
    """True if the pilot was killed."""
    return r["outcome"] == "loss"


def ci(x: list[float]) -> Interval:
    """Mean with a 95% normal-approximation interval: (mean, low, high); NaNs for fewer than 2 values."""
    return mean_ci(x)


def fmt(t: Interval, p: int = 1) -> str:
    """Format (mean, low, high) as '+m [+lo, +hi]'."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def compare(label: str, A: dict[Any, Row], B: dict[Any, Row]) -> Interval | None:
    """Print ΔJ(10), Δdamage, Δdrones lost and pilots saved/lost for matched rows a − b; return the ΔJ interval."""
    pr = [(A[k], B[k]) for k in A if k in B]
    if not pr:
        print(f"   {label:<40} no data")
        return None
    dJ = ci([J(a) - J(b) for a, b in pr])
    dD = ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    s = sum(lost(b) and not lost(a) for a, b in pr)
    k = sum(lost(a) and not lost(b) for a, b in pr)
    same = sum(J(a) == J(b) and a["time"] == b["time"] for a, b in pr)
    print(
        f"   {label:<40} n = {len(pr):4}  ΔJ(10) {fmt(dJ)}  Δdamage {fmt(dD)}  Δlost {fmt(dL, 2)}"
        f"  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g})  identical {same}"
    )
    return dJ


def by_sweep(rs: list[Row]) -> dict[float, dict[Any, Row]]:
    """{sweep value: {seed: row}}."""
    out: dict[float, dict[Any, Row]] = defaultdict(dict)
    for r in rs:
        out[r["sweep"]][r["seed"]] = r
    return out


def s9a(d: str) -> None:
    """Bridge (lab: raiders × skill × hold) and the range-keyed hold (mode 3) in the game and the lab."""
    print(
        "S9a part 1. Raiders only, 8 drones: hold 6 s − none by raider count and skill; seeds 39001–39200 per cell"
    )
    diffs: dict[tuple[int, str], list[float]] = {}
    for R in (3, 6):
        for K in ("0.37", "0.6"):
            C = by_sweep(rows(d, f"s9a_bridge_r{R}_k{K}_"))
            A, B = C.get(6, {}), C.get(0, {})
            if B:
                rs = list(B.values())
                print(
                    f"   {R} raiders, skill {K}: no-hold J(10) {mean([J(r) for r in rs]):6.1f}, pilot lost {mean([lost(r) for r in rs]):5.1%}"
                )
            compare(f"   hold 6 − none ({R} raiders, skill {K})", A, B)
            diffs[(R, K)] = [J(A[s]) - J(B[s]) for s in A if s in B]
    if all(diffs.get(k) for k in diffs) and len(diffs) == 4:
        m = {k: mean(v) for k, v in diffs.items()}
        se = {k: sd(v) / math.sqrt(len(v)) for k, v in diffs.items()}

        def contrast(label: str, w: dict[tuple[int, str], float]) -> None:
            """Print a linear contrast of the four cells' hold effects with a 95% interval."""
            est = sum(w[k] * m[k] for k in w)
            h = 1.96 * math.sqrt(sum((w[k] * se[k]) ** 2 for k in w))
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
    G: dict[tuple[float, int], dict[Any, Row]] = defaultdict(dict)
    for r in rows(d, "s9a_game_"):
        G[(r["h"], r["mode"])][r["seed"]] = r
    none, m1, m3 = G.get((0, 0), {}), G.get((6, 1), {}), G.get((6, 3), {})
    print(
        "S9a part 2. Range-keyed hold (mode 3, raider within 1000 m) in the game's waves; seeds 42001–42400"
    )
    for name, arm_rows in (("no hold", none), ("6 s, mode 1 (default)", m1), ("6 s, mode 3", m3)):
        if arm_rows:
            rs = list(arm_rows.values())
            print(
                f"   {name:<22} J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
                f"  cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}  holds per run {mean([r['holds'] for r in rs]):.2f}  (n {len(rs)})"
            )
    prim = compare("mode 3 − mode 1 (PRIMARY)", m3, m1)
    compare("mode 3 − no hold", m3, none)
    compare("mode 1 − no hold", m1, none)
    ok = []
    print("  Swarm Lab checks (seeds 42401–42600), mode 3 − mode 1:")
    for k, name in (("late", "late swarm"), ("raid", "raiders only")):
        C = by_sweep(rows(d, f"s9a_lab_{k}_"))
        dj = compare(name, C.get(3, {}), C.get(1, {}))
        ok.append(dj is not None and (dj[2] < 3 or all(x == 0 for x in dj)))
    if prim:
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
        print(f"  DECISION RULE: {'ADOPT mode 3' if prim[2] < 0 and all(ok) else 'keep mode 1'}")


def s9b(d: str) -> None:
    """New axis + 4 axes vs default against the early split (replication), misfire checks, pooled with S8b."""

    def arm(dd: str, prefix: str, v: float) -> dict[Any, Row]:
        """Rows of one file group at one sweep value, by seed."""
        return by_sweep(rows(dd, prefix)).get(v, {})

    A, B = arm(d, "s9b_split_ax4_", 45), arm(d, "s9b_split_def_", 0)
    print("S9b. New-axis detector replication against the early split; seeds 38001–38960")
    print(f"   rule fired in {sum(bool(r.get('newAxisUpdates')) for r in A.values())}/{len(A)}")
    prim = compare("new axis + 4 axes − default (PRIMARY)", A, B)
    ok = []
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
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
        print(
            f"  DECISION RULE: {'ADOPT in the threat-aware defaults' if prim[2] < 0 and all(ok) else 'keep off'}"
        )


def s9c(d: str) -> None:
    """Dead-time compensation in the game's waves (degraded comms, τ = 2 s): lead 230 vs 0."""
    G: dict[float, dict[Any, Row]] = defaultdict(dict)
    for r in rows(d, "s9c_game_"):
        G[r["lead"]][r["seed"]] = r
    print("S9c. Game waves, degraded comms, τ = 2 s, default hold; lead 0 vs 230 m/s; seeds 40001–40400")
    for v in sorted(G):
        rs = list(G[v].values())
        print(
            f"   lead {v:3g} m/s  J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
            f"  wave 3 cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}  re-tasks/run {mean([r['retasks'] for r in rs]):.1f}"
            f"  decisions/run {mean([len(r['decisions']) for r in rs]):.1f}  (n {len(rs)})"
        )
    prim = compare("lead 230 − lead 0 (PRIMARY)", G.get(230, {}), G.get(0, {}))
    if prim:
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
        print(f"  DECISION RULE: {'set CONFIG.retask.leadSpeed = 230' if prim[2] < 0 else 'keep 0'}")


def flipflops(dec: list[Row], window: float = 5.0) -> list[tuple[str, str]]:
    """The flip-flops in a decision log: each a → b followed by b → a within `window` s, as (a, b)."""
    out = []
    for x, y in zip(dec, dec[1:]):
        if y["from"] == x["to"] and y["to"] == x["from"] and y["t"] - x["t"] <= window:
            out.append((x["from"], x["to"]))
    return out


def audit(label: str, rs: list[Row]) -> None:
    """Print order changes per fight, the share of chattering fights (≥ 3 flip-flops) and the transitions."""
    if not rs:
        print(f"   {label:<34} no data")
        return
    ff = [flipflops(r.get("decisions") or []) for r in rs]
    chat = sum(len(f) >= 3 for f in ff)
    kinds: dict[tuple[str, str], int] = defaultdict(int)
    for f in ff:
        for a, b in f:
            kinds[tuple(sorted((a, b)))] += 1  # type: ignore[index]
    top = ", ".join(f"{a}↔{b} {n}" for (a, b), n in sorted(kinds.items(), key=lambda t: -t[1])[:3]) or "—"
    nd = [len(r.get("decisions") or []) for r in rs]
    print(
        f"   {label:<34} n {len(rs):4}  decisions/fight {mean(nd):5.1f} (max {max(nd):3})  flip-flops/fight {mean([len(f) for f in ff]):4.2f}"
        f"  chattering {chat / len(rs):5.1%}{'  ← CHATTERS' if chat / len(rs) >= 0.05 else ''}  [{top}]"
    )


def s9d(d: str) -> None:
    """Chatter audit over the Swarm Lab scenarios and the game runs."""
    print(
        "S9d. Chatter audit (flip-flop: a → b → a within 5 s; chattering fight: ≥ 3 flip-flops); seeds 41001–41200"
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
    """Escort during the hold (mode 4) in the game's waves; Swarm Lab checks."""
    G: dict[tuple[float, int], dict[Any, Row]] = defaultdict(dict)
    for r in rows(d, "s9e_game_"):
        G[(r["h"], r["mode"])][r["seed"]] = r
    none, m2, m4 = G.get((0, 0), {}), G.get((6, 2), {}), G.get((6, 4), {})
    print("S9e. Escort during the hold (mode 4) in the game's waves; seeds 43001–43400")
    for name, arm_rows in (("no hold", none), ("6 s, mode 2", m2), ("6 s, mode 4 (escort)", m4)):
        if arm_rows:
            rs = list(arm_rows.values())
            print(
                f"   {name:<22} J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
                f"  cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}  holds per run {mean([r['holds'] for r in rs]):.2f}  (n {len(rs)})"
            )
    prim = compare("mode 4 − no hold (PRIMARY)", m4, none)
    compare("mode 4 − mode 2", m4, m2)
    compare("mode 2 − no hold", m2, none)
    ok = []
    print("  Swarm Lab checks (seeds 43401–43600), mode 4 − mode 1:")
    for k, name in (("late", "late swarm"), ("raid", "raiders only")):
        C = by_sweep(rows(d, f"s9e_lab_{k}_"))
        dj = compare(name, C.get(4, {}), C.get(1, {}))
        ok.append(dj is not None and (dj[2] < 3 or all(x == 0 for x in dj)))
    if prim:
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
        print(f"  DECISION RULE: {'ADOPT mode 4' if prim[2] < 0 and all(ok) else 'keep mode 1'}")


def s9f(d: str) -> None:
    """Swarm-trigger hysteresis H = 300 m vs 0: ΔJ(10) per scenario, pooled three-axis primary, chatter before/after."""
    print("S9f. Swarm-trigger hysteresis (swarmExit 300 m); seeds 44001–44200")
    pooledA: dict[Any, Row] = {}
    pooledB: dict[Any, Row] = {}
    chat_ok, ok = [], []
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
            chat_ok.append(
                bool(A)
                and sum(len(flipflops(r.get("decisions") or [])) >= 3 for r in A.values()) / len(A) < 0.05
            )
        else:
            ok.append(dj is not None and dj[2] < 3)
    prim = compare("pooled three-axis (PRIMARY, non-inferiority)", pooledA, pooledB)
    if prim:
        print(f"  PRIMARY (pre-registered, upper < +3): {fmt(prim)} → {'met' if prim[2] < 3 else 'not met'}")
        print(
            f"  DECISION RULE: {'ADOPT swarmExit 300' if prim[2] < 3 and all(chat_ok) and all(ok) else 'keep 0'}"
        )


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
