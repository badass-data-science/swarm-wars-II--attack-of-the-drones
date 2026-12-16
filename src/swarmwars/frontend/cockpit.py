"""The 3D cockpit's model, instrument screens, warning lights and controls (the browser's cockpit/Cockpit.js).

Canopy frame (front and rear arches, side rails, centre rib), dashboard shelf, an instrument cowl carrying
the SYSTEMS, TARGET and RADAR screens (displays.py; one off-screen texture, redrawn at 15 Hz) and
four warning lights (missile lock, incoming missile, shield up, flight assist), side consoles, and a throttle
lever and side-stick that follow the pilot's controls. A red alarm light pulses when the hull is critical
and a warm flash lights the cockpit on hits and nearby explosions.

The model is laid out in the browser's coordinates (x right, y up, z toward the pilot, metres) under a node
that turns them into Panda3D's (coords.py's mapping as a node transform). Cosmetic and read-only.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
from panda3d.core import (
    Camera,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    NodePath,
    OrthographicLens,
    PointLight,
    SamplerState,
    Texture,
)

from ..core import npmath
from . import displays, geometry
from .geometry import Mesh, hex_rgba
from .systems import Canvas, ratio

METAL, DARK, TRIM = hex_rgba(0x2A2F36), hex_rgba(0x15181D), hex_rgba(0x3A4250)
SCREEN_SIZE = (0.42, 0.294)  # metres (the browser's PlaneGeometry)
SCREENS = (("status", -0.56, 0.0), ("target", 0.0, -0.005), ("radar", 0.56, 0.0))  # name, x, y on the cowl
LIGHTS = (
    ("lock", -0.25, 0xFF3322),
    ("incoming", -0.08, 0xFFAA22),
    ("shield", 0.08, 0x33AAFF),
    ("assist", 0.25, 0x33FF88),
)


def _quad(w: float, h: float, u0: float, u1: float, v0: float) -> NodePath:
    """Return a w × h textured quad in the x–y plane facing +z, showing texture region u0..u1 × v0..1."""
    vd = GeomVertexData("screen", GeomVertexFormat.get_v3t2(), Geom.UH_static)
    pos, uv = GeomVertexWriter(vd, "vertex"), GeomVertexWriter(vd, "texcoord")
    for x, y, u, v in (
        (-w / 2, -h / 2, u0, v0),
        (w / 2, -h / 2, u1, v0),
        (w / 2, h / 2, u1, 1),
        (-w / 2, h / 2, u0, 1),
    ):
        pos.add_data3(x, y, 0)
        uv.add_data2(u, v)
    tri = GeomTriangles(Geom.UH_static)
    tri.add_vertices(0, 1, 2)
    tri.add_vertices(0, 2, 3)
    g = Geom(vd)
    g.add_primitive(tri)
    gn = GeomNode("screen")
    gn.add_geom(g)
    return NodePath(gn)


def _point_light(parent: NodePath, name: str, pos: tuple[float, float, float], quad: float) -> NodePath:
    """Return a point light at pos under parent, off (black) until coloured; falloff 1 / (1 + quad·d²)."""
    pl = PointLight(name)
    pl.set_color((0, 0, 0, 1))
    pl.set_attenuation((1, 0, quad))
    np_ = parent.attach_new_node(pl)
    np_.set_pos(*pos)
    return np_


class Cockpit:
    """The cockpit model under a scene root, with its screens and animated parts."""

    def __init__(
        self, root: NodePath, win: Any, font: Any, mesh_node: Callable[[str, Mesh], NodePath]
    ) -> None:
        """Build the cockpit under root (Panda3D axes, the ship's frame).

        win makes the screens' off-screen buffer, font writes their text, mesh_node turns a Mesh into a node.
        """
        self.root = root
        bf = root.attach_new_node("browser-frame")
        bf.set_p(90)  # browser (x, y, z) → Panda3D (x, −z, y), as coords.pos
        self.bf = bf
        tube = geometry.tube
        parts = [
            # Canopy frame: front arch, side rails, centre rib, rear arch (mostly out of view).
            tube(
                [
                    (-1.05, -0.36, -1.15),
                    (-0.95, 0.35, -1.05),
                    (-0.5, 0.78, -1.0),
                    (0, 0.88, -1.0),
                    (0.5, 0.78, -1.0),
                    (0.95, 0.35, -1.05),
                    (1.05, -0.36, -1.15),
                ],
                0.035,
                METAL,
                64,
            ),
            tube([(-1.05, -0.36, -1.15), (-1.1, -0.3, -0.4), (-1.05, -0.28, 0.4)], 0.04, METAL),
            tube([(1.05, -0.36, -1.15), (1.1, -0.3, -0.4), (1.05, -0.28, 0.4)], 0.04, METAL),
            tube([(0, 0.88, -1.0), (0, 1.0, -0.4), (0, 0.98, 0.4)], 0.03, METAL),
            tube(
                [(-1.05, -0.28, 0.2), (-0.8, 0.7, 0.2), (0, 1.0, 0.2), (0.8, 0.7, 0.2), (1.05, -0.28, 0.2)],
                0.05,
                METAL,
            ),
            # Dashboard shelf and side consoles.
            geometry.box((0, -0.62, -0.85), (2.3, 0.08, 0.7), hex_rgba(0x0D0F12)),
            geometry.box((-0.86, -0.62, -0.1), (0.45, 0.25, 1.0), DARK),
            geometry.box((0.86, -0.62, -0.1), (0.45, 0.25, 1.0), DARK),
        ]
        mesh_node("cockpit-frame", Mesh.concat(parts)).reparent_to(bf)

        # Instrument cowl, tilted to face the pilot.
        cowl = bf.attach_new_node("cowl")
        cowl.set_pos(0, -0.43, -1.0)
        cowl.set_p(npmath.degrees(-0.55))
        cparts = [
            geometry.box((0, -0.01, 0), (1.75, 0.36, 0.05), DARK),
            geometry.box((0, 0.18, 0.04), (1.8, 0.03, 0.12), TRIM),
        ]
        cparts += [geometry.box((x, y, 0.03 - 0.012), (0.45, 0.32, 0.02), TRIM) for _, x, y in SCREENS]
        mesh_node("cowl", Mesh.concat(cparts)).reparent_to(cowl)

        # Screens: one off-screen strip (three 320 × 224 canvases side by side) shown on three quads.
        self.canvas: Canvas | None = None
        # A power-of-two buffer, so the driver does not pad it (padding would shift the screens' regions).
        bw, bh = 1024, 256
        self.buffer = win.make_texture_buffer("cockpit-screens", bw, bh)
        if self.buffer is not None:
            self.buffer.set_clear_color((0.016, 0.031, 0.047, 1))
            tex: Texture = self.buffer.get_texture()
            tex.set_minfilter(SamplerState.FT_linear_mipmap_linear)
            tex.set_magfilter(SamplerState.FT_linear)
            tex.set_anisotropic_degree(4)
            scene = NodePath("cockpit-screens-2d")
            scene.set_two_sided(True)  # the canvas winds triangles either way (render2d does the same)
            lens = OrthographicLens()
            lens.set_film_size(bw, bh)  # one film unit per canvas pixel; canvas (0, 0) at the top left
            lens.set_film_offset(bw / 2, -bh / 2)
            lens.set_near_far(-10, 10)
            cam = scene.attach_new_node(Camera("cockpit-screens-cam", lens))
            dr = self.buffer.make_display_region()
            dr.set_camera(cam)
            self.canvas = Canvas(scene, font)
            self._scene = scene
            for i, (_, x, y) in enumerate(SCREENS):
                q = _quad(*SCREEN_SIZE, i * displays.W / bw, (i + 1) * displays.W / bw, 1 - displays.H / bh)
                q.reparent_to(cowl)
                q.set_pos(x, y, 0.03)
                q.set_texture(tex)
                q.set_light_off()

        # Warning lights along the cowl's lip (unlit boxes, coloured on or dim).
        self.lights: dict[str, tuple[NodePath, tuple[float, ...], tuple[float, ...]]] = {}
        for name, x, col in LIGHTS:
            c = hex_rgba(col)
            n = mesh_node(f"light-{name}", geometry.box((0, 0, 0), (0.06, 0.018, 0.02), hex_rgba(0xFFFFFF)))
            n.reparent_to(cowl)
            n.set_pos(x, 0.2, 0.09)
            n.set_light_off()
            on = tuple(float(v) for v in np.minimum(1.0, c[:3] * 1.6)) + (1.0,)
            off = tuple(float(v) for v in c[:3] * 0.12) + (1.0,)
            self.lights[name] = (n, on, off)

        # Throttle lever (left) and side-stick (right).
        self.throttle = bf.attach_new_node("throttle")
        self.throttle.set_pos(-0.74, -0.5, -0.4)
        mesh_node(
            "throttle",
            Mesh.concat(
                [
                    geometry.box((0, 0.07, 0), (0.025, 0.14, 0.025), TRIM),
                    geometry.box((0, 0.15, 0), (0.07, 0.05, 0.09), METAL),
                ]
            ),
        ).reparent_to(self.throttle)
        self.stick = bf.attach_new_node("stick")
        self.stick.set_pos(0.74, -0.5, -0.4)
        self.stick.set_scale(0.8)
        stem = geometry.cylinder(0.014, 0.02, 0.24, TRIM, 8)
        stem.p[:, 1] += 0.12
        grip = geometry.cylinder(0.03, 0.028, 0.1, DARK)
        grip.p[:, 1] += 0.27
        mesh_node("stick", Mesh.concat([stem, grip])).reparent_to(self.stick)
        btn = mesh_node(
            "stick-button", geometry.box((0, 0.325, -0.01), (0.02, 0.012, 0.02), hex_rgba(0xFF3322))
        )
        btn.reparent_to(self.stick)
        btn.set_light_off()

        # Screen glow, the hull-critical alarm and the hit flash.
        glow = _point_light(bf, "screen-glow", (0, -0.15, -0.9), 1.5)
        glow.node().set_color((0.4 * 0.6, 0.8 * 0.6, 1.0 * 0.6, 1))
        self.alarm = _point_light(bf, "alarm", (0, 0.5, -0.3), 1.0)
        self.flash = _point_light(bf, "flash", (0, 0.6, -1.5), 0.6)
        for n in (glow, self.alarm, self.flash):
            root.set_light(n)
        self.flash_level = 0.0
        self._screen_t = 0.0

    def set_active(self, on: bool) -> None:
        """Render the screens' buffer only while the cockpit is shown."""
        if self.buffer is not None:
            self.buffer.set_active(on)

    def pulse(self, intensity: float) -> None:
        """Flash the cockpit light (a hit or a nearby explosion; the browser's Cockpit.pulse)."""
        self.flash_level = max(self.flash_level, intensity)

    def update(self, dt: float, game: Any) -> None:
        """Animate the controls, lights and alarm and redraw the screens (15 Hz) from the game's player."""
        p = game.player
        if p is None:
            return
        c = p.controls
        t = game.world.time
        # Stick deflects with pitch, roll and yaw; the throttle slides and tilts forward with the throttle.
        self.stick.set_hpr(
            npmath.degrees(-c.roll * 0.35), npmath.degrees(-c.pitch * 0.35), npmath.degrees(-c.yaw * 0.3)
        )
        self.throttle.set_pos(-0.74, -0.5, -0.3 - c.throttle * 0.2)
        self.throttle.set_p(npmath.degrees(-0.3 + c.throttle * 0.6))
        tg = game.targeting
        blink = (t * 4) % 1 < 0.5
        lock = tg.lock if tg is not None else 0.0
        locked = bool(tg is not None and tg.locked)
        incoming = len(game.world.projectiles.incoming_for(p)) if p.alive else 0
        state = {
            "lock": locked or (lock > 0 and blink),
            "incoming": incoming > 0 and blink,
            "shield": ratio(p.shield, p.max_shield) > 0.02,
            "assist": p.flight.assist,
        }
        for name, (node, on, off) in self.lights.items():
            node.set_color_scale(on if state[name] else off)
        hull = max(0.0, ratio(p.hull, p.max_hull))
        a = (npmath.sin(t * 8) * 0.5 + 0.5) * 1.5 if hull < 0.3 and p.alive else 0.0
        self.alarm.node().set_color((a, a * 0.13, a * 0.07, 1))
        self.flash_level = max(0.0, self.flash_level - dt * 30)
        f = self.flash_level / 6
        self.flash.node().set_color((f, f * 0.67, f * 0.4, 1))
        self._screen_t -= dt
        if self.canvas is not None and self._screen_t <= 0:
            self._screen_t = 1 / 15
            s = displays.screen_state(game)
            cv = self.canvas
            cv.begin()
            if s is not None:
                displays.draw_status(cv, 0, 0, s)
                displays.draw_target(cv, displays.W, 0, s)
                displays.draw_radar(cv, 2 * displays.W, 0, s)
            cv.end()
