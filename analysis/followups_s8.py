#!/usr/bin/env python3
"""Eighth batch: why the per-wave hold hurts, a new-axis detector for the early split, dead-time compensation.

Usage: python3 analysis/followups_s8.py {s8a|s8b|s8c|all} DIR

  s8a   the game's waves traced: no hold vs mode-2 holds of 2, 4, 6 s
  s8b   new axis (45°, 4 axes) vs the early split; misfire checks
  s8c   dead-time compensation (lead speed v) for a late wing, τ = 2 s
  all   all three

DIR is .smoke/s8. Pre-registered in docs/PREREGISTRATION.md (eighth batch, 2026-11-30); results in FINDINGS
§36. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. NumPy and
SciPy (statkit.py).

Game rows in s8a carry `samples`, one per second of the run (written by `gameOpening` with trace=1 in the
browser's tests/devtests.js): [cumulative pilot damage, nearest raider (m), drones' mean distance from the
pilot (m; None with no drone alive), raiders alive, wave, cumulative drone hold-fire ticks]. This script reads
columns 0, 2 and 5.
"""

import sys
from collections import defaultdict

import labdata
import numpy as np
from labdata import BySeed, J, Row, by_sweep, fmt_ci, lateness, lost, rows

from statkit import Interval, count, mean, mean_ci


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation interval: (mean, low, high).

    The interval is NaN for fewer than two values (the published method of this batch).
    """
    return mean_ci(x)


def compare(label: str, A: BySeed, B: BySeed) -> Interval | None:
    """Print the paired comparison A − B (labdata.compare, this batch's label width); return ΔJ."""
    return labdata.compare(label, A, B, width=40, identical=True)


def dmg_at(r: Row, t: float) -> float:
    """Return the cumulative pilot damage at time t (s): second ⌊t⌋'s sample, or the run's total after it."""
    S = r["samples"]
    k = int(t)
    return float(S[k][0] if k < len(S) else r["leaderDamage"])


def col_at(r: Row, t: float, col: int) -> float:
    """Return one sample column at second ⌊t⌋, holding the last sample if the run ended earlier."""
    S = r["samples"]
    return float(S[min(int(t), len(S) - 1)][col])


def window(r: Row, t0: float, t1: float, col: int) -> list[float]:
    """Return one sample column over the whole seconds in [t0, t1), skipping missing (None) values."""
    S = r["samples"]
    return [
        S[k][col]
        for k in range(max(0, int(np.ceil(t0))), min(len(S), int(np.ceil(t1))))
        if S[k][col] is not None
    ]


def s8a(d: str) -> None:
    """Print study S8a, the game's waves traced: totals, raider closure in holds, kill ranges, damage timing.

    Rows carry the hold h (0 = none, else a mode-2 hold in s), the raider kills ({t, r, by}: time, range from
    the pilot in m, killer), the hold episodes (holdLog: {t0, t1, r0, r1, wave}: start and end times, nearest
    raider at start and end in m, wave number) and the per-second samples. P1–P4 are the pre-registered
    predictions of FINDINGS §36.
    """
    A: dict[float, BySeed] = defaultdict(dict)  # hold → {seed: row}
    for r in rows(d, "s8a_game_"):
        A[r["h"]][r["seed"]] = r
    none = A.get(0, {})
    print(
        "S8a. The game's own waves traced (normal, 8 drones, AI pilot, to wave 3 cleared or 300 s); "
        "seeds 34001–34400"
    )
    for h in sorted(A):
        rs = list(A[h].values())
        drone_kills = [k for r in rs for k in r["kills"] if k["by"] == "drone"]
        all_kills = [k for r in rs for k in r["kills"]]
        kill_range = np.median([k["r"] for k in drone_kills]) if drone_kills else float("nan")
        print(
            f"   hold {h:g} s{' (mode 2)' if h else '         '}  J(10) {mean([J(r) for r in rs]):6.1f}"
            f"  pilot lost {mean([lost(r) for r in rs]):5.1%}"
            f"  cleared {mean([r['outcome'] == 'cleared' for r in rs]):5.1%}"
            f"  holds/run {mean([r['holds'] for r in rs]):.2f}"
            f"  raider kills/run {len(all_kills) / len(rs):.2f}"
            f" (drones {len(drone_kills) / max(1, len(all_kills)):.0%})"
            f"  drone-kill range median {kill_range:.0f} m  (n {len(rs)})"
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
                f"   hold {h:g} s: {len(ep)} episodes; nearest raider {mean([e['r0'] for e in ep]):.0f} m"
                f" → {mean([e['r1'] for e in ep]):.0f} m"
                f" (closes {mean([e['r0'] - e['r1'] for e in ep]):.0f} m);"
                f" first-wave episodes {count(e['wave'] == 1 for e in ep)}"
            )
    print("  P2/P3 the first hold, paired with no hold on the same seed (identical up to the hold's start):")
    for h in sorted(A):
        if not h:
            continue
        # Differences (held − not held) on the same seed, split into time windows around the first hold
        # [t0, t1]: before it, during it, the 30 s after it, and the rest of the run.
        pre: list[float] = []
        during: list[float] = []
        after30: list[float] = []
        rest: list[float] = []
        dist_h: list[float] = []  # drones' distance from the pilot during the hold, held run
        dist_n: list[float] = []  # the same seconds of the run without a hold
        hf_h: list[float] = []  # drone hold-fire ticks from the hold's start to 30 s after it ends, held run
        hf_n: list[float] = []
        first_kill_h: list[float] = []  # first raider kill after the hold's start (s), held run
        first_kill_n: list[float] = []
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
            f"   hold {h:g} s (n {len(pre)}): Δdamage before the hold {fmt_ci(ci(pre))};"
            f" during {fmt_ci(ci(during))}; next 30 s {fmt_ci(ci(after30))}; later {fmt_ci(ci(rest))}"
        )
        print(
            f"      drones' mean distance from the pilot during the hold {mean(dist_h):.0f} m"
            f" vs {mean(dist_n):.0f} m without;"
            f" drone hold-fire ticks from hold start to 30 s after {mean(hf_h):.0f} vs {mean(hf_n):.0f};"
            f" first raider kill {np.median(first_kill_h):.1f} s vs {np.median(first_kill_n):.1f} s"
            " after the hold starts (median)"
        )
    print("  P2 range from the pilot at which drones kill raiders (all kills after the first hold's start):")
    for h in sorted(A):
        rr = []
        for s, r in A[h].items():
            # Every arm uses the start of the longest hold's first episode on the same seed, so all arms
            # count kills over the same time span.
            ref = A[max(A)].get(s)
            t0 = ref["holdLog"][0]["t0"] if ref and ref["holdLog"] else 0
            rr += [k["r"] for k in r["kills"] if k["by"] == "drone" and k["t"] >= t0]
        if rr:
            near = count(x < 500 for x in rr) / len(rr)
            print(f"   hold {h:g} s: median {np.median(rr):.0f} m, inside 500 m {near:.0%} (n {len(rr)})")


