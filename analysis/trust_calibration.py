#!/usr/bin/env python3
"""Trust calibration from counterfactual override branches (NumPy, SciPy).

  python3 analysis/trust_calibration.py TRUST_DIR FIXED_DIR [LAMBDA]

TRUST_DIR holds
  train_tau<τ>_op<o>_b<batch>.json  branch rows (k = −1 factual, 20 s hold; k ≥ 0: one
                                    override changed to arm 'suppress' or 5 s), seeds 2001–2080
  pol_tau<τ>_op<o>.json             policy-level runs on the same seeds (sweep = hold; op 0 = no operator)
FIXED_DIR holds the section 15 fixed-hold grid (test seeds 1001–1120).

For every override e: advantage of trusting it, A_e = J(suppressed) − J(factual, held 20 s)
(positive = the override helped). A per-operator, per-τ trust record is built from the
training seeds; the policy picks the arm (ignore / 5 s / 20 s) with the lowest estimated
J, and is scored on the test seeds. J = pilot damage + λ·drones lost (λ = 10).
"""

import json
import os
import random
import sys
from collections import defaultdict

from statkit import mean, mean_ci


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


OPS = {1: "panicky", 2: "erratic", 3: "anticipatory"}
ARMS = ("ignore", 5, 20)


def ci(ds):
    """Mean of paired differences with a 95% t confidence interval: returns (mean, low, high)."""
    return mean_ci(ds, lambda n: 1.98 if n > 100 else 2.0, single="zero")


def load_train(d, tau, op):
    """Training rows for τ and operator op: (factual runs {seed: row}, override branches {(seed, override k): {arm: row}}) from branchOverrides runs."""
    fact, br = {}, defaultdict(dict)
    for f in os.listdir(d):
        if f.startswith(f"train_tau{tau}_op{op}_") and f.endswith(".json"):
            for r in read_json(os.path.join(d, f)):
                if r["k"] == -1:
                    fact[r["seed"]] = r
                else:
                    br[(r["seed"], r["k"])][r["arm"]] = r
    return fact, br


def load_cells(path):
    """Rows of one trials file as {sweep value: {seed: row}} (empty if the file is missing)."""
    cells = defaultdict(dict)
    if os.path.exists(path):
        for r in read_json(path):
            cells[r["sweep"]][r["seed"]] = r
    return cells


def fixed_test(fd, tau, op):
    """Fixed-hold test rows for operator op and τ: {hold (s): {seed: row}}."""
    cells = defaultdict(dict)
    for f in os.listdir(fd):
        if f.endswith(f"_op{op}_tau{tau}.json") and not f.startswith("lead"):
            for r in read_json(os.path.join(fd, f)):
                cells[r["sweep"]][r["seed"]] = r
    return cells


def test_j(rows, pick):
    """Mean test J over summary rows when each responds with the arm pick(row) chooses.

    A summary row is (τ, operator, calibrated choice, oracle best arm, {arm: test J}).
    """
    return mean([x[4][pick(x)] for x in rows])


