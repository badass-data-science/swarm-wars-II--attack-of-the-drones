"""The game layer (game/game.py, game/waves.py, research/telemetry.py, research/study.py) against the browser.

golden/runs.json.gz (scripts/golden_runs.sh) holds combat runs flown in the real game: their recordings, the
results of re-simulating them (unchanged, without wing orders, with every order held 5 s) and the telemetry of
the unchanged replay. Python replays each recording and must reproduce the end-state hash, every result field
and every telemetry number. Ship ids are compared relative to the player's (the browser page made other ships
before these runs).
"""

from __future__ import annotations

import gzip
import json
import os
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from swarmwars.core.jsnum import js_json
from swarmwars.game.game import Game
from swarmwars.research.replay import Recording, control_activity, state_hash
from swarmwars.research.study import LOA_PROTOCOL, REVEALED_SWITCH_PROTOCOL, Study, williams_row
from swarmwars.research.version import sim_version

from .test_equivalence import first_json_difference

GOLDEN = Path(os.environ.get("SWARMWARS_RUNS") or Path(__file__).parent / "golden" / "runs.json.gz")
_ID_KEYS = ("id", "ship", "source", "target", "a", "b")


def load_runs() -> dict[str, Any]:
    """Return the browser's reference runs."""
    return json.loads(gzip.decompress(GOLDEN.read_bytes()).decode())


def relative_ids(tel: dict[str, Any], pid: int) -> dict[str, Any]:
    """Return telemetry with every ship id made relative to the player's.

    The page-dependent meta is removed.
    """

    def fix(e: dict[str, Any]) -> dict[str, Any]:
        """Return event e with its ship ids made relative to the player's id."""
        return {k: (v - pid if k in _ID_KEYS and isinstance(v, int) else v) for k, v in e.items()}

    meta = {k: v for k, v in tel["meta"].items() if k not in ("createdAt", "run")}
    snaps = [{**s, "ships": [fix(x) for x in s["ships"]]} for s in tel["snapshots"]]
    return {
        "meta": meta,
        "actions": tel["actions"],
        "snapshots": snaps,
        "events": [fix(e) for e in tel["events"]],
    }


def replay_run(run: dict[str, Any]) -> dict[str, Any]:
    """Replay one reference run in Python as the browser did; return the same fields as JSON text."""
    g = Game(seed=7)
    out: dict[str, str] = {}
    same = g.counterfactual_replay(run["recording"])
    tel = g.telemetry.to_json()
    out["same"] = js_json(same)
    out["telemetry"] = js_json(relative_ids({**tel, "snapshots": tel["snapshots"][::10]}, g.player.id))
    for key, kw in (("drop", {"drop_squad": True}), ("hold5", {"hold": 5})):
        if key in run:
            out[key] = js_json(g.counterfactual_replay(run["recording"], **kw))
    return out


class TestGoldenRuns(unittest.TestCase):
    """Browser recordings replay identically in Python."""

    def test_runs(self) -> None:
        """Every run (combat and Flight School) is identical to the browser's.

        Hash verified; results and telemetry identical.
        """
        d = load_runs()
        self.assertEqual(
            d["simVersion"], sim_version()["id"], "golden runs recorded by another simulation version"
        )
        with ProcessPoolExecutor(max_workers=min(len(d["runs"]), os.cpu_count() or 1)) as ex:
            results = list(ex.map(replay_run, d["runs"]))
        for run, py in zip(d["runs"], results):
            with self.subTest(run=run["name"]):
                self.assertTrue(run["same"]["verified"], "the browser replay itself verified")
                self.assertIs(json.loads(py["same"])["verified"], True, "state hash at the recorded end")
                for key in ("same", "drop", "hold5"):
                    if key in run:
                        js = js_json(run[key])
                        self.assertEqual(js, py[key], f"{key}: {first_json_difference(js, py[key])}")
                js_tel = js_json(relative_ids(run["telemetry"], run["replayPlayerId"]))
                self.assertEqual(
                    js_tel, py["telemetry"], f'telemetry: {first_json_difference(js_tel, py["telemetry"])}'
                )
                rec = run["recording"]
                self.assertEqual(js_json(control_activity(rec["controls"])), js_json(run["live"]["control"]))


