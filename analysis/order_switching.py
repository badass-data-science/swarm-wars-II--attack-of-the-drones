#!/usr/bin/env python3
"""Order-switching cost × override hold time (NumPy, SciPy).

Usage: python3 analysis/order_switching.py DIR [LAMBDA]

Reads per-trial rows DIR/g_op<o>_tau<τ>.json (the Swarm Lab's labtrials; sweep = overrideHold) and
prints, per simulated operator and re-tasking delay τ: pilot damage, drones lost, pilot lost, wins, order
changes and re-tasking events by hold time, plus paired differences (same seeds) against the no-operator wing
with the same τ, and the effect of τ at each hold. If DIR also holds lead_*_tau<τ>.json files (sweep = lead
speed, no operator), the dead-time compensation table follows.

LAMBDA (default 10) is the value of a drone in pilot damage points for the combined cost
J = damage + λ·drones lost (docs/FINDINGS.md §13). Results in FINDINGS §15.
"""

import os
import sys
from collections.abc import Callable, Iterable

import numpy as np
from labdata import BySeed, Row, read_json

from statkit import Interval, count, mean, mean_ci, sign_p, t975, total

OPS = {0: "none", 1: "panicky", 2: "random", 3: "anticipatory"}
"""Simulated operator types by their Swarm Lab code (0: no operator)."""


def ci(ds: Iterable[float]) -> Interval:
    """Return the mean of paired differences with a 95% t confidence interval: (mean, low, high).

    The critical value is t's with n − 1 degrees of freedom (SciPy; until 2026-12-18 a three-entry table,
    1.96 otherwise). A single difference gives the point itself as its interval (this study's published
    method).
    """
    return mean_ci(ds, t975, single="zero")


def cells_of(d: str, match: str, start: str | None = None, exclude: str | None = None) -> dict[float, BySeed]:
    """Return the rows of every file in d ending in match as {sweep: {seed: row}}.

    start: only names starting with it; exclude: skip names starting with it. Files are read in directory
    order (as published), so a later file's row replaces an earlier one with the same (sweep, seed).
    """
    cells: dict[float, BySeed] = {}
    for f in os.listdir(d):
        if (
            f.endswith(match)
            and (start is None or f.startswith(start))
            and not (exclude and f.startswith(exclude))
        ):
            for r in read_json(os.path.join(d, f)):
                cells.setdefault(r["sweep"], {})[r["seed"]] = r
    return cells


def load(d: str, op: int, tau: int) -> dict[float, BySeed]:
    """Return every seed batch of this (operator, τ), files <prefix>_op<o>_tau<τ>.json: {hold: {seed: row}}.

    The lead-speed files (lead_*) are a separate experiment and are skipped. Empty if there are none.
    """
    return cells_of(d, f"_op{op}_tau{tau}.json", exclude="lead")


def corr(x: Iterable[float], y: Iterable[float]) -> float:
    """Return the Pearson correlation of x and y (NaN if either is constant)."""
    xa, ya = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    return float(np.corrcoef(xa, ya)[0, 1]) if np.ptp(xa) and np.ptp(ya) else float("nan")


def costs(lam: float) -> tuple[Callable[[Row], float], Callable[[Row], bool]]:
    """Return (J, lost) for this run's λ: J(r) = pilot damage + λ · drones lost; lost(r): pilot killed."""

    def J(r: Row) -> float:
        """Return the cost of one trial with this run's λ."""
        return float(r["leaderDamage"] + lam * r["dronesLost"])

    def lost(r: Row) -> bool:
        """Return whether the pilot was killed in this trial."""
        return bool(r["outcome"] == "loss")

    return J, lost


