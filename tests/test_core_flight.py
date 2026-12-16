"""Unit tests for the core and flight modules (Python versions of the matching tests in tests/tests.js)."""

from __future__ import annotations

import unittest

from swarmwars.core.events import Events
from swarmwars.core.jsnum import i32, imul, js_round, to_fixed, u32
from swarmwars.core.mathutil import segment_sphere
from swarmwars.core.rng import Rng
from swarmwars.core.vec import Body, Quat, Vec3
from swarmwars.flight.flight_model import Controls, FlightModel, make_flight_params
from swarmwars.flight.pilot import Pilot


def params(**kw: float) -> object:
    """Return the flight params used by the JavaScript unit tests."""
    spec = dict(
        mass=10000,
        inertia=[50000, 50000, 50000],
        max_speed=100,
        boost_multiplier=2,
        accel=40,
        retro=30,
        lateral=60,
        pitch_rate=1.5,
        yaw_rate=1,
        roll_rate=3,
        ang_accel=[10, 10, 10],
        g_limit=9,
    )
    spec.update(kw)
    return make_flight_params(**spec)  # type: ignore[arg-type]


def run(fm: FlightModel, obj: Body, controls: Controls, seconds: float, hz: int = 60) -> None:
    """Step fm for the given time at hz."""
    for _ in range(int(seconds * hz)):
        fm.step(obj, controls, 1 / hz)


class TestJsNum(unittest.TestCase):
    """JavaScript number semantics."""

    def test_int_ops(self) -> None:
        """u32, i32 and imul wrap like JavaScript."""
        self.assertEqual(u32(-1), 0xFFFFFFFF)
        self.assertEqual(u32(3.7), 3)
        self.assertEqual(u32(-3.7), 0xFFFFFFFD)
        self.assertEqual(i32(0xFFFFFFFF), -1)
        self.assertEqual(imul(0xFFFFFFFF, 5), u32(-5))

    def test_rounding(self) -> None:
        """js_round rounds halves up; to_fixed rounds the exact double, exact halves to even (NumPy)."""
        self.assertEqual([js_round(x) for x in (0.5, 1.5, 2.5, -0.5, -2.5, -2.6)], [1, 2, 3, -0.0, -2, -3])
        self.assertEqual(to_fixed(1.005, 2), "1.00")  # 1.005 is 1.00499999999999989… as a double
        self.assertEqual(to_fixed(0.125, 2), "0.12")  # an exact half: to even
        self.assertEqual(to_fixed(0.375, 2), "0.38")
        self.assertEqual(to_fixed(2.5, 0), "2")
        self.assertEqual(to_fixed(12.0, 3), "12.000")
        self.assertEqual(to_fixed(-0.0, 1), "0.0")


class TestMath(unittest.TestCase):
    """Geometry helpers."""

    def test_segment_sphere(self) -> None:
        """segment_sphere: hit, miss, start inside, moving away."""
        c = Vec3()
        self.assertAlmostEqual(segment_sphere(Vec3(-10, 0, 0), Vec3(10, 0, 0), c, 1), 0.45, places=9)
        self.assertEqual(segment_sphere(Vec3(-10, 5, 0), Vec3(10, 5, 0), c, 1), -1)
        self.assertEqual(segment_sphere(Vec3(0, 0, 0), Vec3(10, 0, 0), c, 1), 0)
        self.assertEqual(segment_sphere(Vec3(5, 0, 0), Vec3(10, 0, 0), c, 1), -1)

    def test_rotation(self) -> None:
        """A quarter turn about +Y takes forward (−Z) to −X; the inverse undoes it."""
        q = Quat(0, 0.7071067811865476, 0, 0.7071067811865476)
        v = Vec3(0, 0, -1).apply_quaternion(q)
        for a, b in zip(v.to_list(), [-1, 0, 0]):
            self.assertAlmostEqual(a, b, places=12)
        v.apply_quaternion(q.clone().invert())
        for a, b in zip(v.to_list(), [0, 0, -1]):
            self.assertAlmostEqual(a, b, places=12)


