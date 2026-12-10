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
from swarmwars.core.mathutil import clamp, damp_factor, lerp, segment_sphere, smoothstep
from swarmwars.core.rng import Rng, keyed_seed
from swarmwars.core.units import fmt_accel, fmt_angle, fmt_distance, fmt_force, fmt_g, fmt_mass, fmt_speed
from swarmwars.core.vec import Body, Vec3
from swarmwars.flight.flight_model import Controls, FlightModel, FlightParams, make_flight_params
from swarmwars.flight.pilot import Pilot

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
        _trace = json.loads(GOLDEN.read_text())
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
