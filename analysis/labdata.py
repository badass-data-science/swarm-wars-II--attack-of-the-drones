"""Reading Swarm Lab trial rows, and the outcome measures every analysis script shares.

The Swarm Lab (`scripts/lab_py.sh --out`, its labtrials.json; the browser lab before 2026-12-12) writes one
JSON file per batch of trials: a list of rows, one per trial. A row is a flat dict of the trial's settings
and results, for example

    {"seed": 9001, "sweep": 4, "drones": 12, "locusts": 24, "outcome": "win",
     "leaderDamage": 31.5, "dronesLost": 2, "time": 118.2, ...}

`seed` names the random-number streams of the trial and `sweep` the value of the swept option, so two policies
run on the same seeds can be compared trial by trial (common random numbers). Each analysis script names its
batch files by a prefix and reads them with `rows` or `load_by_sweep`.

The outcome measures:

* the cost J(λ) = pilot damage + λ · drones lost (docs/FINDINGS.md §13): λ is how many points of damage to the
  pilot's own ship one drone is worth; the studies report λ = 10 unless they say otherwise;
* pilot lost: the trial ended in the pilot's death (outcome "loss").

It also holds what several studies print the same way: the paired comparison of two arms (`compare`), the
chatter audit of the automation's decision logs (`flipflops`, `audit`) and the screen's lateness (`lateness`).
"""

from __future__ import annotations

import json
import os
from collections import defaultdict
from typing import Any

from statkit import count, mean, mean_ci, sign_p

Row = dict[str, Any]
"""One trial's settings and results, as the Swarm Lab writes them (see the module docstring)."""

BySeed = dict[Any, Row]
"""Rows of one condition keyed by seed (an int), or by (scenario, seed) where a script pools scenarios."""

LAM = 10.0
"""The default drone value λ in J: one drone is worth 10 points of pilot damage."""


def read_json(path: str) -> Any:
    """Return the parsed contents of the JSON file at path."""
    with open(path) as fh:
        return json.load(fh)


def read_text(path: str) -> str:
    """Return the text of the file at path."""
    with open(path) as fh:
        return fh.read()


def json_files(d: str, prefix: str) -> list[str]:
    """Return the paths of the non-empty files DIR/<prefix>*.json, sorted by file name.

    Sorting makes the order of the rows, and so any order-dependent output, the same on every machine; an
    empty file is a batch that was started but has not written its results yet.
    """
    names = sorted(os.listdir(d))
    paths = [os.path.join(d, f) for f in names if f.startswith(prefix) and f.endswith(".json")]
    return [p for p in paths if os.path.getsize(p)]


def rows(d: str, prefix: str) -> list[Row]:
    """Return every row of the batch files DIR/<prefix>*.json, in file order (a missing DIR gives none).

    A file that holds something other than a list (a summary object, say) is skipped.
    """
    out: list[Row] = []
    if not os.path.isdir(d):
        return out
    for path in json_files(d, prefix):
        data = read_json(path)
        if isinstance(data, list):
            out += data
    return out


def by_sweep(rs: list[Row]) -> dict[Any, BySeed]:
    """Return rows grouped by their swept value, then keyed by seed: {sweep: {seed: row}}.

    A later row with the same (sweep, seed) replaces an earlier one: a re-run batch overrides the first run.
    """
    out: dict[Any, BySeed] = defaultdict(dict)
    for r in rs:
        out[r["sweep"]][r["seed"]] = r
    return out


def load_by_sweep(d: str, prefix: str) -> dict[Any, BySeed]:
    """Return the rows of DIR/<prefix>*.json as {sweep value: {seed: row}}, so conditions pair by seed."""
    return by_sweep(rows(d, prefix))


def J(r: Row, lam: float = LAM) -> float:
    """Return the cost of one trial: pilot damage + λ · drones lost (lower is better)."""
    return r["leaderDamage"] + lam * r["dronesLost"]


def lost(r: Row) -> bool:
    """Return whether the pilot was killed in this trial (the run ended in a loss)."""
    return r["outcome"] == "loss"


def fmt_ci(t: tuple[float, float, float], p: int = 1) -> str:
    """Format (mean, low, high) as '+m [+lo, +hi]' with p decimals and explicit signs (for differences)."""
    return f"{t[0]:+.{p}f} [{t[1]:+.{p}f}, {t[2]:+.{p}f}]"


