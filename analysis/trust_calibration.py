#!/usr/bin/env python3
"""Trust calibration from counterfactual override branches (NumPy, SciPy).

Usage: python3 analysis/trust_calibration.py TRUST_DIR FIXED_DIR [LAMBDA]

TRUST_DIR holds
  train_tau<τ>_op<o>_b<batch>.json  branch rows (k = −1 factual, 20 s hold; k ≥ 0: one
                                    override changed to arm 'suppress' or 5 s), seeds 2001–2080
  pol_tau<τ>_op<o>.json             policy-level runs on the same seeds (sweep = hold; op 0 = no operator)
FIXED_DIR holds the section 15 fixed-hold grid (test seeds 1001–1120).

For every override e: advantage of trusting it, A_e = J(suppressed) − J(factual, held 20 s)
(positive = the override helped). A per-operator, per-τ trust record is built from the
training seeds; the policy picks the arm (ignore / 5 s / 20 s) with the lowest estimated
J, and is scored on the test seeds. J = pilot damage + λ·drones lost (λ = 10).

A factual row's log lists its overrides: each entry has k (the override's index, which names its branch
rows), orderAfter (the order the operator gave) and locustsNear (locusts near the pilot at that moment).
"""

import os
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable
from typing import Any, NamedTuple

import numpy as np
from labdata import BySeed, Row, read_json

from statkit import Interval, count, mean, mean_ci, t975, total

Arm = str | int
"""A response to an override: 'ignore' (suppress it), or hold it 5 or 20 s."""
Branches = dict[tuple[Any, int], dict[Any, Row]]
"""{(seed, override k): {arm ('suppress', 5 or 20): branch row}}."""

OPS = {1: "panicky", 2: "erratic", 3: "anticipatory"}
"""Simulated operator types by their Swarm Lab code (0: no operator)."""
ARMS: tuple[Arm, ...] = ("ignore", 5, 20)
"""The arms, in tie-break order."""


class Summary(NamedTuple):
    """One (τ, operator) cell's result on the test seeds."""

    tau: int
    op: int
    choice: Arm
    """The arm the trust record chose on the training seeds."""
    best: Arm
    """The arm that was best on the test seeds (the oracle)."""
    tj: dict[Arm, float]
    """Mean test J of each arm."""


def ci(ds: list[float]) -> Interval:
    """Return the mean of paired differences with a 95% interval: (mean, low, high).

    The critical value is t's with n − 1 degrees of freedom (SciPy; until 2026-12-18 2.0 for n ≤ 100 and
    1.98 above); a single difference gives the point itself as its interval (this study's published method).
    """
    return mean_ci(ds, t975, single="zero")


def load_train(d: str, tau: int, op: int) -> tuple[BySeed, Branches]:
    """Return the training rows of τ and operator op from the branchOverrides runs.

    The result is (factual runs {seed: row}, override branches {(seed, override k): {arm: row}}). Files are
    read in directory order, as published.
    """
    fact: BySeed = {}
    br: Branches = defaultdict(dict)
    for f in os.listdir(d):
        if f.startswith(f"train_tau{tau}_op{op}_") and f.endswith(".json"):
            for r in read_json(os.path.join(d, f)):
                if r["k"] == -1:
                    fact[r["seed"]] = r
                else:
                    br[(r["seed"], r["k"])][r["arm"]] = r
    return fact, br


def load_cells(path: str) -> dict[Any, BySeed]:
    """Return the rows of one trials file as {sweep value: {seed: row}} (empty if the file is missing)."""
    cells: dict[Any, BySeed] = defaultdict(dict)
    if os.path.exists(path):
        for r in read_json(path):
            cells[r["sweep"]][r["seed"]] = r
    return cells


def fixed_test(fd: str, tau: int, op: int) -> dict[Any, BySeed]:
    """Return the fixed-hold test rows of operator op and τ: {hold (s): {seed: row}}.

    The lead-speed files (lead*) of the same directory are a separate experiment and are skipped.
    """
    cells: dict[Any, BySeed] = defaultdict(dict)
    for f in os.listdir(fd):
        if f.endswith(f"_op{op}_tau{tau}.json") and not f.startswith("lead"):
            for r in read_json(os.path.join(fd, f)):
                cells[r["sweep"]][r["seed"]] = r
    return cells


def test_j(rows: list[Summary], pick: Callable[[Summary], Arm]) -> float:
    """Return the mean test J over summary rows when each responds with the arm pick(row) chooses."""
    return mean([x.tj[pick(x)] for x in rows])


