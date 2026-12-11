#!/usr/bin/env python3
"""Revealed value of drones (NumPy, SciPy).

Before each trial of the `revealed-drone-value` study protocol the operator
chooses a screen policy k ∈ {urgency, threat, single}, shown with its expected
pilot damage D_kc and drones lost L_kc for that attack c. Random-utility
(multinomial logit) model of the choice:

    P(k | c; λ, β) = exp(−β·J_kc(λ)) / Σ_j exp(−β·J_jc(λ)),   J_kc(λ) = D_kc + λ·L_kc

λ ≥ 0 is the operator's value of one drone in pilot damage points; β > 0 is
choice precision (β → ∞: always the option with the lowest J). Estimation is
by maximum likelihood on a grid; the 95% CI for λ is the profile-likelihood
interval {λ : 2(ℓ_max − max_β ℓ(λ, β)) ≤ 3.84}. With deterministic choices the
likelihood is flat over the λ interval consistent with all choices, and the
CI is that interval.

  python3 analysis/revealed_lambda.py bundles path/to/*.json     # per-participant revealed vs stated λ
  python3 analysis/revealed_lambda.py simulate [design.json|-] [out.json]   # parameter-recovery experiment
  python3 analysis/revealed_lambda.py design [design.json]       # break-even λ of each attack in the design
"""

import json
import math
import os
import random
import sys

import numpy as np
from scipy.special import logsumexp

from statkit import sign_p


def read_json(path):
    """Parse the JSON file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return json.load(fh)


HERE = os.path.dirname(os.path.abspath(__file__))
POLICIES = ("urgency", "threat", "single")
LAM = np.arange(401) / 4  # λ grid 0–100
BETA = np.array([0.005 * 1.25**i for i in range(40)] + [1e3])  # β grid 0.005–30, plus ≈ deterministic
BANDS = (6.5, 21)  # pooled break-evens (docs/FINDINGS.md §13)
CHI2_95 = 3.841


def band(lam):
    """Best split policy for drone value λ under the shipped breaks: 'urgency', 'threat' or 'single'."""
    return "urgency" if lam < BANDS[0] else "threat" if lam < BANDS[1] else "single"


def log_probs(exp, lam, beta):
    """Log choice probabilities of each policy of one attack on a grid: an array (policy, λ, β) for the policies
    of `exp` ({policy: [D, L]}) in their order, λ values lam and β values beta (1-d arrays).
    """
    D = np.array([exp[p][0] for p in exp], dtype=float)[:, None, None]
    L = np.array([exp[p][1] for p in exp], dtype=float)[:, None, None]
    u = -beta[None, None, :] * (D + lam[None, :, None] * L)
    return u - logsumexp(u, axis=0)


def loglik(choices, lam=LAM, beta=BETA):
    """Log-likelihood of the choices (a list of (expected {policy: [D, L]}, chosen policy)) at every (λ, β) of the
    grid: an array (λ, β).
    """
    ll = np.zeros((len(lam), len(beta)))
    for exp, k in choices:
        ll += log_probs(exp, lam, beta)[list(exp).index(k)]
    return ll


def profile_interval(prof):
    """From a profile log-likelihood over LAM: (λ̂, low, high), λ̂ the middle of the maximising λ values and the
    interval {λ : 2(ℓ_max − ℓ(λ)) ≤ 3.84}.
    """
    mx = prof.max()
    best = LAM[prof >= mx - 1e-6]
    inside = LAM[2 * (mx - prof) <= CHI2_95]
    return float((best[0] + best[-1]) / 2), float(inside[0]), float(inside[-1])


def estimate(choices):
    """Profile-likelihood estimate of λ. Returns dict(lam, lo, hi, beta, upper_open, lower_open)."""
    lam, lo, hi = profile_interval(loglik(choices).max(axis=1))
    bbest = float(BETA[np.argmax(loglik(choices, np.array([lam]))[0])])
    return {
        "lam": lam,
        "lo": lo,
        "hi": hi,
        "beta": bbest,
        "upper_open": hi >= LAM[-1],
        "lower_open": lo <= LAM[0],
    }


def breakeven(exp):
    """Break-even λ between the non-dominated policies of one attack, and the best policy on each side."""
    names = list(exp)
    J = np.array([[exp[p][0] for p in names]]) + LAM[:, None] * np.array([[exp[p][1] for p in names]])
    b = J.argmin(axis=1)
    change = np.flatnonzero(np.concatenate(([True], b[1:] != b[:-1])))
    return [(float(LAM[i]), names[b[i]]) for i in change]


def load_design(path=None):
    """Read the revealed-λ attack design (default: analysis/revealed_design.json)."""
    return read_json(path or os.path.join(HERE, "revealed_design.json"))


def cmd_design(path=None):
    """Print each attack's expected pilot damage / drones lost per policy and its break-even λ values."""
    d = load_design(path)
    print("Attack design: expected pilot damage / drones lost per policy, and where the best policy changes")
    for c in d["conditions"]:
        e = c["expected"]
        segs = breakeven(e)
        print(
            f"  {c['id']:<5} "
            + "  ".join(f"{p} {e[p][0]:>4}/{e[p][1]:<4}" for p in POLICIES)
            + "   best: "
            + ", ".join(f"{b} from λ={lam:g}" for lam, b in segs)
        )