def main(td, fd, lam=10.0):
    """Trust calibration: learn from override branches (TRUST_DIR) which response to an operator override
    is best per (τ, operator), then test the learned choice against fixed holds (FIXED_DIR) on fresh
    seeds. lam: λ in J.
    """

    def J(r):
        """Cost of one fight: pilot damage + λ · drones lost."""
        return r["leaderDamage"] + lam * r["dronesLost"]

    taus = sorted(
        {int(f.split("_tau")[1].split("_")[0]) for f in os.listdir(td) if f.startswith("train_tau")}
    )

    def est(arm, ss, fact, br):
        """Estimated mean J of responding with `arm` over seeds ss: the factual run's J (fact[s]) plus, for each
        logged override, the change in J of the branch (br[(s, k)]) that answered it that way."""
        js = []
        for s in ss:
            j = J(fact[s])
            if arm != 20:
                key = "suppress" if arm == "ignore" else 5
                j += sum(
                    J(br[(s, e["k"])][key]) - J(fact[s])
                    for e in fact[s]["log"]
                    if (s, e["k"]) in br and key in br[(s, e["k"])]
                )
            js.append(j)
        return mean(js)

    rng = random.Random(1)
    summary = []
    print(
        f"J = pilot damage + {lam:g} × drones lost. A = J(override ignored) − J(override held 20 s); A > 0: the override helped."
    )
    for tau in taus:
        none_test = next(iter(fixed_test(fd, tau, 0).values()))
        for op in OPS:
            fact, br = load_train(td, tau, op)
            if not fact:
                continue
            seeds = sorted(fact)
            ev = [(s, k, b) for (s, k), b in br.items() if "suppress" in b and 5 in b]
            A = [J(b["suppress"]) - J(fact[s]) for s, k, b in ev]
            A5 = [J(b["suppress"]) - J(b[5]) for s, k, b in ev]
            n = len(A)
            print(
                f"\n== τ = {tau} s, {OPS[op]} operator: {n} overrides in {len(seeds)} training engagements ({n / len(seeds):.1f} per engagement)"
            )
            if not n:
                continue
            m, lo, hi = ci(A)
            m5, lo5, hi5 = ci(A5)
            helped = sum(a > 0 for a in A) / n
            hurt = sum(a < 0 for a in A) / n
            zero = sum(a == 0 for a in A) / n
            print(
                f"   trusting an override (held 20 s vs ignored): mean A {m:+6.1f} [{lo:+6.1f}, {hi:+6.1f}]; helped {helped:.0%}, hurt {hurt:.0%}, no effect {zero:.0%}"
            )
            print(
                f"   held 5 s vs ignored:                         mean A {m5:+6.1f} [{lo5:+6.1f}, {hi5:+6.1f}]"
            )
            by = defaultdict(list)
            for (s, k, b), a in zip(ev, A):
                by[
                    b[20]["event"]["orderAfter"]
                    if 20 in b
                    else (
                        b["suppress"]["event"].get("orderAfter") or fact[s]["log"][k].get("orderAfter", "?")
                    )
                ].append(a)
            print(
                "   by order given: "
                + "; ".join(
                    f"{o} n={len(v)} A={mean(v):+.1f}"
                    for o, v in sorted(by.items(), key=lambda x: -len(x[1]))
                )
            )
            ctx = defaultdict(list)
            for (s, k, _), a in zip(ev, A):
                ctx["swarm near" if fact[s]["log"][k]["locustsNear"] >= 4 else "no swarm near"].append(a)
            print("   by context: " + "; ".join(f"{c} n={len(v)} A={mean(v):+.1f}" for c, v in ctx.items()))

            # Engagement-level estimate for each arm applied to every override (additive), vs direct policy runs.
            E = {a: est(a, seeds, fact, br) for a in ARMS}
            pol = load_cells(os.path.join(td, f"pol_tau{tau}_op{op}.json"))
            pol0 = load_cells(os.path.join(td, f"pol_tau{tau}_op0.json"))
            direct = {}
            if pol0:
                direct["ignore"] = mean([J(r) for r in next(iter(pol0.values())).values()])
            for h in (5, 20):
                if h in pol:
                    direct[h] = mean([J(r) for r in pol[h].values()])
            print(
                "   estimated J by arm (additive over overrides): "
                + "  ".join(
                    f"{a}: {E[a]:6.1f}" + (f" (direct {direct[a]:6.1f})" if a in direct else "") for a in ARMS
                )
            )
            choice = min(ARMS, key=E.get)
            # Test: the same arm applied as a policy on the section 15 grid (ignore = no operator).
            T = fixed_test(fd, tau, op)
            test = {"ignore": none_test, 5: T[5], 20: T[20]}
            tj = {a: mean([J(r) for r in test[a].values()]) for a in ARMS}
            best = min(ARMS, key=tj.get)
            print(
                f"   chosen arm: {choice}; test J by arm: "
                + "  ".join(f"{a}: {tj[a]:6.1f}" for a in ARMS)
                + f"; best on test: {best}; regret {tj[choice] - tj[best]:+.1f}"
            )
            # Learning curve: choose from n random training engagements; P(choose the test-best arm), mean regret.
            curve = []
            for nn in (1, 2, 5, 10, 20, 40):
                if nn > len(seeds):
                    break
                picks = [min(ARMS, key=lambda a: est(a, rng.sample(seeds, nn), fact, br)) for _ in range(300)]
                curve.append(
                    f"n={nn}: {sum(p == best for p in picks) / 300:.0%} right, regret {mean([tj[p] - tj[best] for p in picks]):+.1f}"
                )
            print("   learning curve: " + "; ".join(curve))
            summary.append((tau, op, choice, best, tj))
    print("\nPolicy comparison on the test seeds (mean J over the three operators):")
    for tau in taus:
        rows = [x for x in summary if x[0] == tau]
        if len(rows) < 3:
            continue
        print(
            f"   τ = {tau}: trust-calibrated {test_j(rows, lambda x: x[2]):6.1f}   oracle {test_j(rows, lambda x: x[3]):6.1f}   always 20 s {test_j(rows, lambda x: 20):6.1f}   always 5 s {test_j(rows, lambda x: 5):6.1f}   always ignore {test_j(rows, lambda x: 'ignore'):6.1f}"
        )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 10.0)
