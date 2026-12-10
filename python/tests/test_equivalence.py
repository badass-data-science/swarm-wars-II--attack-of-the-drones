"""Equivalence of the Python port with the JavaScript simulation.

Replays the inputs of tests/trace/trace.js and compares with the JavaScript results recorded in
golden/core_flight.json (scripts/trace.sh). Numbers must be identical doubles, not merely close:
a port that matches bit for bit inherits every JavaScript finding until the models change.
"""

from __future__ import annotations

import json
import math
import os
import unittest
from dataclasses import asdict
from pathlib import Path
from typing import Any

from swarmwars.config import CONFIG
from swarmwars.core import jsmath
from swarmwars.core.mathutil import clamp, damp_factor, lerp, segment_sphere, smoothstep
from swarmwars.core.rng import Rng, keyed_seed
from swarmwars.core.units import fmt_accel, fmt_angle, fmt_distance, fmt_force, fmt_g, fmt_mass, fmt_speed
from swarmwars.core.vec import Body, Vec3
from swarmwars.flight.flight_model import Controls, FlightModel, FlightParams, make_flight_params
from swarmwars.flight.pilot import Pilot
from swarmwars.ai.fighter_ai import FighterAI
from swarmwars.combat.weapons import FlakGun, LaserCannons, MissileRack
from swarmwars.core.world import Obstacle, World
from swarmwars.entities.ship import Ship
from swarmwars.entities.targeting import Targeting
from swarmwars.game.factory import create_raider

# SWARMWARS_TRACE points at a freshly recorded trace (scripts/check.sh does this to catch JavaScript changes
# that the Python port has not followed); by default the committed one is used.
GOLDEN = Path(os.environ.get('SWARMWARS_TRACE') or Path(__file__).parent / 'golden' / 'core_flight.json')
_trace: dict[str, Any] | None = None

# FlightParams field (snake_case) for each JavaScript key.
_PARAM_KEYS = {
    'mass': 'mass', 'inertia': 'inertia', 'maxSpeed': 'max_speed', 'boostMultiplier': 'boost_multiplier',
    'pitchRate': 'pitch_rate', 'yawRate': 'yaw_rate', 'rollRate': 'roll_rate', 'rateGain': 'rate_gain',
    'velocityGain': 'velocity_gain', 'gLimit': 'g_limit', 'gyroscopic': 'gyroscopic', 'mainThrust': 'main_thrust',
    'retroThrust': 'retro_thrust', 'rcsThrust': 'rcs_thrust', 'maxTorque': 'max_torque',
}


def trace() -> dict[str, Any]:
    """Return the recorded JavaScript trace (loaded once)."""
    global _trace
    if _trace is None:
        # JSON.stringify writes integral doubles without a decimal point (4.297e16 → "42970892671257130");
        # as a Python int that is not the double's exact value, so long integers are read as floats.
        _trace = json.loads(GOLDEN.read_text(), parse_int=lambda s: int(s) if len(s.lstrip('-')) < 16 else float(s))
    return _trace


def first_mismatch(js: list[Any], py: list[Any]) -> str | None:
    """Return a description of the first position where two flat lists differ (exact float equality), or None."""
    if len(js) != len(py):
        return f'length {len(py)} != {len(js)}'
    for i, (a, b) in enumerate(zip(js, py)):
        same = (a == b) or (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))
        if not same:
            return f'index {i}: python {b!r} != js {a!r}'
    return None


