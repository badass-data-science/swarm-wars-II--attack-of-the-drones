"""Scripted gameplay checks in the Python game, ported from the browser's devtests (tests/devtests.js).

These were the checks scripts/check.sh ran in headless Chromium; they now run on the Python port, which is the
reference. Each drives the real game through Game.input (stick, throttle, held buttons) and Game.act, as a
player would:

- the autopilot student flies every Flight School lesson (devtest ``school``);
- the ring course stays inside the training area from awkward start poses (``schoolBounds``);
- full study sessions of the 2×2 and four-level protocols, with a replay of a stored trial (``study``,
  ``studyLOA``);
- the revealed drone-value protocol end to end, with a scripted operator of known λ (``studyRevealed``);
- mid-fight policy switching, logged and replayed, ignored without the protocol (``studyPolicySwitch``);
- counterfactual replays of study trials (``studyCounterfactual``);
- a spectated trial equals the headless lab trial after a dirty session (``spectateEquiv``);
- the combat and school boots and replay determinism of an adaptive wing on degraded comms (smoke.sh).

The long sessions run in worker processes, one per check, so the file takes about as long as its slowest one.
"""

from __future__ import annotations

import json
import unittest
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from swarmwars.ai.fighter_ai import FighterAI
from swarmwars.ai.steering import steer_toward
from swarmwars.combat.ballistics import lead_point
from swarmwars.core.jsnum import js_json
from swarmwars.core.vec import Quat, Vec3
from swarmwars.entities.player_controller import ScriptedInput
from swarmwars.entities.ship import empty_controls
from swarmwars.game.game import Game
from swarmwars.research.replay import Recording, state_hash
from swarmwars.research.study import PROTOCOLS

REPO = Path(__file__).resolve().parents[1]
TLX: dict[str, float] = {
    "mental": 60,
    "physical": 20,
    "temporal": 50,
    "performance": 30,
    "effort": 55,
    "frustration": 25,
}
TLX2: dict[str, float] = {
    "mental": 50,
    "physical": 20,
    "temporal": 50,
    "performance": 40,
    "effort": 50,
    "frustration": 30,
}


def _inp(g: Game) -> ScriptedInput:
    """Return the game's scripted input (every test game is made with one)."""
    assert isinstance(g.input, ScriptedInput)
    return g.input


def _clear(inp: ScriptedInput) -> None:
    """Centre the stick and release every held button."""
    inp.axes["pitch"] = inp.axes["yaw"] = inp.axes["roll"] = 0.0
    inp.down = {}


def _replays(rec_json: Any) -> bool | None:
    """Return whether a stored recording (JSON data) replays to its end hash in a fresh game."""
    return Game(seed=1).replay(Recording.from_json(json.loads(js_json(rec_json))))


def _finish_trial(g: Game, max_ticks: int = 200 * 60) -> None:
    """Step the current study trial hands off until it ends; a trial in which the pilot died is ended then."""
    n = 0
    while g.mode == "playing" and n < max_ticks:
        g.sim_step(1 / 60)
        n += 1
    if g.mode == "dead" and not g._run_ended:
        g.end_run("destroyed")


# --- Flight School ---------------------------------------------------------------------------------------