def main(d: str, lam: float = 10.0) -> None:
    """Print the order-switching experiment: re-tasking delay τ × override hold × operator type.

    Each cell is paired with the no-operator wing on the same seeds. Prints per operator and τ the outcome of
    each hold and its ΔJ against no operator (with discordant pilot losses b/c and an exact sign test), then
    the effect of τ, the pairing efficiency (correlations of J across cells) and the trend of J with hold
    time. lam: λ in J.
    """
    # The re-tasking delays present in DIR, from the file names (…_tau<τ>.json).
    taus = sorted(
        {int(f.split("_tau")[1].split(".")[0]) for f in os.listdir(d) if "_op" in f and f.endswith(".json")}
    )
    J, lost = costs(lam)
    data = {(op, tau): load(d, op, tau) for op in OPS for tau in taus}
    n0 = len(next(iter(data[(0, taus[0])].values()))) if data.get((0, taus[0])) else 0
    print(
        f"J = pilot damage + {lam:g} × drones lost."
        f" Paired vs the no-operator wing at the same τ ({n0} seeds)."
    )
    for op in OPS:
        for tau in taus:
            c = data[(op, tau)]
            if not c:
                continue
            base = data[(0, tau)]
            print(f"\n== operator {OPS[op]}, re-tasking delay τ = {tau} s")
            print(
                "   hold   damage  lost  pilot lost  wins  overrides  order changes  re-tasks"
                "    ΔJ vs no operator [95% CI]   pilot lost b/c (p)"
            )
            for hold in sorted(c):
                rows = list(c[hold].values())
                n = len(rows)
                # Mean of each reported field over this cell's fights.
                avg = {
                    k: mean([r[k] for r in rows])
                    for k in ("leaderDamage", "dronesLost", "overrides", "orderChanges", "retasks")
                }
                line = (
                    f"   {hold:>4g}  {avg['leaderDamage']:7.1f} {avg['dronesLost']:5.2f}"
                    f"  {count(map(lost, rows)) / n:9.0%}"
                    f"  {count(r['outcome'] == 'win' for r in rows) / n:4.0%}"
                    f"  {avg['overrides']:9.1f}  {avg['orderChanges']:13.1f}  {avg['retasks']:8.1f}"
                )
                if op != 0 and base:
                    # The no-operator wing has no override to hold, so its one cell is the baseline.
                    b0 = next(iter(base.values()))
                    seeds = sorted(set(c[hold]) & set(b0))
                    m, lo, hi = ci([J(c[hold][s]) - J(b0[s]) for s in seeds])
                    bb = count(lost(c[hold][s]) and not lost(b0[s]) for s in seeds)
                    cc = count(lost(b0[s]) and not lost(c[hold][s]) for s in seeds)
                    line += f"   {m:+7.1f} [{lo:+6.1f}, {hi:+6.1f}]      {bb}/{cc} ({sign_p(bb, cc):.3f})"
                print(line)
    # Effect of the switching cost itself: τ vs τ = 0 at each hold, per operator.
    if 0 in taus:
        print("\nEffect of the re-tasking delay: ΔJ(τ) − J(τ = 0), same operator, hold and seeds")
        for op in OPS:
            for tau in taus:
                if tau == 0 or not data[(op, tau)] or not data[(op, 0)]:
                    continue
                parts = []
                for hold in sorted(data[(op, tau)]):
                    A, B = data[(op, 0)][hold], data[(op, tau)][hold]
                    seeds = sorted(set(A) & set(B))
                    m, lo, hi = ci([J(B[s]) - J(A[s]) for s in seeds])
                    parts.append(f"{hold:g}s {m:+5.1f} [{lo:+5.1f},{hi:+5.1f}]")
                print(f"   {OPS[op]:<12} τ={tau}: " + "  ".join(parts))
    # Pairing efficiency: correlation of J between paired cells (same seeds).
    if data.get((0, 0)) and data.get((0, 2)):
        A = next(iter(data[(0, 0)].values()))
        B = next(iter(data[(0, 2)].values()))
        seeds = sorted(set(A) & set(B))
        print(
            f"\nPairing: corr(J) between the no-operator wing at τ = 0 and τ = 2 over {len(seeds)} seeds"
            f" = {corr([J(A[s]) for s in seeds], [J(B[s]) for s in seeds]):+.2f}"
        )
        for op in (1, 2, 3):
            if data.get((op, 0)):
                C = data[(op, 0)]
                h = sorted(C)
                r1 = corr([J(C[h[0]][s]) for s in seeds], [J(C[h[-1]][s]) for s in seeds])
                r0 = corr([J(A[s]) for s in seeds], [J(C[20][s]) for s in seeds]) if 20 in C else float("nan")
                print(
                    f"   {OPS[op]}: corr(J) hold {h[0]:g} s vs {h[-1]:g} s = {r1:+.2f};"
                    f" vs no operator (hold 20 s) = {r0:+.2f}"
                )
    # Slope of J in hold time (per operator, τ): least squares over the per-seed values.
    print("\nTrend of J with hold time (OLS slope per 10 s of hold, seed-paired: per-seed slopes then t-CI)")
    for op in OPS:
        if op == 0:
            continue
        for tau in taus:
            c = data[(op, tau)]
            if not c:
                continue
            hs = sorted(c)
            seeds = sorted(set.intersection(*[set(c[h]) for h in hs]))
            x = np.array(hs, dtype=float) - mean(hs)  # centred hold times
            Y = np.array([[J(c[h][s]) for h in hs] for s in seeds])  # one row of J per seed
            slopes = 10 * (Y @ x) / (x @ x)  # least-squares slope of each seed's J on hold, per 10 s
            m, lo, hi = ci(slopes)
            best = min(hs, key=lambda h: total(J(r) for r in c[h].values()))
            print(
                f"   {OPS[op]:<12} τ={tau}: {m:+6.1f} [{lo:+6.1f}, {hi:+6.1f}] per 10 s;"
                f" lowest mean J at hold {best:g} s"
            )


