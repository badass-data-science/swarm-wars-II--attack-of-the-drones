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
interval {λ : 2(ℓ_max − max_β ℓ(λ, β)) ≤ χ²₁(0.95) = 3.84}. With deterministic choices the
likelihood is flat over the λ interval consistent with all choices, and the
CI is that interval.

Usage: python3 analysis/revealed_lambda.py {bundles|simulate|design} …

  bundles path/to/*.json                  per-participant revealed vs stated λ
  simulate [design.json|-] [out.json]     parameter-recovery experiment
  design [design.json]                    break-even λ of each attack in the design
"""

import json
import os
import sys
from typing import Any

import numpy as np
from labdata import read_json
from numpy.typing import NDArray
from scipy import stats
from scipy.special import logsumexp

from statkit import count, sign_p

Expected = dict[str, list[float]]
"""One attack's expected outcomes as shown to the operator: {policy: [pilot damage D, drones lost L]}."""
Choice = tuple[Expected, str]
"""One choice: (the expected outcomes shown, the policy chosen)."""
type Grid = NDArray[np.float64]
"""A float array over the λ and/or β grids."""

HERE = os.path.dirname(os.path.abspath(__file__))
POLICIES = ("urgency", "threat", "single")
"""Screen policies in the design's order (urgency split, threat-aware split, single screen)."""
LAM = np.arange(401) / 4  # λ grid 0–100
BETA = np.array([0.005 * 1.25**i for i in range(40)] + [1e3])  # β grid 0.005–30, plus ≈ deterministic
BANDS = (6.5, 21)  # pooled break-evens (docs/FINDINGS.md §13)
CHI2_95 = float(stats.chi2.ppf(0.95, 1))
"""95% quantile of χ² with 1 df (3.8415; SciPy): the profile-likelihood cut."""


def band(lam: float) -> str:
    """Return the best split policy for drone value λ under the shipped breaks: urgency, threat or single."""
    return "urgency" if lam < BANDS[0] else "threat" if lam < BANDS[1] else "single"


def log_probs(exp: Expected, lam: Grid, beta: Grid) -> Grid:
    """Return the log choice probabilities of each policy of one attack on a grid: an array (policy, λ, β).

    The policies are those of `exp` ({policy: [D, L]}) in their order; lam and beta are 1-d arrays of λ and
    β values. log P = u − logsumexp(u) over policies, with utility u = −β·(D + λ·L).
    """
    D = np.array([exp[p][0] for p in exp], dtype=float)[:, None, None]
    L = np.array([exp[p][1] for p in exp], dtype=float)[:, None, None]
    u = -beta[None, None, :] * (D + lam[None, :, None] * L)
    return u - logsumexp(u, axis=0)


def loglik(choices: list[Choice], lam: Grid = LAM, beta: Grid = BETA) -> Grid:
    """Return the log-likelihood of the choices at every (λ, β) of the grid: an array (λ, β).

    Choices are independent, so their log-probabilities add.
    """
    ll = np.zeros((len(lam), len(beta)))
    for exp, k in choices:
        ll += log_probs(exp, lam, beta)[list(exp).index(k)]
    return ll


def profile_interval(prof: Grid) -> tuple[float, float, float]:
    """Return (λ̂, low, high) from a profile log-likelihood over LAM.

    λ̂ is the middle of the maximising λ values (the likelihood can be flat over an interval) and [low, high]
    the outermost grid values of {λ : 2(ℓ_max − ℓ(λ)) ≤ χ²₁(0.95) = 3.84}.
    """
    mx = prof.max()
    best = LAM[prof >= mx - 1e-6]
    inside = LAM[2 * (mx - prof) <= CHI2_95]
    return float((best[0] + best[-1]) / 2), float(inside[0]), float(inside[-1])


def estimate(choices: list[Choice]) -> dict[str, Any]:
    """Return the profile-likelihood estimate of λ: dict(lam, lo, hi, beta, upper_open, lower_open).

    beta is the β grid value that maximises the likelihood at λ̂; upper_open / lower_open flag an interval
    that reaches the end of the λ grid (the data do not bound λ on that side).
    """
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


def breakeven(exp: Expected) -> list[tuple[float, str]]:
    """Return [(λ from, best policy)] along the λ grid: where the J-optimal policy of one attack changes.

    Ties go to the first policy of exp.
    """
    names = list(exp)
    J = np.array([[exp[p][0] for p in names]]) + LAM[:, None] * np.array([[exp[p][1] for p in names]])
    b = J.argmin(axis=1)
    change = np.flatnonzero(np.concatenate(([True], b[1:] != b[:-1])))
    return [(float(LAM[i]), names[b[i]]) for i in change]


def load_design(path: str | None = None) -> dict[str, Any]:
    """Return the revealed-λ attack design (default: analysis/revealed_design.json).

    Its conditions each have an id and the expected outcomes {policy: [D, L]} shown to the operator.
    """
    return read_json(path or os.path.join(HERE, "revealed_design.json"))


def cmd_design(path: str | None = None) -> None:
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


def simulate_choices(
    design: dict[str, Any], lam: float, beta: float, blocks: int, rng: np.random.Generator
) -> list[Choice]:
    """Return the simulated choices of a participant with true drone value lam and choice sharpness beta.

    For each block and attack, the policy is drawn by a logit over −β·J(lam) (the best one if beta is ∞), as
    [(expected outcomes, policy)] in block-major order. Each logit choice uses one uniform draw from rng.
    """
    E = np.array([[c["expected"][p] for p in POLICIES] for c in design["conditions"]], dtype=float)
    J = E[..., 0] + lam * E[..., 1]  # (attack, policy)
    if beta == np.inf:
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
            # one uniform draw per choice from the seeded stream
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

    def __init__(self, design: dict[str, Any]) -> None:
        """Precompute the log-probability of each policy choice: an array (condition, policy, λ, β)."""
        self.tab = np.stack(
            [log_probs({p: c["expected"][p] for p in POLICIES}, LAM, BETA) for c in design["conditions"]]
        )
        self.cache: dict[tuple[tuple[int, ...], ...], dict[str, Any]] = {}  # counts → estimate

    def estimate(self, counts: tuple[tuple[int, ...], ...]) -> dict[str, Any]:
        """Return the λ estimate (lam, lo, hi, upper_open) for choice counts, cached by counts.

        counts: tuple over attacks of (n_urgency, n_threat, n_single). The log-likelihood is
        Σ n · log P, so only the counts matter, not the order of the choices.
        """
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


def _sim_cell(args: tuple[str | None, float, float, int, int, int]) -> dict[str, Any]:
    """Return one parameter-recovery cell (a multiprocessing worker): `reps` participants at (lam, beta).

    args = (design path, λ, β, blocks, reps, RNG seed). The result holds the median and quartiles of the λ
    estimates, the interval coverage, the share in the right policy band, the median interval width and the
    share with an open upper bound.
    """
    path, lam, beta, blocks, reps, seed = args
    d = load_design(path)
    fl = FastLik(d)
    rng = np.random.default_rng(seed)
    ests = []
    for _ in range(reps):
        ch = simulate_choices(d, lam, beta, blocks, rng)
        counts = [[0, 0, 0] for _ in d["conditions"]]
        for i, (_, k) in enumerate(ch):
            counts[i % len(d["conditions"])][POLICIES.index(k)] += 1
        ests.append(fl.estimate(tuple(tuple(c) for c in counts)))
    lh = sorted(e["lam"] for e in ests)

    def q(f: float) -> float:
        """Return the f-quantile of the λ estimates (the order statistic at ⌊f·reps⌋)."""
        return lh[min(reps - 1, int(f * reps))]

    return {
        "lam": lam,
        "beta": beta,
        "choices": blocks * len(d["conditions"]),
        "median": q(0.5),
        "q25": q(0.25),
        "q75": q(0.75),
        "cover": count(e["lo"] <= lam <= e["hi"] for e in ests) / reps,
        "band": count(band(e["lam"]) == band(lam) for e in ests) / reps,
        "width": np.median([e["hi"] - e["lo"] for e in ests]),
        "open": count(e["upper_open"] for e in ests) / reps,
    }


def cmd_simulate(path: str | None = None, reps: int = 200, out: str | None = None) -> list[dict[str, Any]]:
    """Run the parameter-recovery experiment: how well the design recovers λ for a grid of true λ and β.

    Cells cross 1, 2 or 4 blocks with β ∈ {∞, 0.3, 0.1, 0.03} and seven true λ; cell i is seeded 1000·i + 7,
    so the table does not depend on the number of worker processes. Prints the table, optionally writes it
    to `out` (β = ∞ as null), and returns the rows.
    """
    from multiprocessing import Pool

    d = load_design(path)
    lams = [2, 4.5, 8, 10, 15, 30, 60]
    betas = [np.inf, 0.3, 0.1, 0.03]
    cells = [
        (path, lam, b, k, reps, 1000 * i + 7)
        for i, (k, b, lam) in enumerate((k, b, lam) for k in (1, 2, 4) for b in betas for lam in lams)
    ]
    with Pool() as pool:
        rows = pool.map(_sim_cell, cells)
    print(
        f"Parameter recovery: {len(d['conditions'])} attacks per block,"
        f" {reps} simulated logit operators per cell (seeded)"
    )
    print(
        "  true λ     β  choices   median λ̂ [IQR]          CI covers λ   band correct"
        "   CI width   CI open above"
    )
    for r in rows:
        bs = "det" if r["beta"] == np.inf else f"{r['beta']:g}"
        print(
            f"  {r['lam']:>6} {bs:>5} {r['choices']:>8}"
            f"   {r['median']:6.1f} [{r['q25']:5.1f},{r['q75']:5.1f}]"
            f"       {r['cover']:6.0%} "
            f"       {r['band']:6.0%}       {r['width']:6.1f}     {r['open']:5.0%}"
        )
    if out:
        with open(out, "w") as fh:
            json.dump([{**r, "beta": None if r["beta"] == np.inf else r["beta"]} for r in rows], fh, indent=1)
    return rows


def cmd_bundles(paths: list[str]) -> None:
    """Print the revealed λ of each participant in revealed-drone-value study bundles, against their stated λ.

    Then, over participants with a stated λ: how often it lies inside the revealed interval, and a sign test
    of stated above vs below.
    """
    parts: dict[
        str, tuple[list[Choice], list[float], list[str]]
    ] = {}  # participant → (choices, stated, policies)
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
        f"{'participant':<12} {'choices':<40} {'revealed λ̂ [95% CI]':<28} {'β̂':>7}"
        f" {'stated λ (median)':>18}  band revealed / stated"
    )
    diffs: list[tuple[dict[str, Any], float]] = []  # (estimate, stated median λ)
    for pid, (ch, stated, pol) in sorted(parts.items()):
        e = estimate(ch)
        s = np.median(stated) if stated else None
        ci = f"{e['lam']:.1f} [{e['lo']:.1f}, {e['hi']:.1f}{'+' if e['upper_open'] else ''}]"
        print(
            f"{pid:<12} {' '.join(x[0].upper() for x in pol):<40} {ci:<28}"
            f" {e['beta']:7.3f} {('—' if s is None else f'{s:.0f}'):>18}"
            f"  {band(e['lam'])} / {band(s) if s is not None else '—'}"
        )
        if s is not None:
            diffs.append((e, s))
    if len(diffs) >= 2:
        inside = count(e["lo"] <= s <= e["hi"] for e, s in diffs)
        above = count(s > e["hi"] for e, s in diffs)
        below = count(s < e["lo"] for e, s in diffs)
        pval = sign_p(above, below)
        print(
            f"\nStated λ inside the revealed CI for {inside}/{len(diffs)} participants;"
            f" above {above}, below {below} (sign test p = {pval:.3f})."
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