def school(max_per_lesson: float = 120) -> list[dict[str, Any]]:
    """Fly Flight School with the autopilot student; return one row per lesson (lesson, ok, t).

    The student steers with the AI steering law and acts only through the input layer and Game.act, lesson by
    lesson as devtests.js ``school`` does; a lesson not passed within max_per_lesson s is skipped and fails.
    """
    g = Game(seed=1, inp=ScriptedInput())
    g.start_game({"scenario": "school"})
    sc: Any = g.scenario
    inp = _inp(g)
    ax, c = inp.axes, empty_controls()
    a, b, cc = Vec3(), Vec3(), Vec3()
    res: list[dict[str, Any]] = []

    def steer(pt: Vec3, gain: float = 2.2) -> None:
        steer_toward(g.player, pt, c, gain)
        ax["pitch"], ax["yaw"], ax["roll"] = c.pitch, c.yaw, c.roll

    while sc.lesson is not None:
        idx, title = sc.lesson_index, sc.lesson.title
        t, phase, done = 0.0, 0, False
        data: dict[str, Any] = {}
        while t < max_per_lesson and sc.lesson_index == idx:
            _clear(inp)
            dn = inp.down
            p = g.player
            d = sc.data
            if title == "Throttle":
                if p.controls.throttle < 0.85 and not data.get("hi"):
                    dn["throttleUp"] = True
                else:
                    data["hi"] = True
                    dn["throttleDown"] = True
            elif title == "Pitch":
                ax["pitch"] = 1 if d.get("up", 0) < np.pi / 2 else -1
            elif title == "Roll":
                ax["roll"] = 1
            elif title == "Rudder (yaw)":
                ax["yaw"] = -1 if (d.get("l") or 0) < 0.6 else 1
            elif title == "Gates":
                if d.get("waypoint"):
                    steer(d["waypoint"], 2.5)
                dn["throttleDown"] = p.controls.throttle > 0.5
                dn["throttleUp"] = p.controls.throttle < 0.45
            elif title == "Flight assist":
                if phase == 0:
                    g.act("toggleAssist")
                    phase = 1
                    dn["throttleUp"] = True
                elif phase == 1:
                    ax["pitch"] = 1
                    dn["throttleUp"] = True
                    if (d.get("maxSlip") or 0) >= 0.55:
                        g.act("toggleAssist")
                        phase = 2
            elif title == "Guns":
                assert g.targeting is not None
                if g.targeting.target is None:
                    g.act("targetNearest")
                tg = g.targeting.target
                if tg is not None:
                    lp = lead_point(
                        a, p.position, p.velocity, tg.position, tg.velocity, 750, b, cc
                    ) or a.copy(tg.position)
                    steer(lp, 3)
                    dn["fire"] = p.forward(b).angle_to(cc.copy(lp).sub(p.position).normalize()) < 0.05
                    dist = p.position.distance_to(tg.position)
                    dn["throttleDown"] = dist < 350 and p.controls.throttle > 0.2
                    dn["throttleUp"] = dist > 600 and p.controls.throttle < 0.6
            elif title == "Missiles":
                assert g.targeting is not None
                tg = d.get("target")
                if tg is not None and tg.alive:
                    steer(tg.position, 3)
                    if g.targeting.target is not tg:
                        g.targeting.set_target(tg)
                    dn["missile"] = g.targeting.locked
                dn["throttleDown"] = p.controls.throttle > 0.4
            elif title == "Commanding your drone wing":
                assert g.targeting is not None
                st = d.get("step")
                if st == 0 and not data.get("m"):
                    g.act("toggleMap")
                    data["m"] = 1
                if st == 1 and not data.get("f1"):
                    g.act("squadFormUp")
                    data["f1"] = 1
                if st == 2 and not data.get("f2"):
                    g.act("squadFormUp")
                    data["f2"] = 1
                if st == 3:
                    if g.targeting.target is not d.get("target"):
                        g.act("targetNearest")
                    if not data.get("at") and g.targeting.target is d.get("target"):
                        g.act("squadAttack")
                        data["at"] = 1
                if st == 4 and not data.get("rc"):
                    g.act("squadRecall")
                    data["rc"] = 1
            elif title == "G-force":
                if not data.get("peak"):
                    dn["throttleUp"] = True
                    if p.controls.throttle > 0.95:
                        ax["pitch"] = 1
                    assert p.pilot is not None
                    if p.pilot.strain > 0.5:
                        data["peak"] = 1
            g.sim_step(1 / 60)
            t += 1 / 60
            if sc.done_timer >= 0 and not done:
                done = True
                res.append({"lesson": title, "ok": True, "t": round(t, 1)})
        if not done:
            res.append({"lesson": title, "ok": False, "t": round(t, 1), "progress": round(sc.progress, 2)})
            sc.skip()
    _clear(inp)
    return res