def lead(d: str, lam: float = 10.0) -> None:
    """Print the dead-time compensation table: files lead_<batch>_tau<τ>.json (sweep = lead speed).

    No operator.

    With lead speed v (m/s) the wing screens a swarm v·τ m earlier: the swarm trigger range becomes
    1800 + v·τ m. Each lead speed is compared on the same seeds with no lead at the same τ and with τ = 0.
    """
    J, lost = costs(lam)
    base0 = next(iter(load(d, 0, 0).values()))  # no operator, τ = 0
    print(
        "\nDead-time compensation (no operator): screen a swarm lead·τ m earlier."
        " Baselines: same τ without lead, and τ = 0."
    )
    print(
        "   τ   lead m/s  trigger km   damage  lost  pilot lost  wins    ΔJ vs no lead [95% CI]"
        "   lost b/c (p)    ΔJ vs τ = 0 [95% CI]   lost b/c (p)"
    )
    for tau in (2, 5):
        cells = cells_of(d, f"_tau{tau}.json", start="lead_")
        nolead = next(iter(load(d, 0, tau).values()))
        for v in [0] + sorted(cells):
            C = nolead if v == 0 else cells[v]
            seeds = sorted(set(C) & set(nolead) & set(base0))
            rows = [C[s] for s in seeds]
            n = len(rows)
            line = (
                f"   {tau}   {v:>6g}     {(1800 + v * tau) / 1000:5.2f}"
                f"    {mean([r['leaderDamage'] for r in rows]):6.1f}"
                f" {mean([r['dronesLost'] for r in rows]):5.2f}"
                f"  {count(map(lost, rows)) / n:9.0%}"
                f"  {count(r['outcome'] == 'win' for r in rows) / n:4.0%}"
            )
            if not v:
                line += "   " + "—".center(40)  # no lead: nothing to compare with itself
            for ref in ((nolead,) if v else ()) + (base0,):
                m, lo, hi = ci([J(C[s]) - J(ref[s]) for s in seeds])
                b = count(lost(C[s]) and not lost(ref[s]) for s in seeds)
                c = count(lost(ref[s]) and not lost(C[s]) for s in seeds)
                line += f"   {m:+6.1f} [{lo:+6.1f}, {hi:+6.1f}]   {b:>2}/{c:<2} ({sign_p(b, c):.3f})"
            print(line)


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
    if any(f.startswith("lead_") for f in os.listdir(sys.argv[1])):
        lead(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
