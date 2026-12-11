#!/usr/bin/env python3
"""Eighth batch: why the per-wave hold hurts in the game, a new-axis detector for the early split, dead-time compensation.

  python3 analysis/followups_s8.py s8a DIR    the game's waves traced: no hold vs mode-2 holds of 2, 4, 6 s
  python3 analysis/followups_s8.py s8b DIR    new axis (45°, 4 axes) vs the early split; misfire checks
  python3 analysis/followups_s8.py s8c DIR    dead-time compensation (lead speed v) for a late wing, τ = 2 s
  python3 analysis/followups_s8.py all DIR

DIR is .smoke/s8. Pre-registered in docs/PREREGISTRATION.md (eighth batch, 2026-11-30); results in FINDINGS
§36. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. NumPy and SciPy (statkit.py).
"""

import json
import math
import os
import sys
from collections import defaultdict
from typing import Any

import numpy as np

from statkit import mean, mean_ci, sign_p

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


def dmg_at(r: Row, t: float) -> float:
    """Cumulative pilot damage at time t (s) from the per-second samples (the run's total after it ended)."""
    S = r["samples"]
    k = int(t)
    return S[k][0] if k < len(S) else r["leaderDamage"]


def col_at(r: Row, t: float, col: int) -> float:
    """One sample column at time t (s), from the last sample if the run ended earlier."""
    S = r["samples"]
    return S[min(int(t), len(S) - 1)][col]


def window(r: Row, t0: float, t1: float, col: int) -> list[float]:
    """Values of one sample column for the samples taken in [t0, t1) s (None values dropped)."""
    S = r["samples"]
    return [
        S[k][col] for k in range(max(0, math.ceil(t0)), min(len(S), math.ceil(t1))) if S[k][col] is not None
    ]


def s8a(d: str) -> None:
    """The game's waves traced: per-arm totals, raider closure during holds, kill ranges, where the damage accrues."""
    A: dict[float, dict[Any, Row]] = defaultdict(dict)
    for r in rows(d, "s8a_game_"):
        A[r["h"]][r["seed"]] = r
    none = A.get(0, {})
    print(
        "S8a. The game's own waves traced (normal, 8 drones, AI pilot, to wave 3 cleared or 300 s); seeds 34001–34400"
    )
    for h in sorted(A):
        rs = list(A[h].values())
        drone_kills = [k for r in rs for k in r["kills"] if k["by"] == "drone"]
        all_kills = [k for r in rs for k in r["kills"]]
        print(
            f"   hold {h:g} s{' (mode 2)' if h else '         '}  J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
            f"  cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}  holds/run {mean([r['holds'] for r in rs]):.2f}"
            f"  raider kills/run {len(all_kills) / len(rs):.2f} (drones {len(drone_kills) / max(1, len(all_kills)):.0%})"
            f"  drone-kill range median {np.median([k['r'] for k in drone_kills]) if drone_kills else float('nan'):.0f} m  (n {len(rs)})"
        )
    print("  P4 dose-response (each − no hold):")
    for h in sorted(A):
        if h:
            compare(f"hold {h:g} s − none", A[h], none)
    print("  P1 raider closure during each hold (all episodes):")
    for h in sorted(A):
        if not h:
            continue
        ep = [
            e
            for r in A[h].values()
            for e in r["holdLog"]
            if e.get("r0") is not None and e.get("r1") is not None
        ]
        if ep:
            print(
                f"   hold {h:g} s: {len(ep)} episodes; nearest raider {mean([e['r0'] for e in ep]):.0f} m → {mean([e['r1'] for e in ep]):.0f} m"
                f" (closes {mean([e['r0'] - e['r1'] for e in ep]):.0f} m); first-wave episodes {sum(e['wave'] == 1 for e in ep)}"
            )
    print("  P2/P3 the first hold, paired with no hold on the same seed (identical up to the hold's start):")
    for h in sorted(A):
        if not h:
            continue
        pre, during, after30, rest, dist_h, dist_n, hf_h, hf_n, first_kill_h, first_kill_n = (
            [],
            [],
            [],
            [],
            [],
            [],
            [],
            [],
            [],
            [],
        )
        for s, r in A[h].items():
            if s not in none or not r["holdLog"] or "t1" not in r["holdLog"][0]:
                continue
            b, e = none[s], r["holdLog"][0]
            t0, t1 = e["t0"], e["t1"]
            pre.append(dmg_at(r, t0) - dmg_at(b, t0))
            during.append((dmg_at(r, t1) - dmg_at(r, t0)) - (dmg_at(b, t1) - dmg_at(b, t0)))
            after30.append((dmg_at(r, t1 + 30) - dmg_at(r, t1)) - (dmg_at(b, t1 + 30) - dmg_at(b, t1)))
            rest.append((r["leaderDamage"] - dmg_at(r, t1 + 30)) - (b["leaderDamage"] - dmg_at(b, t1 + 30)))
            dist_h += window(r, t0, t1, 2)
            dist_n += window(b, t0, t1, 2)
            hf_h.append(col_at(r, t1 + 30, 5) - col_at(r, t0, 5))
            hf_n.append(col_at(b, t1 + 30, 5) - col_at(b, t0, 5))
            kh = [k for k in r["kills"] if k["t"] >= t0]
            kn = [k for k in b["kills"] if k["t"] >= t0]
            if kh and kn:
                first_kill_h.append(kh[0]["t"] - t0)
                first_kill_n.append(kn[0]["t"] - t0)
        if not pre:
            continue
        print(
            f"   hold {h:g} s (n {len(pre)}): Δdamage before the hold {fmt(ci(pre))}; during {fmt(ci(during))};"
            f" next 30 s {fmt(ci(after30))}; later {fmt(ci(rest))}"
        )
        print(
            f"      drones' mean distance from the pilot during the hold {mean(dist_h):.0f} m vs {mean(dist_n):.0f} m without;"
            f" drone hold-fire ticks from hold start to 30 s after {mean(hf_h):.0f} vs {mean(hf_n):.0f};"
            f" first raider kill {np.median(first_kill_h):.1f} s vs {np.median(first_kill_n):.1f} s after the hold starts (median)"
        )
    print("  P2 range from the pilot at which drones kill raiders (all kills after the first hold's start):")
    for h in sorted(A):
        rr = []
        for s, r in A[h].items():
            ref = A[max(A)].get(s)
            t0 = ref["holdLog"][0]["t0"] if ref and ref["holdLog"] else 0
            rr += [k["r"] for k in r["kills"] if k["by"] == "drone" and k["t"] >= t0]
        if rr:
            near = sum(x < 500 for x in rr) / len(rr)
            print(f"   hold {h:g} s: median {np.median(rr):.0f} m, inside 500 m {near:.0%} (n {len(rr)})")