def school_bounds() -> list[dict[str, Any]]:
    """Lay the ring course from awkward start poses and fly it; return a row per pose (devtest schoolBounds).

    Every ring must lie inside the training area (or within the start distance, if the student starts
    beyond it), and the course must be completed without a boundary warning when it starts inside.
    """
    from swarmwars.game.flight_school import START

    g = Game(seed=1, inp=ScriptedInput())
    g.start_game({"scenario": "school"})
    sc: Any = g.scenario
    inp = _inp(g)
    ax = inp.axes
    gates_idx = next(i for i, lesson in enumerate(sc.lessons) if lesson.title == "Gates")
    s0 = g.player.position.clone()
    radius, margin = 5000, 400

    def yaw_q(deg: float, pitch_deg: float = 0) -> Quat:
        return Quat().set_from_euler_yxz(pitch_deg * np.pi / 180, deg * np.pi / 180, 0)

    def out(d: Vec3, dist: float) -> Vec3:
        return s0.clone().add_scaled_vector(d.clone().normalize(), dist)

    poses = [
        ("start, heading -Z", s0.clone(), yaw_q(0)),
        ("start, heading +X", s0.clone(), yaw_q(-90)),
        ("start, heading +Z", s0.clone(), yaw_q(180)),
        ("start, heading -X", s0.clone(), yaw_q(90)),
        ("start, nose up 60°", s0.clone(), yaw_q(0, 60)),
        ("3.5 km out (+Z), heading outward", out(Vec3(0, 0, 1), 3500), yaw_q(180)),
        ("4.5 km out (+X), heading outward", out(Vec3(1, 0, 0), 4500), yaw_q(-90)),
        ("5.5 km out (+Y), climbing", out(Vec3(0, 1, 0), 5500), yaw_q(0, 80)),
    ]
    c = empty_controls()
    res = []
    for name, pos, q in poses:
        p = g.player
        sc.lesson_index = gates_idx - 1
        p.object.position.copy(pos)
        p.object.quaternion.copy(q)
        p.velocity.set(0, 0, -60).apply_quaternion(q)
        p.flight.angular_velocity.set(0, 0, 0)
        sc.next()  # lays out the ring course from this pose
        start_dist = p.position.distance_to(s0)
        limit = max(radius - margin, start_dist)
        rings_inside = all(gt["pos"].distance_to(START) <= limit + 1e-6 for gt in sc.data["gates"])
        out_frames, t = 0, 0.0
        while sc.lesson_index == gates_idx and t < 240:
            _clear(inp)
            if sc.data.get("waypoint"):
                steer_toward(p, sc.data["waypoint"], c, 2.5)
                ax["pitch"], ax["yaw"], ax["roll"] = c.pitch, c.yaw, c.roll
            inp.down["throttleDown"] = p.controls.throttle > 0.5
            inp.down["throttleUp"] = p.controls.throttle < 0.45
            g.sim_step(1 / 60)
            t += 1 / 60
            if g.bounds_status()["out"]:
                out_frames += 1
            if sc.done_timer >= 0:
                break
        completed = sc.done_timer >= 0
        started_out = start_dist > radius
        res.append(
            {
                "pose": name,
                "ringsInside": rings_inside,
                "completed": completed,
                "outSeconds": round(out_frames / 60, 1),
                "ok": rings_inside and completed and (started_out or out_frames == 0),
            }
        )
        _clear(inp)
    return res


# --- Study sessions ---------------------------------------------------------------------------------------


def study(protocol_name: str) -> dict[str, Any]:
    """Run a full study session hands off (four trials to the time limit, TLX each) and replay trial 2.

    As devtests.js ``study``: participant 7, the protocol's own trial length, TLX ratings with raw score 40
    and a drone value of 15 after every trial.
    """
    g = Game(seed=1, inp=ScriptedInput())
    st = g.start_study("7", PROTOCOLS[protocol_name])
    order = [st.protocol["conditions"][i]["id"] for i in st.order]
    trials = []
    guard = 0
    while not st.done and guard < 10:
        guard += 1
        g.start_study_trial()
        _finish_trial(g)
        t = st.trials[-1]
        trials.append({"cond": t["condition"]["id"], "reason": t["result"]["reason"]})
        st.record_tlx(TLX, "test", 15)
    b = json.loads(js_json(st.bundle()))
    return {
        "order": order,
        "trials": trials,
        "bundleTrials": len(b["trials"]),
        "allTLX": all(t["tlx"] and abs(t["tlx"]["raw"] - 40) < 1e-9 for t in b["trials"]),
        "allDroneValue": all(t["droneValue"] == 15 for t in b["trials"]),
        "replayVerified": _replays(b["trials"][1]["replay"]),
    }


