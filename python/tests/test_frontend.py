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


class TestSounds(unittest.TestCase):
    """Synthesized clips (NumPy + SciPy) follow the browser's WebAudio recipes."""

    def test_envelope(self) -> None:
        """Exponential attack–decay: 0.0001 at start, the peak at the attack time, 0.0001 at the end, then 0."""
        from swarmwars.frontend import sounds
        e = sounds.env(int(0.2 * sounds.SR), 0.01, 0.5, 0.1)
        self.assertAlmostEqual(e[0], 0.0001)
        self.assertAlmostEqual(e[int(0.01 * sounds.SR)], 0.5, places=6)
        self.assertAlmostEqual(e[int(0.1 * sounds.SR)], 0.0001, places=6)
        self.assertEqual(e[-1], 0)

    def test_catalogue(self) -> None:
        """Every clip is finite, normalized, and as long as its recipe; the laser sweeps down in pitch."""
        from swarmwars.frontend import sounds
        clips = sounds.catalogue()
        self.assertEqual(len(clips), 8 + len(sounds.BLIPS))
        for x in clips.values():
            self.assertTrue(np.isfinite(x).all())
            self.assertAlmostEqual(float(np.abs(x).max()), 0.9)
        self.assertEqual(len(clips['explosion']), int(1.7 * sounds.SR))
        z = np.flatnonzero(np.diff(np.sign(sounds.osc('square', sounds.sweep(1400, 180, 0.12, 7056), 7056))))
        self.assertLess(np.diff(z[:5]).mean(), np.diff(z[-5:]).mean())


@unittest.skipUnless(importlib.util.find_spec('panda3d'), 'Panda3D not installed (python/requirements-frontend.txt)')
class TestControls(unittest.TestCase):
    """Axis shaping as the browser's axisMath.js."""

    def test_ring_and_map_rotation(self) -> None:
        """Scope ring buffer keeps the newest samples in order; the map's NumPy frame change matches Ship.to_local."""
        from swarmwars.frontend.systems import Ring
        r = Ring(('a',), 4)
        for i in range(6):
            r.push({'a': i})
        np.testing.assert_array_equal(r.col('a'), [2, 3, 4, 5])
        q = Quat().set_from_axis_angle(Vec3(0.6, 0.8, 0), 1.1)
        v = np.array([3.0, -2.0, 5.0])
        u = -np.array([q.x, q.y, q.z])
        t = 2 * np.cross(u, v)
        mine = v + q.w * t + np.cross(u, t)
        ref = Vec3(*v).apply_quaternion(q.clone().invert())
        np.testing.assert_allclose(mine, [ref.x, ref.y, ref.z], atol=1e-12)

    def test_debrief(self) -> None:
        """The debrief analyses a headless run's telemetry: series per snapshot, order time adding up to the run."""
        from swarmwars.entities.player_controller import ScriptedInput
        from swarmwars.frontend import debrief
        from swarmwars.game.game import Game
        g = Game(seed=7, inp=ScriptedInput(), difficulty='normal', settings={'wing': 4, 'autonomy': 'adaptive', 'comms': 'ideal'})
        g.start_game()
        for _ in range(60 * 30):
            g.sim_step(1 / 60)
        a = debrief.analyze(g.telemetry, g.player.id, g.stats, g.recording)
        self.assertEqual(len(a['series']), len(g.telemetry.snapshots))
        self.assertAlmostEqual(sum(a['orderTime'].values()), a['T'])
        self.assertTrue(a['hasWing'])
        labels = [k for k, _ in debrief.summary_rows(a)]
        self.assertIn('Time per order', labels)
        self.assertIn('Stick activity', labels)

    def test_settings_file(self) -> None:
        """Settings round-trip through the JSON file; unknown keys are dropped, missing ones default."""
        import os
        import tempfile
        from swarmwars.frontend import menus
        with tempfile.TemporaryDirectory() as d:
            old = os.environ.get('XDG_CONFIG_HOME')
            os.environ['XDG_CONFIG_HOME'] = d
            try:
                self.assertEqual(menus.load_settings(), menus.DEFAULT_SETTINGS)
                menus.save_settings({'wing': 12, 'bogus': 1, 'nextSeed': 5})
                s = menus.load_settings()
                self.assertEqual((s['wing'], s['nextSeed'], s['comms']), (12, 5, 'ideal'))
                self.assertNotIn('bogus', s)
            finally:
                if old is None:
                    del os.environ['XDG_CONFIG_HOME']
                else:
                    os.environ['XDG_CONFIG_HOME'] = old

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
