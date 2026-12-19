"""Analysis layer (pandas, SciPy): frames from lab results and paired statistics.

Checked against the lab's own statistics and on constructed data.
"""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from swarmwars import analysis as an
from swarmwars.lab import Lab
from swarmwars.research.experiment import mcnemar_exact, wilson


def fake(cells: dict[str, list[tuple[str, float]]]) -> pd.DataFrame:
    """Return a trials frame from {cell: [(outcome, leaderDamage) per seed]}."""
    rows = []
    for cell, vals in cells.items():
        for i, (outcome, dmg) in enumerate(vals):
            rows.append(
                {
                    "seed": 1001 + i,
                    "cell": cell,
                    "outcome": outcome,
                    "leaderDamage": dmg,
                    "win": outcome == "win",
                    "loss": outcome == "loss",
                }
            )
    df = pd.DataFrame(rows)
    df["cell"] = pd.Categorical(df["cell"], categories=list(cells), ordered=True)
    return df


class TestStatistics(unittest.TestCase):
    """SciPy statistics agree with the lab's and with known values."""

    def test_wilson_matches_lab(self) -> None:
        """Wilson CI matches the lab's formula (z = 1.96 there, the exact normal quantile here)."""
        for k, n in ((0, 10), (5, 10), (17, 40)):
            for a, b in zip(an.wilson_ci(k, n), wilson(k, n)):
                self.assertAlmostEqual(a, b, places=3)

    def test_mcnemar_matches_lab(self) -> None:
        """Exact McNemar p equals the lab's."""
        df = fake(
            {"A": [("win", 0.0)] * 6 + [("loss", 0.0)] * 4, "B": [("loss", 0.0)] * 5 + [("win", 0.0)] * 5}
        )
        r = an.compare_rates(df, "win").iloc[0]
        self.assertEqual((r["baseOnly"], r["condOnly"]), (5, 4))  # A only: seeds 1–5; B only: seeds 7–10
        self.assertAlmostEqual(r["p_mcnemar"], mcnemar_exact(5, 4), places=12)

    def test_paired_compare(self) -> None:
        """Paired differences: mean, t-interval, tests and a bootstrap interval.

        The t-interval uses the exact quantile; the bootstrap interval is around the mean.
        """
        a = [10.0, 0.0, 30.0, 5.0, 0.0, 12.0, 8.0, 40.0]
        b = [x - d for x, d in zip(a, [4, 0, 9, 1, 0, 6, 2, 10])]
        df = fake({"base": [("win", x) for x in a], "cond": [("win", x) for x in b]})
        r = an.compare(df, "leaderDamage", n_boot=2000).iloc[0]
        d = np.array(b) - np.array(a)
        self.assertEqual(r["n"], 8)
        self.assertAlmostEqual(r["mean"], d.mean(), places=12)
        self.assertAlmostEqual(r["t_hi"] - r["mean"], 2.364624 * d.std(ddof=1) / np.sqrt(8), places=5)
        self.assertAlmostEqual(r["p_t"], 0.0245466, places=6)  # t = −2.91 on 7 df
        self.assertLess(r["p_wilcoxon"], 0.05)
        self.assertTrue(r["boot_lo"] < r["mean"] < r["boot_hi"])
        again = an.compare(df, "leaderDamage", n_boot=2000).iloc[0]
        self.assertEqual(
            (r["boot_lo"], r["boot_hi"]), (again["boot_lo"], again["boot_hi"]), "seeded: reproducible"
        )


class TestFrames(unittest.TestCase):
    """Frames from a real (short) lab run."""

    def test_frames(self) -> None:
        """trials_frame flattens results; group, decision and rate tables line up with the trials."""
        lab = Lab(
            "drones=0,4&orders=autoScreen&seeds=2&raiders=2&locusts=8&maxTime=20&set=swarmAxes:2", jobs=1
        )
        lab.run()
        df = lab.frame()
        self.assertEqual(list(df["cell"].cat.categories), ["0 drones", "4 drones autoScreen/ideal"])
        self.assertEqual(len(df), 4)
        for col in (
            "leaderDamage",
            "shots_blue",
            "orderTime_screen",
            "ooda_order",
            "wing_polarization",
            "nGroups",
            "win",
        ):
            self.assertIn(col, df.columns)
        self.assertNotIn("decisions", df.columns)
        g = an.groups_frame(lab.trials)
        self.assertEqual(len(g), int(df["nGroups"].sum()))
        n_decisions = int(np.sum([len(t["decisions"]) for t in lab.trials]))
        self.assertEqual(len(an.decisions_frame(lab.trials)), n_decisions)
        self.assertEqual(an.rates(df)["n"].tolist(), [2, 2])
        self.assertEqual(an.compare(df, "leaderDamage")["n"].tolist(), [2])
        self.assertEqual(an.summary(df)["n"].tolist(), [2, 2])


if __name__ == "__main__":
    unittest.main()