def simulate_choices(design, lam, beta, blocks, rng):
    """Simulate a participant with true drone value lam and choice sharpness beta: for each block and attack, pick a policy by a logit over −J(lam) (the best one if beta is ∞). Returns [(expected outcomes, policy)]."""
    E = np.array([[c["expected"][p] for p in POLICIES] for c in design["conditions"]], dtype=float)
    J = E[..., 0] + lam * E[..., 1]  # (attack, policy)
    if beta == math.inf:
        pick = [[POLICIES[k]] * blocks for k in J.argmin(axis=1)]
        return [
            (c["expected"], pick[i][b]) for b in range(blocks) for i, c in enumerate(design["conditions"])
        ]
    u = -beta * J
    w = np.exp(u - u.max(axis=1, keepdims=True))  # logit weights, unnormalised
    weights, totals = w.tolist(), w.sum(axis=1).tolist()
    out = []
    for _ in range(blocks):
        for i, c in enumerate(design["conditions"]):
            # one uniform draw per choice from the seeded stream, as in the published runs
            r = rng.random() * totals[i]
            k = POLICIES[-1]
            for p, wp in zip(POLICIES, weights[i]):
                r -= wp
                if r <= 0:
                    k = p
                    break
            out.append((c["expected"], k))
    return out


class FastLik:
    """Log-likelihood from choice counts per (attack, policy), using a precomputed log-P table."""

    def __init__(self, design):
        """Precompute the log-probability of each policy choice for every (condition, λ grid, β grid) cell: an
        array (condition, policy, λ, β).
        """
        self.tab = np.stack(
            [log_probs({p: c["expected"][p] for p in POLICIES}, LAM, BETA) for c in design["conditions"]]
        )
        self.cache = {}

    def estimate(self, counts):
        """counts: tuple over attacks of (n_urgency, n_threat, n_single)."""
        if counts in self.cache:
            return self.cache[counts]
        ll = np.zeros((len(LAM), len(BETA)))
        for ci, cc in enumerate(counts):
            for ki, n in enumerate(cc):
                if n:
                    ll += n * self.tab[ci, ki]
        lam, lo, hi = profile_interval(ll.max(axis=1))
        r = {"lam": lam, "lo": lo, "hi": hi, "upper_open": hi >= LAM[-1]}
        self.cache[counts] = r
        return r


def _sim_cell(args):
    """One parameter-recovery cell (worker for multiprocessing): simulate `reps` participants at (lam, beta) and return the median and quartiles of the λ estimates, interval coverage, the share in the right policy band, the median interval width and the share with an open upper bound."""
    path, lam, beta, blocks, reps, seed = args
    d = load_design(path)
    fl = FastLik(d)
    rng = random.Random(seed)
    ests = []
    for _ in range(reps):
        ch = simulate_choices(d, lam, beta, blocks, rng)
        counts = [[0, 0, 0] for _ in d["conditions"]]
        for i, (_, k) in enumerate(ch):
            counts[i % len(d["conditions"])][POLICIES.index(k)] += 1
        ests.append(fl.estimate(tuple(tuple(c) for c in counts)))
    lh = sorted(e["lam"] for e in ests)

    def q(f):
        return lh[min(reps - 1, int(f * reps))]

    return {
        "lam": lam,
        "beta": beta,
        "choices": blocks * len(d["conditions"]),
        "median": q(0.5),
        "q25": q(0.25),
        "q75": q(0.75),
        "cover": sum(e["lo"] <= lam <= e["hi"] for e in ests) / reps,
        "band": sum(band(e["lam"]) == band(lam) for e in ests) / reps,
        "width": np.median([e["hi"] - e["lo"] for e in ests]),
        "open": sum(e["upper_open"] for e in ests) / reps,
    }