def group3(R: BySeed, key: str) -> str:
    """Return the mean of one field of locust group 3 (the half that re-routed) over the rows that have it.

    Formatted to 2 decimals; "—" if no row has a group 3 with that field.
    """
    v = [
        ((r.get("diag") or {}).get("groups") or [{}] * 4)[3].get(key)
        for r in R.values()
        if len((r.get("diag") or {}).get("groups") or []) > 3
    ]
    v = [x for x in v if x is not None]
    return f"{mean(v):.2f}" if v else "—"


def s8b(d: str) -> None:
    """Print study S8b: the new-axis detector against the early split, misfire checks and a structural check.

    The detector (sweep 45: a new contact 45° off every axis, beyond 1000 m) runs with 4 screen axes. Primary:
    new axis + 4 axes − default. It is adopted only if the primary is confirmed and neither misfire check (a
    scenario where it should not fire) costs more than +3. The structural check expects new contact G = 4 to
    change nothing in the early split.
    """

    def arm(prefix: str, v: float) -> BySeed:
        """Return the rows of one file group at one sweep value, by seed."""
        return by_sweep(rows(d, prefix)).get(v, {})

    default, ax4, na = arm("s8b_split_def_", 0), arm("s8b_split_ax4_", 0), arm("s8b_split_ax4_", 45)
    print("S8b. New-axis detector (45°, beyond 1000 m, with 4 axes) vs the early split; seeds 36101–36420")
    for name, R in (("default", default), ("4 axes", ax4), ("new axis + 4 axes", na)):
        if R:
            rs = list(R.values())
            print(
                f"   {name:<20} J(10) {mean([J(r) for r in rs]):6.1f}"
                f"  pilot lost {mean([lost(r) for r in rs]):5.1%}"
                f"  rule fired in {count(bool(r.get('newAxisUpdates')) for r in rs)}/{len(rs)}  (n {len(rs)})"
            )
    prim = compare("new axis + 4 axes − default (PRIMARY)", na, default)
    compare("new axis + 4 axes − 4 axes", na, ax4)
    compare("4 axes − default", ax4, default)
    for name, R in (("default", default), ("4 axes", ax4), ("new axis + 4 axes", na)):
        print(
            f"   re-routed half, {name:<18} pilot damage {group3(R, 'dmg'):>6}"
            f"  cover inbound {group3(R, 'cover'):>5}  killed by drones {group3(R, 'killedDrone'):>5}"
        )
    ok = []  # one entry per misfire check: ΔJ upper bound below +3
    print("  Misfire checks (new axis + 4 axes − default):")
    for k, name in (("sim", "no feint, 3 simultaneous axes"), ("stag", "staggered, 5 s")):
        A, B = arm(f"s8b_{k}_ax4_", 45), arm(f"s8b_{k}_def_", 0)
        dj = compare(name, A, B)
        print(f"      rule fired in {count(bool(r.get('newAxisUpdates')) for r in A.values())}/{len(A)}")
        ok.append(dj is not None and dj[2] < 3)
    print("  Structural check: new contact G = 0 vs 4 in the early split (expected identical):")
    C = by_sweep(rows(d, "s8b_nc_"))
    compare("G 4 − G 0", C.get(4, {}), C.get(0, {}))
    if prim:
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )
        adopt = prim[2] < 0 and all(ok)
        print(f"  DECISION RULE: {'ADOPT in the threat-aware defaults' if adopt else 'keep off'}")