def study_revealed() -> dict[str, Any]:
    """Run the revealed drone-value protocol end to end with a scripted operator (λ = 10); return the checks.

    Before each trial the operator picks the policy with the lowest shown J = damage + λ·drones lost; trials
    are flown hands off. Checks (devtests.js ``studyRevealed``): the analysis design file describes the
    protocol's attacks; every trial records its policy, what was shown and the drone value; split policies
    form two or more disks (except against D) and the single screen none; each attack has its swarm size;
    every stored trial replays to its end hash.
    """
    lam = 10
    p = PROTOCOLS["revealed-drone-value"]
    design = json.loads((REPO / "analysis" / "revealed_design.json").read_text())

    def strip(c: dict[str, Any]) -> str:
        keys = ("id", "wing", "swarm", "intel", "expected", "autonomy", "comms")
        return js_json({k: c.get(k) for k in keys})

    design_matches = len(design["conditions"]) == len(p["conditions"]) and all(
        strip(a) == strip(b) for a, b in zip(design["conditions"], json.loads(js_json(p["conditions"])))
    )
    g = Game(seed=1, inp=ScriptedInput())
    st = g.start_study("3", p)
    rows = []
    guard = 0
    while not st.done and guard < 14:
        guard += 1
        e = st.current["expected"]
        pick = min(e, key=lambda k: e[k][0] + lam * e[k][1])  # the first of equals, as the browser's reduce
        st.choose_policy(pick)
        g.start_study_trial()
        n, max_axes, max_locusts = 0, 0, 0
        while g.mode == "playing" and n < 200 * 60:
            g.sim_step(1 / 60)
            n += 1
            if g.squad is not None:
                max_axes = max(max_axes, len(g.squad.screen_axes))
            max_locusts = max(max_locusts, int(np.count_nonzero([s.kind == "locust" for s in g.world.ships])))
        if g.mode == "dead" and not g._run_ended:
            g.end_run("destroyed")
        t = st.trials[-1]
        rows.append(
            {
                "cond": t["condition"]["id"],
                "policy": t["policy"],
                "maxAxes": max_axes,
                "maxLocusts": max_locusts,
            }
        )
        st.record_tlx(TLX2, "", lam)
    b = json.loads(js_json(st.bundle()))
    sizes = {c["id"]: c["swarm"]["locusts"] for c in p["conditions"]}
    return {
        "designMatches": design_matches,
        "allRecorded": len(b["trials"]) == 2 * len(p["conditions"])
        and all(
            t["policy"]
            and t["shown"]
            and t["result"]["screenPolicy"] == t["policy"]
            and t["droneValue"] == lam
            for t in b["trials"]
        ),
        "splitsForm": all(r["maxAxes"] >= 2 for r in rows if r["policy"] != "single" and r["cond"] != "D")
        and all(r["maxAxes"] == 0 for r in rows if r["policy"] == "single"),
        "swarmSizes": all(r["maxLocusts"] == sizes[r["cond"]] for r in rows),
        "replays": [_replays(t["replay"]) for t in b["trials"]],
    }


def study_policy_switch() -> dict[str, Any]:
    """Press cyclePolicy twice per trial in the switching protocol and once more in the plain one.

    As devtests.js ``studyPolicySwitch``: the switches are logged in the trial result and replay identically;
    in the plain protocol the presses do nothing.
    """

    def run(protocol_name: str, n_trials: int) -> list[dict[str, Any]]:
        g = Game(seed=1, inp=ScriptedInput())
        st = g.start_study("5", PROTOCOLS[protocol_name])
        rows = []
        for _ in range(n_trials):
            st.choose_policy("single")
            g.start_study_trial()
            n = 0
            while g.mode == "playing" and n < 200 * 60:
                n += 1
                if n in (300, 900):  # 5 s and 15 s in
                    g.act("cyclePolicy")
                g.sim_step(1 / 60)
            if g.mode == "dead" and not g._run_ended:
                g.end_run("destroyed")
            t = json.loads(js_json(st.bundle()))["trials"][-1]
            rows.append({"switches": t["result"]["policySwitches"], "replay": t["replay"]})
            st.record_tlx(TLX2, "", 10)
        return rows

    sw = run("revealed-drone-value-switch", 3)
    plain = run("revealed-drone-value", 1)
    replays = []
    for r in sw:
        g = Game(seed=1)
        ok = g.replay(Recording.from_json(r["replay"]))
        log = json.loads(js_json(g.squad.policy_log)) if g.squad is not None else None
        replays.append({"verified": ok, "sameSwitches": log == r["switches"]})
    return {
        "switchesLogged": all(r["switches"] and r["switches"][0]["from"] == "single" for r in sw),
        "plainIgnores": all(not r["switches"] for r in plain),
        "replays": replays,
    }