def cmd_simulate(path=None, reps=200, out=None):
    """Parameter-recovery experiment: how well the design recovers λ for a grid of true λ and β. Prints the table and optionally writes it to `out`; returns the rows."""
    from multiprocessing import Pool

    d = load_design(path)
    lams = [2, 4.5, 8, 10, 15, 30, 60]
    betas = [math.inf, 0.3, 0.1, 0.03]
    cells = [
        (path, lam, b, k, reps, 1000 * i + 7)
        for i, (k, b, lam) in enumerate((k, b, lam) for k in (1, 2, 4) for b in betas for lam in lams)
    ]
    with Pool() as pool:
        rows = pool.map(_sim_cell, cells)
    print(
        f"Parameter recovery: {len(d['conditions'])} attacks per block, {reps} simulated logit operators per cell (seeded)"
    )
    print(
        "  true λ     β  choices   median λ̂ [IQR]          CI covers λ   band correct   CI width   CI open above"
    )
    for r in rows:
        bs = "det" if r["beta"] == math.inf else f"{r['beta']:g}"
        print(
            f"  {r['lam']:>6} {bs:>5} {r['choices']:>8}   {r['median']:6.1f} [{r['q25']:5.1f},{r['q75']:5.1f}]       {r['cover']:6.0%}        {r['band']:6.0%}       {r['width']:6.1f}     {r['open']:5.0%}"
        )
    if out:
        with open(out, "w") as fh:
            json.dump(
                [{**r, "beta": None if r["beta"] == math.inf else r["beta"]} for r in rows], fh, indent=1
            )
    return rows


def cmd_bundles(paths):
    """Revealed λ of each participant in revealed-drone-value study bundles, against their stated λ."""
    parts = {}
    for p in paths:
        b = read_json(p)
        if b.get("kind") != "starfighter-study" or not b.get("protocol", {}).get("choosePolicy"):
            print(f"skip {p}: not a revealed-drone-value bundle")
            continue
        ch = [(t["shown"] or t["condition"]["expected"], t["policy"]) for t in b["trials"] if t.get("policy")]
        stated = [t["droneValue"] for t in b["trials"] if t.get("droneValue") is not None]
        parts[b["participant"]] = (ch, stated, [t["policy"] for t in b["trials"] if t.get("policy")])
    if not parts:
        print("no data")
        return
    print(
        f"{'participant':<12} {'choices':<40} {'revealed λ̂ [95% CI]':<28} {'β̂':>7} {'stated λ (median)':>18}  band revealed / stated"
    )
    diffs = []
    for pid, (ch, stated, pol) in sorted(parts.items()):
        e = estimate(ch)
        s = np.median(stated) if stated else None
        ci = f"{e['lam']:.1f} [{e['lo']:.1f}, {e['hi']:.1f}{'+' if e['upper_open'] else ''}]"
        print(
            f"{pid:<12} {' '.join(x[0].upper() for x in pol):<40} {ci:<28} {e['beta']:7.3f} {('—' if s is None else f'{s:.0f}'):>18}  {band(e['lam'])} / {band(s) if s is not None else '—'}"
        )
        if s is not None:
            diffs.append((e, s))
    if len(diffs) >= 2:
        inside = sum(e["lo"] <= s <= e["hi"] for e, s in diffs)
        above = sum(s > e["hi"] for e, s in diffs)
        below = sum(s < e["lo"] for e, s in diffs)
        p = sign_p(above, below)
        print(
            f"\nStated λ inside the revealed CI for {inside}/{len(diffs)} participants; above {above}, below {below} (sign test p = {p:.3f})."
        )


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(0)
    if a[0] == "bundles":
        cmd_bundles(a[1:])
    elif a[0] == "simulate":
        cmd_simulate(a[1] if len(a) > 1 and a[1] != "-" else None, out=a[2] if len(a) > 2 else None)
    elif a[0] == "design":
        cmd_design(a[1] if len(a) > 1 else None)