def main(td: str, fd: str, lam: float = 10.0) -> None:
    """Print the trust-calibration study.

    Learns from override branches (TRUST_DIR) which response to an operator override is best per
    (τ, operator), then tests the learned choice against fixed holds (FIXED_DIR) on fresh seeds. Per cell:
    the advantage of trusting an override, by order given and by context; each arm's estimated J (with the
    direct policy runs for comparison); the chosen arm against the test; and a learning curve. lam: λ in J.
    """

    def J(r: Row) -> float:
        """Return the cost of one fight: pilot damage + λ · drones lost."""
        return float(r["leaderDamage"] + lam * r["dronesLost"])

    # The re-tasking delays present in TRUST_DIR, from the file names (train_tau<τ>_…).
    taus = sorted(
        {int(f.split("_tau")[1].split("_")[0]) for f in os.listdir(td) if f.startswith("train_tau")}
    )

    def est(arm: Arm, ss: Iterable[Any], fact: BySeed, br: Branches) -> float:
        """Return the estimated mean J of responding with `arm` over seeds ss.

        Per seed: the factual run's J (every override held 20 s) plus, for each logged override, the change in
        J of the branch that answered it with `arm` instead (additive over overrides; 0 for the 20 s arm).
        """
        js = []
        for s in ss:
            j = J(fact[s])
            if arm != 20:
                key = "suppress" if arm == "ignore" else 5
                j += total(
                    J(br[(s, e["k"])][key]) - J(fact[s])
                    for e in fact[s]["log"]
                    if (s, e["k"]) in br and key in br[(s, e["k"])]
                )
            js.append(j)
        return mean(js)

    rng = np.random.default_rng(1)  # the learning curve's draws
    summary: list[Summary] = []
    print(
        f"J = pilot damage + {lam:g} × drones lost."
        " A = J(override ignored) − J(override held 20 s); A > 0: the override helped."
    )
    for tau in taus:
        none_test = next(iter(fixed_test(fd, tau, 0).values()))  # no operator: every override "ignored"
        for op in OPS:
            fact, br = load_train(td, tau, op)
            if not fact:
                continue
            seeds = sorted(fact)
            # Overrides with both a suppressed and a 5 s branch.
            ev = [(s, k, b) for (s, k), b in br.items() if "suppress" in b and 5 in b]
            A = [J(b["suppress"]) - J(fact[s]) for s, k, b in ev]
            A5 = [J(b["suppress"]) - J(b[5]) for s, k, b in ev]
            n = len(A)
            print(
                f"\n== τ = {tau} s, {OPS[op]} operator: {n} overrides in {len(seeds)} training engagements"
                f" ({n / len(seeds):.1f} per engagement)"
            )
            if not n:
                continue
            m, lo, hi = ci(A)
            m5, lo5, hi5 = ci(A5)
            helped = count(a > 0 for a in A) / n
            hurt = count(a < 0 for a in A) / n
            zero = count(a == 0 for a in A) / n
            print(
                f"   trusting an override (held 20 s vs ignored): mean A {m:+6.1f} [{lo:+6.1f}, {hi:+6.1f}];"
                f" helped {helped:.0%}, hurt {hurt:.0%}, no effect {zero:.0%}"
            )
            print(
                f"   held 5 s vs ignored:                         mean A {m5:+6.1f}"
                f" [{lo5:+6.1f}, {hi5:+6.1f}]"
            )
            by: dict[str, list[float]] = defaultdict(list)  # order given → advantages
            for (s, k, b), a in zip(ev, A):
                # The order the operator gave: from the 20 s branch's event, else the suppressed branch's,
                # else the factual log.
                order = (
                    b[20]["event"]["orderAfter"]
                    if 20 in b
                    else (
                        b["suppress"]["event"].get("orderAfter") or fact[s]["log"][k].get("orderAfter", "?")
                    )
                )
                by[order].append(a)
            print(
                "   by order given: "
                + "; ".join(
                    f"{o} n={len(v)} A={mean(v):+.1f}"
                    for o, v in sorted(by.items(), key=lambda x: -len(x[1]))
                )
            )
            ctx: dict[str, list[float]] = defaultdict(list)  # context → advantages
            for (s, k, _), a in zip(ev, A):
                ctx["swarm near" if fact[s]["log"][k]["locustsNear"] >= 4 else "no swarm near"].append(a)
            print("   by context: " + "; ".join(f"{c} n={len(v)} A={mean(v):+.1f}" for c, v in ctx.items()))

            # Engagement-level estimate for each arm applied to every override (additive),
            # vs the direct policy runs.
            E = {a: est(a, seeds, fact, br) for a in ARMS}
            pol = load_cells(os.path.join(td, f"pol_tau{tau}_op{op}.json"))
            pol0 = load_cells(os.path.join(td, f"pol_tau{tau}_op0.json"))
            direct: dict[Arm, float] = {}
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
            choice = min(ARMS, key=lambda a: E[a])
            # Test: the same arm applied as a policy on the section 15 grid (ignore = no operator).
            T = fixed_test(fd, tau, op)
            test = {"ignore": none_test, 5: T[5], 20: T[20]}
            tj = {a: mean([J(r) for r in test[a].values()]) for a in ARMS}
            best = min(ARMS, key=lambda a: tj[a])
            print(
                f"   chosen arm: {choice}; test J by arm: "
                + "  ".join(f"{a}: {tj[a]:6.1f}" for a in ARMS)
                + f"; best on test: {best}; regret {tj[choice] - tj[best]:+.1f}"
            )
            # Learning curve: choose from n random training engagements;
            # P(choose the test-best arm) and mean regret.
            # Each arm's estimate draws its own sample (min evaluates the key once per arm, in ARMS order).
            curve = []
            for nn in (1, 2, 5, 10, 20, 40):
                if nn > len(seeds):
                    break
                picks = [
                    min(
                        ARMS,
                        key=lambda a: est(
                            a, [seeds[i] for i in rng.choice(len(seeds), nn, replace=False)], fact, br
                        ),
                    )
                    for _ in range(300)
                ]
                curve.append(
                    f"n={nn}: {count(p == best for p in picks) / 300:.0%} right,"
                    f" regret {mean([tj[p] - tj[best] for p in picks]):+.1f}"
                )
            print("   learning curve: " + "; ".join(curve))
            summary.append(Summary(tau, op, choice, best, tj))
    print("\nPolicy comparison on the test seeds (mean J over the three operators):")
    for tau in taus:
        rows = [x for x in summary if x.tau == tau]
        if len(rows) < 3:
            continue
        print(
            f"   τ = {tau}: trust-calibrated {test_j(rows, lambda x: x.choice):6.1f}"
            f"   oracle {test_j(rows, lambda x: x.best):6.1f}"
            f"   always 20 s {test_j(rows, lambda x: 20):6.1f}   always 5 s {test_j(rows, lambda x: 5):6.1f}"
            f"   always ignore {test_j(rows, lambda x: 'ignore'):6.1f}"
        )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 10.0)
