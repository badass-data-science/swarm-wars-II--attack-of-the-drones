#!/usr/bin/env python3
"""Swarm-size scaling with flak (NumPy, SciPy).

Usage: python3 analysis/swarm_scaling.py DIR

DIR holds b_d<drones>_b<base>.json (Swarm Lab, autoScreen, 2 raiders, one attack axis,
flak on; sweep = locusts 8–48; seeds 6001–6080). Rows carry the wing's mean order
parameters (polarization, milling, dispersion, nearest-neighbour distance; 1 Hz samples
of the surviving drones).

Reports, per (drones, locusts): win / pilot-lost rates, pilot damage, drones lost, time,
wing polarization; marginal effect of +4 drones (paired by seed); where the win rate
crosses 50% and how steeply; whether outcomes depend only on the drone:locust ratio
(diagonal cells); and the wing size that minimises J(λ) = damage + λ·drones lost.
"""

import math
import sys
from collections import defaultdict
from collections.abc import Callable

import numpy as np
from labdata import BySeed, Row, rows
from scipy import stats

from statkit import Interval, mean, mean_ci

Grid = dict[tuple[int, int], BySeed]
"""The scaling grid: {(drones, locusts): {seed: row}}."""


def load(d: str) -> Grid:
    """Return the scaling-grid rows (DIR/b_d*.json) as {(drones, locusts): {seed: row}}."""
    c: Grid = defaultdict(dict)
    for r in rows(d, "b_d"):
        c[(r["drones"], r["sweep"])][r["seed"]] = r
    return c


def ci(x: list[float]) -> Interval:
    """Return the mean with a 95% normal-approximation confidence interval (±1.96 SE): (mean, low, high).

    A single value gives the point itself as its interval (this study's published method).
    """
    return mean_ci(x, single="zero")


def win(r: Row) -> float:
    """Return 1.0 if the fight was won (all raiders and locusts destroyed), else 0.0 (mean: win rate)."""
    return 1.0 if r["outcome"] == "win" else 0.0


def lost(r: Row) -> float:
    """Return 1.0 if the pilot was killed, else 0.0: its mean is the pilot-loss rate."""
    return 1.0 if r["outcome"] == "loss" else 0.0


def table(
    c: Grid, D: list[int], L: list[int], name: str, f: Callable[[Row], float], fmt: Callable[[float], str]
) -> None:
    """Print a drones × locusts table titled `name`: the cell mean of f(row), formatted with fmt.

    D and L are the drone counts (rows) and swarm sizes (columns); '—' marks a cell without data.
    """
    print(f"\n{name}")
    print("   drones \\ locusts" + "".join(f"{nl:>9}" for nl in L))
    for dr in D:
        print(
            f"   {dr:>16} "
            + "".join(
                f"{fmt(mean([f(r) for r in c[(dr, nl)].values()])) if c.get((dr, nl)) else '—':>9}"
                for nl in L
            )
        )


def outcome_tables(c: Grid, D: list[int], L: list[int]) -> None:
    """Print the outcome tables: win rate, pilot lost, pilot damage, drones lost, share lost, kills, time."""
    table(c, D, L, "Win rate (all raiders and locusts destroyed within 180 s)", win, lambda v: f"{v:.0%}")
    table(c, D, L, "Pilot lost", lost, lambda v: f"{v:.0%}")
    table(c, D, L, "Pilot damage (of 200)", lambda r: r["leaderDamage"], lambda v: f"{v:.0f}")
    table(c, D, L, "Drones lost", lambda r: r["dronesLost"], lambda v: f"{v:.1f}")
    table(
        c,
        D,
        L,
        "Share of the wing lost",
        lambda r: r["dronesLost"] / max(1, r["drones"]),
        lambda v: f"{v:.0%}",
    )
    table(
        c, D, L, "Kills by the drones (locusts + raiders)", lambda r: r["killsByDrones"], lambda v: f"{v:.1f}"
    )
    table(c, D, L, "Engagement time (s)", lambda r: r["time"], lambda v: f"{v:.0f}")