def compare(
    label: str, A: BySeed, B: BySeed, width: int = 40, identical: bool = False
) -> tuple[float, float, float] | None:
    """Print the paired differences a − b over the keys both arms share; return the ΔJ(10) interval.

    Printed: ΔJ(10), Δpilot damage and Δdrones lost with 95% normal-approximation intervals (statkit.mean_ci:
    NaN for fewer than two pairs), and the discordant pilot outcomes (saved: lost in B but not in A; lost: the
    reverse) with an exact sign test. With identical=True it also prints how many pairs had the same J and
    duration. The label is padded to `width` columns. Returns None, printing "no data", if no key is shared.
    """
    pr = [(A[k], B[k]) for k in A if k in B]
    if not pr:
        print(f"   {label:<{width}} no data")
        return None
    dJ = mean_ci([J(a) - J(b) for a, b in pr])
    dD = mean_ci([a["leaderDamage"] - b["leaderDamage"] for a, b in pr])
    dL = mean_ci([a["dronesLost"] - b["dronesLost"] for a, b in pr])
    s = count(lost(b) and not lost(a) for a, b in pr)
    k = count(lost(a) and not lost(b) for a, b in pr)
    same = f"  identical {count(J(a) == J(b) and a['time'] == b['time'] for a, b in pr)}" if identical else ""
    print(
        f"   {label:<{width}} n = {len(pr):4}  ΔJ(10) {fmt_ci(dJ)}  Δdamage {fmt_ci(dD)}"
        f"  Δlost {fmt_ci(dL, 2)}"
        f"  pilot saved/lost {s}/{k} (p = {sign_p(s, k):.3g}){same}"
    )
    return dJ


def flipflops(dec: list[Row], window: float = 5.0) -> list[tuple[str, str]]:
    """Return the flip-flops in a decision log: each a → b followed directly by b → a within `window` s.

    The log is the automation's order changes in time order ({t, from, to}); each flip-flop is returned as
    (a, b).
    """
    out = []
    for x, y in zip(dec, dec[1:]):
        if y["from"] == x["to"] and y["to"] == x["from"] and y["t"] - x["t"] <= window:
            out.append((x["from"], x["to"]))
    return out


def chattering(r: Row) -> bool:
    """Return whether a fight chatters: 3 or more flip-flops in its decision log."""
    return len(flipflops(r.get("decisions") or [])) >= 3


def audit(label: str, rs: list[Row]) -> None:
    """Print a chatter audit of fights rs: decisions and flip-flops per fight, share chattering, top pairs.

    A scenario is flagged if 5% or more of its fights chatter. The three most frequent flip-flop pairs are
    listed without direction (attack↔screen counts both attack → screen → attack and the reverse).
    """
    if not rs:
        print(f"   {label:<34} no data")
        return
    ff = [flipflops(r.get("decisions") or []) for r in rs]
    chat = count(len(f) >= 3 for f in ff)
    kinds: dict[tuple[str, str], int] = defaultdict(int)
    for f in ff:
        for a, b in f:
            lo, hi = sorted((a, b))
            kinds[(lo, hi)] += 1
    top = ", ".join(f"{a}↔{b} {n}" for (a, b), n in sorted(kinds.items(), key=lambda t: -t[1])[:3]) or "—"
    nd = [len(r.get("decisions") or []) for r in rs]
    print(
        f"   {label:<34} n {len(rs):4}  decisions/fight {mean(nd):5.1f} (max {max(nd):3})"
        f"  flip-flops/fight {mean([len(f) for f in ff]):4.2f}"
        f"  chattering {chat / len(rs):5.1%}{'  ← CHATTERS' if chat / len(rs) >= 0.05 else ''}  [{top}]"
    )


def lateness(r: Row) -> float | None:
    """Return when the screen got on station minus the first locust's arrival (s; > 0 is late), or None.

    Both times come from the row's OODA record (row['ooda']: onStation, arrival); None if either is missing.
    """
    o = r.get("ooda") or {}
    if o.get("onStation") is None or o.get("arrival") is None:
        return None
    return float(o["onStation"] - o["arrival"])
