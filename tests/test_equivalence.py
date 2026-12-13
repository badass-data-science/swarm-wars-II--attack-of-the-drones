"""Equivalence of the Python port with the JavaScript simulation.

Replays the inputs of tests/trace/trace.js and compares with the JavaScript results recorded in
golden/trace.json.gz (recorded by scripts/trace.sh, removed with the JavaScript). Numbers must be identical
doubles, not merely close: a port that matches bit for bit inherits every JavaScript finding until the models
change.
"""

from __future__ import annotations

import gzip
import json
import math
import os
import re
import struct
import unittest
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any

from swarmwars.ai.fighter_ai import FighterAI
from swarmwars.combat.weapons import FlakGun, LaserCannons, MissileRack
from swarmwars.config import CONFIG
from swarmwars.core import jsmath
from swarmwars.core.jsnum import js_json
from swarmwars.core.mathutil import clamp, damp_factor, lerp, segment_sphere, smoothstep
from swarmwars.core.rng import Rng, keyed_seed
from swarmwars.core.units import fmt_accel, fmt_angle, fmt_distance, fmt_force, fmt_g, fmt_mass, fmt_speed
from swarmwars.core.vec import Body, Vec3
from swarmwars.core.world import Obstacle, World
from swarmwars.entities.ship import Ship
from swarmwars.entities.targeting import Targeting
from swarmwars.flight.flight_model import Controls, FlightModel, FlightParams, make_flight_params
from swarmwars.flight.pilot import Pilot
from swarmwars.frontend.labels import binding_label, pad_style
from swarmwars.game.factory import create_drone, create_locust, create_raider
from swarmwars.research.experiment import SWEEPABLE, create_trial
from swarmwars.research.version import from_golden
from swarmwars.swarm.flock import Flock
from swarmwars.swarm.metrics import order_parameters
from swarmwars.swarm.squad import Squad

# SWARMWARS_TRACE points at a freshly recorded trace (scripts/check.sh does this to catch JavaScript changes
# that the Python port has not followed); by default the committed one is used.
GOLDEN = Path(os.environ.get("SWARMWARS_TRACE") or Path(__file__).parent / "golden" / "trace.json.gz")
_trace: dict[str, Any] | None = None

# FlightParams field (snake_case) for each JavaScript key.
_PARAM_KEYS = {
    "mass": "mass",
    "inertia": "inertia",
    "maxSpeed": "max_speed",
    "boostMultiplier": "boost_multiplier",
    "pitchRate": "pitch_rate",
    "yawRate": "yaw_rate",
    "rollRate": "roll_rate",
    "rateGain": "rate_gain",
    "velocityGain": "velocity_gain",
    "gLimit": "g_limit",
    "gyroscopic": "gyroscopic",
    "mainThrust": "main_thrust",
    "retroThrust": "retro_thrust",
    "rcsThrust": "rcs_thrust",
    "maxTorque": "max_torque",
}


def trace() -> dict[str, Any]:
    """Return the recorded JavaScript trace (loaded once)."""
    global _trace
    if _trace is None:
        # JSON.stringify writes integral doubles without a decimal point (4.297e16 → "42970892671257130");
        # as a Python int that is not the double's exact value, so long integers are read as floats.
        _trace = json.loads(
            from_golden(gzip.decompress(GOLDEN.read_bytes()).decode()),
            parse_int=lambda s: int(s) if len(s.lstrip("-")) < 16 else float(s),
        )
    return _trace


def first_mismatch(js: list[Any], py: list[Any]) -> str | None:
    """Return where two flat lists first differ (exact float equality), or None."""
    if len(js) != len(py):
        return f"length {len(py)} != {len(js)}"
    for i, (a, b) in enumerate(zip(js, py)):
        same = (a == b) or (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))
        if not same:
            return f"index {i}: python {b!r} != js {a!r}"
    return None