class TestEquivalence(unittest.TestCase):
    """Python results equal the JavaScript reference trace exactly."""

    def assert_same(self, js: list[Any], py: list[Any], what: str) -> None:
        """Fail with the first differing element when the lists differ."""
        msg = first_mismatch(js, py)
        if msg:
            self.fail(f'{what}: {msg}')

    def test_rng(self) -> None:
        """Every Rng method reproduces the JavaScript draws for every seed."""
        for case in trace()['rng']:
            r = Rng(case['seed'])
            self.assertEqual(r.initial_seed, case['initialSeed'], case['seed'])
            self.assert_same(case['next'], [r.next() for _ in range(40)], f"next seed={case['seed']}")
            self.assert_same(case['range'], [r.range(-250, 900) for _ in range(10)], 'range')
            self.assert_same(case['int'], [r.randint(-3, 7) for _ in range(20)], 'int')
            self.assert_same(case['sign'], [r.sign() for _ in range(10)], 'sign')
            v = Vec3()
            unit = [c for _ in range(40) for c in r.unit_vector(v).to_list()]
            self.assert_same([c for row in case['unit'] for c in row], unit, f"unitVector seed={case['seed']}")

    def test_streams(self) -> None:
        """Keyed streams have the JavaScript seeds and draws (including non-ASCII keys)."""
        for case in trace()['stream']:
            r = Rng(keyed_seed(Rng(case['seed']).initial_seed, case['key']))
            self.assertEqual(r.initial_seed, case['initialSeed'], (case['seed'], case['key']))
            self.assert_same(case['next'], [r.next(), r.next(), r.next()], f"stream {case['key']!r}")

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
            rows += [clamp(a, -10, 10), lerp(a, b, t), damp_factor(abs(a), abs(t) / 60), smoothstep(-20, 30, a),
                     segment_sphere(p0, p1, c, rad)]
        self.assert_same([x for row in trace()['math'] for x in row], rows, 'math')

    def test_libm(self) -> None:
        """jsmath reproduces the browser's sin, cos, acos, atan2, exp, log and hypot on random arguments."""
        self.assertTrue(jsmath.EXACT, 'gmpy2 is missing: jsmath falls back to glibc (pip install gmpy2)')
        r = Rng(2024)
        scales = [1e-3, 0.5, 1, 4, 40, 1e3]
        rows: dict[str, list[float]] = {k: [] for k in ('sin', 'cos', 'acos', 'atan2', 'exp', 'log', 'hypot')}
        for i in range(1500):
            s = scales[i % len(scales)]
            x, y, z, u = r.range(-s, s), r.range(-s, s), r.range(-s, s), r.range(-1, 1)
            rows['sin'].append(jsmath.sin(x))
            rows['cos'].append(jsmath.cos(x))
            rows['acos'].append(jsmath.acos(u))
            rows['atan2'].append(jsmath.atan2(y, x))
            rows['exp'].append(jsmath.exp(min(x, 700)))
            rows['log'].append(jsmath.log(abs(x)))
            rows['hypot'].append(jsmath.hypot(x, y, z))
        for k, js in trace()['libm'].items():
            self.assert_same(js, rows[k], f'Math.{k}')

    def test_units(self) -> None:
        """Display strings match JavaScript formatting (toFixed and Math.round rounding)."""
        fns = [fmt_distance, fmt_speed, fmt_accel, fmt_g, fmt_mass, fmt_force, fmt_angle]
        for row in trace()['units']:
            x = float(row[0])
            self.assertEqual(row[1:], [f(x) for f in fns], x)

    def test_params(self) -> None:
        """make_flight_params gives the JavaScript parameters for every ship type and a custom spec."""
        custom = make_flight_params(mass=777, inertia=[10, 20, 30], max_speed=99, boost_multiplier=1.3, accel=11,
                                    retro=7.5, lateral=13, pitch_rate=1.1, yaw_rate=0.7, roll_rate=2.2,
                                    ang_accel=[3, 4, 5])
        ours = {k: CONFIG[k]['flight'] for k in ('player', 'enemy', 'drone', 'locust')} | {'custom': custom}
        for name, js in trace()['params'].items():
            py = asdict(ours[name])
            self.assertEqual({_PARAM_KEYS[k]: v for k, v in js.items()}, py, name)

    def test_flight(self) -> None:
        """Flight-model and pilot trajectories are bit-identical to JavaScript for every ship type."""
        for run in trace()['flight']:
            with self.subTest(run=run['name']):
                rows, events = flight_run(run['name'], run['seed'], run['assist'], run['pilot'],
                                          ticks=run['rows'][-1][0] + 1, every=run['rows'][1][0] - run['rows'][0][0])
                self.assertEqual(len(rows), len(run['rows']))
                for js_row, py_row in zip(run['rows'], rows):
                    msg = first_mismatch(js_row, py_row)
                    if msg:
                        self.fail(f"{run['name']} tick {js_row[0]}: {msg}")
                self.assertEqual([list(e) for e in events], run['events'])

    def test_combat(self) -> None:
        """A 40 s fight (raiders, fighters, drone; lasers, missiles, flak; asteroids, collisions) is identical."""
        for run in trace()['combat']:
            with self.subTest(seed=run['seed']):
                py = combat_run(run['seed'], asteroids=run['asteroids'], ticks=run['ticks'])
                self.assertEqual(py['names'], run['names'])
                for js_snap, py_snap in zip(run['snaps'], py['snaps']):
                    for name, js_row, py_row in zip(run['names'], js_snap['ships'], py_snap['ships']):
                        msg = first_mismatch(js_row, py_row)
                        if msg:
                            self.fail(f"seed {run['seed']} tick {js_snap['tick']} {name}: {msg}")
                    self.assertEqual(js_snap, py_snap, f"seed {run['seed']} tick {js_snap['tick']} projectiles")
                self.assertEqual(len(py['snaps']), len(run['snaps']))
                for js_ev, py_ev in zip(run['events'], py['events']):
                    self.assertEqual(js_ev, py_ev, f"seed {run['seed']}")
                self.assertEqual(len(py['events']), len(run['events']))
                self.assertEqual(py['counts'], run['counts'])


