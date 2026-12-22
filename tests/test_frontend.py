"""Front end: coordinate conversion, procedural geometry and controller shaping.

Coordinates and geometry need NumPy only; controller shaping is tested if Panda3D is installed.
"""

from __future__ import annotations

import importlib.util
import os
import unittest
from typing import Any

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
        """Rotating then converting equals converting then rotating by the converted quaternion."""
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
        out = np.einsum("ij,ij->i", m.n[0::3], tri.mean(axis=1) - center)
        self.assertTrue((out > 0).all())

    def test_meshes(self) -> None:
        """Asteroid, ship bodies and a box: shapes, unit normals, outward winding."""
        rock = geometry.asteroid(np.random.default_rng(0), 50.0, np.array([10.0, 0, 0]))
        self.assertEqual(rock.p.shape, (320 * 3, 3))
        np.testing.assert_allclose(np.linalg.norm(rock.n, axis=1), 1, atol=1e-5)
        self.check_outward(rock, np.array([10.0, 0, 0]))
        self.check_outward(
            geometry.box((1, 2, 3), (2, 2, 2), geometry.hex_rgba(0xFFFFFF)), np.array([1.0, 2, 3])
        )
        for kind in ("raider", "drone", "locust", "target", "player"):
            body, glow = geometry.ship(kind, 5.0)
            self.assertEqual(body.interleaved().shape[1], 10)
            self.assertGreater(len(glow.p), 0)
        p, c = geometry.stars(100)
        np.testing.assert_allclose(np.linalg.norm(p, axis=1), 40000, rtol=1e-5)


class TestSounds(unittest.TestCase):
    """Synthesized clips (NumPy + SciPy) follow the browser's WebAudio recipes."""

    def test_envelope(self) -> None:
        """Exponential attack–decay envelope.

        0.0001 at start, the peak at the attack time, 0.0001 at the end, then 0.
        """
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
        self.assertEqual(len(clips["explosion"]), int(1.7 * sounds.SR))
        z = np.flatnonzero(np.diff(np.sign(sounds.osc("square", sounds.sweep(1400, 180, 0.12, 7056), 7056))))
        self.assertLess(np.diff(z[:5]).mean(), np.diff(z[-5:]).mean())