def study_counterfactual() -> dict[str, Any]:
    """Fly an LOA session with scripted wing orders, then re-simulate each stored trial open-loop.

    As devtests.js ``studyCounterfactual``: unchanged (must reproduce the stored result exactly), with every
    wing order removed (must change some trial) and with every order held 5 s.
    """
    g = Game(seed=1, inp=ScriptedInput())
    st = g.start_study("5", PROTOCOLS["loa-4level"])
    inp = _inp(g)
    orders = {600: "squadAttack", 1500: "squadDefend", 2400: "squadDefend", 4200: "squadFormUp"}
    guard = 0
    while not st.done and guard < 6:
        guard += 1
        g.start_study_trial()
        n = 0
        while g.mode == "playing" and n < 200 * 60:
            n += 1
            o = orders.get(g.world.tick)
            if o:
                g.act(o)
            inp.axes["pitch"] = float(np.sin(g.world.tick / 90)) * 0.4  # keep the pilot moving
            g.sim_step(1 / 60)
        inp.axes["pitch"] = 0.0
        if g.mode == "dead" and not g._run_ended:
            g.end_run("destroyed")
        st.record_tlx(TLX2, "")
    b = json.loads(js_json(st.bundle()))
    rows = []
    for t in b["trials"]:
        same = g.counterfactual_replay(Recording.from_json(t["replay"]))
        drop = g.counterfactual_replay(Recording.from_json(t["replay"]), drop_squad=True)
        g.counterfactual_replay(Recording.from_json(t["replay"]), hold=5)
        stored = (t["result"]["damageTaken"], t["result"]["dronesLost"])
        rows.append(
            {
                "commands": int(
                    np.count_nonzero([a["type"].startswith("squad") for a in t["replay"]["actions"]])
                ),
                "reproduces": same["verified"] is True
                and (same["damageTaken"], same["dronesLost"]) == stored,
                "dropChanges": (drop["damageTaken"], drop["dronesLost"]) != stored,
            }
        )
    return {"trials": rows}


# --- Spectating, boots and replay determinism -------------------------------------------------------------


def spectate_equiv() -> list[bool]:
    """Return, per case, whether a spectated trial equals the headless lab trial after a dirty session."""
    from swarmwars.research.experiment import create_trial

    g = Game(seed=1, inp=ScriptedInput(), settings={"wing": 4})
    g.start_game({"scenario": "combat"})
    inp = _inp(g)
    for i in range(900):
        inp.down["fire"] = i % 50 < 20
        g.sim_step(1 / 60)
    inp.down = {}
    out = []
    for opts in (
        {"seed": 1003, "drones": 12, "order": "screen", "raiders": 2, "locusts": 32, "maxTime": 90},
        {
            "seed": 1007,
            "drones": 8,
            "order": "autoScreen",
            "comms": "degraded",
            "raiders": 3,
            "locusts": 16,
            "maxTime": 90,
        },
    ):
        lab = create_trial(dict(opts))
        while not lab.step(600):
            pass
        a = lab.result()
        sp = g.start_spectate(dict(opts))
        while not sp.done:
            sp.step(600)
        r = sp.result()
        keys = ("outcome", "time", "leaderDamage", "raidersKilled", "dronesLost")
        out.append(all(a[k] == r[k] for k in keys))
    return out


def replay_determinism() -> bool | None:
    """Fly 40 s with an adaptive wing of 8 on degraded comms and a scripted stick; return whether it replays.

    The Python counterpart of smoke.sh ``&wing=8&comms=degraded&autonomy=adaptive&presim=40&replaycheck``.
    """
    g = Game(seed=7, inp=ScriptedInput(), settings={"wing": 8, "comms": "degraded", "autonomy": "adaptive"})
    g.start_game({"scenario": "combat"})
    inp = _inp(g)
    ai = FighterAI(world=g.world, skill=0.6, rng_key="smokePilot")
    for _ in range(40 * 60):
        if g.mode != "playing":
            break
        c = ai.update(g.player, 1 / 60)
        inp.axes.update(pitch=c.pitch, yaw=c.yaw, roll=c.roll)
        inp.down["fire"] = c.fire_primary
        g.sim_step(1 / 60)
    rec = g.recording
    assert rec is not None
    rec.end_tick, rec.end_hash = g.world.tick, state_hash(g.world)
    return Game(seed=99).replay(Recording.from_json(json.loads(js_json(rec.to_json()))))


