"""Unit tests for the combat layer and the rest of the flight tests.

Python versions of tests in tests/tests.js.
"""

from __future__ import annotations

import unittest
from typing import Any

import numpy as np

from swarmwars.combat.ballistics import intercept_time, lead_point
from swarmwars.combat.guidance import pn_accel
from swarmwars.config import CONFIG
from swarmwars.core.mathutil import clamp
from swarmwars.core.vec import Body, Vec3
from swarmwars.core.world import World
from swarmwars.entities.ship import Ship
from swarmwars.flight.flight_model import Controls, FlightModel, FlightParams
from tests.test_core_flight import params, run


def mini_world(seed: int = 3) -> tuple[World, Any]:
    """Return a world and a function making a drone-stat ship of a team and kind at (x, 0, 0)."""
    w = World(seed)

    def mk(team: str, kind: str, x: float) -> Ship:
        """Add a ship of the given team and kind (drone stats) at (x, 0, 0)."""
        sh = Ship(world=w, team=team, kind=kind, name=kind, stats=CONFIG["drone"])
        sh.object.position.set(x, 0, 0)
        w.add_ship(sh)
        return sh

    return w, mk


class TestBallistics(unittest.TestCase):
    """Intercept and guidance math."""

    def test_intercept_time(self) -> None:
        """intercept_time: stationary target, moving target, unreachable target."""
        self.assertAlmostEqual(intercept_time(Vec3(100, 0, 0), Vec3(), 50) or 0, 2, places=9)
        self.assertAlmostEqual(intercept_time(Vec3(100, 0, 0), Vec3(0, 30, 0), 50) or 0, 2.5, places=9)
        self.assertIsNone(intercept_time(Vec3(100, 0, 0), Vec3(100, 0, 0), 50))

    def test_lead_point(self) -> None:
        """lead_point leads a crossing target."""
        out = Vec3()
        lead_point(out, Vec3(), Vec3(), Vec3(0, 0, -500), Vec3(50, 0, 0), 500, Vec3(), Vec3())
        self.assertTrue(40 < out.x < 60, out.x)

    def test_pn(self) -> None:
        """PN: zero acceleration on a collision course, N·Vc·λ̇ toward a crossing target's motion."""
        a = Vec3()
        pn_accel(a, Vec3(), Vec3(100, 0, 0), Vec3(1000, 0, 0), Vec3(), 4)
        self.assertAlmostEqual(a.length(), 0, places=9)
        pn_accel(a, Vec3(), Vec3(200, 0, 0), Vec3(1000, 0, 0), Vec3(0, 50, 0), 4)
        self.assertTrue(a.y > 0 and abs(a.x) < 1e-9)
        self.assertAlmostEqual(a.y, 4 * 200 * (50 / 1000), places=9)


class TestCollisions(unittest.TestCase):
    """World contact physics."""

    def test_ship_ship(self) -> None:
        """Ship–ship collision: inelastic, momentum conserved, speed-dependent damage, overlap removed."""
        w, mk = mini_world()
        a, b = mk("blue", "leader", 0), mk("blue", "drone", 5)  # overlapping (radii 3.5 + 3.5)
        a.velocity.set(50, 0, 0)
        b.velocity.set(-50, 0, 0)
        m = a.flight.p.mass
        p0 = a.velocity.x * m + b.velocity.x * m
        hits: list[dict[str, Any]] = []
        w.events.on("shipsCollided", hits.append)
        h0 = a.hull + a.shield
        w._collide_ships()
        self.assertAlmostEqual(a.velocity.x * m + b.velocity.x * m, p0, places=6)
        self.assertGreaterEqual(b.velocity.x - a.velocity.x, -1e-9)
        self.assertAlmostEqual(hits[0]["speed"], 100, places=9)
        self.assertGreaterEqual(h0 - max(0, a.hull) - a.shield, min(h0, 51) - 1e-6)  # (100 − 15)·0.6 = 51
        self.assertGreaterEqual(a.position.distance_to(b.position), 7 - 1e-9)


class TestFlightMore(unittest.TestCase):
    """The remaining flight-model tests."""

    def test_coasts(self) -> None:
        """Newton's 1st law: assist off and zero throttle coasts."""
        fm = FlightModel(params())  # type: ignore[arg-type]
        fm.assist = False
        o = Body()
        fm.velocity.set(10, -5, 20)
        run(fm, o, Controls(), 2)
        self.assertAlmostEqual(fm.velocity.x, 10, places=9)
        self.assertAlmostEqual(fm.velocity.z, 20, places=9)
        self.assertAlmostEqual(o.position.x, 20, places=6)
        self.assertAlmostEqual(o.position.y, -10, places=6)

    def test_main_engine(self) -> None:
        """Acceleration respects the main engine limit (a = F/m)."""
        fm = FlightModel(params())  # type: ignore[arg-type]
        fm.step(Body(), Controls(throttle=1), 1 / 60)
        self.assertAlmostEqual(fm.acceleration.length(), 40, places=6)

    def test_rate_controller(self) -> None:
        """The rate controller converges to the commanded pitch rate."""
        fm = FlightModel(params())  # type: ignore[arg-type]
        run(fm, Body(), Controls(pitch=1), 2)
        self.assertAlmostEqual(fm.angular_velocity.x, 1.5, delta=1e-3)

    def test_torque_saturation(self) -> None:
        """Torque saturation limits angular acceleration (10 rad/s² for 0.01 s)."""
        fm = FlightModel(params())  # type: ignore[arg-type]
        fm.step(Body(), Controls(roll=1), 0.01)
        self.assertAlmostEqual(abs(fm.angular_velocity.z), 0.1, places=9)

    def test_attitude_integration(self) -> None:
        """First-order attitude integration: holding π/2 rad/s of pitch for 1 s points the nose up."""
        p: FlightParams = params()  # type: ignore[assignment]
        p.rate_gain = 0  # hold rate
        fm = FlightModel(p)
        fm.angular_velocity.set(np.pi / 2, 0, 0)
        o = Body()
        run(fm, o, Controls(), 1, 240)
        self.assertAlmostEqual(Vec3(0, 0, -1).apply_quaternion(o.quaternion).y, 1, delta=1e-3)

    def test_conventions(self) -> None:
        """Controls convention: +yaw turns the nose right, +roll rolls right."""
        fm, o = FlightModel(params()), Body()  # type: ignore[arg-type]
        run(fm, o, Controls(yaw=1), 0.5)
        self.assertGreater(Vec3(0, 0, -1).apply_quaternion(o.quaternion).x, 0.1)
        fm2, o2 = FlightModel(params()), Body()  # type: ignore[arg-type]
        run(fm2, o2, Controls(roll=1), 0.5)
        self.assertLess(Vec3(1, 0, 0).apply_quaternion(o2.quaternion).y, -0.1)

    def test_config(self) -> None:
        """Config sanity."""
        self.assertEqual(CONFIG["player"]["flight"].g_limit, 9)
        self.assertLess(CONFIG["difficulty"]["trainee"]["enemyDamage"], 1)
        self.assertEqual(clamp(5, 0, 1), 1)


if __name__ == "__main__":
    unittest.main()