def order_parameters(c: Grid, D: list[int], L: list[int]) -> None:
    """Print the wing's mean polarization and dispersion per cell (wings of 2+, rows with wing data)."""

    def has_w(r: Row) -> bool:
        """Return whether the row carries the wing's order parameters."""
        return r.get("wing") is not None

    print("\nWing polarization (mean over the engagement; 1 = all drones flying the same way)")
    print("   drones \\ locusts" + "".join(f"{nl:>9}" for nl in L))
    for dr in D:
        if dr < 2:
            continue
        print(
            f"   {dr:>16} "
            + "".join(
                f"{mean([r['wing']['polarization'] for r in c[(dr, nl)].values() if has_w(r)]):>9.2f}"
                if any(has_w(r) for r in c[(dr, nl)].values())
                else f"{'—':>9}"
                for nl in L
            )
        )
    print("\nWing dispersion (RMS distance from the wing centroid, m)")
    for dr in D:
        if dr < 2:
            continue
        print(
            f"   {dr:>16} "
            + "".join(
                f"{mean([r['wing']['dispersion'] for r in c[(dr, nl)].values() if has_w(r)]):>9.0f}"
                if any(has_w(r) for r in c[(dr, nl)].values())
                else f"{'—':>9}"
                for nl in L
            )
        )


def marginal(c: Grid, D: list[int], L: list[int]) -> None:
    """Print the marginal effect of the next wing size (4 more drones), paired by seed.

    The same seed fixes the raiders, swarm and pilot streams, so the difference isolates the extra drones.
    Per step and swarm size: Δpilot damage with a 95% interval and Δwin rate.
    """
    print("\nMarginal effect of 4 more drones, paired by seed: Δpilot damage [95% CI] / Δwin rate")
    print("   step \\ locusts " + "".join(f"{nl:>22}" for nl in L))
    for a, b in zip(D, D[1:]):
        row = []
        for nl in L:
            ss = sorted(set(c.get((a, nl), {})) & set(c.get((b, nl), {})))
            if len(ss) < 2:
                row.append(f"{'—':>22}")
                continue
            dd = ci([c[(b, nl)][s]["leaderDamage"] - c[(a, nl)][s]["leaderDamage"] for s in ss])
            dw = mean([win(c[(b, nl)][s]) - win(c[(a, nl)][s]) for s in ss])
            row.append(f"{dd[0]:+6.0f} [{dd[1]:+4.0f},{dd[2]:+4.0f}] {dw:+4.0%}")
        print(f"   {a:>2}→{b:<2}          " + "".join(f"{x:>22}" for x in row))


def diminishing_returns(c: Grid, D: list[int], L: list[int]) -> None:
    """Print, per swarm size, the fit D(N) = D∞ + (D0 − D∞)·exp(−N/N0) of mean pilot damage on wing size N.

    N0 is found by a grid search over 0.5–60 drones in steps of 0.25; for each N0 the model is linear in
    e = exp(−N/N0), so (D∞, A = D0 − D∞) come from least squares, all N0 at once. The first N0 with the
    smallest residual sum of squares is kept. Half the avoidable damage is gone by N0·ln 2 drones.
    """
    print("\nDiminishing returns: pilot damage vs wing size, fitted D(N) = D∞ + (D0 − D∞)·exp(−N/N0)")
    for nl in L:
        wings = [dr for dr in D if c.get((dr, nl))]
        xs = np.array(wings, dtype=float)
        ys = np.array([mean([r["leaderDamage"] for r in c[(dr, nl)].values()]) for dr in wings])
        # For each N0 on the grid, D(N) is linear in e = exp(−N/N0): least squares for (D∞, A), all N0 at once
        # (A_ and B_ hold A and D∞ for every N0).
        grid = np.arange(2, 241) / 4
        E = np.exp(-xs[None, :] / grid[:, None])  # (N0, wing size)
        e0 = E - E.mean(axis=1, keepdims=True)
        see = (e0**2).sum(axis=1)
        ok = see != 0  # a constant e (one wing size) has no slope
        A_ = np.where(ok, (e0 * (ys - ys.mean())).sum(axis=1) / np.where(ok, see, 1), 0.0)
        B_ = ys.mean() - A_ * E.mean(axis=1)
        sse = np.where(ok, ((ys[None, :] - B_[:, None] - A_[:, None] * E) ** 2).sum(axis=1), np.inf)
        i = int(np.argmin(sse))  # the first N0 with the smallest residual, as the grid search took
        N0, Dinf, A = float(grid[i]), float(B_[i]), float(A_[i])
        print(
            f"   {nl:>2} locusts: D0 = {Dinf + A:5.1f}, D∞ = {Dinf:5.1f}, N0 = {N0:5.2f} drones"
            f" (half the avoidable damage gone by {N0 * math.log(2):.1f} drones)"
        )


