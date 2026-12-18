"""Tests of swarmwars.batchcompare: the statistical comparison of two runs of a Swarm Lab batch."""

from __future__ import annotations

import unittest
from typing import Any

import numpy as np

from swarmwars.batchcompare import bh, cells, compare_rows, fisher, is_trials, paired, summary, welch


def batch(
    seed: int, win: tuple[float, float], time: tuple[float, float], n: int = 200
) -> list[dict[str, Any]]:
    """Return a synthetic trials file: cells sweep 0, 1 on seeds 1..n, with these win rates and mean times."""
    g = np.random.default_rng(seed)
    rows = []
    for sweep, (w, t) in enumerate(zip(win, time)):
        for s in range(1, n + 1):
            rows.append(
                {
                    "seed": s,
                    "drones": 8,
                    "order": "autoScreen",
                    "comms": "ideal",
                    "sweep": sweep,
                    "outcome": "win" if g.random() < w else "loss",
                    "time": float(g.normal(t, 20)),
                    "leaderDamage": float(g.normal(50, 15)),
                    "dronesLost": int(g.integers(0, 5)),
                }
            )
    return rows


class TestBatchCompare(unittest.TestCase):
    """The tests, their pairing and the summary behave as documented."""

    def test_same_distribution_flags_nothing(self) -> None:
        """Two runs drawn from the same distributions give no Benjamini-Hochberg flags."""
        tests = compare_rows(batch(1, (0.6, 0.4), (120, 140)), batch(2, (0.6, 0.4), (120, 140)))
        kinds = {(t["kind"], t["what"]) for t in tests}
        self.assertIn(("effect", "win"), kinds)
        self.assertIn(("rate", "loss"), kinds)
        self.assertEqual(summary(tests)[-1][4], 0)

    def test_shift_is_flagged(self) -> None:
        """A real change in a cell's win rate and time is flagged, in the rate, level and effect tests."""
        tests = compare_rows(batch(1, (0.6, 0.4), (120, 140)), batch(2, (0.6, 0.9), (120, 180)))
        low = {(t["kind"], t["what"]) for t in tests if t["p"] is not None and t["p"] < 1e-6}
        self.assertTrue({("rate", "win"), ("level", "time"), ("effect", "time"), ("effect", "win")} <= low)
        self.assertGreater(summary(tests)[-1][4], 0)

    def test_pairing_and_cells(self) -> None:
        """Cells keep the file's order; paired differences use only the seeds both cells have."""
        rows = batch(3, (0.5, 0.5), (100, 100), n=5)
        c = cells(rows)
        self.assertEqual([k[3] for k in c], [0, 1])
        base, other = c[(8, "autoScreen", "ideal", 0)], dict(c[(8, "autoScreen", "ideal", 1)])
        del other[3]
        d = paired(other, base, "time")
        self.assertEqual(d.size, 4)
        self.assertAlmostEqual(float(d[0]), other[1]["time"] - base[1]["time"])

    def test_undefined_tests(self) -> None:
        """Tests that cannot be computed return None (all wins in both runs, constant values, too few)."""
        self.assertIsNone(fisher(10, 10, 20, 20))
        self.assertIsNone(fisher(0, 10, 0, 20))
        self.assertIsNone(welch(np.ones(5), np.ones(7)))
        self.assertIsNone(welch(np.array([1.0]), np.arange(5.0)))
        self.assertIsNotNone(welch(np.arange(5.0), np.arange(5.0) + 1))

    def test_bh(self) -> None:
        """Benjamini-Hochberg flags the step-up count."""
        self.assertEqual(bh(np.array([0.001, 0.02, 0.04, 0.5])), 2)  # thresholds 0.0125, 0.025, …
        self.assertEqual(bh(np.array([0.001, 0.03, 0.04, 0.5])), 1)
        self.assertEqual(bh(np.array([])), 0)

    def test_is_trials(self) -> None:
        """Only non-empty lists of rows with an outcome are trials files."""
        self.assertTrue(is_trials([{"outcome": "win"}]))
        self.assertFalse(is_trials([]))
        self.assertFalse(is_trials({"outcome": "win"}))
        self.assertFalse(is_trials([{"seed": 1}]))


if __name__ == "__main__":
    unittest.main()
