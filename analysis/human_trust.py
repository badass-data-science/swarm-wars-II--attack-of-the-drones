#!/usr/bin/env python3
"""Policy-level trust for human operators from open-loop replays (NumPy, SciPy).

  python3 analysis/human_trust.py validate HUM_DIR TP_DIR [LAMBDA]
  python3 analysis/human_trust.py bundles counterfactuals.json [LAMBDA]

validate: HUM_DIR holds ol_tau<τ>_op<o>_b<base>.json (Swarm Lab ?openLoop=1; seeds
70001–70400; arms factual / ignore / 5 / 20), TP_DIR the closed-loop policy re-runs on the
same seeds (trpol_*) and the test runs (test_*, seeds 80001–80400) of the pooled
trust-calibration experiment. Part A compares open-loop with closed-loop trust estimates.
Part B simulates study participants (k early trials each, scored open-loop) choosing a
per-person hold policy, scored by the expected test J of the arm they choose.

bundles: output of scripts/counterfactuals.sh for real study bundles; prints each
participant's open-loop trust record and the hold policy it would choose.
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


def rows(d, prefix):
    """All rows of DIR/<prefix>*.json (non-empty files) as one list."""
    out = []
    for f in os.listdir(d):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            out += read_json(os.path.join(d, f))
    return out


def mse(x):
    """Mean and standard error of x: returns (mean, se)."""
    return mean(x), sd(x) / math.sqrt(len(x))


def fit(xs, ys):
    """Least-squares line y = b·x + a through the points: returns (slope b, intercept a, Pearson r)."""
    return line(xs, ys)


def test_j(cells, pick):
    """Mean test J over (τ, operator) cells when each responds with the arm pick(cell) chooses."""
    return mean([c["tj"][pick(c)] for c in cells])


def choice(x, rule, post):
    """Arm chosen by a rule from one participant's mean advantages x ({arm: advantage}).

    'raw' takes the arm with the lowest raw mean; otherwise each arm's mean is first shrunk toward its prior
    mean pm with weight B/(B + w) (empirical Bayes). post lists (arm, pm, B, w) per arm. Holding 20 s is the
    reference arm, with advantage 0, so another arm wins only with a negative (better) advantage.
    """
    b, bv = 20, 0.0
    for a, pm, B, w in post:
        v = x[a] if rule == "raw" else (pm + (x[a] - pm) * B / (B + w) if B + w > 0 else pm)
        if v < bv:
            b, bv = a, v
    return b


def validate(hd, tp, lam=10.0):
    """Check that open-loop counterfactuals of recorded fights predict closed-loop branch results.

    hd: open-loop runs (recorded pilot inputs replayed with each override arm); tp: the closed-loop
    policy runs and test runs of the pooled trust experiment, same seeds. Part A prints, per τ and
    operator, open-loop and closed-loop advantages of each arm, their calibration against the test
    effects, and the hold policy each record would choose. Part B simulates participants who score k
    early trials open-loop and choose a per-person hold policy.
    """

    def J(r):
        return r["leaderDamage"] + lam * r["dronesLost"]

    cells = {}
    for tau in (0, 2, 5):
        pol0 = {r["seed"]: r for r in rows(tp, f"trpol_tau{tau}_op0_")}
        test0 = {r["seed"]: r for r in rows(tp, f"test_tau{tau}_op0_")}
        for op in OPS:
            ol = defaultdict(dict)
            for r in rows(hd, f"ol_tau{tau}_op{op}_"):
                ol[r["seed"]][r["arm"]] = r
            if not ol:
                continue
            cl = defaultdict(dict)
            for r in rows(tp, f"trpol_tau{tau}_op{op}_"):
                cl[r["sweep"]][r["seed"]] = r
            te = defaultdict(dict)
            for r in rows(tp, f"test_tau{tau}_op{op}_"):
                te[r["sweep"]][r["seed"]] = r
            seeds = sorted(
                s
                for s in ol
                if all(a in ol[s] for a in ("factual", "ignore", 5, 20))
                and s in pol0
                and s in cl[20]
                and s in cl[5]
            )
            same20 = sum(
                ol[s][20]["leaderDamage"] == ol[s]["factual"]["leaderDamage"]
                and ol[s][20]["time"] == ol[s]["factual"]["time"]
                for s in seeds
            )
            factual_cl = sum(
                ol[s]["factual"]["leaderDamage"] == cl[20][s]["leaderDamage"]
                and ol[s]["factual"]["time"] == cl[20][s]["time"]
                for s in seeds
            )
            olad = {a: np.array([J(ol[s][a]) - J(ol[s]["factual"]) for s in seeds]) for a in ("ignore", 5)}
            clad = {
                "ignore": np.array([J(pol0[s]) - J(cl[20][s]) for s in seeds]),
                5: np.array([J(cl[5][s]) - J(cl[20][s]) for s in seeds]),
            }
            ts = sorted(set(test0) & set(te[20]) & set(te[5]))
            tj = {
                "ignore": mean([J(test0[s]) for s in ts]),
                5: mean([J(te[5][s]) for s in ts]),
                20: mean([J(te[20][s]) for s in ts]),
            }
            cells[(tau, op)] = dict(
                seeds=seeds,
                olad=olad,
                clad=clad,
                tj=tj,
                same20=same20,
                factual_cl=factual_cl,
                ovr=mean([ol[s]["factual"]["overrides"] for s in seeds]),
            )
    print(
        f"J = pilot damage + {lam:g} × drones lost. d = J(arm) − J(as recorded, 20 s hold); negative = the arm would have been better."
    )
    print(
        "\nA. Open-loop (recorded pilot inputs replayed) vs closed-loop (pilot and operator react) trust estimates, training seeds"
    )
    pairs_ol, pairs_cl, pairs_seed = [], [], []
    for (tau, op), c in sorted(cells.items()):
        n = len(c["seeds"])
        print(
            f"   τ = {tau}, {OPS[op]:<12} n = {n}, {c['ovr']:.1f} overrides/engagement; checks: 20 s replay == recorded {c['same20']}/{n}, recorded == closed-loop run {c['factual_cl']}/{n}"
        )
        for a in ("ignore", 5):
            mo, so = mse(c["olad"][a])
            mc, sc = mse(c["clad"][a])
            tt = c["tj"][a] - c["tj"][20]
            r = (
                float(np.corrcoef(c["olad"][a], c["clad"][a])[0, 1])
                if np.std(c["olad"][a]) and np.std(c["clad"][a])
                else float("nan")
            )
            print(
                f"      {str(a) + (' s' if a == 5 else ''):<7} open-loop {mo:+6.1f} ± {1.96 * so:4.1f}   closed-loop {mc:+6.1f} ± {1.96 * sc:4.1f}   test {tt:+6.1f}   per-engagement r(open, closed) {r:+.2f}"
            )
            pairs_ol.append((mo, tt))
            pairs_cl.append((mc, tt))
            pairs_seed.append((mo, mc))
    for name, pr in (
        ("open-loop estimate → test effect", pairs_ol),
        ("closed-loop estimate → test effect", pairs_cl),
        ("open-loop vs closed-loop estimate", pairs_seed),
    ):
        b, a0, r = fit([x for x, _ in pr], [y for _, y in pr])
        print(
            f"   calibration, {name:<36} slope {b:.2f}, intercept {a0:+.1f}, r = {r:+.2f} ({len(pr)} cell-arms)"
        )

    # Policies chosen from each record, scored on the test seeds
    def pick(c, src, idx=None):
        """The override arm ('ignore', 5 s, or the 20 s default) with the lowest mean advantage in c[src]."""
        best, bv = 20, 0.0
        for a in ("ignore", 5):
            x = c[src][a] if idx is None else c[src][a][idx]
            v = mean(x)
            if v < bv:
                best, bv = a, v
        return best

    print(
        "\n   Hold policy chosen from each record (all 400 training engagements), mean test J over operators:"
    )
    for tau in (0, 2, 5, "all"):
        cs = [c for (t, op), c in cells.items() if tau == "all" or t == tau]
        if not cs:
            continue
        print(
            f"      τ = {tau}: open-loop record {test_j(cs, lambda c: pick(c, 'olad')):6.1f}   closed-loop record {test_j(cs, lambda c: pick(c, 'clad')):6.1f}   "
            f"always 20 s {test_j(cs, lambda c: 20):6.1f}   always ignore {test_j(cs, lambda c: 'ignore'):6.1f}   hindsight {test_j(cs, lambda c: min(ARMS, key=c['tj'].get)):6.1f}"
        )

    # B. Simulated study participants: k early trials scored open-loop → per-person hold choice.
    print(
        "\nB. Simulated participants (one operator type each; k early trials scored open-loop); mean expected J on later trials, and regret vs each type's best arm"
    )
    rng = random.Random(5)
    for tau in (0, 2, 5):
        cs = {op: cells[(tau, op)] for op in OPS if (tau, op) in cells}
        if len(cs) < 3:
            continue
        best = {op: min(ARMS, key=c["tj"].get) for op, c in cs.items()}
        for k in (3, 6, 12, 24):
            persons = [
                (op, rng.sample(range(len(c["seeds"])), k)) for _ in range(600) for op, c in cs.items()
            ]
            # One row per simulated participant: the open-loop advantages of their k scored trials, per arm.
            X = {a: np.stack([cs[op]["olad"][a][idx] for op, idx in persons]) for a in ("ignore", 5)}
            mu = {a: X[a].mean(axis=1) for a in X}
            means = [{a: float(mu[a][i]) for a in X} for i in range(len(persons))]
            # Empirical Bayes across persons, per arm: shrink each person's mean toward the population mean.
            post = []
            for a in ("ignore", 5):
                pm = mean(mu[a])
                within = mean(X[a].var(axis=1, ddof=1) / k)
                B = max(0.0, var(mu[a]) - within)
                post.append((a, pm, B, within))

            pop_arm = min(ARMS, key=lambda a: 0.0 if a == 20 else mean([x[a] for x in means]))
            # The arm each simulated participant ends up with under each policy (one entry per person).
            shrunk = [choice(m, "shrunk", post) for m in means]
            arms = {
                "per-person": [choice(m, "raw", post) for m in means],
                "per-person shrunk": shrunk,
                "one policy for all": [pop_arm] * len(persons),
                "always 20 s": [20] * len(persons),
            }
            res = {}
            for name, chosen in arms.items():
                Js = [cs[op]["tj"][arm] for arm, (op, _) in zip(chosen, persons)]
                regs = [cs[op]["tj"][arm] - cs[op]["tj"][best[op]] for arm, (op, _) in zip(chosen, persons)]
                res[name] = (mean(Js), mean(regs))
            right = mean([arm == best[op] for arm, (op, _) in zip(shrunk, persons)])
            print(
                f"   τ = {tau}, k = {k:>2}: "
                + "   ".join(f"{n} {v[0]:6.1f} (+{v[1]:.1f})" for n, v in res.items())
                + f"   shrunk picks the type's best arm {right:.0%}"
            )


def bundles(path, lam=10.0):
    """Open-loop counterfactuals of human study bundles (counterfactuals.json from the study page):
    d = J(counterfactual) − J(as flown) per arm, by participant and pooled.
    """

    def J(r):
        return r["damage"] + lam * r["dronesLost"]

    data = read_json(path)
    rows_ = [r for b in data for r in (b if isinstance(b, list) else [])]
    by = defaultdict(list)
    for r in rows_:
        by[r["participant"]].append(r)
    print(
        f"{len(by)} participants, {len(rows_)} trials. d = J(counterfactual) − J(as flown); negative = it would have been better."
    )
    for p, rs in sorted(by.items()):
        ok = all(r["same"].get("verified") is not False for r in rs)
        di = [J(r["drop"]) - J(r["factual"]) for r in rs if r["commands"]]
        d5 = [J(r["hold5"]) - J(r["factual"]) for r in rs if r["commands"] and r["autonomy"] == "adaptive"]

        def f(x):
            return f"{mean(x):+6.1f} (n={len(x)})" if x else "   —"

        arm = min(
            (("ignore", mean(di) if di else 0.0), (5, mean(d5) if d5 else 0.0), (20, 0.0)),
            key=lambda t: t[1],
        )[0]
        print(
            f"   {p:<10} replays reproduce: {'yes' if ok else 'NO'};  removing the wing orders {f(di)};  holding orders 5 s (adaptive trials) {f(d5)};  suggested hold policy: {arm}"
        )


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "validate":
        validate(a[1], a[2], float(a[3]) if len(a) > 3 else 10.0)
    elif a and a[0] == "bundles":
        bundles(a[1], float(a[2]) if len(a) > 2 else 10.0)
    else:
        print(__doc__)