@unittest.skipUnless(
    importlib.util.find_spec("panda3d"), "Panda3D not installed (pip install -e '.[frontend]')"
)
class TestControls(unittest.TestCase):
    """Axis shaping as the browser's axisMath.js."""

    def test_ring_and_map_rotation(self) -> None:
        """Scope ring buffer keeps the newest samples in order; map frame change matches Ship.to_local.

        The map's frame change is the NumPy one.
        """
        from swarmwars.frontend.systems import Ring

        r = Ring(("a",), 4)
        for i in range(6):
            r.push({"a": i})
        np.testing.assert_array_equal(r.col("a"), [2, 3, 4, 5])
        q = Quat().set_from_axis_angle(Vec3(0.6, 0.8, 0), 1.1)
        v = np.array([3.0, -2.0, 5.0])
        u = -np.array([q.x, q.y, q.z])
        t = 2 * np.cross(u, v)
        mine = v + q.w * t + np.cross(u, t)
        ref = Vec3(*v).apply_quaternion(q.clone().invert())
        np.testing.assert_allclose(mine, [ref.x, ref.y, ref.z], atol=1e-12)

    def test_debrief(self) -> None:
        """The debrief analyses a headless run's telemetry.

        Series per snapshot; order times add up to the run.
        """
        from swarmwars.entities.player_controller import ScriptedInput
        from swarmwars.frontend import debrief
        from swarmwars.game.game import Game

        g = Game(
            seed=7,
            inp=ScriptedInput(),
            difficulty="normal",
            settings={"wing": 4, "autonomy": "adaptive", "comms": "ideal"},
        )
        g.start_game()
        for _ in range(60 * 30):
            g.sim_step(1 / 60)
        a = debrief.analyze(g.telemetry, g.player.id, g.stats, g.recording)
        self.assertEqual(len(a["series"]), len(g.telemetry.snapshots))
        self.assertAlmostEqual(float(np.sum(list(a["orderTime"].values()))), a["T"])
        self.assertTrue(a["hasWing"])
        labels = [k for k, _ in debrief.summary_rows(a)]
        self.assertIn("Time per order", labels)
        self.assertIn("Stick activity", labels)

    def test_settings_file(self) -> None:
        """Settings round-trip through the JSON file; unknown keys are dropped, missing ones default."""
        import os
        import tempfile

        from swarmwars.frontend import menus

        with tempfile.TemporaryDirectory() as d:
            old = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = d
            try:
                self.assertEqual(menus.load_settings(), menus.DEFAULT_SETTINGS)
                menus.save_settings({"wing": 12, "bogus": 1, "nextSeed": 5})
                s = menus.load_settings()
                self.assertEqual((s["wing"], s["nextSeed"], s["comms"]), (12, 5, "ideal"))
                self.assertNotIn("bogus", s)
            finally:
                if old is None:
                    del os.environ["XDG_CONFIG_HOME"]
                else:
                    os.environ["XDG_CONFIG_HOME"] = old

    def test_bindings_and_capture(self) -> None:
        """Controller bindings: defaults, capture, saving and reset.

        Defaults per controller; capture of a button and of an axis (its direction sets the inversion).
        """
        from types import SimpleNamespace

        from panda3d.core import InputDevice

        from swarmwars.frontend.controls import DeviceInput, default_bindings, profile_key

        def device(dual: bool) -> SimpleNamespace:
            """Return a fake device: the Dual Action's numbered buttons (dual) or an Xbox-style pad."""
            names = (
                ["trigger"]
                + [f"joystick{i}" for i in range(2, 13)]
                + ["hat_left", "hat_right", "hat_up", "hat_down"]
                if dual
                else [
                    "face_a",
                    "face_b",
                    "face_x",
                    "face_y",
                    "lshoulder",
                    "rshoulder",
                    "back",
                    "start",
                    "lstick",
                    "rstick",
                    "dpad_up",
                    "dpad_down",
                    "dpad_left",
                    "dpad_right",
                ]
            )
            axes = (
                ["roll", "pitch", "throttle", "yaw", "none", "none"]
                if dual
                else ["left_x", "left_y", "right_x", "right_y", "left_trigger", "right_trigger"]
            )
            return SimpleNamespace(
                name="pad",
                vendor_id=0x046D if dual else 0x045E,
                product_id=0xC216 if dual else 0x028E,
                device_class=InputDevice.DeviceClass.flight_stick
                if dual
                else InputDevice.DeviceClass.gamepad,
                buttons=[SimpleNamespace(handle=n, pressed=False) for n in names],
                axes=[SimpleNamespace(value=0.0, axis=SimpleNamespace(name=n)) for n in axes],
            )

        dual, pad = device(True), device(False)
        d = default_bindings(dual)
        self.assertEqual(d["buttons"]["fire"], {"button": 1})
        self.assertEqual(d["buttons"]["squadAttack"], {"button": 14})  # hat_up
        g = default_bindings(pad)
        self.assertEqual((g["axes"]["pitch"] or {}).get("invert"), True)
        self.assertEqual(g["buttons"]["throttleUp"], {"axis": 5, "dir": 1})
        self.assertEqual(g["buttons"]["squadRecall"], {"button": 13})

        saves = []
        store: dict = {}
        base = SimpleNamespace(
            devices=SimpleNamespace(get_devices=lambda: [dual]),
            accept=lambda *a: None,
            attach_input_device=lambda d: None,
            detach_input_device=lambda d: None,
            mouseWatcherNode=None,
        )
        inp = DeviceInput(base, store=store, on_change=lambda: saves.append(1))
        self.assertEqual(inp.label("fire", long=False), "button 2")
        # Named as input/labels.js names them in the browser (frontend/labels.py)
        self.assertEqual(inp.label("squadAttack"), "D-pad ↑ (the cross-shaped pad, upper left)")
        self.assertEqual(inp.label("fire"), "button 2 (bottom of the four right-hand buttons)")
        self.assertEqual(inp.binding_label({"axis": 1}), "left stick ↑/↓")
        std = DeviceInput(
            SimpleNamespace(
                devices=SimpleNamespace(get_devices=lambda: [pad]),
                accept=lambda *a: None,
                attach_input_device=lambda d: None,
                detach_input_device=lambda d: None,
                mouseWatcherNode=None,
            ),
            store={},
        )
        self.assertEqual(std.label("throttleUp"), "RT")  # an analogue trigger is a button in the browser
        self.assertEqual(std.label("boost"), "L3 (click the left stick)")
        self.assertEqual(std.label("squadRecall"), "D-pad →")
        got: list[Any] = []
        inp.start_capture("buttons", "fire", got.append)
        for _ in range(3):
            inp.poll()
        dual.buttons[6].pressed = True
        inp.poll()
        self.assertEqual(got, [{"button": 6}])
        self.assertEqual(store[profile_key(dual)]["buttons"]["fire"], {"button": 6})
        dual.buttons[6].pressed = False
        inp.start_capture("axes", "pitch", got.append)
        for _ in range(3):
            inp.poll()
        dual.axes[3].value = -0.9  # pulled back reads negative on this axis → inverted
        inp.poll()
        self.assertEqual((got[-1]["axis"], got[-1]["invert"]), (3, True))
        inp.poll()
        self.assertGreater(inp.axes["pitch"], 0.8)  # pulled back = nose up
        inp.set_binding("buttons", "missile", None)
        self.assertIsNone(inp.label("missile"))
        inp.reset_bindings()
        self.assertNotIn(profile_key(dual), store)
        self.assertEqual(inp.bindings["buttons"]["fire"], {"button": 1})
        self.assertEqual(len(saves), 4)

    def test_dual_action_right_stick_x(self) -> None:
        """The Dual Action's axis 2 (right stick X) reads as a centred stick, both ways.

        Panda3D names it "throttle" and reports it 0..1, resting at about 0.52 (read from a real pad); head
        look, a captured axis and a button bound to it must all see −1..1, as the browser did.
        """
        from types import SimpleNamespace

        from panda3d.core import InputDevice

        from swarmwars.frontend.controls import DeviceInput

        rest = 0.5215686274509804
        values = [0.0, 0.0, rest, 0.0, 0.0, 0.0]
        names = ["roll", "pitch", "throttle", "yaw", "none", "none"]
        dual = SimpleNamespace(
            name="Logitech Dual Action",
            vendor_id=0x046D,
            product_id=0xC216,
            device_class=InputDevice.DeviceClass.flight_stick,
            buttons=[SimpleNamespace(handle=f"joystick{i}", pressed=False) for i in range(1, 13)],
            axes=[SimpleNamespace(value=v, axis=SimpleNamespace(name=n)) for v, n in zip(values, names)],
        )
        base = SimpleNamespace(
            devices=SimpleNamespace(get_devices=lambda: [dual]),
            accept=lambda *a: None,
            attach_input_device=lambda d: None,
            detach_input_device=lambda d: None,
            mouseWatcherNode=None,
        )
        inp = DeviceInput(base, store={})
        inp.poll()
        self.assertEqual(inp.axes["lookX"], 0.0, "untouched")
        stick = dual.axes[2]
        for v, want in ((1.0, 1.0), (0.0, -1.0), (0.51, 0.0), (0.55, 0.0)):
            stick.value = v
            inp.poll()
            self.assertAlmostEqual(inp.axes["lookX"], want, msg=f"raw {v}")
        stick.value = rest
        got: list[Any] = []
        inp.start_capture("axes", "lookX", got.append)
        for _ in range(3):
            inp.poll()
        stick.value = 0.1  # pushed left: the action's +1 direction is right, so inverted
        inp.poll()
        self.assertEqual((got[-1]["axis"], got[-1]["invert"]), (2, True))
        stick.value = rest
        inp.poll()
        inp.start_capture("buttons", "yawLeft", got.append)
        for _ in range(3):
            inp.poll()
        stick.value = 0.1
        inp.poll()
        self.assertEqual(got[-1], {"axis": 2, "dir": -1})
        inp.poll()
        self.assertTrue(inp.is_down("yawLeft"))
        stick.value = rest
        inp.poll()
        self.assertFalse(inp.is_down("yawLeft"))
        # Elsewhere a 0..1 axis read as a stick stays 0..1: a standard pad's trigger bound to yaw rests at 0.
        pad = SimpleNamespace(
            name="pad",
            vendor_id=0x045E,
            product_id=0x028E,
            device_class=InputDevice.DeviceClass.gamepad,
            buttons=[],
            axes=[SimpleNamespace(value=0.0, axis=SimpleNamespace(name="left_trigger"))],
        )
        std = DeviceInput(
            SimpleNamespace(**{**vars(base), "devices": SimpleNamespace(get_devices=lambda: [pad])})
        )
        std.set_binding("axes", "yaw", {"axis": 0, "invert": False, "deadzone": 0.08, "expo": 0.0})
        pad.axes[0].value = 1e-3  # touched, so armed
        std.poll()
        self.assertEqual(std.axes["yaw"], 0.0)
        pad.axes[0].value = 1.0
        std.poll()
        self.assertEqual(std.axes["yaw"], 1.0)

    def test_squad_dpad(self) -> None:
        """D-pad wing orders through the real input layer, in combat and in Flight School with a wing.

        The Python counterpart of the browser's devtest squadDpad: a fake controller in each layout Panda3D
        reports (the Dual Action as a flight stick with hat buttons; a standard gamepad with dpad_* buttons);
        each of the four D-pad directions, pressed and released, gives one wing order through just_pressed and
        Game.act, and none moves the head-look axes.
        """
        from types import SimpleNamespace

        from panda3d.core import InputDevice

        from swarmwars.frontend.controls import DeviceInput
        from swarmwars.game.game import Game

        layouts = {
            "dual action": (
                0x046D,
                0xC216,
                InputDevice.DeviceClass.flight_stick,
                ["trigger"]
                + [f"joystick{i}" for i in range(2, 13)]
                + ["hat_left", "hat_right", "hat_up", "hat_down"],
                ["roll", "pitch", "throttle", "yaw", "none", "none"],
                ["hat_up", "hat_down", "hat_left", "hat_right"],
            ),
            "standard": (
                0x045E,
                0x028E,
                InputDevice.DeviceClass.gamepad,
                "face_a face_b face_x face_y lshoulder rshoulder back start lstick rstick".split()
                + ["dpad_up", "dpad_down", "dpad_left", "dpad_right"],
                ["left_x", "left_y", "right_x", "right_y", "left_trigger", "right_trigger"],
                ["dpad_up", "dpad_down", "dpad_left", "dpad_right"],
            ),
        }
        for name, (vendor, product, cls, buttons, axes, dpad) in layouts.items():
            for scenario in ("combat", "school"):
                with self.subTest(layout=name, scenario=scenario):
                    dev = SimpleNamespace(
                        name="pad",
                        vendor_id=vendor,
                        product_id=product,
                        device_class=cls,
                        buttons=[SimpleNamespace(handle=n, pressed=False) for n in buttons],
                        axes=[SimpleNamespace(value=0.0, axis=SimpleNamespace(name=n)) for n in axes],
                    )
                    base = SimpleNamespace(
                        devices=SimpleNamespace(get_devices=lambda dev=dev: [dev]),
                        accept=lambda *a: None,
                        attach_input_device=lambda d: None,
                        detach_input_device=lambda d: None,
                        mouseWatcherNode=None,
                    )
                    inp = DeviceInput(base, store={})
                    g = Game(seed=1, inp=inp)
                    g.start_game({"scenario": scenario, "wing": 4})
                    sq = g.squad
                    assert sq is not None
                    self.assertEqual(len(sq.drones), 4)
                    c0 = sq.command_count
                    orders: list[str] = []
                    look = [False]

                    def frames(
                        n: int, inp: Any = inp, g: Any = g, orders: Any = orders, look: Any = look
                    ) -> None:
                        """Run n frames: poll the pad, issue the actions just pressed, step the game."""
                        for _ in range(n):
                            inp.poll()
                            for a in inp.just_pressed():
                                orders.append(a)
                                g.act(a)
                            look[0] = (
                                look[0] or abs(inp.axes["lookX"]) > 0.05 or abs(inp.axes["lookY"]) > 0.05
                            )
                            g.sim_step(1 / 60)

                    frames(10)
                    for handle in dpad:
                        b = next(x for x in dev.buttons if x.handle == handle)
                        b.pressed = True
                        frames(12)
                        b.pressed = False
                        frames(12)
                    self.assertEqual(orders, ["squadAttack", "squadDefend", "squadFormUp", "squadRecall"])
                    self.assertEqual(sq.command_count - c0, 4)
                    self.assertFalse(look[0])

    def test_flight_stick_axes(self) -> None:
        """A generic flight stick: twist yaw, an absolute throttle lever and a throttle-rate axis.

        As the browser's InputManager: the lever sets the throttle only on frames it moved (so the throttle
        buttons still work while it rests), there is no reading before Panda3D has seen it move, the twist
        adds to the rudder buttons, and the player's controller follows the lever.
        """
        from types import SimpleNamespace

        from panda3d.core import InputDevice

        from swarmwars.entities.player_controller import PlayerController
        from swarmwars.frontend.controls import DeviceInput, default_bindings, shape_axis, shape_throttle

        stick = SimpleNamespace(
            name="stick",
            vendor_id=0x044F,
            product_id=0xB10A,
            device_class=InputDevice.DeviceClass.flight_stick,
            buttons=[SimpleNamespace(handle=f"joystick{i + 1}", pressed=False) for i in range(13)],
            axes=[
                SimpleNamespace(value=0.0, axis=SimpleNamespace(name=n))
                for n in ("x", "y", "yaw", "throttle")
            ],
        )
        d = default_bindings(stick)
        self.assertEqual((d["axes"]["yaw"] or {})["axis"], 2)
        self.assertEqual(d["axes"]["throttle"], {"axis": 3, "invert": False, "deadzone": 0.03})
        self.assertEqual(d["buttons"]["fire"], {"button": 0})
        self.assertEqual(d["buttons"]["cyclePolicy"], {"button": 12})
        base = SimpleNamespace(
            devices=SimpleNamespace(get_devices=lambda: [stick]),
            accept=lambda *a: None,
            attach_input_device=lambda d: None,
            detach_input_device=lambda d: None,
            mouseWatcherNode=None,
        )
        inp = DeviceInput(base)
        inp.poll()
        self.assertIsNone(inp.axes["throttle"], "no reading before the lever has moved")
        stick.axes[3].value = 0.75  # Panda3D: 0..1 → −1..1 is +0.5
        stick.axes[2].value = 0.6
        inp.poll()
        self.assertTrue(inp.throttle_moved)
        self.assertEqual(inp.axes["throttle"], shape_throttle(0.5))
        self.assertEqual(inp.axes["yaw"], shape_axis(0.6, deadzone=0.1))
        pc = PlayerController(inp)
        pc.boost_cfg = {"drain": 25, "regen": 8}
        pc.update(None, 1 / 60)
        self.assertEqual(pc.throttle, shape_throttle(0.5))
        inp.poll()  # resting lever: the throttle buttons are free to change the throttle
        self.assertFalse(inp.throttle_moved)
        self.assertEqual(inp.axes["throttle"], shape_throttle(0.5))
        stick.buttons[0].pressed = True
        inp.poll()
        self.assertTrue(inp.is_down("fire"))
        inp.set_binding("buttons", "yawLeft", {"button": 12})
        stick.buttons[12].pressed = True
        inp.poll()
        self.assertAlmostEqual(inp.axes["yaw"], shape_axis(0.6, deadzone=0.1) - 1)
        got: list = []
        inp.start_capture("axes", "throttleRate", got.append)
        for _ in range(3):
            inp.poll()
        self.assertIsNone(inp.axes["throttle"], "no throttle reading while capturing")
        stick.axes[1].value = -0.9
        inp.poll()
        self.assertEqual(got[-1], {"axis": 1, "invert": True, "deadzone": 0.2, "expo": 0.0})
        inp.poll()
        self.assertGreater(inp.axes["throttleRate"], 0.8)

    def test_shape_throttle(self) -> None:
        """Lever travel −1..1 to throttle 0..1 with 3% deadzones at both ends (axisMath.shapeThrottle)."""
        from swarmwars.frontend.controls import shape_throttle

        self.assertEqual(
            (shape_throttle(-1), shape_throttle(-0.95), shape_throttle(0.95), shape_throttle(1)), (0, 0, 1, 1)
        )
        self.assertEqual(shape_throttle(0), 0.5)
        self.assertEqual(shape_throttle(0.5), (0.75 - 0.03) / (1 - 0.06))
        self.assertEqual(shape_throttle(0.5, invert=True), (0.25 - 0.03) / (1 - 0.06))

    def test_shape_axis(self) -> None:
        """Deadzone removed and rescaled, expo blend, inversion, clamping."""
        from swarmwars.frontend.controls import apply_deadzone, shape_axis

        self.assertEqual(apply_deadzone(0.05, 0.08), 0)
        self.assertAlmostEqual(apply_deadzone(0.54, 0.08), 0.5)
        self.assertAlmostEqual(shape_axis(1.0), 1.0)
        self.assertAlmostEqual(shape_axis(-0.54), -(0.5 * 0.75 + 0.125 * 0.25))
        self.assertAlmostEqual(shape_axis(0.54, invert=True), -(0.5 * 0.75 + 0.125 * 0.25))


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(
    importlib.util.find_spec("panda3d"), "Panda3D not installed (pip install -e '.[frontend]')"
)
class TestStudyScreens(unittest.TestCase):
    """Study mode in the front end: the NASA-TLX sliders and a whole autopilot session.

    The session (with SWARMWARS_OFFSCREEN=1; needs OpenGL) is flown by the autopilot through the real screens.
    """

    def test_slider(self) -> None:
        """Steps clamp to the range; an unanswered slider starts from the middle; clicks snap to the step."""
        from swarmwars.frontend.menus import Slider

        box: dict[str, float | None] = {"v": None}

        def put(v: float) -> None:
            """Record the slider's value."""
            box["v"] = v

        s = Slider(lambda: box["v"], put, 0, 100, 5)
        s.nudge(-1)
        self.assertEqual(box["v"], 50)
        for _ in range(30):
            s.nudge(1)
        self.assertEqual(box["v"], 100)
        s.at(0.33)
        self.assertEqual(box["v"], 35)
        s.at(-2)
        self.assertEqual(box["v"], 0)

    @unittest.skipUnless(
        os.environ.get("SWARMWARS_OFFSCREEN") == "1", "set SWARMWARS_OFFSCREEN=1 (needs OpenGL)"
    )
    def test_session(self) -> None:
        """Two trials of the revealed-value protocol through the real screens.

        Policy choice, TLX with a moved slider and a comment, autosave after each step, the end screen's
        export; every trial's replay in the bundle verifies.
        """
        import json
        import tempfile
        from pathlib import Path

        from swarmwars.frontend.app import SwarmWarsApp, parse_args
        from swarmwars.game.game import Game
        from swarmwars.research.replay import Recording
        from swarmwars.research.study import REVEALED_PROTOCOL

        old = os.environ.get("XDG_DATA_HOME")
        self.addCleanup(
            lambda: os.environ.__setitem__("XDG_DATA_HOME", old)
            if old is not None
            else os.environ.pop("XDG_DATA_HOME", None)
        )
        with tempfile.TemporaryDirectory() as d:
            os.environ["XDG_DATA_HOME"] = d
            proto = {
                **REVEALED_PROTOCOL,
                "name": "test-2",
                "conditions": REVEALED_PROTOCOL["conditions"][:2],
                "blocks": 1,
            }
            app = SwarmWarsApp(parse_args(["--offscreen", "--autopilot"]))
            app.downloads = lambda: Path(d)  # type: ignore[method-assign]
            app.start_study("3", proto)
            g, m = app.game, app.menus
            for n in range(2):
                assert m.screen is not None
                self.assertEqual(m.screen.name, "studyBrief")
                m._pick(1)  # second policy in this participant's order
                while g.mode in ("playing", "dead"):
                    app.input.poll()
                    app._fly_autopilot()
                    app._step()
                app._check_end()
                assert app._end_t is not None
                app._end_t -= 5
                app._check_end()
                assert m.screen is not None
                self.assertEqual(m.screen.name, "tlx")
                saved = json.loads(
                    (Path(d) / "swarm-wars-ii" / "studies" / "starfighter-study-test-2-P3.json").read_text()
                )
                self.assertEqual(len(saved["trials"]), n + 1)
                m.screen.sliders[0].nudge(1)
                m._pick(7)
                for ch in "ok\r":
                    m._key(ch)
                m._pick(len(m.screen.items) - 1)
            assert m.screen is not None
            self.assertEqual(m.screen.name, "studyDone")
            b = json.loads((Path(d) / "starfighter-study-test-2-P3.json").read_text())
            self.assertTrue(b["finishedAt"])
            self.assertEqual([t["tlx"]["mental"] for t in b["trials"]], [55, 55])
            self.assertEqual([t["comment"] for t in b["trials"]], ["ok", "ok"])
            self.assertEqual([t["policy"] for t in b["trials"]], [b["trials"][0]["policyOrder"][1]] * 2)
            self.assertEqual(
                [Game(seed=1).replay(Recording.from_json(t["replay"])) for t in b["trials"]], [True, True]
            )
            app.destroy()


