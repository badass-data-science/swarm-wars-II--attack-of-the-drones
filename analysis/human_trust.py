#!/usr/bin/env python3
"""Policy-level trust for human operators from open-loop replays (NumPy, SciPy).

Usage: python3 analysis/human_trust.py {validate HUM_DIR TP_DIR | bundles counterfactuals.json} [LAMBDA]

validate: HUM_DIR holds ol_tau<τ>_op<o>_b<base>.json (Swarm Lab ?openLoop=1; seeds
70001–70400; arms factual / ignore / 5 / 20), TP_DIR the closed-loop policy re-runs on the
same seeds (trpol_*) and the test runs (test_*, seeds 80001–80400) of the pooled
trust-calibration experiment. Part A compares open-loop with closed-loop trust estimates.
Part B simulates study participants (k early trials each, scored open-loop) choosing a
per-person hold policy, scored by the expected test J of the arm they choose.

bundles: output of scripts/counterfactuals.py for real study bundles; prints each
participant's open-loop trust record and the hold policy it would choose.
J = pilot damage + λ·drones lost (λ = 10).

Open loop: the recorded pilot inputs are replayed unchanged while the wing answers the overrides with a
different arm, so the pilot cannot react to the change. Closed loop: the fight is re-run with the simulated
pilot and operator reacting as they would.
"""

import os
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from labdata import BySeed, Row, read_json

from statkit import Z975, count, line, mean, sd, var

Arm = str | int
"""A response to an override: 'ignore' (suppress it), or hold it 5 or 20 s (the default)."""
Record = dict[Arm, np.ndarray]
"""A trust record: per alternative arm, the per-engagement advantage d = J(arm) − J(20 s)."""
Posterior = list[tuple[Arm, float, float, float]]
"""Per arm: (arm, population mean pm, between-person variance B, within-person variance w)."""

OPS = {1: "panicky", 2: "erratic", 3: "anticipatory"}
"""Simulated operator types by their Swarm Lab code (0: no operator)."""
ARMS: tuple[Arm, ...] = ("ignore", 5, 20)
"""The arms, in tie-break order."""


@dataclass
class Cell:
    """One (τ, operator) cell of the validation: both trust records and the test results."""

    seeds: list[Any]
    """Training seeds with every open-loop arm and the closed-loop runs."""
    olad: Record
    """Open-loop record: J(arm, replayed) − J(as recorded)."""
    clad: Record
    """Closed-loop record: J(policy re-run with the arm) − J(policy re-run with 20 s)."""
    tj: dict[Arm, float]
    """Mean test J of each arm applied to every override."""
    same20: int
    """Seeds where the 20 s replay reproduced the recording (a check: it should be all)."""
    factual_cl: int
    """Seeds where the recording equals the closed-loop 20 s run (same seed, same policy)."""
    ovr: float
    """Overrides per engagement."""

    def record(self, src: str) -> Record:
        """Return the open-loop ('olad') or closed-loop ('clad') record."""
        return self.olad if src == "olad" else self.clad

    def best(self) -> Arm:
        """Return the arm with the lowest test J (hindsight; ties: ARMS order)."""
        return min(ARMS, key=lambda a: self.tj[a])


def rows(d: str, prefix: str) -> list[Row]:
    """Return all rows of DIR/<prefix>*.json (non-empty files, directory order as published) in one list."""
    out = []
    for f in os.listdir(d):
        if f.startswith(prefix) and f.endswith(".json") and os.path.getsize(os.path.join(d, f)):
            out += read_json(os.path.join(d, f))
    return out


def mse(x: Iterable[float]) -> tuple[float, float]:
    """Return the mean and standard error of x: (mean, se)."""
    xs = list(x)
    return mean(xs), sd(xs) / np.sqrt(len(xs))


def fit(xs: list[float], ys: list[float]) -> tuple[float, float, float]:
    """Return the least-squares line y = b·x + a through the points: (slope b, intercept a, Pearson r)."""
    return line(xs, ys)


def test_j(cells: list[Cell], pick: Callable[[Cell], Arm]) -> float:
    """Return the mean test J over (τ, operator) cells when each responds with the arm pick(cell) chooses."""
    return mean([c.tj[pick(c)] for c in cells])


