"""Game jobs (research/gamerun.py): query parsing, era restores, and short runs."""

from __future__ import annotations

import unittest

from swarmwars.game.game import Game
from swarmwars.research.gamerun import parse_query, restore, run_game_job


class TestGameRun(unittest.TestCase):
    """The options of a game job and the rows it returns."""

    def test_parse(self) -> None:
        """Arms, era settings (set= and eraAfter=) and defaults."""
        o = parse_query(
            "seeds=3&seedBase=10&arms=0:0,6:2:230&set=openingHold:0,swarmExit:0&eraAfter=splitNewAxis:0"
        )
        self.assertEqual(o["arms"], [{"h": 0, "m": 0, "v": 0}, {"h": 6, "m": 2, "v": 230}])
        self.assertEqual(o["era"], {"swarmExit": 0.0, "splitNewAxis": 0.0})
        self.assertIsNone(o["exit"])
        with self.assertRaises(ValueError):
            parse_query("set=flak:0")

    def test_restore(self) -> None:
        """Older defaults reach the wing."""
        g = Game(seed=1)
        g.start_game({"scenario": "combat", "wing": 8})
        restore(g, {"splitNewAxis": 0, "maxAxes": 3, "swarmExit": 0, "wingSnapshot": 0})
        assert g.squad is not None
        self.assertEqual(g.squad.split_threat["newAxis"], 0)
        self.assertEqual((g.squad.max_axes, g.squad.swarm_exit, g.squad.separation_snapshot), (3, 0, False))

    def test_rows(self) -> None:
        """One row per seed and arm, the same in one process or two."""
        q = "seeds=2&seedBase=5&arms=0:0,6:1&cap=3&trace=1"
        rows = run_game_job(q)
        self.assertEqual([(r["seed"], r["h"]) for r in rows], [(6, 0), (6, 6), (7, 0), (7, 6)])
        self.assertEqual(rows[0]["outcome"], "timeout")
        self.assertEqual(len(rows[0]["samples"]), 4)  # t = 0, 1, 2, 3 s
        self.assertEqual(run_game_job(q, jobs=2), rows)


if __name__ == "__main__":
    unittest.main()