@unittest.skipUnless(
    importlib.util.find_spec("panda3d"), "Panda3D not installed (pip install -e '.[frontend]')"
)
class TestMenuFocus(unittest.TestCase):
    """The D-pad and fire work in the menus whatever row the mouse pointer rests on."""

    def test_dpad_with_resting_mouse(self) -> None:
        """A resting pointer leaves the D-pad's focus alone; a moving one takes it; fire picks the focus."""
        from functools import partial
        from types import SimpleNamespace
        from unittest import mock

        from panda3d.core import InputDevice, NodePath

        from swarmwars.frontend.controls import DeviceInput
        from swarmwars.frontend.menus import Menus, Screen
        from swarmwars.frontend.systems import Canvas

        pads = {
            "dual action": (
                0x046D,
                0xC216,
                InputDevice.DeviceClass.flight_stick,
                ["trigger"]
                + [f"joystick{i}" for i in range(2, 13)]
                + ["hat_left", "hat_right", "hat_up", "hat_down"],
                ("hat_up", "hat_down", "joystick2"),
            ),
            "standard": (
                0x045E,
                0x028E,
                InputDevice.DeviceClass.gamepad,
                ["face_a", "dpad_up", "dpad_down"],
                ("dpad_up", "dpad_down", "face_a"),
            ),
        }
        for name, (vendor, product, cls, handles, (up, down, fire)) in pads.items():
            with self.subTest(pad=name):
                dev = SimpleNamespace(
                    name="pad",
                    vendor_id=vendor,
                    product_id=product,
                    device_class=cls,
                    buttons=[SimpleNamespace(handle=n, pressed=False) for n in handles],
                    axes=[],
                )
                base = SimpleNamespace(
                    devices=SimpleNamespace(get_devices=lambda dev=dev: [dev]),
                    accept=lambda *a: None,
                    attach_input_device=lambda d: None,
                    detach_input_device=lambda d: None,
                    mouseWatcherNode=None,
                )
                inp = DeviceInput(base, store={})
                app = SimpleNamespace(
                    accept=lambda *a: None,
                    mouseWatcherNode=None,
                    win=SimpleNamespace(get_x_size=lambda: 1280, get_y_size=lambda: 720),
                    input=inp,
                )
                m = Menus(app, Canvas(NodePath("overlay"), font=None))
                picked: list[int] = []
                items: list[tuple[str, Any]] = [(f"Row {i}", partial(picked.append, i)) for i in range(4)]

                def frame(m: Any = m, inp: Any = inp) -> None:
                    """Poll the pad and update the menu once."""
                    inp.poll()
                    m.update(1 / 60, inp.just_pressed())

                def press(handle: str, dev: Any = dev, frame: Any = frame) -> None:
                    """Hold a button for a few frames, then release it."""
                    b = next(x for x in dev.buttons if x.handle == handle)
                    for state in (True, False):
                        b.pressed = state
                        for _ in range(3):
                            frame()

                with (
                    mock.patch.object(m.cv, "text"),  # no font in the test
                    mock.patch.object(m, "_mouse", return_value=None) as mouse,
                ):
                    m.show(Screen("t", "T", None, items))
                    frame()
                    assert m.screen is not None
                    x, y, w, h = m.screen.rects[0]
                    mouse.return_value = (x + w / 2, y + h / 2)
                    frame()
                    press(down)
                    press(down)
                    self.assertEqual(m.focus, 2, "pointer resting on row 0")
                    press(up)
                    self.assertEqual(m.focus, 1)
                    press(fire)
                    self.assertEqual(picked, [1])
                    x, y, w, h = m.screen.rects[3]
                    mouse.return_value = (x + w / 2, y + h / 2)
                    frame()
                    self.assertEqual(m.focus, 3, "the moved pointer takes the focus")
                    m.show(Screen("t", "T", None, items))
                    frame()
                    self.assertEqual(m.focus, 0, "a new panel opens on its own focus")


