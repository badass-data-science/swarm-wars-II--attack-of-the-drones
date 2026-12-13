"""Identities of the Swarm Lab's research harnesses, on the Python lab (formerly steps of scripts/check.sh).

Each harness re-runs a trial with one thing changed; with a change of zero it must reproduce the factual run:

- override branches (trust calibration): an override that is not actually changed leaves the outcome alone;
- value of tempo: shifting the automation's swarm decision by 0 s;
- decision criticality: holding any automation decision for 0 s;
- the opening hold: a 3 s opening hold equals holding the first decision 3 s.

A plain sweep must also run and print its summary.
"""

from __future__ import annotations

import unittest
from typing import Any

from swarmwars.lab import run_lab, summary_lines

WING = "drones=8&orders=autoScreen&raiders=4&locusts=32&seeds=2"


def _trials(query: str) -> list[dict[str, Any]]:
    """Return the lab's per-trial rows for query (the browser lab's #labtrials, scripts/lab.sh LAB_TRIALS)."""
    rows: list[dict[str, Any]] = run_lab(query)["labtrials"]
    return rows


def _key(r: dict[str, Any], *extra: str) -> tuple[Any, ...]:
    """Return the outcome fields compared between a factual run and its zero-change re-run."""
    return (r["leaderDamage"], r["dronesLost"], r["time"], *(r[k] for k in extra))


class TestLabIdentities(unittest.TestCase):
    """Zero-change re-runs of the lab's harnesses reproduce the factual run."""

    def test_sweep_runs(self) -> None:
        """A plain two-order sweep runs and prints a summary line per cell."""
        out = run_lab("drones=4&orders=defend,screen&seeds=2&raiders=1&locusts=4&maxTime=30")
        self.assertTrue(any("drones= 4 screen" in line for line in summary_lines(out)))

    def test_override_branches(self) -> None:
        """Every override branch whose arm leaves the order unchanged reproduces the factual run."""
        q = f"{WING}&branchOverrides=1&branchArms=20"
        q += "&set=swarmDelay:25,overrideOperator:1,overrideHold:20,openingHold:0"
        r = _trials(q)
        f = {x["seed"]: x for x in r if x["k"] == -1}
        b = [x for x in r if x["k"] >= 0]
        self.assertTrue(b)
        for x in b:
            self.assertEqual(_key(x, "outcome"), _key(f[x["seed"]], "outcome"))

    def test_tempo_shift_zero(self) -> None:
        """Shifting the automation's swarm decision by 0 s reproduces the factual run and its OODA order."""
        r = _trials(f"{WING}&maxTime=90&tempoShift=0&set=swarmDelay:25")
        f = {x["seed"]: x for x in r if x["dt"] is None}
        z = [x for x in r if x["dt"] == 0]
        self.assertTrue(z)
        for x in z:
            self.assertEqual(
                _key(x) + (x["ooda"]["order"],), _key(f[x["seed"]]) + (f[x["seed"]]["ooda"]["order"],)
            )

    def test_criticality_zero(self) -> None:
        """Holding any automation decision for 0 s reproduces the factual run."""
        r = _trials(f"{WING}&maxTime=90&criticality=0&set=swarmDelay:25")
        f = {x["seed"]: x for x in r if x["k"] == 0}
        b = [x for x in r if x["k"] > 0]
        self.assertTrue(b)
        for x in b:
            self.assertEqual(_key(x), _key(f[x["seed"]]))

    def test_opening_hold_equals_held_decision(self) -> None:
        """An opening hold of 3 s equals holding the automation's first decision (to attack) 3 s."""
        a = {
            x["seed"]: x
            for x in _trials(f"{WING}&maxTime=60&sweepParam=openingHold&sweepValues=3&set=swarmDelay:25")
        }
        held = _trials(f"{WING}&maxTime=60&criticality=3&set=swarmDelay:25,openingHold:0")
        b = [x for x in held if x["k"] == 1 and x["to"] == "attack"]
        self.assertTrue(b)
        for x in b:
            self.assertEqual(_key(x), _key(a[x["seed"]]))


if __name__ == "__main__":
    unittest.main()
