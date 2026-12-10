"""Front end: coordinate conversion and procedural geometry (NumPy only), and controller shaping (if Panda3D is
installed)."""

from __future__ import annotations

import importlib.util
import unittest

import numpy as np

from swarmwars.core.vec import Quat, Vec3
from swarmwars.frontend import coords, geometry


def rotate(q: tuple[float, float, float, float], v: tuple[float, float, float]) -> np.ndarray:
    """Return v rotated by the quaternion (w, x, y, z)."""
    w, x, y, z = q
    u = np.array([x, y, z])
    vv = np.array(v)
    return vv + 2 * np.cross(u, np.cross(u, vv) + w * vv)


class TestCoords(unittest.TestCase):
    """Simulation (Y up, −Z forward) to Panda3D (Z up, +Y forward)."""

    def test_axes(self) -> None:
        """Forward, up and right map to Panda3D's +Y, +Z, +X."""
        self.assertEqual(coords.pos(Vec3(0, 0, -1)), (0, 1, 0))
        self.assertEqual(coords.pos(Vec3(0, 1, 0)), (0, 0, 1))
        self.assertEqual(coords.pos(Vec3(1, 0, 0)), (1, 0, 0))

    def test_rotation_commutes(self) -> None:
        """Rotating in the simulation then converting equals converting then rotating with the converted quaternion."""
        rng = np.random.default_rng(1)
        for _ in range(50):
            a = rng.normal(size=3)
            q = Quat().set_from_axis_angle(Vec3(*(a / np.linalg.norm(a))), float(rng.uniform(-3, 3)))
            v = Vec3(*rng.normal(size=3))
            sim = coords.pos(v.clone().apply_quaternion(q))
            panda = rotate(coords.quat(q), coords.pos(v))
            np.testing.assert_allclose(sim, panda, atol=1e-12)


class TestGeometry(unittest.TestCase):
    """Procedural meshes are closed, outward-facing triangle soup."""

    def check_outward(self, m: geometry.Mesh, center: np.ndarray) -> None:
        """Every face normal points away from the centre."""
        tri = m.p.reshape(-1, 3, 3)
        out = np.einsum('ij,ij->i', m.n[0::3], tri.mean(axis=1) - center)
        self.assertTrue((out > 0).all())

    def test_meshes(self) -> None:
        """Asteroid, ship bodies and a box: shapes, unit normals, outward winding."""
        rock = geometry.asteroid(np.random.default_rng(0), 50.0, np.array([10.0, 0, 0]))
        self.assertEqual(rock.p.shape, (320 * 3, 3))
        np.testing.assert_allclose(np.linalg.norm(rock.n, axis=1), 1, atol=1e-5)
        self.check_outward(rock, np.array([10.0, 0, 0]))
        self.check_outward(geometry.box((1, 2, 3), (2, 2, 2), geometry.hex_rgba(0xffffff)), np.array([1.0, 2, 3]))
        for kind in ('raider', 'drone', 'locust', 'target', 'player'):
            body, glow = geometry.ship(kind, 5.0)
            self.assertEqual(body.interleaved().shape[1], 10)
            self.assertGreater(len(glow.p), 0)
        p, c = geometry.stars(100)
        np.testing.assert_allclose(np.linalg.norm(p, axis=1), 40000, rtol=1e-5)


@unittest.skipUnless(importlib.util.find_spec('panda3d'), 'Panda3D not installed (python/requirements-frontend.txt)')
class TestControls(unittest.TestCase):
    """Axis shaping as the browser's axisMath.js."""

    def test_shape_axis(self) -> None:
        """Deadzone removed and rescaled, expo blend, inversion, clamping."""
        from swarmwars.frontend.controls import apply_deadzone, shape_axis
        self.assertEqual(apply_deadzone(0.05, 0.08), 0)
        self.assertAlmostEqual(apply_deadzone(0.54, 0.08), 0.5)
        self.assertAlmostEqual(shape_axis(1.0), 1.0)
        self.assertAlmostEqual(shape_axis(-0.54), -(0.5 * 0.75 + 0.125 * 0.25))
        self.assertAlmostEqual(shape_axis(0.54, invert=True), -(0.5 * 0.75 + 0.125 * 0.25))


if __name__ == '__main__':
    unittest.main()