class TestEquivalence(unittest.TestCase):
    """Python results equal the JavaScript reference trace exactly."""

    def assert_same(self, js: list[Any], py: list[Any], what: str) -> None:
        """Fail with the first differing element when the lists differ."""
        msg = first_mismatch(js, py)
        if msg:
            self.fail(f"{what}: {msg}")

    def test_rng(self) -> None:
        """Every Rng method reproduces the JavaScript draws for every seed."""
        for case in trace()["rng"]:
            r = Rng(case["seed"])
            self.assertEqual(r.initial_seed, case["initialSeed"], case["seed"])
            self.assert_same(case["next"], [r.next() for _ in range(40)], f"next seed={case['seed']}")
            self.assert_same(case["range"], [r.range(-250, 900) for _ in range(10)], "range")
            self.assert_same(case["int"], [r.randint(-3, 7) for _ in range(20)], "int")
            self.assert_same(case["sign"], [r.sign() for _ in range(10)], "sign")
            v = Vec3()
            unit = [c for _ in range(40) for c in r.unit_vector(v).to_list()]
            self.assert_same(
                [c for row in case["unit"] for c in row], unit, f"unitVector seed={case['seed']}"
            )

    def test_streams(self) -> None:
        """Keyed streams have the JavaScript seeds and draws (including non-ASCII keys)."""
        for case in trace()["stream"]:
            r = Rng(keyed_seed(Rng(case["seed"]).initial_seed, case["key"]))
            self.assertEqual(r.initial_seed, case["initialSeed"], (case["seed"], case["key"]))
            self.assert_same(case["next"], [r.next(), r.next(), r.next()], f"stream {case['key']!r}")

    def test_math(self) -> None:
        """clamp, lerp, damp_factor, smoothstep and segment_sphere match on random inputs."""
        r = Rng(99)
        rows: list[float] = []
        for _ in range(300):
            a, b, t = r.range(-50, 50), r.range(-50, 50), r.range(-0.5, 1.5)
            p0 = Vec3(r.range(-20, 20), r.range(-20, 20), r.range(-20, 20))
            p1 = Vec3(r.range(-20, 20), r.range(-20, 20), r.range(-20, 20))
            c = Vec3(r.range(-10, 10), r.range(-10, 10), r.range(-10, 10))
            rad = r.range(0.5, 12)
            rows += [
                clamp(a, -10, 10),
                lerp(a, b, t),
                damp_factor(abs(a), abs(t) / 60),
                smoothstep(-20, 30, a),
                segment_sphere(p0, p1, c, rad),
            ]
        self.assert_same([x for row in trace()["math"] for x in row], rows, "math")

    def test_libm(self) -> None:
        """The jsmath module reproduces the browser's Math functions on random arguments.

        sin, cos, acos, atan2, exp, log and hypot.
        """
        self.assertTrue(jsmath.EXACT, "gmpy2 is missing: jsmath falls back to glibc (pip install gmpy2)")
        r = Rng(2024)
        scales = [1e-3, 0.5, 1, 4, 40, 1e3]
        rows: dict[str, list[float]] = {k: [] for k in ("sin", "cos", "acos", "atan2", "exp", "log", "hypot")}
        for i in range(1500):
            s = scales[i % len(scales)]
            x, y, z, u = r.range(-s, s), r.range(-s, s), r.range(-s, s), r.range(-1, 1)
            rows["sin"].append(jsmath.sin(x))
            rows["cos"].append(jsmath.cos(x))
            rows["acos"].append(jsmath.acos(u))
            rows["atan2"].append(jsmath.atan2(y, x))
            rows["exp"].append(jsmath.exp(min(x, 700)))
            rows["log"].append(jsmath.log(abs(x)))
            rows["hypot"].append(jsmath.hypot(x, y, z))
        for k, js in trace()["libm"].items():
            self.assert_same(js, rows[k], f"Math.{k}")

    def test_atan2_hard(self) -> None:
        """jsmath.atan2 matches the browser bit for bit where V8's atan2 is not correctly rounded.

        The trace holds the pair that split Swarm Lab seed 47069, a second near-halfway pair, and every
        combination of zeros, infinities, NaN, subnormals and huge values of both signs.
        """

        def f(h: str) -> float:
            """Return the double with these 16 hex digits of IEEE bits."""
            return float(struct.unpack(">d", bytes.fromhex(h))[0])

        def h(v: float) -> str:
            """Return the IEEE bits of a double as 16 hex digits."""
            return struct.pack(">d", v).hex()

        rows = trace()["atan2Hard"]
        self.assertGreater(len(rows), 200)
        for y, x, r in rows:
            got = jsmath.atan2(f(y), f(x))
            # NaN has many bit patterns; any NaN matches.
            self.assertTrue(h(got) == r or (math.isnan(got) and math.isnan(f(r))), (f(y), f(x), f(r), got))

    def test_units(self) -> None:
        """Display strings match JavaScript formatting (toFixed and Math.round rounding)."""
        fns = [fmt_distance, fmt_speed, fmt_accel, fmt_g, fmt_mass, fmt_force, fmt_angle]
        for row in trace()["units"]:
            x = float(row[0])
            self.assertEqual(row[1:], [f(x) for f in fns], x)

    def test_labels(self) -> None:
        """Control labels match input/labels.js for every binding kind and controller style."""
        rows = trace()["labels"]
        self.assertEqual(len(rows), 800)  # 5 controllers × 40 bindings × long × axis
        for gp, b, long, axis, style, label in rows:
            self.assertEqual(pad_style(gp), style, gp)
            self.assertEqual(binding_label(gp, b, long=long, axis=axis), label, (gp, b, long, axis))

    def test_params(self) -> None:
        """make_flight_params gives the JavaScript parameters for every ship type and a custom spec."""
        custom = make_flight_params(
            mass=777,
            inertia=[10, 20, 30],
            max_speed=99,
            boost_multiplier=1.3,
            accel=11,
            retro=7.5,
            lateral=13,
            pitch_rate=1.1,
            yaw_rate=0.7,
            roll_rate=2.2,
            ang_accel=[3, 4, 5],
        )
        ours = {k: CONFIG[k]["flight"] for k in ("player", "enemy", "drone", "locust")} | {"custom": custom}
        for name, js in trace()["params"].items():
            py = asdict(ours[name])
            self.assertEqual({_PARAM_KEYS[k]: v for k, v in js.items()}, py, name)

    def test_flight(self) -> None:
        """Flight-model and pilot trajectories are bit-identical to JavaScript for every ship type."""
        for run in trace()["flight"]:
            with self.subTest(run=run["name"]):
                rows, events = flight_run(
                    run["name"],
                    run["seed"],
                    run["assist"],
                    run["pilot"],
                    ticks=run["rows"][-1][0] + 1,
                    every=run["rows"][1][0] - run["rows"][0][0],
                )
                self.assertEqual(len(rows), len(run["rows"]))
                for js_row, py_row in zip(run["rows"], rows):
                    msg = first_mismatch(js_row, py_row)
                    if msg:
                        self.fail(f"{run['name']} tick {js_row[0]}: {msg}")
                self.assertEqual([list(e) for e in events], run["events"])

    def test_combat(self) -> None:
        """A 40 s fight is identical to the browser's.

        Raiders, fighters, a drone; lasers, missiles, flak; asteroids, collisions.
        """
        for run in trace()["combat"]:
            with self.subTest(seed=run["seed"]):
                py = combat_run(run["seed"], asteroids=run["asteroids"], ticks=run["ticks"])
                self.assertEqual(py["names"], run["names"])
                for js_snap, py_snap in zip(run["snaps"], py["snaps"]):
                    for name, js_row, py_row in zip(run["names"], js_snap["ships"], py_snap["ships"]):
                        msg = first_mismatch(js_row, py_row)
                        if msg:
                            self.fail(f"seed {run['seed']} tick {js_snap['tick']} {name}: {msg}")
                    self.assertEqual(
                        js_snap, py_snap, f"seed {run['seed']} tick {js_snap['tick']} projectiles"
                    )
                self.assertEqual(len(py["snaps"]), len(run["snaps"]))
                for js_ev, py_ev in zip(run["events"], py["events"]):
                    self.assertEqual(js_ev, py_ev, f"seed {run['seed']}")
                self.assertEqual(len(py["events"]), len(run["events"]))
                self.assertEqual(py["counts"], run["counts"])

    def test_swarm(self) -> None:
        """Wing fights match the browser's ships, squad state and events.

        Every automation level, comms mode and split rule.
        """
        for run in trace()["swarm"]:
            with self.subTest(seed=run["seed"]):
                py = swarm_run(run["seed"], _swarm_cfg(run["seed"]))
                self.assertEqual(py["names"], run["names"])
                for i, (a, b) in enumerate(zip(run["chk"], py["chk"])):
                    if a != b:
                        self.fail(
                            f"seed {run['seed']}: position checksum differs first at tick {30 * (i + 1)}: "
                            f"{b!r} != {a!r}"
                        )
                self.assertEqual(len(py["chk"]), len(run["chk"]))
                for js_snap, py_snap in zip(run["snaps"], py["snaps"]):
                    for name, js_row, py_row in zip(run["names"], js_snap["ships"], py_snap["ships"]):
                        msg = first_mismatch(js_row, py_row)
                        if msg:
                            self.fail(f"seed {run['seed']} tick {js_snap['tick']} {name}: {msg}")
                    for key in ("ctl", "squad", "axes", "assign", "metrics"):
                        self.assertEqual(
                            js_snap[key], py_snap[key], f"seed {run['seed']} tick {js_snap['tick']} {key}"
                        )
                for js_ev, py_ev in zip(run["events"], py["events"]):
                    self.assertEqual(js_ev, py_ev, f"seed {run['seed']}")
                self.assertEqual(len(py["events"]), len(run["events"]))
                self.assertEqual(py["counts"], run["counts"])

    def test_lab(self) -> None:
        """Swarm Lab trials, open-loop replays and counterfactual branches are byte-identical to the JS.

        Covers the swept options and the full result() JSON.
        """
        with ProcessPoolExecutor(min(len(LAB_CASES), os.cpu_count() or 1)) as ex:  # the cases run in parallel
            done = list(ex.map(lab_case, *zip(*LAB_CASES)))
        for (base, _), js, (opts, rows) in zip(LAB_CASES, trace()["lab"], done):
            with self.subTest(seed=base["seed"]):
                self.assertEqual(js_json(opts), js["opts"])
                for key in ("result", "openLoop", "branches"):
                    if key in js or key in rows:
                        a, b = js.get(key), rows.get(key)
                        if a != b:
                            self.fail(
                                f"seed {base['seed']} {key}: first difference: {first_json_difference(a, b)}"
                            )