class BlueAI(FighterAI):
    """FighterAI plus the player's targeting: missiles fire on lock, flak inside 600 m (as in trace.js)."""

    def __init__(self, *, world: World, skill: float, rng_key: str, rack: MissileRack | None) -> None:
        super().__init__(world=world, skill=skill, rng_key=rng_key)
        self.rack = rack
        self.targeting = Targeting(CONFIG['player']['missiles'])

    def update(self, ship: Ship, dt: float) -> Controls:
        """Return FighterAI controls with the secondary trigger set on lock or at flak range."""
        c = super().update(ship, dt)
        self.targeting.set_target(self.target)
        locked = self.targeting.step(self.world, ship, dt)
        if self.rack is not None:
            self.rack.lock_target = locked
        c.fire_secondary = locked is not None or (self.target is not None and ship.distance_to(self.target) < 600)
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
        d = CONFIG['difficulty']['ace' if i == 4 else 'normal']
        w.add_ship(create_raider(w, position=position, look_at=Vec3(), skill=r.range(0.3, 1), wave=1 + i % 2, index=i,
                                 d=d))
    for i in range(4):
        crewed = i < 3
        rack = MissileRack(CONFIG['player']['missiles']) if i == 0 else None
        ai = BlueAI(world=w, skill=r.range(0.5, 1), rng_key=f'blue:{i}', rack=rack)
        ship = Ship(world=w, team='blue', kind='leader' if crewed else 'drone', name=f'Blue {i + 1}',
                    stats=CONFIG['player' if crewed else 'drone'], controller=ai, pilot=CONFIG['pilot'] if crewed else None)
        ship.object.position.set(r.range(-300, 300), r.range(-100, 100), r.range(-100, 100))
        ship.velocity.set(0, 0, -80)
        if not crewed:  # start just ahead of Blue 3 and slower: a ship-ship collision in the first ticks
            ship.object.position.copy(w.ships[-1].position).add(Vec3(0.5, 0, -6))
            ship.velocity.set(0, 0, -20)
        ship.weapons.append(LaserCannons(CONFIG['player' if crewed else 'drone']['lasers']))
        if rack is not None:
            ship.weapons.append(rack)
        ship.weapons.append(FlakGun(CONFIG['drone']['flak']))
        w.add_ship(ship)
    events: list[list[Any]] = []
    counts = {'laserFired': 0, 'missileTrail': 0}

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
        events.append([w.tick, type_, nm(first(p, 'ship', 'a')), nm(first(p, 'source', 'victim', 'target', 'b')),
                       first(p, 'amount', 'speed'), p.get('hullDamage')])

    w.events.on('*', on_any)
    states = ['attack', 'breakoff', 'evade']
    snaps = []
    for i in range(ticks):
        w.step(1 / 60)
        if i % 60 == 59:
            ships = [[int(s.alive), *s.position.to_list(), *s.quaternion.to_list(), *s.velocity.to_list(), s.shield,
                      s.hull, s.pilot.strain if s.pilot else -1, states.index(s.controller.state), s.weapons[0].energy]
                     for s in w.ships]
            pr = w.projectiles
            bolts = pr.active_bolts()
            bolt_sum = 0.0
            for b in bolts:
                bolt_sum = bolt_sum + b.pos.x + b.pos.y + b.pos.z
            snaps.append({'tick': w.tick, 'ships': ships, 'cursor': pr._bolt_cursor, 'bolts': len(bolts),
                          'boltSum': bolt_sum if bolts else 0,
                          'missiles': [[*m.pos.to_list(), *m.vel.to_list(), m.life] for m in pr.missiles],
                          'flak': [[*f.pos.to_list(), f.life] for f in pr.flak]})
    return {'names': [s.name for s in w.ships], 'events': events, 'counts': counts, 'snaps': snaps}


def _run_params(name: str) -> FlightParams:
    """Return the flight params of a trace run by name (tests/trace/trace.js flightCase)."""
    ship = name.split('-')[0]
    p = CONFIG[ship]['flight']
    if name == 'player-gyro':
        p = FlightParams(**{**asdict(p), 'gyroscopic': True})
    return p


def flight_run(name: str, seed: int, assist: bool, pilot: dict[str, Any] | None, ticks: int,
               every: int) -> tuple[list[list[float]], list[tuple[int, str]]]:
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
            row: list[float] = [i, *o.position.to_list(), *o.quaternion.to_list(), *fm.velocity.to_list(),
                                *fm.angular_velocity.to_list(), *fm.force.to_list(), *fm.torque.to_list(),
                                *fm.acceleration.to_list(), int(fm.saturated.lateral), int(fm.saturated.torque),
                                int(fm.g_limited), int(fm.boosting)]
            if pl:
                row += [pl.strain, pl.redout, pl.gloc, pl.load, pl.gz, pl.gx, pl.gy, pl.capacity]
            rows.append(row)
    return rows, events


if __name__ == '__main__':
    unittest.main()
