"""The game layer (game/game.py, game/waves.py, research/telemetry.py, research/study.py) against golden runs.

golden/runs.json.gz (recorded by scripts/golden_runs.sh, removed with the JavaScript) holds combat runs flown
in the real game: their recordings, the results of re-simulating them (unchanged, without wing orders, with
every order held 5 s) and the telemetry of the unchanged replay, and the pilot's raw input on every tick.
Python replays each recording and must reproduce the end-state hash, every result field and every telemetry
number; it also flies each run again live from the logged input (stick, throttle lever and rate, held buttons)
and must record the same recording. Since 2026-12-16 the outputs are the Python simulation's own
(scripts/rebaseline.py; the pilot's logged input is the browser's), and numbers are compared to a tolerance
(tests/canon.py). Ship ids are compared relative to the player's (the browser page made
other ships before these runs). The file also holds study sessions with their pilot input; Python runs them
live and must produce the same bundles.
"""

from __future__ import annotations

import gzip
import json
import os
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from swarmwars.config import CONFIG
from swarmwars.core.jsnum import js_json
from swarmwars.entities.player_controller import ScriptedInput
from swarmwars.game.game import Game
from swarmwars.research.replay import Recording, control_activity, state_hash
from swarmwars.research.study import LOA_PROTOCOL, REVEALED_SWITCH_PROTOCOL, Study, williams_row
from swarmwars.research.version import from_golden, sim_version

from .canon import first_difference

GOLDEN = Path(os.environ.get("SWARMWARS_RUNS") or Path(__file__).parent / "golden" / "runs.json.gz")
_ID_KEYS = ("id", "ship", "source", "target", "a", "b")


def load_runs() -> dict[str, Any]:
    """Return the browser's reference runs."""
    return json.loads(from_golden(gzip.decompress(GOLDEN.read_bytes()).decode()))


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


INPUT_KEYS = (
    "fire",
    "missile",
    "boost",
    "throttleUp",
    "throttleDown",
    "throttleCut",
)  # devtests.js, bit order


def refly_run(run: dict[str, Any]) -> dict[str, str]:
    """Fly a reference run again live in Python from the browser's logged pilot input; return results as JSON.

    Unlike replay_run, the controls are not taken from the recording: each tick the logged raw input (stick
    axes, throttle lever and rate, held buttons; devtests.js logInput) is fed through Python's live
    PlayerController, the recorded pilot actions are performed through Game.act at their ticks, and the
    autopilot student's direct target selections are repeated. The recording this produces (controls, actions,
    end tick and hash) and the live run result must equal the browser's.
    """
    rec = run["recording"]
    header = rec["header"]
    log = run["input"]
    g = Game(difficulty=log.get("difficulty") or header["difficulty"])
    overrides = {k: v for k, v in header.items() if k not in ("createdAt", "simVersion")}
    g.start_game({"scenario": header["scenario"], "wing": header["wing"], "overrides": overrides})
    w = g.world
    hud: list[Any] | None = [] if "hud" in log else None
    _feed(g, log["inputs"], rec["actions"], {tick: rel for tick, rel in log["targets"]}, hud)
    r = g.recording
    assert r is not None
    # As devtests.js goldenRecord: a run still going is closed at the current tick.
    if r.end_tick is None:
        r.end_tick = w.tick
        r.end_hash = state_hash(w)
    out = r.to_json()
    return {
        "header": js_json({k: v for k, v in out["header"].items() if k != "createdAt"}),
        "controls": js_json(out["controls"]),
        "actions": js_json(out["actions"]),
        "end": js_json(out["endTick"]),
        "endHash": out["endHash"],
        "live": js_json(g.run_result("golden")),
        **({"hud": js_json(hud)} if hud is not None else {}),
    }


# branchOf is the original recording's createdAt.
_WALL_CLOCK = ("createdAt", "startedAt", "finishedAt", "branchOf")