class BlueAI(FighterAI):
    """FighterAI plus the player's targeting: missiles fire on lock, flak inside 600 m (as in trace.js)."""

    def __init__(self, *, world: World, skill: float, rng_key: str, rack: MissileRack | None) -> None:
        """Create the pilot (as FighterAI) with an optional missile rack and player targeting."""
        super().__init__(world=world, skill=skill, rng_key=rng_key)
        self.rack = rack
        self.targeting = Targeting(CONFIG["player"]["missiles"])

    def update(self, ship: Ship, dt: float) -> Controls:
        """Return FighterAI controls with the secondary trigger set on lock or at flak range."""
        c = super().update(ship, dt)
        self.targeting.set_target(self.target)
        locked = self.targeting.step(self.world, ship, dt)
        if self.rack is not None:
            self.rack.lock_target = locked
        c.fire_secondary = locked is not None or (
            self.target is not None and ship.distance_to(self.target) < 600
        )
        return c


def combat_run(seed: int, asteroids: bool, ticks: int) -> dict[str, Any]:
    """Return the record of one fight; mirrors combatRun in tests/trace/trace.js."""
    w = World(seed)
    r = w.rng
    if asteroids:
        for _ in range(8):
            pos = Vec3(r.range(-900, 900), r.range(-300, 300), r.range(-1500, -300))
            w.obstacles.append(Obstacle(pos, r.range(30, 120)))
    for i in range(5):
        position = Vec3(r.range(-600, 600), r.range(-200, 200), r.range(-2200, -1600))
        d = CONFIG["difficulty"]["ace" if i == 4 else "normal"]
        w.add_ship(
            create_raider(
                w, position=position, look_at=Vec3(), skill=r.range(0.3, 1), wave=1 + i % 2, index=i, d=d
            )
        )
    for i in range(4):
        crewed = i < 3
        rack = MissileRack(CONFIG["player"]["missiles"]) if i == 0 else None
        ai = BlueAI(world=w, skill=r.range(0.5, 1), rng_key=f"blue:{i}", rack=rack)
        ship = Ship(
            world=w,
            team="blue",
            kind="leader" if crewed else "drone",
            name=f"Blue {i + 1}",
            stats=CONFIG["player" if crewed else "drone"],
            controller=ai,
            pilot=CONFIG["pilot"] if crewed else None,
        )
        ship.object.position.set(r.range(-300, 300), r.range(-100, 100), r.range(-100, 100))
        ship.velocity.set(0, 0, -80)
        if not crewed:  # start just ahead of Blue 3 and slower: a ship-ship collision in the first ticks
            ship.object.position.copy(w.ships[-1].position).add(Vec3(0.5, 0, -6))
            ship.velocity.set(0, 0, -20)
        ship.weapons.append(LaserCannons(CONFIG["player" if crewed else "drone"]["lasers"]))
        if rack is not None:
            ship.weapons.append(rack)
        ship.weapons.append(FlakGun(CONFIG["drone"]["flak"]))
        w.add_ship(ship)
    events: list[list[Any]] = []
    counts = {"laserFired": 0, "missileTrail": 0}

    def nm(s: Any) -> str | None:
        """Return a ship's name, or None."""
        return s.name if s is not None else None

    def first(p: dict[str, Any], *keys: str) -> Any:
        """Return the first present, non-None payload value among keys (JavaScript's a || b)."""
        for k in keys:
            if p.get(k) is not None:
                return p[k]
        return None

    def on_any(type_: str, p: dict[str, Any]) -> None:
        """Record an event as trace.js does."""
        if type_ in counts:
            counts[type_] += 1
            return
        events.append(
            [
                w.tick,
                type_,
                nm(first(p, "ship", "a")),
                nm(first(p, "source", "victim", "target", "b")),
                first(p, "amount", "speed"),
                p.get("hullDamage"),
            ]
        )

    w.events.on("*", on_any)
    states = ["attack", "breakoff", "evade"]
    snaps = []
    for i in range(ticks):
        w.step(1 / 60)
        if i % 60 == 59:
            ships = [
                [
                    int(s.alive),
                    *s.position.to_list(),
                    *s.quaternion.to_list(),
                    *s.velocity.to_list(),
                    s.shield,
                    s.hull,
                    s.pilot.strain if s.pilot else -1,
                    states.index(s.controller.state),
                    s.weapons[0].energy,
                ]
                for s in w.ships
            ]
            pr = w.projectiles
            bolts = pr.active_bolts()
            bolt_sum = 0.0
            for b in bolts:
                bolt_sum = bolt_sum + b.pos.x + b.pos.y + b.pos.z
            snaps.append(
                {
                    "tick": w.tick,
                    "ships": ships,
                    "cursor": pr._bolt_cursor,
                    "bolts": len(bolts),
                    "boltSum": bolt_sum if bolts else 0,
                    "missiles": [[*m.pos.to_list(), *m.vel.to_list(), m.life] for m in pr.missiles],
                    "flak": [[*f.pos.to_list(), f.life] for f in pr.flak],
                }
            )
    return {"names": [s.name for s in w.ships], "events": events, "counts": counts, "snaps": snaps}