def boots() -> dict[str, int]:
    """Start combat (wing of 4) and Flight School and run them 8 s and 2 s; return the ticks run."""
    out = {}
    for scenario, secs, wing in (("combat", 8, 4), ("school", 2, 0)):
        g = Game(seed=1, inp=ScriptedInput(), settings={"wing": wing})
        g.start_game({"scenario": scenario})
        for _ in range(secs * 60):
            g.sim_step(1 / 60)
        out[scenario] = g.world.tick
    return out


CHECKS: dict[str, Callable[[], Any]] = {
    "school": school,
    "school_bounds": school_bounds,
    "study_2x2": lambda: study("autonomy-x-comms-2x2"),
    "study_loa": lambda: study("loa-4level"),
    "study_revealed": study_revealed,
    "study_policy_switch": study_policy_switch,
    "study_counterfactual": study_counterfactual,
    "spectate_equiv": spectate_equiv,
    "replay_determinism": replay_determinism,
    "boots": boots,
}


def _run(name: str) -> Any:
    """Run one check by name (in a worker process)."""
    return CHECKS[name]()


class TestDevtests(unittest.TestCase):
    """The browser devtests' gameplay checks, run on the Python game."""

    results: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        """Run every check, each in its own worker process."""
        with ProcessPoolExecutor() as ex:
            futures = {name: ex.submit(_run, name) for name in CHECKS}
            cls.results = {name: f.result() for name, f in futures.items()}

    def test_school(self) -> None:
        """The autopilot student passes every Flight School lesson."""
        rows = self.results["school"]
        self.assertGreaterEqual(len(rows), 9)
        self.assertEqual([r["lesson"] for r in rows if not r["ok"]], [])

    def test_school_bounds(self) -> None:
        """From any pose, the ring course lies in the training area and is flown without a warning."""
        self.assertEqual([r for r in self.results["school_bounds"] if not r["ok"]], [])

    def test_studies(self) -> None:
        """Both protocols run four trials with TLX and drone value recorded, and a stored trial replays."""
        for name in ("study_2x2", "study_loa"):
            r = self.results[name]
            with self.subTest(name):
                self.assertEqual(r["bundleTrials"], 4)
                self.assertEqual(len(set(r["order"])), 4)
                self.assertTrue(r["allTLX"] and r["allDroneValue"])
                self.assertIs(r["replayVerified"], True)

    def test_study_revealed(self) -> None:
        """The revealed drone-value protocol records choices, forms the chosen splits and replays."""
        r = self.results["study_revealed"]
        self.assertTrue(r["designMatches"])
        self.assertTrue(r["allRecorded"])
        self.assertTrue(r["splitsForm"])
        self.assertTrue(r["swarmSizes"])
        self.assertTrue(all(v is True for v in r["replays"]))

    def test_study_policy_switch(self) -> None:
        """Policy switches are logged and replayed in the switching protocol and ignored in the plain one."""
        r = self.results["study_policy_switch"]
        self.assertTrue(r["switchesLogged"])
        self.assertTrue(r["plainIgnores"])
        self.assertTrue(all(x["verified"] is True and x["sameSwitches"] for x in r["replays"]))

    def test_study_counterfactual(self) -> None:
        """Open-loop replays reproduce stored trials; removing the wing orders changes some outcome."""
        rows = self.results["study_counterfactual"]["trials"]
        self.assertTrue(all(t["commands"] > 0 and t["reproduces"] for t in rows))
        self.assertTrue(any(t["dropChanges"] for t in rows))

    def test_spectate_equiv(self) -> None:
        """A spectated trial reproduces the headless lab trial exactly."""
        self.assertEqual(self.results["spectate_equiv"], [True, True])

    def test_replay_determinism(self) -> None:
        """A run with an adaptive wing on degraded comms replays to its end hash."""
        self.assertIs(self.results["replay_determinism"], True)

    def test_boots(self) -> None:
        """Combat and Flight School start and run."""
        self.assertEqual(self.results["boots"], {"combat": 480, "school": 120})


if __name__ == "__main__":
    unittest.main()