def thresholds(c: Grid, D: list[int], L: list[int]) -> None:
    """Print where the win rate crosses 50% per swarm size, the steepest step, and the threshold's power law.

    The threshold is interpolated linearly between the first pair of adjacent wing sizes whose win rate
    crosses 50% from below. The exponent b of N50 ∝ M^b is the least-squares slope of log N50 on log M (at
    least three swarm sizes with a threshold).
    """
    print(
        "\nWin-rate threshold per swarm size: wing size at 50% (linear interpolation) and the steepest step"
    )
    thr: dict[int, float | None] = {}
    for nl in L:
        xs = [dr for dr in D if c.get((dr, nl))]
        ws = [mean([win(r) for r in c[(dr, nl)].values()]) for dr in xs]
        t = None
        for (x0, w0), (x1, w1) in zip(zip(xs, ws), zip(xs[1:], ws[1:])):
            if w0 < 0.5 <= w1:
                t = x0 + (0.5 - w0) * (x1 - x0) / (w1 - w0)
                break
        # (win-rate gain, from, to) for each adjacent pair; max() takes the largest gain (ties: smaller wing).
        steps = [(w1 - w0, x0, x1) for (x0, w0), (x1, w1) in zip(zip(xs, ws), zip(xs[1:], ws[1:]))]
        j = max(steps)
        thr[nl] = t
        reached = f"{t:.1f} drones" if t is not None else "never reached"
        print(
            f"   {nl:>2} locusts: 50% win at {reached};  steepest step {j[1]}→{j[2]} drones, +{j[0]:.0%};"
            f"  max win rate {max(ws):.0%}"
        )
    ts = [(nl, t) for nl, t in thr.items() if t is not None]
    if len(ts) >= 3:
        b = stats.linregress(np.log([nl for nl, _ in ts]), np.log([t for _, t in ts])).slope
        print(
            f"   threshold scaling: N_drones(50%) ∝ N_locusts^{b:.2f}"
            " (1 = a fixed drone:locust ratio; < 1 = drones scale better than linearly)"
        )


def ratio_collapse(c: Grid) -> None:
    """Print cells with the same drone:locust ratio at different scales (ratios with at least three cells).

    If only the ratio mattered, win rate, pilot damage and the share of the wing lost would be equal along
    each line.
    """
    print("\nSame drone:locust ratio, different scale (does only the ratio matter?)")
    by_ratio: dict[float, list[tuple[int, int]]] = defaultdict(list)  # ratio (3 decimals) → cells
    for dr, nl in c:
        if dr:
            by_ratio[round(dr / nl, 3)].append((dr, nl))
    for r, ks in sorted(by_ratio.items()):
        if len(ks) < 3:
            continue
        ks.sort()
        parts = []
        for dr, nl in ks:
            rs = list(c[(dr, nl)].values())
            parts.append(
                f"{dr}:{nl} win {mean([win(x) for x in rs]):.0%}"
                f" dmg {mean([x['leaderDamage'] for x in rs]):.0f}"
                f" lost {mean([x['dronesLost'] / dr for x in rs]):.0%}"
            )
        print(f"   ratio {r:<5} " + "   ".join(parts))