def choice(x: dict[Arm, float], rule: str, post: Posterior) -> Arm:
    """Return the arm chosen by a rule from one participant's mean advantages x ({arm: advantage}).

    'raw' takes the arm with the lowest raw mean; otherwise each arm's mean is first shrunk toward its prior
    mean pm with weight B/(B + w) (empirical Bayes). post lists (arm, pm, B, w) per arm. Holding 20 s is the
    reference arm, with advantage 0, so another arm wins only with a negative (better) advantage.
    """
    b: Arm = 20
    bv = 0.0
    for a, pm, B, w in post:
        v = x[a] if rule == "raw" else (pm + (x[a] - pm) * B / (B + w) if B + w > 0 else pm)
        if v < bv:
            b, bv = a, v
    return b


def pick(c: Cell, src: str, idx: Sequence[int] | None = None) -> Arm:
    """Return the override arm ('ignore', 5 s or the 20 s default) with the lowest mean advantage in a record.

    src names the record ('olad' or 'clad'); idx restricts it to those engagements. The default is kept
    unless an alternative's mean advantage is below 0.
    """
    best: Arm = 20
    bv = 0.0
    rec = c.record(src)
    for a in ("ignore", 5):
        x = rec[a] if idx is None else rec[a][idx]
        v = mean(x)
        if v < bv:
            best, bv = a, v
    return best


def load_cells(hd: str, tp: str, J: Callable[[Row], float]) -> dict[tuple[int, int], Cell]:
    """Return the validation cells {(τ, operator): Cell} from the open-loop (hd) and pooled (tp) runs."""
    cells: dict[tuple[int, int], Cell] = {}
    for tau in (0, 2, 5):
        pol0 = {r["seed"]: r for r in rows(tp, f"trpol_tau{tau}_op0_")}  # no operator: every override ignored
        test0 = {r["seed"]: r for r in rows(tp, f"test_tau{tau}_op0_")}
        for op in OPS:
            ol: dict[Any, dict[Any, Row]] = defaultdict(dict)  # seed → {arm: open-loop row}
            for r in rows(hd, f"ol_tau{tau}_op{op}_"):
                ol[r["seed"]][r["arm"]] = r
            if not ol:
                continue
            cl: dict[Any, BySeed] = defaultdict(dict)  # hold → {seed: closed-loop row}
            for r in rows(tp, f"trpol_tau{tau}_op{op}_"):
                cl[r["sweep"]][r["seed"]] = r
            te: dict[Any, BySeed] = defaultdict(dict)  # hold → {seed: test row}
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
            same20 = count(
                ol[s][20]["leaderDamage"] == ol[s]["factual"]["leaderDamage"]
                and ol[s][20]["time"] == ol[s]["factual"]["time"]
                for s in seeds
            )
            factual_cl = count(
                ol[s]["factual"]["leaderDamage"] == cl[20][s]["leaderDamage"]
                and ol[s]["factual"]["time"] == cl[20][s]["time"]
                for s in seeds
            )
            olad: Record = {
                a: np.array([J(ol[s][a]) - J(ol[s]["factual"]) for s in seeds]) for a in ("ignore", 5)
            }
            clad: Record = {
                "ignore": np.array([J(pol0[s]) - J(cl[20][s]) for s in seeds]),
                5: np.array([J(cl[5][s]) - J(cl[20][s]) for s in seeds]),
            }
            ts = sorted(set(test0) & set(te[20]) & set(te[5]))
            tj: dict[Arm, float] = {
                "ignore": mean([J(test0[s]) for s in ts]),
                5: mean([J(te[5][s]) for s in ts]),
                20: mean([J(te[20][s]) for s in ts]),
            }
            cells[(tau, op)] = Cell(
                seeds=seeds,
                olad=olad,
                clad=clad,
                tj=tj,
                same20=same20,
                factual_cl=factual_cl,
                ovr=mean([ol[s]["factual"]["overrides"] for s in seeds]),
            )
    return cells