def _no_wall_clock(o: Any) -> Any:
    """Return JSON data o without wall-clock timestamps (createdAt, startedAt, finishedAt) at any depth."""
    if isinstance(o, dict):
        return {k: _no_wall_clock(v) for k, v in o.items() if k not in _WALL_CLOCK}
    if isinstance(o, list):
        return [_no_wall_clock(v) for v in o]
    return o


def _feed(
    g: Game,
    inputs: list[list[Any]],
    actions: list[dict[str, Any]],
    targets: dict[int, int],
    hud: list[Any] | None = None,
) -> None:
    """Fly the current run live from logged pilot input (devtests.js logInput), one tick per entry, from now.

    Each tick: the recorded pilot actions due then go through Game.act, a logged direct target choice (ship id
    relative to the player's) is repeated, then the stick, throttle and held buttons are set and the
    simulation steps. The browser's driver did its actions before setting the stick; none of them reads the
    input, so the order within a tick does not matter. With hud, the Flight School lesson panel is appended
    every 30 ticks before the step, as devtests.js school logs it.
    """
    w = g.world
    inp = g.input
    assert isinstance(inp, ScriptedInput)
    pid = g.player.id
    due: dict[int, list[str]] = {}
    for act in actions:
        due.setdefault(act["tick"], []).append(act["type"])
    for i, (pitch, yaw, roll, throttle, rate, moved, mask) in enumerate(inputs, start=w.tick):
        assert w.tick == i, (w.tick, i)
        for a in due.get(i, []):
            g.act(a)
        if i in targets:
            assert g.targeting is not None
            g.targeting.set_target(next(s for s in w.ships if s.id == pid + targets[i]))
        inp.axes.update(pitch=pitch, yaw=yaw, roll=roll, throttle=throttle, throttleRate=rate)
        inp.throttle_moved = bool(moved)
        inp.down = {k: bool(mask >> j & 1) for j, k in enumerate(INPUT_KEYS)}
        if hud is not None and i % 30 == 0:
            info = dict(g.scenario.hud_info())
            wp = info.get("waypoint")
            if wp is not None:  # JSON.stringify of a Three.js Vector3
                info["waypoint"] = {"x": wp.x, "y": wp.y, "z": wp.z}
            hud.append([i, info])
        g.sim_step(1 / 60)
    inp.down = {}


def run_study(session: dict[str, Any]) -> str:
    """Run a reference study session live in Python as the browser did; return its bundle as JSON text.

    The same participant and (shortened) protocol, the same policy choices, the pilot's logged input and wing
    orders per trial (then hands off, if the fight outlasts the input), a trial in which the pilot dies ended
    on that tick, and the same NASA-TLX ratings,
    comment and drone value after each trial (devtests.js goldenStudies). Wall-clock timestamps are removed.
    """
    g = Game()
    st = g.start_study(session["participant"], session["protocol"])
    trials = session["bundle"]["trials"]
    for k, inputs in enumerate(session["inputs"]):
        if session["choices"]:
            st.choose_policy(session["choices"][k])
        g.start_study_trial()
        _feed(g, inputs, trials[k]["replay"]["actions"], {})
        inp = g.input
        assert isinstance(inp, ScriptedInput)
        inp.axes.update(pitch=0.0, yaw=0.0, roll=0.0)
        while (
            g.mode == "playing"
        ):  # the logged input ran out before this fight ended: hands off until it does
            g.sim_step(1 / 60)
        if g.mode == "dead" and not g._run_ended:
            g.end_run("destroyed")
        tlx = {"mental": 40 + k, "physical": 20, "temporal": 55, "performance": 30 + 5 * k, "effort": 50}
        st.record_tlx({**tlx, "frustration": 25}, f"trial {k}", 10 + k)
    return js_json(_no_wall_clock(st.bundle()))