LAB_CASES: list[tuple[dict[str, Any], list[tuple[str, float]]]] = [
    ({"seed": 1001, "drones": 8, "order": "defend", "raiders": 6, "maxTime": 45}, []),
    (
        {"seed": 1002, "drones": 12, "order": "autoScreen", "raiders": 4, "locusts": 36, "maxTime": 50},
        [("swarmAxes", 3), ("swarmStagger", 4), ("splitRule", 3)],
    ),
    (
        {
            "seed": 1003,
            "drones": 8,
            "order": "consent",
            "comms": "degraded",
            "raiders": 4,
            "locusts": 20,
            "maxTime": 45,
        },
        [("droneG", 12), ("opLatency", 1.5)],
    ),
    (
        {"seed": 1004, "drones": 8, "order": "veto", "raiders": 3, "maxTime": 45},
        [("loss", 0.3), ("latency", 0.4), ("flak", 0), ("safetyRadius", 90)],
    ),
    (
        {
            "seed": 1005,
            "drones": 10,
            "order": "autoScreen",
            "raiders": 3,
            "locusts": 30,
            "maxTime": 50,
            "recordLeader": True,
        },
        [
            ("swarmAxes", 2),
            ("swarmRange", 2600),
            ("overrideOperator", 3),
            ("retaskDelay", 0.5),
            ("adaptiveHold", 1),
            ("screenHold", 300),
        ],
    ),
    (
        {"seed": 1006, "drones": 10, "order": "autoScreen", "raiders": 3, "locusts": 30, "maxTime": 50},
        [
            ("swarmAxes", 3),
            ("splitRule", 3),
            ("feint", 2),
            ("swarmDelay", 4),
            ("raiderDelay", 3),
            ("swarmSpread", 150),
        ],
    ),
    (
        {"seed": 1007, "drones": 10, "order": "autoScreen", "raiders": 2, "locusts": 30, "maxTime": 50},
        [
            ("swarmAxes", 3),
            ("splitFilter", 0),
            ("feint", 1),
            ("feintMode", 1),
            ("swarmMainShare", 0.5),
            ("trackPeriod", 1),
            ("trackNoise", 15),
        ],
    ),
    (
        {"seed": 1008, "drones": 10, "order": "autoScreen", "raiders": 2, "locusts": 30, "maxTime": 50},
        [
            ("swarmAxes", 2),
            ("droneValue", 0),
            ("feint", 1),
            ("feintMode", 2),
            ("swarmSideShare", 0.3),
            ("sensorDelay", 1),
            ("screenReserve", 2),
        ],
    ),
    (
        {"seed": 1009, "drones": 10, "order": "autoScreen", "raiders": 2, "locusts": 30, "maxTime": 50},
        [
            ("swarmAxes", 3),
            ("screenPolicy", 2),
            ("switchOperator", 3),
            ("feint", 0),
            ("feintMode", 3),
            ("splitEarlyAt", 0.5),
            ("maxAxes", 3),
        ],
    ),
    (
        {"seed": 1010, "drones": 8, "order": "autoScreen", "raiders": 4, "locusts": 20, "maxTime": 50},
        [
            ("startOrder", 1),
            ("openingHoldMode", 4),
            ("forwardEscort", 0.25),
            ("defendTriggerExtra", 200),
            ("swarmDelay", 10),
            ("swarmExit", 0),
            ("splitRule", 5),
            ("valueBands", 4),
            ("shipCollisions", 0),
        ],
    ),
    (
        {"seed": 1016, "drones": 6, "order": "auto", "raiders": 5, "maxTime": 50, "withAsteroids": False},
        [("overrideOperator", 2), ("overrideHold", 6), ("range", 800)],
    ),
    (
        {
            "seed": 1012,
            "drones": 6,
            "order": "attack",
            "formation": "ring",
            "raiders": 5,
            "locusts": 12,
            "maxTime": 40,
        },
        [
            ("overrideOperator", 1),
            ("screenPolicy", 1),
            ("switchOperator", 1),
            ("splitNewAxis", 30),
            ("splitNewContact", 2),
            ("splitHorizon", 12),
            ("droneValueThreshold", 3),
        ],
    ),
]