class TestRng(unittest.TestCase):
    """Seeded generator."""

    def test_deterministic(self) -> None:
        """Same seed, same sequence; different seed, different sequence; unit vectors have length 1."""
        a, b, c = Rng(42), Rng(42), Rng(43)
        sa = [a.next() for _ in range(3)]
        self.assertEqual(sa, [b.next() for _ in range(3)])
        self.assertNotEqual(c.next(), sa[0])
        self.assertAlmostEqual(Rng(1).unit_vector(Vec3()).length(), 1, places=9)

    def test_int_bounds(self) -> None:
        """Rng.randint covers both ends and nothing outside."""
        r = Rng(5)
        seen = {r.randint(-2, 2) for _ in range(500)}
        self.assertEqual(seen, {-2, -1, 0, 1, 2})


class TestEvents(unittest.TestCase):
    """Event bus."""

    def test_emit_and_unsubscribe(self) -> None:
        """Typed handlers get the payload, '*' handlers get (type, payload); unsubscribe stops delivery."""
        ev = Events()
        got: list[object] = []
        off = ev.on("boltHit", got.append)
        ev.on("*", lambda t, p: got.append((t, p)))
        ev.emit("boltHit", 1)
        off()
        ev.emit("boltHit", 2)
        self.assertEqual(got, [1, ("boltHit", 1), ("boltHit", 2)])


class TestFlight(unittest.TestCase):
    """Flight model and pilot."""

    def test_assist_tracks_speed(self) -> None:
        """Assist tracks the commanded speed along the nose."""
        fm = FlightModel(params())  # type: ignore[arg-type]
        o = Body()
        run(fm, o, Controls(throttle=0.5), 6)
        self.assertAlmostEqual(fm.velocity.z, -50, delta=0.5)
        self.assertAlmostEqual(fm.velocity.x, 0, delta=1e-6)

    def test_g_limiter(self) -> None:
        """The G limiter caps total acceleration."""
        p = make_flight_params(
            mass=1000,
            inertia=[1, 1, 1],
            max_speed=1000,
            boost_multiplier=1,
            accel=200,
            retro=200,
            lateral=200,
            pitch_rate=1,
            yaw_rate=1,
            roll_rate=1,
            ang_accel=[1, 1, 1],
            g_limit=5,
        )
        fm = FlightModel(p)
        fm.velocity.set(300, 0, 0)
        fm.step(Body(), Controls(throttle=1), 1 / 60)
        self.assertLessEqual(fm.g_load, 5.0001)

    def test_pilot_gloc(self) -> None:
        """Strain builds above tolerance to G-LOC in (excess/τ)⁻¹ s, and the pilot recovers.

        Forward G is tolerated.
        """
        pl = Pilot({"tolerance": 6, "onsetTau": 6, "glocDuration": 4})
        f = Vec3(0, 8 * 9.81 * 1000, 0)  # 8 g positive
        gloc, t = False, 0.0
        while not gloc and t < 10:
            gloc = pl.step(f, 1000, 1 / 60) == "gloc"
            t += 1 / 60
        self.assertTrue(gloc)
        self.assertAlmostEqual(t, 3, delta=0.05)  # excess 2 g, tau 6 -> 3 s
        self.assertFalse(pl.conscious)
        none = Vec3()
        for _ in range(int(4.1 * 60)):
            pl.step(none, 1000, 1 / 60)
        self.assertTrue(pl.conscious)
        eyeballs_in = Vec3(0, 0, -9 * 9.81 * 1000)  # 9 g forward
        pl.reset()
        for _ in range(600):
            pl.step(eyeballs_in, 1000, 1 / 60)
        self.assertEqual(pl.strain, 0)


if __name__ == "__main__":
    unittest.main()