def run_replays(ref: dict[str, Any]) -> dict[str, Any]:
    """Repeat the browser's seed, fly-again and branch sequence live in Python (devtests.js goldenBranch).

    Returns the three recordings (closed as watchReplay closes them, wall-clock fields removed) as JSON text,
    the next fresh mission's seed, whether the branch was taken and whether the branch's replay verified.
    """

    def close(g: Game) -> str:
        """Close the current recording at this tick if it is still open; return it as JSON text."""
        r = g.recording
        assert r is not None
        if r.end_tick is None:
            r.end_tick = g.world.tick
            r.end_hash = state_hash(g.world)
        return js_json(_no_wall_clock(r.to_json()))

    g = Game(difficulty="normal", settings={"wing": 4})
    g.set_next_seed(424242)
    g.start_game({"scenario": "combat"})
    _feed(g, ref["first"], ref["firstRec"]["actions"], {})
    first = close(g)
    g.fly_again()
    _feed(g, ref["again"], ref["againRec"]["actions"], {})
    again = close(g)
    g.start_game({"scenario": "combat"})
    next_seed = g.run["seed"]
    g.replay(Recording.from_json(ref["firstRec"]), until=900)
    branched = g.branch_from_replay()
    _feed(g, ref["branch"], ref["branchRec"]["actions"], {})
    branch = close(g)
    assert g.recording is not None
    verified = Game(difficulty="normal").replay(Recording.from_json(g.recording.to_json()))
    return {
        "firstRec": first,
        "againRec": again,
        "nextSeed": next_seed,
        "branched": branched,
        "branchRec": branch,
        "branchVerified": verified,
    }