def s8c(d: str) -> None:
    """Print study S8c, dead-time compensation for a late wing: each lead speed's totals and lateness.

    The screen trigger distance is increased by v·τ (sweep = lead speed v in m/s, τ = 2 s), so the order goes
    out earlier by the radio dead time. Primary (pre-registered): v = 230 m/s − none.
    """
    C = by_sweep(rows(d, "s8c_"))
    none = C.get(0, {})
    print(
        "S8c. Swarm only (32 locusts at 25 s), degraded comms, τ = 2 s, lead speed v (trigger + v·τ); "
        "seeds 37001–37400"
    )
    for v in sorted(C):
        R = C[v]
        rs = list(R.values())
        lt = [x for x in (lateness(r) for r in rs) if x is not None]
        timing = (
            f"  on station in {len(lt)}/{len(rs)}, median {np.median(lt):+.1f} s vs first arrival,"
            f" late in {count(x > 0 for x in lt)}"
            if lt
            else "  never on station"
        )
        print(
            f"   v = {v:3g} m/s (+{2 * v:3g} m)  J(10) {mean([J(r) for r in rs]):6.1f}"
            f"  pilot lost {mean([lost(r) for r in rs]):5.1%}" + timing
        )
    prim = None
    for v in sorted(C):
        if v:
            dj = compare(f"v = {v:g} − none" + (" (PRIMARY)" if v == 230 else ""), C[v], none)
            if v == 230:
                prim = dj
    if prim:
        print(
            f"  PRIMARY (pre-registered): {fmt_ci(prim)} → {'confirmed' if prim[2] < 0 else 'not confirmed'}"
        )


if __name__ == "__main__":
    args = sys.argv[1:]
    cmds = {"s8a": [s8a], "s8b": [s8b], "s8c": [s8c], "all": [s8a, s8b, s8c]}
    if len(args) == 2 and args[0] in cmds:
        for fn in cmds[args[0]]:
            fn(args[1])
            print()
    else:
        print(__doc__)
