#!/usr/bin/env python3
"""Pooled trust calibration (NumPy, SciPy).

  python3 analysis/trust_pooled.py DIR [LAMBDA]

DIR holds
  train_tau<τ>_op<o>_b<base>.json   override branches (k = −1 factual at 20 s; k ≥ 0 arms
                                    'suppress' and 5), seeds 70001–70400
  test_tau<τ>_op<o>_b<base>.json    direct policy runs (sweep = hold; op 0 = no operator,
                                    which is what "ignore every override" amounts to), seeds 80001–80400

Per operator and τ, the trust record gives, for each arm a ∈ {ignore, 5 s}, the
per-engagement additive advantage over the 20 s default,
  d_a(s) = Σ_e [J(override e at arm a) − J(factual)]   (negative = arm better).
Policies (pre-registered): raw = arm with the lowest mean estimate; shrunk = empirical-Bayes
posterior of each d̄_a toward 0 (the default), switching only if the posterior is
negative; conservative = switch only if the 95% CI of d̄_a lies below 0. Baselines:
always 20 s, 5 s, ignore; hindsight = best arm on the test seeds.
J = pilot damage + λ·drones lost (λ = 10).
"""

import json
import math
import os
import random
import sys
from collections import defaultdict

import numpy as np

from statkit import line, mean, sd, var


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


OPS = {1: "panicky", 2: "erratic", 3: "anticipatory"}
ARMS = ("ignore", 5, 20)


def ci(x):
    """Mean and standard error of x: returns (mean, se)."""
    return mean(x), sd(x) / math.sqrt(len(x))


def load_rows(d, prefix):
    """All rows of DIR/<prefix>*.json (non-empty files) as one list."""
    rows = []
    for f in os.listdir(d):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            rows += read_json(os.path.join(d, f))
    return rows


def test_j(cells, pick):
    """Mean test J over (τ, operator) cells when each responds with the arm pick(cell) chooses."""
    return mean([c["tj"][pick(c)] for c in cells])