def loss_law(c: Grid) -> None:
    """Print the power law of drones lost in swarm size M and wing size N, fitted on log cell means.

    log L = log a + p·log M + q·log N by ordinary least squares over cells with wings ≥ 12 and swarms ≥ 16
    (and some drones lost); the ± are 1.96 standard errors from s²·(XᵀX)⁻¹. Lanchester's square law with
    small losses predicts p = 2, q = −1; the linear law, q = 0.
    """
    X: list[tuple[float, float, float]] = []  # design rows (1, log locusts, log drones)
    Y: list[float] = []  # log mean drones lost
    for (dr, nl), rs in c.items():
        L_ = mean([r["dronesLost"] for r in rs.values()])
        if dr >= 12 and nl >= 16 and L_ > 0:
            X.append((1.0, math.log(nl), math.log(dr)))
            Y.append(math.log(L_))
    if len(X) > 4:
        Xa, Ya = np.array(X), np.array(Y)
        inv = np.linalg.inv(Xa.T @ Xa)  # (XᵀX)⁻¹: coefficients and their covariance (× s²)
        b = inv @ (Xa.T @ Ya)
        s2 = float(((Ya - Xa @ b) ** 2).sum()) / (len(Xa) - 3)
        print(
            f"\nLoss law (wings ≥ 12, swarms ≥ 16, {len(Xa)} cells): drones lost ≈ {math.exp(b[0]):.3f}"
            f" · locusts^{b[1]:.2f} (±{1.96 * math.sqrt(s2 * inv[1][1]):.2f})"
            f" · drones^{b[2]:.2f} (±{1.96 * math.sqrt(s2 * inv[2][2]):.2f})"
            "   [Lanchester square law, small losses: locusts² · drones⁻¹;"
            " linear law: independent of the wing size]"
        )


def best_wing(c: Grid, D: list[int], L: list[int]) -> None:
    """Print, per λ and swarm size, the wing size with the lowest mean J(λ) (ties: the smaller wing)."""
    print(
        "\nWing size minimising J(λ) = pilot damage + λ·drones lost (bringing drones costs only those lost)"
    )
    for lam in (0, 5, 10, 20, 40):
        row = []
        for nl in L:
            js = {
                dr: mean([r["leaderDamage"] + lam * r["dronesLost"] for r in c[(dr, nl)].values()])
                for dr in D
                if c.get((dr, nl))
            }
            k = min(js, key=lambda dr: js[dr])
            row.append(f"{k:>3} ({js[k]:5.1f})")
        print(f"   λ = {lam:>2}: " + "  ".join(f"{nl} loc → {x}" for nl, x in zip(L, row)))


def main(d: str) -> None:
    """Print the swarm-size scaling report.

    Outcomes over the drones × locusts grid, the wing order parameters, the marginal value of 4 more drones,
    diminishing returns, the win-rate threshold per swarm size and its power law, same-ratio comparisons,
    the drones-lost law and the best wing size per value of a drone.
    """
    c = load(d)
    D = sorted({k[0] for k in c})
    L = sorted({k[1] for k in c})
    n = {k: len(v) for k, v in c.items()}
    print(
        f"Swarm-size scaling: drones {D} × locusts {L}; seeds per cell {min(n.values())}–{max(n.values())}."
        " 2 raiders, one attack axis, flak on, auto-screen."
    )
    outcome_tables(c, D, L)
    order_parameters(c, D, L)
    marginal(c, D, L)
    diminishing_returns(c, D, L)
    thresholds(c, D, L)
    ratio_collapse(c)
    loss_law(c)
    best_wing(c, D, L)


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) > 1 else print(__doc__)
