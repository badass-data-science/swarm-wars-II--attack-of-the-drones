"""Swarm Lab runner: JavaScript-compatible parsing and output formatting, design, and a small end-to-end run.

(Byte-for-byte agreement with the browser lab's recorded output: tests/test_lab_golden.py.)
"""

from __future__ import annotations

import unittest

import numpy as np
from scipy import stats

from swarmwars.core.jsnum import js_json, js_str
from swarmwars.lab import Lab, parse_float, parse_int, run_lab
from swarmwars.research.experiment import SWEEPABLE, mcnemar_exact, paired_diff, wilson


class TestJsFormatting(unittest.TestCase):
    """String(x), JSON.stringify, parseFloat and parseInt as JavaScript has them."""

    def test_js_str(self) -> None:
        """Numbers print as JavaScript prints them (no '.0', exponents only outside 1e-7 … 1e21)."""
        cases = {
            0.1: "0.1",
            1e-7: "1e-7",
            1e-6: "0.000001",
            1e21: "1e+21",
            1e20: "100000000000000000000",
            2.0: "2",
            -0.5: "-0.5",
            1.5e300: "1.5e+300",
            5e-324: "5e-324",
            0.00001: "0.00001",
            -0.0: "0",
            123.456: "123.456",
        }
        for x, s in cases.items():
            self.assertEqual(js_str(x), s, x)

    def test_js_json(self) -> None:
        """NaN and ±∞ become null; keys keep insertion order; no spaces."""
        self.assertEqual(
            js_json({"b": [1.0, np.nan, np.inf, None, True], "a": 'é"'}),
            '{"b":[1,null,null,null,true],"a":"é\\""}',
        )

    def test_parse(self) -> None:
        """The ports of parseFloat and parseInt read the leading number, NaN if there is none."""
        self.assertEqual(parse_float(" 2.5e1x"), 25)
        self.assertEqual(parse_float("-Infinity"), -np.inf)
        self.assertTrue(np.isnan(parse_float("x1")))
        self.assertEqual(parse_int("12.9"), 12)
        self.assertTrue(np.isnan(parse_int("")))


class TestLabDesign(unittest.TestCase):
    """Cells, seeds and ?set= handling."""

    def test_cells_and_seeds(self) -> None:
        """Lab cells and seeds: 0 drones is one cell; seeds and set= follow the query.

        Seeds follow seedBase/seedStride/seedOrder; set= applies SWEEPABLE keys (bad pairs dropped).
        """
        lab = Lab(
            "drones=0,4&orders=defend,attack&comms=ideal,degraded&seeds=3&seedBase=10&seedStride=5&seedOrder=reverse"
            "&set=loss:0.2,bogus:1,flak:x&sweepParam=screenRange&sweepValues=300,500"
        )
        cells = lab.cells()
        self.assertEqual(len(cells), 2 * (1 + 2 * 2))
        self.assertEqual([lab.seed_of(s) for s in lab.seed_idx()], [25, 20, 15])
        self.assertEqual(lab.fixed, [("loss", 0.2)])
        o = lab.trial_opts(cells[-1], 1)
        self.assertEqual(
            (o["screenRange"], o["commsOver"]["loss"], o["commsOver"]["relay"]), (500, 0.2, True)
        )
        with self.assertRaises(ValueError):
            Lab("sweepParam=nope")

    def test_sweepable_sets_known_options(self) -> None:
        """Every SWEEPABLE parameter writes only trial options createTrial knows."""
        from swarmwars.research.experiment import DEFAULTS

        for k, p in SWEEPABLE.items():
            o: dict[str, object] = {}
            p["apply"](o, 1)
            self.assertTrue(set(o) <= set(DEFAULTS), (k, o))


class TestStats(unittest.TestCase):
    """Statistics helpers."""

    def test_stats(self) -> None:
        """Wilson interval, exact McNemar and the paired t-interval on known values."""
        lo, hi = wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=4)
        self.assertAlmostEqual(hi, 0.7634, places=4)
        self.assertAlmostEqual(mcnemar_exact(0, 6), 0.03125, places=12)
        self.assertEqual(mcnemar_exact(0, 0), 1)
        d = paired_diff([1, 2, 3], [2, 4, 6])
        self.assertEqual((d["n"], d["mean"]), (3, 2))
        self.assertAlmostEqual(d["hi"] - d["mean"], float(stats.t.ppf(0.975, 2)) * 1 / np.sqrt(3), places=9)


class TestLabRun(unittest.TestCase):
    """A short run end to end."""

    def test_small_run(self) -> None:
        """Two cells × two seeds give summaries, a paired comparison and four trial rows."""
        out = run_lab("drones=0,2&orders=defend&seeds=2&raiders=2&maxTime=4", jobs=1)
        self.assertEqual([r["n"] for r in out["labresult"]], [2, 2])
        self.assertEqual(out["labpaired"][0]["cell"], "2 drones defend/ideal")
        self.assertEqual(
            [(r["drones"], r["seed"]) for r in out["labtrials"]], [(0, 1001), (0, 1002), (2, 1001), (2, 1002)]
        )


if __name__ == "__main__":
    unittest.main()


class TestSpectateEquivalence(unittest.TestCase):
    """A trial run in a reused host world (the front end spectating) equals the same trial run headless."""

    def test_reused_world(self) -> None:
        """After a combat run in the game's world, a trial hosted there gives the headless trial's result."""
        from swarmwars.entities.player_controller import ScriptedInput
        from swarmwars.game.game import Game
        from swarmwars.research.experiment import Trial

        opts = {"seed": 1003, "drones": 8, "order": "screen", "raiders": 2, "locusts": 16, "maxTime": 60}
        fresh = Trial(dict(opts)).run()
        g = Game(
            seed=5,
            inp=ScriptedInput(),
            difficulty="normal",
            settings={"wing": 8, "autonomy": "adaptive", "comms": "ideal"},
        )
        g.start_game()
        for _ in range(60 * 20):  # ships, bolts and missiles in flight when the trial takes the world over
            g.sim_step(1 / 60)
        hosted = Trial(dict(opts), world=g.world).run()
        self.assertEqual(js_json(hosted), js_json(fresh))

    def test_watch_query_reproduces_lab_trial(self) -> None:
        """The --watch command's options give the lab's own trial for that condition's first seed."""
        import importlib.util

        if not importlib.util.find_spec("panda3d"):
            self.skipTest("Panda3D not installed (pip install -e '.[frontend]')")
        from swarmwars.frontend.app import spectate_options
        from swarmwars.research.experiment import Trial

        lab = Lab(
            "drones=8&orders=screen&comms=degraded&seeds=1&maxTime=40&sweepParam=loss&sweepValues=0.2&set=droneG:20"
        )
        cell = lab.cells()[0]
        mine = Trial(lab.trial_opts(cell, lab.seed_idx()[0])).run()
        watched = Trial(spectate_options(lab.watch_query(cell))).run()
        self.assertEqual(js_json(watched), js_json(mine))