def _fly(g: Game, seconds: float, actions: dict[int, str] | None = None) -> None:
    """Fly the current run with a scripted stick for `seconds` (or until it ends)."""
    inp: Any = g.input
    for _ in range(round(seconds * 60)):
        if g.mode != "playing":
            break
        i = g.world.tick
        inp.axes["pitch"] = ((i % 200) - 100) / 140
        inp.axes["roll"] = 0.3 if (i // 150) % 2 else -0.3
        inp.down["fire"] = i % 90 < 40
        inp.down["throttleUp"] = i % 400 < 80
        if actions and i in actions:
            g.act(actions[i])
        g.sim_step(1 / 60)


class TestPythonRuns(unittest.TestCase):
    """Runs flown in Python: replays, fly-again and study sessions.

    Recordings replay deterministically and fly-again repeats the fight.
    """

    def test_record_and_replay(self) -> None:
        """A live Python run with a wing and pilot orders replays to the same end hash."""
        g = Game(seed=11, settings={"wing": 4, "autonomy": "adaptive"})
        g.start_game({"scenario": "combat", "overrides": {"seed": 4242, "timeLimit": 20}})
        _fly(g, 25, {300: "squadAttack", 600: "targetNearest", 700: "squadDefend"})
        rec = g.recording
        assert rec is not None
        self.assertEqual(g.mode, "dead")  # the time limit ended it
        self.assertEqual(rec.end_tick, 1200)
        self.assertEqual(len(rec.actions), 3)
        again = Recording.from_json(json.loads(js_json(rec.to_json())))
        self.assertIs(Game(seed=99).replay(again), True)

    def test_fly_again_and_seeds(self) -> None:
        """The same seed and inputs give the same fight; fresh missions advance the seed cursor."""
        g = Game(seed=11, settings={"wing": 4})
        g.set_next_seed(424242)
        g.start_game({"scenario": "combat"})
        _fly(g, 10, {200: "squadAttack"})
        h1 = state_hash(g.world)
        g.fly_again()
        self.assertEqual(g.run["seed"], 424242)
        _fly(g, 10, {200: "squadAttack"})
        self.assertEqual(state_hash(g.world), h1)
        g.start_game({"scenario": "combat"})
        self.assertEqual(g.run["seed"], 424243)
        self.assertEqual(g.run["simVersion"], sim_version()["id"])

    def test_study_session(self) -> None:
        """A short LOA session: Williams order, overrides per trial, TLX, a bundle whose replays verify."""
        self.assertEqual(williams_row(4, 0), [0, 1, 3, 2])
        self.assertEqual(williams_row(4, 3), [3, 0, 2, 1])
        g = Game(seed=5)
        st = g.start_study("7", {**LOA_PROTOCOL, "trialSeconds": 8})
        while not st.done:
            g.start_study_trial()
            _fly(g, 12, {120: "squadAttack", 300: "squadDefend"})
            self.assertEqual(g.mode, "studyBreak")
            st.record_tlx(
                {
                    "mental": 60,
                    "physical": 20,
                    "temporal": 50,
                    "performance": 30,
                    "effort": 55,
                    "frustration": 25,
                },
                "ok",
                15,
            )
        b = json.loads(js_json(st.bundle()))
        self.assertEqual(
            b["order"], ["ADA", "MAN", "VET", "CON"]
        )  # participant 7: Williams row 3 = [3, 0, 2, 1]
        self.assertEqual([t["seed"] for t in b["trials"]], [6000, 6001, 6002, 6003])
        self.assertTrue(all(t["tlx"]["raw"] == 40 and t["droneValue"] == 15 for t in b["trials"]))
        self.assertTrue(all(t["result"]["reason"] in ("time", "destroyed") for t in b["trials"]))
        self.assertIs(Game(seed=1).replay(Recording.from_json(b["trials"][1]["replay"])), True)

    def test_flight_school(self) -> None:
        """Flight School in Python: lessons, course layout, the wing lesson and replay verification.

        Lessons run in order; the ring course is turned back into the training area when the student is far
        out; the wing lesson has its drones; the replay verifies.
        """
        from swarmwars.game.flight_school import START

        g = Game(seed=3)
        g.start_game({"scenario": "school"})
        sc = g.scenario
        self.assertEqual(g.run["wing"], 0)
        self.assertEqual(
            [lesson.title for lesson in sc.lessons][:5],
            ["Throttle", "Pitch", "Roll", "Rudder (yaw)", "Gates"],
        )
        inp: Any = g.input
        for _ in range(60 * 16):  # full throttle away from the start
            inp.down["throttleUp"] = True
            g.sim_step(1 / 60)
        far = g.player.position.distance_to(START)
        self.assertGreater(far, 2000)
        for _ in range(4):
            g.act("skipLesson")
        self.assertEqual(sc.lesson.title, "Gates")
        self.assertTrue(sc.data["courseTurned"])
        self.assertTrue(all(gt["pos"].distance_to(START) <= max(4600, far) + 1e-6 for gt in sc.gates))
        self.assertEqual(len(sc.hud_info()["lines"]), 4)  # with the "course turned" line
        for _ in range(4):  # → the wing lesson
            g.act("skipLesson")
        self.assertEqual(sc.lesson.title, "Commanding your drone wing")
        self.assertEqual(len(g.squad.alive), 4)
        g.act("toggleMap")
        g.act("squadFormUp")
        g.sim_step(1 / 60)  # the lesson checks one step per tick: map open, then FORM UP
        g.sim_step(1 / 60)
        self.assertEqual(sc.data["step"], 2)
        rec = g.recording
        assert rec is not None
        rec.end_tick, rec.end_hash = g.world.tick, state_hash(g.world)
        self.assertIs(Game(seed=8).replay(Recording.from_json(json.loads(js_json(rec.to_json())))), True)

    def test_revealed_switch_overrides(self) -> None:
        """Revealed protocol with switching: chosen policy and per-participant policy order reach the run."""
        st = Study(None, "P3", REVEALED_SWITCH_PROTOCOL)
        self.assertEqual(len(st.order), 12)
        self.assertEqual(st.order[6:], st.order[:6][::-1])
        st.choose_policy("threat")
        o = st.run_overrides()
        self.assertEqual(
            (o["screenPolicy"], o["policySwitch"], o["policyOrder"]),
            ("threat", True, ["single", "threat", "urgency"]),
        )
        self.assertEqual(o["firstWave"], 3)
        with self.assertRaises(ValueError):
            st.choose_policy("nope")


if __name__ == "__main__":
    unittest.main()


class TestBranch(unittest.TestCase):
    """Taking control in a replay (devtest `branch`): the branched recording replays to the same end state."""

    def test_branch_from_replay(self) -> None:
        """Record, replay to tick 900 and branch; the branch replays and verifies.

        The branch has different input and a wing order.
        """
        import math

        from swarmwars.entities.player_controller import ScriptedInput
        from swarmwars.game.game import Game
        from swarmwars.research.replay import state_hash

        inp = ScriptedInput()
        g = Game(
            seed=4242,
            inp=inp,
            difficulty="normal",
            settings={"wing": 4, "autonomy": "manual", "comms": "ideal"},
        )
        g.start_game({"scenario": "combat"})
        ax, dn = inp.axes, inp.down
        for i in range(1500):
            ax["pitch"], ax["roll"] = math.sin(i / 40) * 0.7, math.cos(i / 70) * 0.5
            dn["fire"] = i % 90 < 40
            if i == 300:
                g.act("squadAttack")
            g.sim_step(1 / 60)
        original = g.recording
        assert original is not None
        g.replay(original, until=900)
        before = g.player.position.clone()
        self.assertTrue(g.branch_from_replay())
        for i in range(800):
            ax["pitch"], ax["roll"], dn["fire"] = -0.6, 0.3, False
            if i == 100:
                g.act("squadRecall")
            g.sim_step(1 / 60)
        ax["pitch"] = ax["roll"] = 0
        rec = g.recording
        assert rec is not None
        self.assertEqual(rec.header["branchTick"], 900)
        self.assertEqual(len(rec.controls), 1700)
        self.assertEqual(
            [f"{a['tick']}:{a['type']}" for a in rec.actions], ["300:squadAttack", "1000:squadRecall"]
        )
        self.assertGreater(before.distance_to(g.player.position), 1)
        rec.end_tick, rec.end_hash = g.world.tick, state_hash(g.world)
        self.assertTrue(g.replay(rec))