@unittest.skipUnless(
    importlib.util.find_spec("panda3d"), "Panda3D not installed (pip install -e '.[frontend]')"
)
class TestBriefingLink(unittest.TestCase):
    """The mission briefing's book link opens in the web browser, by mouse click or by its button."""

    def test_link_opens(self) -> None:
        """A click on the drawn URL and the panel's button both pass the URL to webbrowser.open."""
        from types import SimpleNamespace
        from unittest import mock

        from panda3d.core import NodePath

        from swarmwars.frontend.menus import Menus
        from swarmwars.frontend.story import BOOKS
        from swarmwars.frontend.systems import Canvas

        app = SimpleNamespace(
            accept=lambda *a: None,
            mouseWatcherNode=None,
            win=SimpleNamespace(get_x_size=lambda: 1280, get_y_size=lambda: 720),
            input=SimpleNamespace(axes={"pitch": 0.0}, capturing=False),
        )
        m = Menus(app, Canvas(NodePath("overlay"), font=None))
        m.story()
        with mock.patch.object(m.cv, "text"):  # no font in the test
            m.draw()
        assert m.screen is not None
        self.assertEqual([u for _, u in m.screen.links], [BOOKS["url"]])
        (x, y, w, h), _ = m.screen.links[0]
        with (
            mock.patch("webbrowser.open", return_value=True) as browser,
            mock.patch.object(m, "_mouse", return_value=(x + w / 2, y + h / 2)),
        ):
            m._click()
            browser.assert_called_once_with(BOOKS["url"])
            self.assertEqual(m.link_status, "Opened in your web browser.")
        with mock.patch("webbrowser.open", return_value=False) as browser:
            m._pick(1)  # the "Open … in your web browser" button, for gamepad players
            browser.assert_called_once_with(BOOKS["url"])
            self.assertIn("Could not open", m.link_status)