def s8b(d: str) -> None:
    """New axis + 4 axes vs the early split (primary), vs 4 axes alone; misfire checks; new-contact structural check."""

    def arm(prefix: str, v: float) -> dict[Any, Row]:
        """Rows of one file group at one sweep value, by seed."""
        return by_sweep(rows(d, prefix)).get(v, {})

    default, ax4, na = arm("s8b_split_def_", 0), arm("s8b_split_ax4_", 0), arm("s8b_split_ax4_", 45)
    print("S8b. New-axis detector (45°, beyond 1000 m, with 4 axes) vs the early split; seeds 36101–36420")
    for name, R in (("default", default), ("4 axes", ax4), ("new axis + 4 axes", na)):
        if R:
            rs = list(R.values())
            print(
                f"   {name:<20} J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
                f"  rule fired in {sum(bool(r.get('newAxisUpdates')) for r in rs)}/{len(rs)}  (n {len(rs)})"
            )
    prim = compare("new axis + 4 axes − default (PRIMARY)", na, default)
    compare("new axis + 4 axes − 4 axes", na, ax4)
    compare("4 axes − default", ax4, default)

    def g3(R: dict[Any, Row], key: str) -> str:
        """Mean of one field of diagnostic group 3 (the re-routed half) over the rows that have it."""
        v = [
            ((r.get("diag") or {}).get("groups") or [{}] * 4)[3].get(key)
            for r in R.values()
            if len((r.get("diag") or {}).get("groups") or []) > 3
        ]
        v = [x for x in v if x is not None]
        return f"{mean(v):.2f}" if v else "—"

    for name, R in (("default", default), ("4 axes", ax4), ("new axis + 4 axes", na)):
        print(
            f"   re-routed half, {name:<18} pilot damage {g3(R, 'dmg'):>6}  cover inbound {g3(R, 'cover'):>5}  killed by drones {g3(R, 'killedDrone'):>5}"
        )
    ok = []
    print("  Misfire checks (new axis + 4 axes − default):")
    for k, name in (("sim", "no feint, 3 simultaneous axes"), ("stag", "staggered, 5 s")):
        A, B = arm(f"s8b_{k}_ax4_", 45), arm(f"s8b_{k}_def_", 0)
        dj = compare(name, A, B)
        print(f"      rule fired in {sum(bool(r.get('newAxisUpdates')) for r in A.values())}/{len(A)}")
        ok.append(dj is not None and dj[2] < 3)
    print("  Structural check: new contact G = 0 vs 4 in the early split (expected identical):")
    C = by_sweep(rows(d, "s8b_nc_"))
    compare("G 4 − G 0", C.get(4, {}), C.get(0, {}))
    if prim:
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")
        print(
            f"  DECISION RULE: {'ADOPT in the threat-aware defaults' if prim[2] < 0 and all(ok) else 'keep off'}"
        )


def lateness(r: Row) -> float | None:
    """Screen on station minus first locust arrival (s; positive = late), or None."""
    o = r.get("ooda") or {}
    if o.get("onStation") is None or o.get("arrival") is None:
        return None
    return o["onStation"] - o["arrival"]


def s8c(d: str) -> None:
    """Dead-time compensation for a late wing: per-arm totals and lateness, each lead speed − none."""
    C = by_sweep(rows(d, "s8c_"))
    none = C.get(0, {})
    print(
        "S8c. Swarm only (32 locusts at 25 s), degraded comms, τ = 2 s, lead speed v (trigger + v·τ); seeds 37001–37400"
    )
    for v in sorted(C):
        R = C[v]
        rs = list(R.values())
        lt = [x for x in (lateness(r) for r in rs) if x is not None]
        print(
            f"   v = {v:3g} m/s (+{2 * v:3g} m)  J(10) {mean([J(r) for r in rs]):6.1f}  pilot lost {mean([lost(r) for r in rs]):5.1%}"
            + (
                f"  on station in {len(lt)}/{len(rs)}, median {np.median(lt):+.1f} s vs first arrival, late in {sum(x > 0 for x in lt)}"
                if lt
                else "  never on station"
            )
        )
    prim = None
    for v in sorted(C):
        if v:
            dj = compare(f"v = {v:g} − none" + (" (PRIMARY)" if v == 230 else ""), C[v], none)
            if v == 230:
                prim = dj
    if prim:
        print(f"  PRIMARY (pre-registered): {fmt(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}")


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"s8a": [s8a], "s8b": [s8b], "s8c": [s8c], "all": [s8a, s8b, s8c]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
