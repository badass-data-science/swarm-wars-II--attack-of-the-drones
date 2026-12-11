#!/usr/bin/env python3
"""Timing-aware split rule (NumPy, SciPy).

  python3 analysis/split_timing.py decompose DIR      A1: which threat-aware filter saves drones
  python3 analysis/split_timing.py grid DIR           A2: timing grid → rule H(λ), W(λ) chosen on training
  seeds
  python3 analysis/split_timing.py test DIR           A3: chosen timing rules vs the λ selector, fresh seeds
  python3 analysis/split_timing.py choices DIR        the chosen (λ, H, W), one per line
  python3 analysis/split_timing.py breaks DIR [DIR3]  break-even λ: threat-aware → 2 s window → single screen

DIR holds a1_<scen>_b<base>.json (splitFilter 0–7: +1 size ≥ 4 locusts and 20%,
+2 horizon due within 15 s, +4 overlap within 6 s of the first; 0 = urgency split,
7 = threat-aware), a1s_<scen>_b<base>.json (single screen), a2_<scen>_w<W>_b<base>.json
(size off; sweep = horizon H, W = overlap; 1000 = no limit), seeds 4001–4080, and the
test files t_<scen>_*.json, seeds 5001–5080. Scenarios: the seven of FINDINGS §12.
J(λ) = pilot damage + λ·drones lost.
"""

import json
import os
import sys
from collections import defaultdict
from collections.abc import Callable

import numpy as np

from statkit import mean, mean_ci, sign_p


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


SCEN = ["A8", "A12", "A18", "E", "B", "C", "D"]
SCEN_LABEL = {
    "A8": "3 groups, 8 drones",
    "A12": "3 groups, 12 drones",
    "A18": "3 groups, 18 drones",
    "E": "uneven 50/25/25",
    "B": "staggered 10 s",
    "C": "main group 70% + 2 small",
    "D": "2 groups",
}
LAMS = (0, 2.5, 5, 7.5, 10, 15, 20, 30, 40)
INF = 1000


def load(d, prefix):
    """{sweep: {seed: row}} from every non-empty file starting with prefix."""
    c = defaultdict(dict)
    for f in sorted(os.listdir(d)):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            for r in read_json(os.path.join(d, f)):
                c[r["sweep"]][r["seed"]] = r
    return c


def ci(x):
    """Mean with a 95% normal-approximation confidence interval (±1.96 SE): returns (mean, low, high)."""
    return mean_ci(x, single="zero")