def part_a(cells: dict[tuple[int, int], Cell]) -> None:
    """Print part A: open-loop vs closed-loop estimates per cell, their calibration, and the chosen policies.

    Per cell and arm: both records' mean advantage (± Z975 SE), the test effect and the per-engagement
    correlation of the two records. Then calibration lines (estimate → test effect, and open vs closed), and
    the mean test J of the hold policy each record would choose from all training engagements.
    """
    print(
        "\nA. Open-loop (recorded pilot inputs replayed) vs closed-loop (pilot and operator react)"
        " trust estimates, training seeds"
    )
    pairs_ol, pairs_cl, pairs_seed = [], [], []  # (estimate, test effect) and (open-loop, closed-loop)
    for (tau, op), c in sorted(cells.items(), key=lambda kv: kv[0]):
        n = len(c.seeds)
        print(
            f"   τ = {tau}, {OPS[op]:<12} n = {n}, {c.ovr:.1f} overrides/engagement;"
            f" checks: 20 s replay == recorded {c.same20}/{n}, recorded == closed-loop run {c.factual_cl}/{n}"
        )
        for a in ("ignore", 5):
            mo, so = mse(c.olad[a])
            mc, sc = mse(c.clad[a])
            tt = c.tj[a] - c.tj[20]  # measured test effect of the arm
            r = (
                float(np.corrcoef(c.olad[a], c.clad[a])[0, 1])
                if np.std(c.olad[a]) and np.std(c.clad[a])
                else float("nan")
            )
            print(
                f"      {str(a) + (' s' if a == 5 else ''):<7} open-loop {mo:+6.1f} ± {Z975 * so:4.1f}"
                f"   closed-loop {mc:+6.1f} ± {Z975 * sc:4.1f}   test {tt:+6.1f} "
                f"  per-engagement r(open, closed) {r:+.2f}"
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
            f"   calibration, {name:<36} slope {b:.2f}, intercept {a0:+.1f}, r = {r:+.2f}"
            f" ({len(pr)} cell-arms)"
        )

    # Policies chosen from each record, scored on the test seeds
    print(
        "\n   Hold policy chosen from each record (all 400 training engagements), mean test J over operators:"
    )
    for tau_or_all in (0, 2, 5, "all"):
        cs = [c for (t, op), c in cells.items() if tau_or_all == "all" or t == tau_or_all]
        if not cs:
            continue
        print(
            f"      τ = {tau_or_all}: open-loop record {test_j(cs, lambda c: pick(c, 'olad')):6.1f}"
            f"   closed-loop record {test_j(cs, lambda c: pick(c, 'clad')):6.1f}   "
            f"always 20 s {test_j(cs, lambda c: 20):6.1f}"
            f"   always ignore {test_j(cs, lambda c: 'ignore'):6.1f}"
            f"   hindsight {test_j(cs, lambda c: c.best()):6.1f}"
        )


def part_b(cells: dict[tuple[int, int], Cell]) -> None:
    """Print part B: simulated study participants choosing a per-person hold policy from k early trials.

    Each simulated participant has one operator type and k training engagements drawn at random (600 per
    type and k, from NumPy's default_rng(5)), scored open-loop. Policies: per-person (raw
    means), per-person shrunk (empirical Bayes across persons), one policy for all (the population's best
    arm) and always 20 s. Each is scored by the expected test J of the arm chosen and its regret against the
    type's best arm.
    """
    print(
        "\nB. Simulated participants (one operator type each; k early trials scored open-loop);"
        " mean expected J on later trials, and regret vs each type's best arm"
    )
    rng = np.random.default_rng(5)
    for tau in (0, 2, 5):
        cs = {op: cells[(tau, op)] for op in OPS if (tau, op) in cells}
        if len(cs) < 3:
            continue
        best = {op: c.best() for op, c in cs.items()}
        for k in (3, 6, 12, 24):
            # (operator type, indices of the person's k scored engagements), 600 rounds over the three types.
            persons = [
                (op, rng.choice(len(c.seeds), k, replace=False)) for _ in range(600) for op, c in cs.items()
            ]
            # One row per simulated participant: the open-loop advantages of their k scored trials, per arm.
            X = {a: np.stack([cs[op].olad[a][idx] for op, idx in persons]) for a in ("ignore", 5)}
            mu = {a: X[a].mean(axis=1) for a in X}
            means: list[dict[Arm, float]] = [{a: float(mu[a][i]) for a in X} for i in range(len(persons))]
            # Empirical Bayes across persons, per arm: shrink each person's mean toward the population mean.
            # The between-person variance B is the variance of the person means less the within-person part.
            post: Posterior = []
            for a in ("ignore", 5):
                pm = mean(mu[a])
                within = mean(X[a].var(axis=1, ddof=1) / k)
                B = max(0.0, var(mu[a]) - within)
                post.append((a, pm, B, within))

            pop_arm = min(ARMS, key=lambda a: 0.0 if a == 20 else mean([x[a] for x in means]))
            # The arm each simulated participant ends up with under each policy (one entry per person).
            shrunk = [choice(m, "shrunk", post) for m in means]
            arms: dict[str, list[Arm]] = {
                "per-person": [choice(m, "raw", post) for m in means],
                "per-person shrunk": shrunk,
                "one policy for all": [pop_arm] * len(persons),
                "always 20 s": [20] * len(persons),
            }
            res = {}  # policy → (mean expected J, mean regret)
            for name, chosen in arms.items():
                Js = [cs[op].tj[arm] for arm, (op, _) in zip(chosen, persons)]
                regs = [cs[op].tj[arm] - cs[op].tj[best[op]] for arm, (op, _) in zip(chosen, persons)]
                res[name] = (mean(Js), mean(regs))
            right = mean([arm == best[op] for arm, (op, _) in zip(shrunk, persons)])
            print(
                f"   τ = {tau}, k = {k:>2}: "
                + "   ".join(f"{n} {v[0]:6.1f} (+{v[1]:.1f})" for n, v in res.items())
                + f"   shrunk picks the type's best arm {right:.0%}"
            )