def lab_case(base: dict[str, Any], sweeps: list[tuple[str, float]]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (options, {result, openLoop?, branches?} as JSON text) for a lab case.

    Mirrors labCase in trace.js.
    """
    opts = dict(base)
    for k, v in sweeps:
        SWEEPABLE[k]["apply"](opts, v)
    r = create_trial(dict(opts)).run()
    rows: dict[str, Any] = {"result": js_json(r)}
    if opts.get("recordLeader"):
        script = [{"tick": e["tick"], "cmds": e["cmds"]} for e in r["overrideLog"]]
        ol = {
            **opts,
            "recordLeader": False,
            "overrideOperator": "none",
            "leaderControls": r["leaderControls"],
            "scriptedCommands": script,
            "scriptedHold": 5,
        }
        rows["openLoop"] = js_json(create_trial(ol).run())
    if opts.get("overrideOperator") in ("random", "anticipate"):
        rows["branches"] = [
            js_json(create_trial({**opts, "recordLeader": False, "overrideArms": arms}).run())
            for arms in ({0: "suppress"}, {1: 5})
        ]
    return opts, rows


def first_json_difference(a: Any, b: Any, path: str = "") -> str:
    """Return where two JSON texts (or parsed values) first differ, for a readable failure message."""
    if isinstance(a, str) and isinstance(b, str) and a[:1] in "{[" and b[:1] in "{[":
        a, b = json.loads(a), json.loads(b)
    if isinstance(a, list) and isinstance(b, list):
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                return first_json_difference(x, y, f"{path}[{i}]")
        return f"{path}: lengths {len(a)} != {len(b)}"
    if isinstance(a, dict) and isinstance(b, dict):
        if list(a) != list(b):
            return f"{path}: keys {list(a)} != {list(b)}"
        for k in a:
            if a[k] != b[k]:
                return first_json_difference(a[k], b[k], f"{path}.{k}")
        return f"{path}: equal values, different text"
    return f"{path}: JavaScript {a!r} != Python {b!r}"


def _swarm_cfg(seed: int) -> dict[str, Any]:
    """Return the configuration of a swarm trace run (as swarmCase in tests/trace/trace.js)."""
    hold = {**CONFIG["holdAdapt"], "enabled": True}
    return {
        11: {
            "drones": 8,
            "comms": "degraded",
            "raiders": 3,
            "ticks": 2400,
            "squad": {"safety": {**CONFIG["safety"], "nearMiss": 60}},
            "script": [
                [60, "squadAttack"],
                [600, "squadDefend"],
                [900, "squadDefend"],
                [1300, "squadFormUp"],
                [1400, "squadFormUp"],
                [1500, "squadFormUp"],
                [1600, "squadFormUp"],
                [1800, "squadRecall"],
                [2100, "squadDefend"],
            ],
        },
        12: {
            "drones": 12,
            "raiders": 2,
            "ticks": 3000,
            "squad": {"autonomy": "adaptive", "screenSplit": True, "screenSplitRule": "threat"},
            "groups": [
                {"bearing": 0, "range": 2600, "n": 14},
                {"bearing": 1.6, "range": 2400, "n": 10},
                {"bearing": -1.9, "range": 3400, "n": 8},
            ],
        },
        13: {
            "drones": 8,
            "comms": "contested",
            "raiders": 3,
            "ticks": 3000,
            "squad": {
                "autonomy": "adaptive",
                "retaskDelay": 2,
                "holdAdapt": hold,
                "trackPeriod": 1,
                "trackNoise": 20,
                "sensorDelay": 1,
                "screenSplit": True,
                "screenSplitRule": "value",
                "screenReserve": 2,
                "forwardEscort": 0.25,
                "overrideHold": 6,
                "holdNow": 6,
            },
            "script": [
                [300, "squadDefend"],
                [420, "squadDefend"],
                [900, "squadDefend"],
                [930, "squadDefend"],
                [1500, "squadAttack"],
                [1560, "squadAttack"],
            ],
            "groups": [
                {"bearing": 0.3, "range": 2700, "n": 12, "prey": True},
                {"bearing": -1.2, "range": 3000, "n": 12},
            ],
        },
        14: {
            "drones": 6,
            "raiders": 4,
            "ticks": 2400,
            "squad": {"autonomy": "veto", "screenSplit": True, "screenHold": 300},
            "script": [[200, "squadDefend"], [1600, "squadRecall"], [1900, "squadDefend"]],
            "groups": [
                {"bearing": 0.8, "range": 2500, "n": 6, "via": [900, 0, -400]},
                {"bearing": -0.8, "range": 2500, "n": 6},
            ],
        },
        15: {
            "drones": 6,
            "comms": "degraded",
            "raiders": 2,
            "ticks": 2400,
            "squad": {
                "autonomy": "consent",
                "screenSplit": True,
                "screenSplitRule": "valueThreshold",
                "maxAxes": 3,
                "openingHoldMode": 2,
                "droneValue": 0,
            },
            "script": [[300, "squadDefend"], [1500, "squadAttack"], [1900, "squadFormUp"]],
            "groups": [{"bearing": 0, "range": 2600, "n": 10}, {"bearing": 2.4, "range": 2600, "n": 5}],
        },
    }[seed]


def snake(name: str) -> str:
    """Return the Python attribute name for a JavaScript one (screenSplitRule → screen_split_rule)."""
    return re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), name)


def swarm_run(seed: int, cfg: dict[str, Any]) -> dict[str, Any]:
    """Return the record of one wing fight; mirrors swarmRun in tests/trace/trace.js."""
    w = World(seed)
    r = w.rng
    h = 1 / 60
    for _ in range(6):
        pos = Vec3(r.range(-1200, 1200), r.range(-300, 300), r.range(-2500, 0))
        w.obstacles.append(Obstacle(pos, r.range(30, 110)))
    leader_ctl = FighterAI(world=w, skill=0.6, rng_key="leader")
    leader = Ship(
        world=w,
        team="blue",
        kind="leader",
        name="Leader",
        stats=CONFIG["player"],
        controller=leader_ctl,
        pilot=CONFIG["pilot"],
    )
    leader.object.position.set(0, 0, 800)
    leader.velocity.set(0, 0, -60)
    leader.weapons.append(LaserCannons(CONFIG["player"]["lasers"]))
    w.add_ship(leader)
    squad = Squad(w, leader, comms=cfg.get("comms", "ideal"))
    for k, v in cfg.get("squad", {}).items():
        attr = snake(k)
        assert hasattr(squad, attr), attr
        setattr(squad, attr, v)
    for i in range(cfg["drones"]):
        d = create_drone(w, name=f"D{i + 1}")
        d.object.position.copy(leader.position).add(
            Vec3(r.range(-80, 80), r.range(-30, 30), r.range(20, 120))
        )
        d.velocity.set(0, 0, -60)
        squad.add(d)
        w.add_ship(d)
    for i in range(cfg["raiders"]):
        position = Vec3(r.range(-700, 700), r.range(-200, 200), r.range(-2600, -1600))
        w.add_ship(
            create_raider(w, position=position, look_at=leader.position, skill=r.range(0.4, 0.9), index=i)
        )
    flock = Flock(w)
    idx = 0
    for g in cfg.get("groups", []):
        center = Vec3(
            jsmath.sin(g["bearing"]) * g["range"],
            r.range(-100, 100),
            800 - jsmath.cos(g["bearing"]) * g["range"],
        )
        for _ in range(g["n"]):
            pos = center.clone().add(Vec3(r.range(-120, 120), r.range(-60, 60), r.range(-120, 120)))
            loc = create_locust(w, flock, position=pos, look_at=leader.position, index=idx)
            idx += 1
            if g.get("prey"):
                loc.controller.prey_drones = True
            if g.get("via"):
                wp = Vec3(*g["via"])
                loc.controller.via = lambda wp=wp: wp
            w.add_ship(loc)
    script = dict((t, c) for t, c in cfg.get("script", []))
    events: list[list[Any]] = []
    counts = {"laserFired": 0, "missileTrail": 0}

    def first(p: dict[str, Any], *keys: str) -> Any:
        """Return the first present, non-None payload value among keys (JavaScript's a ?? b / a || b)."""
        for k in keys:
            if p.get(k) is not None:
                return p[k]
        return None

    def on_any(type_: str, p: dict[str, Any]) -> None:
        """Record an event as trace.js does."""
        if type_ in counts:
            counts[type_] += 1
            return
        a = first(p, "ship", "a")
        b = first(p, "source", "victim", "target", "b")
        events.append(
            [
                w.tick,
                type_,
                a.name if a is not None else None,
                b.name if b is not None else None,
                first(p, "amount", "speed", "distance"),
                first(p, "command", "how"),
            ]
        )

    w.events.on("*", on_any)
    names = [x.name for x in w.ships]
    by_name = {x.name: x for x in w.ships}
    snaps = []
    chk: list[Any] = []
    for _ in range(cfg["ticks"]):
        w.step(h)
        squad.step(h)
        if w.tick in script:
            squad.command(script[w.tick], leader_ctl.target)
        for x in list(w.ships):
            if not x.alive and x is not leader:
                w.remove_ship(x)
        if cfg.get("everyTick"):
            chk.append(
                [
                    [
                        x.name,
                        *x.position.to_list(),
                        *x.quaternion.to_list(),
                        *x.velocity.to_list(),
                        *x.flight.angular_velocity.to_list(),
                    ]
                    for x in w.ships
                ]
            )
        elif w.tick % 30 == 0:
            c = 0.0
            for x in w.ships:
                c += x.position.x + x.position.y + x.position.z  # c + (x + y + z), as JavaScript's c += …
            chk.append(c)
        if w.tick % 120 == 0:
            ships = [
                [int(x.alive), *x.position.to_list(), *x.velocity.to_list(), x.hull, x.shield]
                for x in (by_name[n] for n in names)
            ]
            ctl = [
                [
                    d.controller.mode,
                    d.controller.safety_overrides,
                    d.controller.hold_fires,
                    d.controller.state,
                ]
                for d in squad.drones
            ]
            op = order_parameters([d for d in squad.drones if d.alive])
            st = squad.proposal_stats
            snaps.append(
                {
                    "tick": w.tick,
                    "ships": ships,
                    "ctl": ctl,
                    "squad": [
                        squad.order,
                        squad.formation,
                        squad.version,
                        squad.auto_decisions,
                        squad.order_changes,
                        squad.retasks,
                        squad.near_misses,
                        squad.synced,
                        squad.hold_now,
                        squad.override_timer,
                        squad.new_axis_updates,
                        squad.forward_updates,
                        squad.net.sent,
                        squad.net.lost,
                        squad.net.delivered,
                        len(squad.net.inflight),
                        st.proposed,
                        st.accepted,
                        st.vetoed,
                        st.auto_executed,
                        st.expired,
                    ],
                    "axes": [
                        *squad.threat_axis.to_list(),
                        *(c for v in squad.screen_axes for c in v.to_list()),
                    ],
                    "assign": [[d.name, t.name] for d, t in squad.assignments.items()],
                    "metrics": [op["polarization"], op["milling"], op["dispersion"], op["nnd"]]
                    if op
                    else None,
                }
            )
    return {"names": names, "events": events, "counts": counts, "snaps": snaps, "chk": chk}


def _run_params(name: str) -> FlightParams:
    """Return the flight params of a trace run by name (tests/trace/trace.js flightCase)."""
    ship = name.split("-")[0]
    p = CONFIG[ship]["flight"]
    if name == "player-gyro":
        p = FlightParams(**{**asdict(p), "gyroscopic": True})
    return p


def flight_run(
    name: str, seed: int, assist: bool, pilot: dict[str, Any] | None, ticks: int, every: int
) -> tuple[list[list[float]], list[tuple[int, str]]]:
    """Return (state rows, pilot events) of one trace run; mirrors flightRun in tests/trace/trace.js."""
    params = _run_params(name)
    fm = FlightModel(params)
    o = Body()
    r = Rng(seed)
    fm.assist = assist
    o.position.set(r.range(-100, 100), r.range(-100, 100), r.range(-100, 100))
    o.quaternion.set(r.range(-1, 1), r.range(-1, 1), r.range(-1, 1), r.range(-1, 1)).normalize()
    fm.velocity.set(r.range(-60, 60), r.range(-60, 60), r.range(-60, 60))
    pl = Pilot(pilot) if pilot is not None else None
    c = Controls()
    rows: list[list[float]] = []
    events: list[tuple[int, str]] = []
    for i in range(ticks):
        if i % 30 == 0:
            c.pitch = r.range(-1, 1)
            c.yaw = r.range(-1, 1)
            c.roll = r.range(-1, 1)
            c.throttle = r.next()
            c.boost = r.next() < 0.25
            if r.next() < 0.3:
                c.pitch = r.sign()  # full stick: drive the G limiter and the pilot
        fm.step(o, c, 1 / 60)
        ev = pl.step(fm.force, params.mass, 1 / 60) if pl else None
        if ev:
            events.append((i, ev))
        if i % every == every - 1:
            row: list[float] = [
                i,
                *o.position.to_list(),
                *o.quaternion.to_list(),
                *fm.velocity.to_list(),
                *fm.angular_velocity.to_list(),
                *fm.force.to_list(),
                *fm.torque.to_list(),
                *fm.acceleration.to_list(),
                int(fm.saturated.lateral),
                int(fm.saturated.torque),
                int(fm.g_limited),
                int(fm.boosting),
            ]
            if pl:
                row += [pl.strain, pl.redout, pl.gloc, pl.load, pl.gz, pl.gx, pl.gy, pl.capacity]
            rows.append(row)
    return rows, events


if __name__ == "__main__":
    unittest.main()