def main(d, lam=10.0):
    """Policy-level trust record: estimate each override arm's advantage per (τ, operator) from pooled
    branches, compare raw, shrunk (empirical Bayes) and hybrid selection rules on held-out seeds, and
    check calibration of the estimates, the test-set policies and the learning curve (regret by record size).
    """

    def J(r):
        return r["leaderDamage"] + lam * r["dronesLost"]

    taus = sorted({int(f.split("_tau")[1].split("_")[0]) for f in os.listdir(d) if f.startswith("train_tau")})
    cells = {}
    for tau in taus:
        none = {r["seed"]: r for r in load_rows(d, f"test_tau{tau}_op0_")}
        for op in OPS:
            tr = load_rows(d, f"train_tau{tau}_op{op}_")
            te = defaultdict(dict)
            for r in load_rows(d, f"test_tau{tau}_op{op}_"):
                te[r["sweep"]][r["seed"]] = r
            if not tr or not te or not none:
                continue
            fact = {r["seed"]: r for r in tr if r["k"] == -1}
            br = defaultdict(dict)
            for r in tr:
                if r["k"] >= 0:
                    br[(r["seed"], r["k"])][r["arm"]] = r
            adv = {"ignore": [], 5: []}
            events = []
            for s, f in fact.items():
                for a, key in (("ignore", "suppress"), (5, 5)):
                    adv[a].append(
                        sum(
                            J(br[(s, e["k"])][key]) - J(f) for e in f["log"] if key in br.get((s, e["k"]), {})
                        )
                    )
                for e in f["log"]:
                    b = br.get((s, e["k"]), {})
                    if "suppress" in b:
                        events.append(
                            (e.get("orderAfter") or "?", e["locustsNear"] >= 4, J(b["suppress"]) - J(f))
                        )
            test_seeds = sorted(set(none) & set(te[20]) & set(te[5]))
            tj = {
                "ignore": mean([J(none[s]) for s in test_seeds]),
                5: mean([J(te[5][s]) for s in test_seeds]),
                20: mean([J(te[20][s]) for s in test_seeds]),
            }
            tdiff = {
                a: ci([J((none if a == "ignore" else te[a])[s]) - J(te[20][s]) for s in test_seeds])
                for a in ("ignore", 5)
            }
            # Policy-level trust record: the same training engagements replayed with *every*
            # override ignored (no operator) or held 5 s (trpol_* files), minus the 20 s run.
            pol0 = {r["seed"]: r for r in load_rows(d, f"trpol_tau{tau}_op0_")}
            polh = defaultdict(dict)
            for r in load_rows(d, f"trpol_tau{tau}_op{op}_"):
                polh[r["sweep"]][r["seed"]] = r
            ps = sorted(set(pol0) & set(polh.get(20, {})) & set(polh.get(5, {})) & set(fact))
            padv = (
                {
                    "ignore": [J(pol0[s]) - J(polh[20][s]) for s in ps],
                    5: [J(polh[5][s]) - J(polh[20][s]) for s in ps],
                }
                if ps
                else None
            )
            cells[(tau, op)] = dict(
                adv={a: np.array(v) for a, v in adv.items()},
                padv={a: np.array(v) for a, v in padv.items()} if padv else None,
                events=events,
                tj=tj,
                tdiff=tdiff,
                ntrain=len(fact),
                ntest=len(test_seeds),
                per=len(events) / max(1, len(fact)),
                jtrain20=mean([J(f) for f in fact.values()]),
            )
    if not cells:
        print("no complete cells yet")
        return
    # Empirical-Bayes prior variance of the true advantages, across all (τ, operator, arm) estimates.
    est = [(k, a, *ci(c["adv"][a])) for k, c in cells.items() for a in ("ignore", 5)]
    A2 = max(0.0, var([m for *_, m, se in est]) - mean([se * se for *_, m, se in est]))
    print(
        f"J = pilot damage + {lam:g} × drones lost. Advantage d = J(arm) − J(default 20 s hold); negative = the arm is better."
    )
    print(f"Empirical-Bayes prior SD of true advantages across {len(est)} cell-arms: {math.sqrt(A2):.1f} J")

    def choose(c, rule, idx=None, src="adv"):
        """Override response (arm) a selection rule picks for cell c, or None if there is no estimate.

        src: 'adv' = per-override record (one branch per override), 'padv' = policy-level record (the whole
        engagement replayed with every override answered the same way), 'hybrid' = 'adv' when the cell has
        ≤ 2 overrides per engagement, else 'padv'. rule: 'raw' mean, 'shrunk' (empirical Bayes toward 0
        with prior variance A2), or otherwise switch only when the 95% interval excludes 0.
        """
        if src == "hybrid":
            src = "adv" if c["per"] <= 2 else "padv"
        if c.get(src) is None:
            return None
        best, bestv = 20, 0.0
        for a in ("ignore", 5):
            x = c[src][a] if idx is None else c[src][a][idx]
            m, se = ci(x)
            if rule == "raw":
                v = m
            elif rule == "shrunk":
                v = m * A2 / (A2 + se * se) if A2 + se * se > 0 else 0.0
            else:
                v = m if m + 1.96 * se < 0 else 0.0
            if v < bestv:
                best, bestv = a, v
        return best

    calib = []
    for (tau, op), c in sorted(cells.items()):
        print(
            f"\n== τ = {tau} s, {OPS[op]}: {c['ntrain']} training engagements, {len(c['events'])} overrides; {c['ntest']} test engagements"
        )
        for a in ("ignore", 5):
            m, se = ci(c["adv"][a])
            tm, tse = c["tdiff"][a]
            post = m * A2 / (A2 + se * se) if A2 + se * se else 0
            calib.append((m, tm, se, tse))
            print(
                f"   {str(a) + (' s' if a == 5 else ''):<7} training estimate {m:+6.1f} [{m - 1.96 * se:+6.1f}, {m + 1.96 * se:+6.1f}] (shrunk {post:+6.1f});   measured on test {tm:+6.1f} [{tm - 1.96 * tse:+6.1f}, {tm + 1.96 * tse:+6.1f}]"
            )
        byo = defaultdict(list)
        for o, _near, a in c["events"]:
            byo[o].append(a)
        print(
            "   value of trusting one override (ignored − held), by order: "
            + "; ".join(
                f"{o} {mean(v):+.1f} (n={len(v)})"
                for o, v in sorted(byo.items(), key=lambda x: -len(x[1]))
                if len(v) >= 5
            )
        )
        picks = {r: choose(c, r) for r in ("raw", "shrunk", "conservative")}
        if c["padv"]:
            for a in ("ignore", 5):
                m, se = ci(c["padv"][a])
                tm, tse = c["tdiff"][a]
                print(
                    f"   policy-level {str(a) + (' s' if a == 5 else ''):<7} training {m:+6.1f} [{m - 1.96 * se:+6.1f}, {m + 1.96 * se:+6.1f}];   test {tm:+6.1f}"
                )
            for r in ("raw", "shrunk", "conservative"):
                picks["policy " + r] = choose(c, r, src="padv")
            picks["hybrid"] = choose(c, "raw", src="hybrid")
        best = min(ARMS, key=c["tj"].get)
        print(
            "   test J by arm: "
            + "  ".join(f"{a}: {c['tj'][a]:6.1f}" for a in ARMS)
            + f";  best: {best};  picks: "
            + ", ".join(f"{r} → {p}" for r, p in picks.items())
        )
        c["picks"] = picks
        c["best"] = best

    # Calibration of the trust record: regress test effect on training estimate.
    def calib_line(name, pairs):
        """Print the calibration line (slope, intercept, r) of true against estimated advantages."""
        slope, intercept, r = line([m for m, _ in pairs], [t for _, t in pairs])
        print(
            f"   {name:<34} slope {slope:.2f}, intercept {intercept:+.1f}, correlation {r:+.2f} ({len(pairs)} cell-arms)"
        )

    print("\nCalibration: test effect vs training estimate")
    calib_line("per-override record (all operators)", [(m, t) for m, t, *_ in calib])
    calib_line(
        "per-override, panicky + anticipatory",
        [
            (ci(c["adv"][a])[0], c["tdiff"][a][0])
            for (tau, op), c in cells.items()
            if op != 2
            for a in ("ignore", 5)
        ],
    )
    if all(c["padv"] for c in cells.values()):
        calib_line(
            "policy-level record (all operators)",
            [(ci(c["padv"][a])[0], c["tdiff"][a][0]) for c in cells.values() for a in ("ignore", 5)],
        )
    print("\nPolicies on the test engagements (mean J over operators):")
    names = list(next(iter(cells.values()))["picks"].keys())
    for tau in list(taus) + ["all"]:
        cs = [c for (t, op), c in cells.items() if tau == "all" or t == tau]
        parts = [
            f"{n} {test_j(cs, lambda c, n=n: c['picks'][n]):6.1f}"
            for n in names
            if all(c["picks"].get(n) is not None for c in cs)
        ]
        parts += [
            f"always 20 s {test_j(cs, lambda c: 20):6.1f}",
            f"always 5 s {test_j(cs, lambda c: 5):6.1f}",
            f"always ignore {test_j(cs, lambda c: 'ignore'):6.1f}",
            f"hindsight {test_j(cs, lambda c: c['best']):6.1f}",
        ]
        print(f"   τ = {tau}: " + "   ".join(parts))
    allc = list(cells.values())
    # Learning curves: regret vs number of training engagements (300 resamples without replacement).
    rng = random.Random(11)
    print("\nLearning curve: mean regret on test (J above the hindsight-best arm), averaged over cells")
    for n in (20, 50, 100, 200, 400):
        out = {}
        for rule, src in (
            ("raw", "adv"),
            ("shrunk", "adv"),
            ("conservative", "adv"),
            ("raw", "padv"),
            ("shrunk", "padv"),
            ("conservative", "padv"),
        ):
            regs = []
            for c in allc:
                if c.get(src) is None:
                    continue
                N = len(c[src]["ignore"])
                if n > N:
                    continue
                for _ in range(100 if n < N else 1):
                    idx = rng.sample(range(N), n)
                    regs.append(c["tj"][choose(c, rule, idx, src)] - c["tj"][c["best"]])
            out[("policy " if src == "padv" else "") + rule] = mean(regs) if regs else float("nan")
        print(f"   n = {n:>3}: " + "   ".join(f"{r} {v:+5.1f}" for r, v in out.items()))


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