class TestGoldenRuns(unittest.TestCase):
    """Browser recordings replay identically in Python."""

    def test_runs(self) -> None:
        """Every run (combat and Flight School) is identical to the browser's.

        Hash verified; results and telemetry identical.
        """
        d = load_runs()
        self.assertEqual(d["simVersion"], sim_version()["id"], "golden runs not recorded by JS_FINAL")
        with ProcessPoolExecutor(max_workers=min(len(d["runs"]), os.cpu_count() or 1)) as ex:
            results = list(ex.map(replay_run, d["runs"]))
        for run, py in zip(d["runs"], results):
            with self.subTest(run=run["name"]):
                self.assertTrue(run["same"]["verified"], "the browser replay itself verified")
                self.assertIs(json.loads(py["same"])["verified"], True, "state hash at the recorded end")
                for key in ("same", "drop", "hold5"):
                    if key in run:
                        msg = first_difference(run[key], json.loads(py[key]))
                        if msg:
                            self.fail(f"{key}: {msg}")
                js_tel = relative_ids(run["telemetry"], run["replayPlayerId"])
                msg = first_difference(js_tel, json.loads(py["telemetry"]))
                if msg:
                    self.fail(f"telemetry: {msg}")
                rec = run["recording"]
                msg = first_difference(control_activity(rec["controls"]), run["live"]["control"])
                if msg:
                    self.fail(f"control activity: {msg}")

    def test_live_refly(self) -> None:
        """Every run flown again live from the browser's logged input records the browser's recording.

        This checks what replaying cannot: the live controller (throttle lever, rate axis, cut, boost and the
        held-throttle afterburner), live pilot actions and the end of a live run.
        """
        d = load_runs()
        runs = [r for r in d["runs"] if "input" in r]
        self.assertEqual(len(runs), len(d["runs"]), "every reference run carries its pilot input")
        self.assertTrue(any("hud" in r["input"] for r in runs), "the student run carries its lesson panel")
        with ProcessPoolExecutor(max_workers=min(len(runs), os.cpu_count() or 1)) as ex:
            results = list(ex.map(refly_run, runs))
        for run, py in zip(runs, results):
            with self.subTest(run=run["name"]):
                rec = run["recording"]
                js = {
                    "header": js_json({k: v for k, v in rec["header"].items() if k != "createdAt"}),
                    "controls": js_json(rec["controls"]),
                    "actions": js_json(rec["actions"]),
                    "end": js_json(rec["endTick"]),
                    "live": js_json(run["live"]),
                }
                if "hud" in run["input"]:  # the Flight School student's lesson panel
                    js["hud"] = js_json(run["input"]["hud"])
                for key in js:
                    msg = first_difference(js[key], py[key])
                    if msg:
                        self.fail(f"{key}: {msg}")

    def test_study_sessions(self) -> None:
        """Every protocol's study session, run live from the browser's input, gives the browser's bundle.

        Covers the condition order (Williams rows, ABBA blocks), each trial's settings and seed, policy
        choices and their counterbalanced order, mid-fight policy presses, trials ended by the time limit, by
        clearing the engagement and by the pilot's death, the NASA-TLX and drone-value records and every
        trial's replay.
        """
        sessions = load_runs()["studies"]
        with ProcessPoolExecutor(max_workers=min(len(sessions), os.cpu_count() or 1)) as ex:
            results = list(ex.map(run_study, sessions))
        reasons = set()
        for session, py in zip(sessions, results):
            with self.subTest(protocol=session["protocol"]["name"], participant=session["participant"]):
                msg = first_difference(_no_wall_clock(session["bundle"]), json.loads(py))
                if msg:
                    self.fail(msg)
                reasons |= {t["result"]["reason"] for t in session["bundle"]["trials"]}
        self.assertEqual(reasons, {"time", "cleared", "destroyed"}, "every way a trial ends is covered")

    def test_seeds_fly_again_and_branch(self) -> None:
        """A fresh mission, the same mission flown again and a branch from its replay match the browser's.

        Same seeds (the cursor advances only for fresh missions), the same recordings control for control, the
        same end-state hashes, and the branch keeps the replay's prefix and replays to its own end hash.
        """
        ref = load_runs()["replays"]
        py = run_replays(ref)
        for key in ("firstRec", "againRec", "branchRec"):
            with self.subTest(recording=key):
                msg = first_difference(_no_wall_clock(ref[key]), json.loads(py[key]))
                if msg:
                    self.fail(msg)
        again = (json.loads(py["firstRec"])["endHash"], json.loads(py["againRec"])["endHash"])
        self.assertEqual(again[0], again[1], "flying again repeats the fight")
        self.assertEqual((ref["nextSeed"], ref["branched"], ref["branchVerified"]), (424243, True, True))
        self.assertEqual((py["nextSeed"], py["branched"], py["branchVerified"]), (424243, True, True))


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

    def test_control_activity(self) -> None:
        """A 1 Hz square wave on pitch for 60 s: RMS 0.8, about 120 reversals a minute, no roll activity."""
        c = [[0.8 if np.sin(2 * np.pi * i / 60) > 0 else -0.8, 0, 0, 0.5, 0, 0, 0] for i in range(3600)]
        a = control_activity(c)
        assert a is not None
        self.assertAlmostEqual(a["pitchRms"], 0.8, delta=1e-9)
        self.assertLessEqual(abs(a["pitchRevPerMin"] - 120), 2)
        self.assertEqual((a["rollRevPerMin"], a["activity"]), (0, 1))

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

    def test_boids_update_order(self) -> None:
        """The game's locust swarm and wing take their boids update order from CONFIG["boids"]."""
        g = Game(seed=11, settings={"wing": 4})
        g.start_game({"scenario": "combat", "overrides": {"seed": 4242, "firstWave": 3, "timeLimit": 20}})
        _fly(g, 15)
        locusts = [s for s in g.world.ships if s.kind == "locust"]
        self.assertTrue(locusts)  # wave 3 is a swarm wave
        self.assertIs(locusts[0].controller.flock.p["snapshot"], CONFIG["boids"]["flockSnapshot"])
        self.assertIs(g.squad.separation_snapshot, CONFIG["boids"]["wingSnapshot"])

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
            ax["pitch"], ax["roll"] = float(np.sin(i / 40)) * 0.7, float(np.cos(i / 70)) * 0.5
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