def validate(hd: str, tp: str, lam: float = 10.0) -> None:
    """Check that open-loop counterfactuals of recorded fights predict closed-loop branch results.

    hd: open-loop runs (recorded pilot inputs replayed with each override arm); tp: the closed-loop
    policy runs and test runs of the pooled trust experiment, same seeds. Part A prints, per τ and
    operator, open-loop and closed-loop advantages of each arm, their calibration against the test
    effects, and the hold policy each record would choose. Part B simulates participants who score k
    early trials open-loop and choose a per-person hold policy.
    """

    def J(r: Row) -> float:
        """Return the cost of one fight: pilot damage + λ · drones lost."""
        return float(r["leaderDamage"] + lam * r["dronesLost"])

    cells = load_cells(hd, tp, J)
    print(
        f"J = pilot damage + {lam:g} × drones lost."
        " d = J(arm) − J(as recorded, 20 s hold); negative = the arm would have been better."
    )
    part_a(cells)
    part_b(cells)


def bundles(path: str, lam: float = 10.0) -> None:
    """Print open-loop counterfactuals of human study bundles (counterfactuals.json from the study page).

    Per participant: whether the replays reproduce the recorded trials, d = J(counterfactual) − J(as flown)
    for removing the wing orders (trials with commands) and for holding orders 5 s (adaptive trials), and
    the hold policy with the lowest mean d (20 s, the default, at d = 0).
    """

    def J(r: Row) -> float:
        """Return the cost of one replay: pilot damage + λ · drones lost."""
        return float(r["damage"] + lam * r["dronesLost"])

    data = read_json(path)
    rows_ = [r for b in data for r in (b if isinstance(b, list) else [])]  # every bundle's trials
    by: dict[str, list[Row]] = defaultdict(list)  # participant → trials
    for r in rows_:
        by[r["participant"]].append(r)
    print(
        f"{len(by)} participants, {len(rows_)} trials."
        " d = J(counterfactual) − J(as flown); negative = it would have been better."
    )
    for p, rs in sorted(by.items()):
        ok = all(r["same"].get("verified") is not False for r in rs)
        di = [J(r["drop"]) - J(r["factual"]) for r in rs if r["commands"]]
        d5 = [J(r["hold5"]) - J(r["factual"]) for r in rs if r["commands"] and r["autonomy"] == "adaptive"]

        def f(x: list[float]) -> str:
            """Return '+m (n=N)' for the mean of x, or a dash if x is empty."""
            return f"{mean(x):+6.1f} (n={len(x)})" if x else "   —"

        arm = min(
            (("ignore", mean(di) if di else 0.0), (5, mean(d5) if d5 else 0.0), (20, 0.0)),
            key=lambda t: t[1],
        )[0]
        print(
            f"   {p:<10} replays reproduce: {'yes' if ok else 'NO'};  removing the wing orders {f(di)};"
            f"  holding orders 5 s (adaptive trials) {f(d5)};  suggested hold policy: {arm}"
        )


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "validate":
        validate(a[1], a[2], float(a[3]) if len(a) > 3 else 10.0)
    elif a and a[0] == "bundles":
        bundles(a[1], float(a[2]) if len(a) > 2 else 10.0)
    else:
        print(__doc__)