@unittest.skipUnless(
    importlib.util.find_spec("panda3d"), "Panda3D not installed (pip install -e '.[frontend]')"
)
class TestCockpitDisplays(unittest.TestCase):
    """The HUD (hud.py) and the cockpit screens (displays.py) draw every element from a live game."""

    def test_hud_and_screens(self) -> None:
        """With a target selected and locked: brackets, LOCK, lead pip, flight data; the TARGET screen."""
        from unittest import mock

        from panda3d.core import NodePath

        from swarmwars.core.vec import Vec3
        from swarmwars.frontend import displays
        from swarmwars.frontend.hud import Hud, Proj, control_hints
        from swarmwars.frontend.systems import Canvas
        from swarmwars.game.game import Game

        g = Game(seed=7)
        g.start_game({"wing": 4})
        hud = Hud(g)
        assert g.player is not None
        for _ in range(60 * 30):  # until the first wave is in
            g.sim_step(1 / 60)
            if g.world.hostiles_of("blue"):
                break
        g.act("targetNearest")
        g.sim_step(1 / 60)
        assert g.targeting is not None and g.targeting.target is not None
        g.targeting.lock, g.targeting.locked = 1.0, True
        p = g.player
        assert p is not None

        def project(v: Vec3) -> Proj:
            """Project ahead of the player onto a 1600 × 900 screen (a stand-in camera on the nose)."""
            loc = p.to_local(Vec3(), v)
            d = max(abs(loc.z), 1e-6)
            nx, ny = loc.x / d, loc.y / d
            return Proj((nx + 1) * 800, (1 - ny) * 450, loc.z > 0, nx, ny)

        texts: list[str] = []
        cv = Canvas(NodePath("hud"), font=None)
        with mock.patch.object(cv, "text", side_effect=lambda s, *a, **k: texts.append(s)):
            cv.begin()
            hud.kill_marker = 1.0
            hud.draw(cv, 1600, 900, project, 1 / 60, control_hints(lambda a: None))
            cv.end()
        joined = "\n".join(texts)
        for want in ("SCORE", "HOSTILES", "SPD m/s", "THR", "CAP BST", "MSL 8", "WING 4/4", "G-STRAIN"):
            self.assertIn(want, joined)
        self.assertTrue("LOCK" in texts or any(t.endswith(" km") or t.endswith(" m") for t in texts))
        self.assertGreater(len(cv.tris) + len(cv.lines), 0)

        s = displays.screen_state(g)
        assert s is not None and s["target"] is not None
        self.assertTrue(s["locked"])
        self.assertTrue(any(b[3] == "red" for b in s["blips"]))
        texts.clear()
        with mock.patch.object(cv, "text", side_effect=lambda s, *a, **k: texts.append(s)):
            cv.begin()
            displays.draw_status(cv, 0, 0, s)
            displays.draw_target(cv, displays.W, 0, s)
            displays.draw_radar(cv, 2 * displays.W, 0, s)
            cv.end()
        for want in ("SYSTEMS", "SHIELD", "TARGET", "MISSILE LOCK", "RADAR", "ASSIST ON"):
            self.assertIn(want, texts)
        self.assertTrue(any(t.startswith("RNG ") for t in texts))
        self.assertTrue(any(t.startswith("CLS ") for t in texts))

        # A target with no shield (Flight School's practice drones, locusts) used to divide by zero.
        tgt = g.targeting.target
        tgt.max_shield = tgt.shield = 0
        p.max_shield = p.shield = 0
        with mock.patch.object(cv, "text"):
            cv.begin()
            hud.draw(cv, 1600, 900, project, 1 / 60, control_hints(lambda a: None))
            s = displays.screen_state(g)
            assert s is not None
            displays.draw_status(cv, 0, 0, s)
            displays.draw_target(cv, displays.W, 0, s)
            cv.end()
        self.assertEqual(s["shield"], 0.0)

    def test_spectated_leader(self) -> None:
        """The HUD and cockpit screens draw for a Swarm Lab leader: lasers, but no missiles or afterburner."""
        from unittest import mock

        from panda3d.core import NodePath

        from swarmwars.frontend import displays
        from swarmwars.frontend.app import spectate_options
        from swarmwars.frontend.hud import Hud, Proj, control_hints
        from swarmwars.frontend.systems import Canvas
        from swarmwars.game.game import Game

        g = Game(seed=7)
        g.start_spectate(spectate_options("seed=1003&drones=4&order=screen&locusts=8"))
        g.spectate.step(30)

        def project(v: Any) -> Proj:
            """Put every point at the centre of the screen."""
            return Proj(800, 450, False, 0, 0)

        texts: list[str] = []
        cv = Canvas(NodePath("hud"), font=None)
        with mock.patch.object(cv, "text", side_effect=lambda s, *a, **k: texts.append(s)):
            cv.begin()
            Hud(g).draw(cv, 1600, 900, project, 1 / 60, control_hints(lambda a: None))
            s = displays.screen_state(g)
            assert s is not None
            displays.draw_status(cv, 0, 0, s)
            displays.draw_target(cv, displays.W, 0, s)
            displays.draw_radar(cv, 2 * displays.W, 0, s)
            cv.end()
        self.assertIn("MSL 0", texts)
        self.assertGreater(s["energy"], 0.0)

    def test_projectile_layers_are_never_culled(self) -> None:
        """Bolts, missiles and flak added to a layer first seen empty are inside its bounds, so they draw.

        Panda3D caches a Geom's bounds: empty ones, taken before the first shot, hid every later shot.
        """
        from panda3d.core import NodePath

        from swarmwars.frontend.app import DynamicBolts, DynamicLines

        root = NodePath("r")
        none = np.zeros((0, 3))
        bolts = DynamicBolts(root, "bolts")
        lines = DynamicLines(root, "missiles", 3.0)
        points = DynamicLines(root, "flak", 6.0, points=True)
        bolts.set(none, none, none)
        lines.set(none, np.zeros((0, 4)))
        points.set(none, np.zeros((0, 4)))
        layers = (bolts, lines, points)
        for layer in layers:  # what the first frame's culling reads
            layer.np.node().get_bounds()
            layer.np.node().get_geom(0).get_bounds()
        far = np.array([[0.0, 3000.0, 0.0], [0.0, 3010.0, 0.0]])
        bolts.set(far, np.array([[0.0, 750.0, 0.0]] * 2), np.ones((2, 3)))
        lines.set(far, np.ones((2, 4)))
        points.set(far, np.ones((2, 4)))
        for layer in layers:
            with self.subTest(layer=layer.np.name):
                self.assertFalse(layer.np.is_hidden())
                self.assertTrue(layer.np.node().get_bounds().is_infinite())
                self.assertTrue(layer.np.node().get_geom(0).get_bounds().is_infinite())

    def test_bolts_are_boxes(self) -> None:
        """Each bolt is two additive boxes (glow and core): 72 vertices, centred on the bolt."""
        import numpy as np
        from panda3d.core import NodePath

        from swarmwars.frontend.app import DynamicBolts

        b = DynamicBolts(NodePath("r"), "bolts")
        pos = np.array([[0.0, 100.0, 0.0], [5.0, 50.0, -2.0]])
        vel = np.array([[0.0, 750.0, 0.0], [0.0, 0.0, 750.0]])  # the second flies straight up
        b.set(pos, vel, np.array([[0.33, 1.0, 0.8], [1.0, 0.3, 0.2]]))
        self.assertEqual(b.vdata.get_num_rows(), 144)
        self.assertFalse(b.np.is_hidden())
        b.set(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)))
        self.assertTrue(b.np.is_hidden())