def fmt(t, p=1):
    """Format a (mean, low, high) triple as '+m [+lo, +hi]' with p decimals."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def J(r, lam):
    """Engagement cost J(λ) = pilot damage + λ · drones lost (damage in shield + hull points)."""
    return r["leaderDamage"] + lam * r["dronesLost"]


def lost(r):
    """1 if the pilot was killed in this engagement, else 0."""
    return 1.0 if r["outcome"] == "loss" else 0.0


def decompose(d):
    """A1: which of the threat-aware rule's filters (size, horizon, overlap) saves drones.

    Prints the 2×2×2 factorial means and the main effects and interactions on paired seeds.
    """
    data = {s: load(d, f"a1_{s}_") for s in SCEN}
    single = {s: load(d, f"a1s_{s}_").get(0, {}) for s in SCEN}
    data = {s: c for s, c in data.items() if all(len(c.get(m, {})) for m in range(8))}
    print(
        f"A1. Filter decomposition: {len(data)} scenarios, seeds per scenario: "
        + ", ".join(f"{s} {len(data[s][0])}" for s in data)
    )
    print(
        "\nPilot damage / drones lost / pilot lost, by scenario (mask: 0 urgency split, 1 size, 2 horizon, 4 overlap, 6 timing = horizon + overlap, 7 threat-aware)"
    )
    masks = (0, 1, 2, 4, 6, 7)
    print(
        f"   {'scenario':<26}"
        + "".join(f"{('single' if m is None else str(m)):>20}" for m in (None,) + masks)
    )
    for s, c in data.items():
        cells = [single[s]] + [c[m] for m in masks]
        print(
            f"   {SCEN_LABEL[s]:<26}"
            + "".join(
                f"{mean([r['leaderDamage'] for r in x.values()]):>9.1f} / {mean([r['dronesLost'] for r in x.values()]):3.1f} /{mean([lost(r) for r in x.values()]):4.0%}"
                if x
                else f"{'—':>20}"
                for x in cells
            )
        )

    def pooled(m):
        return [r for s, c in data.items() for r in c[m].values()]

    print(
        f"   {'pooled':<26}"
        + "".join(
            f"{mean([r['leaderDamage'] for r in x]):>9.1f} / {mean([r['dronesLost'] for r in x]):3.1f} /{mean([lost(r) for r in x]):4.0%}"
            for x in [[r for s in data for r in single[s].values()]] + [pooled(m) for m in masks]
        )
    )

    # Main effects in the 2×2×2 factorial, paired by (scenario, seed).
    units = [
        (s, seed) for s, c in data.items() for seed in sorted(c[0]) if all(seed in c[m] for m in range(8))
    ]
    print(
        f"\nMain effect of each filter (mean over the other two filters; paired by scenario × seed, n = {len(units)}). Δ = filter on − off"
    )

    def effect(f, on, off):
        """Per unit (scenario, seed): the mean over the filter-on/off cell pairs (a, b) of f(row a) − f(row b)."""
        return [
            mean([f(data[s][a][seed]) - f(data[s][b][seed]) for a, b in zip(on, off)]) for s, seed in units
        ]

    for bit, name in (
        (1, "size (≥ 4 locusts and 20%)"),
        (2, "horizon (due within 15 s)"),
        (4, "overlap (within 6 s of first)"),
    ):
        on = [m for m in range(8) if m & bit]
        off = [m ^ bit for m in on]
        dD = ci(effect(lambda r: r["leaderDamage"], on, off))
        dL = ci(effect(lambda r: r["dronesLost"], on, off))
        dP = ci(effect(lost, on, off))
        be = -dD[0] / dL[0] if dL[0] < 0 else float("nan")
        print(
            f"   {name:<32} Δdamage {fmt(dD)}   Δdrones lost {fmt(dL, 2)}   Δpilot lost {dP[0]:+.1%} [{dP[1]:+.1%}, {dP[2]:+.1%}]   break-even λ {be:5.1f}"
        )
        for s in data:
            us = [u for u in units if u[0] == s]
            e1 = ci(
                [
                    mean(
                        [
                            data[s][a][seed]["leaderDamage"] - data[s][b][seed]["leaderDamage"]
                            for a, b in zip(on, off)
                        ]
                    )
                    for _, seed in us
                ]
            )
            e2 = ci(
                [
                    mean(
                        [
                            data[s][a][seed]["dronesLost"] - data[s][b][seed]["dronesLost"]
                            for a, b in zip(on, off)
                        ]
                    )
                    for _, seed in us
                ]
            )
            print(f"      {SCEN_LABEL[s]:<26} Δdamage {fmt(e1)}   Δdrones lost {fmt(e2, 2)}")
    # Interactions (drones lost)
    print("\nTwo-way interactions (drones lost; contrast of contrasts, mean over the third filter):")
    for b1, b2, name in ((1, 2, "size × horizon"), (1, 4, "size × overlap"), (2, 4, "horizon × overlap")):
        other = 7 ^ b1 ^ b2
        x = [
            mean(
                [
                    (data[s][m | b1 | b2][seed]["dronesLost"] - data[s][m | b2][seed]["dronesLost"])
                    - (data[s][m | b1][seed]["dronesLost"] - data[s][m][seed]["dronesLost"])
                    for m in (0, other)
                ]
            )
            for s, seed in units
        ]
        y = [
            mean(
                [
                    (data[s][m | b1 | b2][seed]["leaderDamage"] - data[s][m | b2][seed]["leaderDamage"])
                    - (data[s][m | b1][seed]["leaderDamage"] - data[s][m][seed]["leaderDamage"])
                    for m in (0, other)
                ]
            )
            for s, seed in units
        ]
        print(f"   {name:<20} drones lost {fmt(ci(x), 2)}   damage {fmt(ci(y))}")
    # Head-to-head: timing filters only (6) vs threat-aware (7) vs urgency (0)
    print("\nPaired comparisons, pooled (Δ = first − second):")
    for a, b, name in (
        (7, 0, "threat-aware − urgency split"),
        (6, 0, "timing filters only − urgency split"),
        (1, 0, "size filter only − urgency split"),
        (7, 6, "threat-aware − timing only"),
        (7, 1, "threat-aware − size only"),
    ):
        dD = ci([data[s][a][seed]["leaderDamage"] - data[s][b][seed]["leaderDamage"] for s, seed in units])
        dL = ci([data[s][a][seed]["dronesLost"] - data[s][b][seed]["dronesLost"] for s, seed in units])
        sa = sum(bool(lost(data[s][b][seed])) and not lost(data[s][a][seed]) for s, seed in units)
        sb = sum(bool(lost(data[s][a][seed])) and not lost(data[s][b][seed]) for s, seed in units)
        print(
            f"   {name:<38} Δdamage {fmt(dD)}   Δdrones lost {fmt(dL, 2)}   pilot saved/lost {sa}/{sb} (p = {sign_p(sa, sb):.3f})   J(10) {fmt(ci([J(data[s][a][seed], 10) - J(data[s][b][seed], 10) for s, seed in units]))}"
        )


def grid_cells(d):
    """{(H, W): {scen: {seed: row}}}"""
    g = defaultdict(dict)
    for s in SCEN:
        for w in (2, 4, 6, 12, INF):
            c = load(d, f"a2_{s}_w{w}_")
            for h, rows in c.items():
                g[(h, w)][s] = rows
    return {k: v for k, v in g.items() if len(v) == len(SCEN)}


def lab(v):
    """Label for a horizon or window value: '∞' at or above INF, else the number."""
    return "∞" if v >= INF else f"{v:g}"


def grid(d, quiet=False):
    """A2: the timing grid (horizon H × overlap W, size filter off) on training seeds; for each λ, the (H, W) with the lowest pooled J(λ). Prints the grid unless quiet; returns {λ: (H, W)}."""
    g = grid_cells(d)
    if not g:
        print("no complete grid cells yet")
        return {}

    def units(cell):
        return [(s, seed) for s in SCEN for seed in cell[s]]

    pm = {
        k: (
            mean([r["leaderDamage"] for s in SCEN for r in v[s].values()]),
            mean([r["dronesLost"] for s in SCEN for r in v[s].values()]),
        )
        for k, v in g.items()
    }
    if not quiet:
        Hs = sorted({h for h, _ in g})
        Ws = sorted({w for _, w in g})
        print(
            f"A2. Timing grid (size filter off), pooled over the 7 scenarios, {len(units(next(iter(g.values()))))} engagements per cell: pilot damage / drones lost"
        )
        print("   overlap W \\ horizon H " + "".join(f"{lab(h):>14}" for h in Hs))
        for w in Ws:
            print(
                f"   {lab(w):>22} "
                + "".join(
                    f"{pm[(h, w)][0]:>8.1f} / {pm[(h, w)][1]:.2f}" if (h, w) in pm else f"{'—':>14}"
                    for h in Hs
                )
            )
        # Frontier
        pts = sorted(pm.items(), key=lambda kv: kv[1][1])
        front, best = [], float("inf")
        for k, (D, L) in pts:
            if D < best:
                front.append((k, D, L))
                best = D
        print(
            "   Pareto frontier (fewest drones lost → least damage): "
            + "; ".join(f"H {lab(k[0])}, W {lab(k[1])}: {D:.1f} / {L:.2f}" for k, D, L in front)
        )
    choice = {}
    for lam in LAMS:
        k = min(pm, key=lambda k: pm[k][0] + lam * pm[k][1])
        choice[lam] = k
    if not quiet:
        print(
            "\n   Timing rule chosen on the training seeds (lowest pooled J): "
            + "; ".join(f"λ {lam:g} → H {lab(k[0])}, W {lab(k[1])}" for lam, k in choice.items())
        )
        # How much does timing buy over the urgency split at each λ, on training seeds (optimistic)?
        u = (INF, INF)
        for lam in LAMS:
            k = choice[lam]
            dj = ci([J(g[k][s][seed], lam) - J(g[u][s][seed], lam) for s, seed in units(g[u])])
            print(
                f"      λ {lam:>4g}: chosen − urgency split ΔJ {fmt(dj)} (training seeds; selection-biased)"
            )
        # Cross-check: grid cells that coincide with A1 masks
        a1 = {s: load(d, f"a1_{s}_") for s in SCEN}
        for (h, w), m in (((INF, INF), 0), ((15, 6), 6), ((15, INF), 2), ((INF, 6), 4)):
            if (h, w) in g and all(m in a1[s] for s in SCEN):
                same = sum(
                    g[(h, w)][s][seed]["leaderDamage"] == a1[s][m][seed]["leaderDamage"]
                    and g[(h, w)][s][seed]["time"] == a1[s][m][seed]["time"]
                    for s in SCEN
                    for seed in g[(h, w)][s]
                    if seed in a1[s][m]
                )
                tot = sum(seed in a1[s][m] for s in SCEN for seed in g[(h, w)][s])
                print(f"   check: grid H {lab(h)}, W {lab(w)} == A1 mask {m} in {same}/{tot} trials")
    return choice


def test(d):
    """A3: the chosen timing rules against the λ selector and the fixed policies, on fresh seeds."""
    choice = grid(d, quiet=True)
    # t_<s>_fix: splitRule 0,3,4 (sweep 0/3/4); t_<s>_val: droneValue λ (sweep = λ); t_<s>_tim_<i>: chosen timing rules (sweep = H, label in file)
    fix = {s: load(d, f"t_{s}_fix") for s in SCEN}
    val = {s: load(d, f"t_{s}_val") for s in SCEN}
    tim = defaultdict(dict)
    for s in SCEN:
        for f in os.listdir(d):
            if f.startswith(f"t_{s}_tim_w") and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
                w = int(f.split("_w")[1].split("_")[0])
                for r in read_json(os.path.join(d, f)):
                    tim[(r["sweep"], w)].setdefault(s, {})[r["seed"]] = r
    ok = [s for s in SCEN if all(k in fix[s] for k in (0, 3, 4))]
    print(f"A3. Test on fresh seeds (5001–5080): {len(ok)} scenarios")
    if not ok:
        return
    units = [(s, seed) for s in ok for seed in sorted(fix[s][0])]
    print(
        "   fixed policies, pooled: "
        + "   ".join(
            f"{n} {mean([fix[s][k][seed]['leaderDamage'] for s, seed in units]):.1f} / {mean([fix[s][k][seed]['dronesLost'] for s, seed in units]):.2f}"
            for k, n in ((0, "single"), (3, "threat-aware"), (4, "urgency split"))
        )
    )
    flt = {s: load(d, f"t_{s}_flt") for s in SCEN}
    if all(6 in flt[s] for s in ok):
        print(
            "   Confirmation of A1 on fresh seeds (timing filters only = horizon 15 s + overlap 6 s, no size filter):"
        )
        for k, n in ((4, "urgency split"), (3, "threat-aware")):
            dD = ci([flt[s][6][seed]["leaderDamage"] - fix[s][k][seed]["leaderDamage"] for s, seed in units])
            dL = ci([flt[s][6][seed]["dronesLost"] - fix[s][k][seed]["dronesLost"] for s, seed in units])
            dJ = ci([J(flt[s][6][seed], 10) - J(fix[s][k][seed], 10) for s, seed in units])
            print(
                f"      timing only − {n:<14} Δdamage {fmt(dD)}   Δdrones lost {fmt(dL, 2)}   ΔJ(10) {fmt(dJ)}"
            )
        print(
            "      per scenario, timing only − urgency split (Δdamage / Δdrones lost): "
            + "; ".join(
                f"{s} {mean([flt[s][6][x]['leaderDamage'] - fix[s][4][x]['leaderDamage'] for x in fix[s][4]]):+.1f} / {mean([flt[s][6][x]['dronesLost'] - fix[s][4][x]['dronesLost'] for x in fix[s][4]]):+.2f}"
                for s in ok
            )
        )
    print(
        "   λ    chosen timing rule     timing rule J   λ selector J   urgency J   threat J   single J   timing − selector ΔJ            timing − best fixed ΔJ"
    )
    tot = defaultdict(list)
    for lam in LAMS:
        k = choice[lam]
        if k not in tim or not all(s in tim[k] for s in ok) or lam not in val[ok[0]]:
            continue

        # J of each policy per (scenario, seed) at this λ; k and lam are bound now, not looked up later.
        def jt(s, seed, k=k, lam=lam):
            return J(tim[k][s][seed], lam)

        def jv(s, seed, lam=lam):
            return J(val[s][lam][seed], lam)

        jf = {
            n: (lambda s, seed, kk=kk, lam=lam: J(fix[s][kk][seed], lam))
            for kk, n in ((4, "urgency"), (3, "threat"), (0, "single"))
        }
        means = {n: mean([f(s, seed) for s, seed in units]) for n, f in jf.items()}
        bestn = min(means, key=means.get)
        d1 = ci([jt(s, seed) - jv(s, seed) for s, seed in units])
        d2 = ci([jt(s, seed) - jf[bestn](s, seed) for s, seed in units])
        print(
            f"   {lam:<4g} H {lab(k[0]):>3}, W {lab(k[1]):>3}          {mean([jt(s, seed) for s, seed in units]):8.1f}     {mean([jv(s, seed) for s, seed in units]):8.1f}   {means['urgency']:8.1f}   {means['threat']:8.1f}   {means['single']:8.1f}   {fmt(d1)}   {fmt(d2)} vs {bestn}"
        )
        tot["timing"].append(mean([jt(s, seed) for s, seed in units]))
        tot["selector"].append(mean([jv(s, seed) for s, seed in units]))
    print("   Per scenario at λ = 10 (timing rule − λ selector, ΔJ):")
    lam = 10
    k = choice[lam]
    if k in tim:
        for s in ok:
            if s in tim[k] and lam in val[s]:
                print(
                    f"      {SCEN_LABEL[s]:<26} {fmt(ci([J(tim[k][s][seed], lam) - J(val[s][lam][seed], lam) for seed in sorted(fix[s][0])]))}"
                )


def breaks(d, d3=None):
    """Break-even λ between threat-aware → 2 s window → single screen, per seed set and pooled (bootstrap 95%).
    d: training (a1_/a1s_/a2_) and test (t_) files; d3: third seed set (fix_ splitRule 0,3; nar_ splitOverlap 2).
    """
    import random

    sets = {"4001–4080": [], "5001–5080": [], "7001–7080": []}
    for s in SCEN:
        T, N, G = (
            load(d, f"a1_{s}_").get(7, {}),
            load(d, f"a2_{s}_w2_").get(INF, {}),
            load(d, f"a1s_{s}_").get(0, {}),
        )
        sets["4001–4080"] += [(T[x], N[x], G[x]) for x in T if x in N and x in G]
        F, N = load(d, f"t_{s}_fix"), load(d, f"t_{s}_tim_w2_").get(INF, {})
        sets["5001–5080"] += [(F[3][x], N[x], F[0][x]) for x in F.get(3, {}) if x in N and x in F.get(0, {})]
        if d3:
            F, N = load(d3, f"fix_{s}_"), load(d3, f"nar_{s}_").get(2, {})
            sets["7001–7080"] += [
                (F[3][x], N[x], F[0][x]) for x in F.get(3, {}) if x in N and x in F.get(0, {})
            ]
    sets = {k: v for k, v in sets.items() if v}
    sets["pooled"] = [u for v in list(sets.values()) for u in v]

    def be(us, a, b):
        """Break-even λ between policies a and b over units us: λ* = −Δdamage / Δdrones lost (∞ if a doesn't save drones); returns (λ*, Δdamage, Δdrones lost)."""
        dD = mean([u[a]["leaderDamage"] - u[b]["leaderDamage"] for u in us])
        dL = mean([u[a]["dronesLost"] - u[b]["dronesLost"] for u in us])
        return (-dD / dL if dL < 0 else float("inf")), dD, dL

    rng = random.Random(3)
    print(
        "Break-even λ* = Δdamage / −Δdrones lost (95% bootstrap over engagements). Policies: threat-aware, 2 s window (no horizon, no size filter), single screen"
    )
    for name, us in sets.items():
        parts = []
        for a, b, lab_ in (
            (1, 0, "threat-aware → 2 s window"),
            (2, 1, "2 s window → single"),
            (2, 0, "threat-aware → single"),
        ):
            x, dD, dL = be(us, a, b)
            # 2000 resamples of the engagements, drawn one at a time from the seeded stream in the published order
            idx = np.array([[rng.randrange(len(us)) for _ in us] for _ in range(2000)])
            bD = np.array([u[a]["leaderDamage"] - u[b]["leaderDamage"] for u in us])[idx].mean(axis=1)
            bL = np.array([u[a]["dronesLost"] - u[b]["dronesLost"] for u in us])[idx].mean(axis=1)
            bs = np.sort(np.where(bL < 0, -bD / np.where(bL < 0, bL, -1), np.inf))
            parts.append(
                f"{lab_} {x:5.1f} [{bs[50]:5.1f}, {bs[1949]:6.1f}] (Δdamage {dD:+.1f}, Δlost {dL:+.2f})"
            )
        print(f"   {name:<10} n = {len(us):4}: " + ";  ".join(parts))


def choices(d):
    """Print 'λ H W' lines of the timing rule chosen on the training seeds (used to queue the test runs)."""
    for lam, (h, w) in grid(d, quiet=True).items():
        print(lam, h, w)


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds: dict[str, Callable[..., object]] = {
        "decompose": decompose,
        "grid": grid,
        "test": test,
        "choices": choices,
        "breaks": breaks,
    }
    cmds.get(a[0] if a else "", lambda *_: print(__doc__))(*a[1:])
