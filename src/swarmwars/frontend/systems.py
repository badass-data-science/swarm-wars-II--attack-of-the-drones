"""Systems-science overlays: the control-loop scope, the swarm order-parameter scope and the tactical map.

The browser's hud/SystemsViews.js and Game._sampleScope, _sampleSwarm, _tacMapData.

Samples go into NumPy ring buffers after each simulation step; the overlays are drawn with a small
immediate-mode 2D canvas over Panda3D's pixel2d (pixel coordinates, y down, as the browser's canvas).
Read-only: nothing here feeds back into the simulation.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from panda3d.core import (
    Geom,
    GeomLines,
    GeomNode,
    GeomTriangles,
    GeomVertexArrayFormat,
    GeomVertexData,
    GeomVertexFormat,
    InternalName,
    NodePath,
    TextNode,
    TransparencyAttrib,
)

from ..combat.weapons import LaserCannons, MissileRack
from ..core.npmath import atan2
from ..core.vec import Vec3
from ..swarm.metrics import order_parameters

RGBA = tuple[float, float, float, float]


def ratio(a: float, b: float) -> float:
    """Return a / b, or 0 when b is 0 (a ship with no shield; the browser's 0 / 0 gave a harmless NaN)."""
    return a / b if b else 0.0


def laser_charge(p: Any) -> float:
    """Return the charge (0..1) of ship p's laser capacitor, 0 if it carries no lasers."""
    gun = next((w for w in p.weapons if isinstance(w, LaserCannons)), None)
    return ratio(gun.energy, gun.cfg["energyMax"]) if gun is not None else 0.0


def boost_charge(pc: Any) -> float:
    """Return the afterburner fuel (0..1) of player controller pc; 0 for None (a lab leader has none)."""
    return ratio(pc.boost_fuel, pc.boost_max) if pc is not None else 0.0


def missile_load(p: Any) -> tuple[int, int]:
    """Return (missiles left, rack size) of ship p; (0, 0) without a rack, as a Swarm Lab leader has none."""
    rack = next((w for w in p.weapons if isinstance(w, MissileRack)), None)
    return (rack.count, rack.cfg["count"]) if rack is not None else (0, 0)


def css(c: str, a: float = 1.0) -> RGBA:
    """Return '#rrggbb' as RGBA with alpha a."""
    c = c.lstrip("#")
    return (int(c[0:2], 16) / 255, int(c[2:4], 16) / 255, int(c[4:6], 16) / 255, a)


C = {
    "main": css("#7dffc4"),
    "dim": css("#7dffc4", 0.35),
    "red": css("#ff5040"),
    "amber": css("#ffc04d"),
    "blue": css("#79c9ff"),
    "grid": css("#7dffc4", 0.12),
}

SCOPE_KEYS = ("pc", "pa", "rc", "ra", "vc", "va", "g", "strain", "tsat", "lsat")
SWARM_KEYS = ("bP", "bM", "bR", "bN", "rP", "rM", "rR", "rN", "nb", "nr")


class Ring:
    """Fixed-size ring buffer of named float samples (NaN = no value); `frame()` returns them oldest first."""

    def __init__(self, keys: tuple[str, ...], size: int) -> None:
        """Create an empty buffer of size samples of the named keys."""
        self.keys = {k: i for i, k in enumerate(keys)}
        self.buf = np.full((size, len(keys)), np.nan)
        self.n = 0

    def push(self, row: dict[str, float]) -> None:
        """Append one sample."""
        r = self.buf[self.n % len(self.buf)]
        for k, i in self.keys.items():
            r[i] = row[k]
        self.n += 1

    def clear(self) -> None:
        """Drop every sample."""
        self.n = 0

    def col(self, key: str) -> np.ndarray:
        """Return one series, oldest first."""
        size = len(self.buf)
        if self.n <= size:
            return self.buf[: self.n, self.keys[key]]
        k = self.n % size
        return np.concatenate((self.buf[k:, self.keys[key]], self.buf[:k, self.keys[key]]))


# ---------------------------------------------------------------------- 2D canvas
def _vertex_format() -> GeomVertexFormat:
    """Return a float32 format: position (3), colour (4)."""
    arr = GeomVertexArrayFormat()
    arr.add_column(InternalName.get_vertex(), 3, Geom.NT_float32, Geom.C_point)
    arr.add_column(InternalName.get_color(), 4, Geom.NT_float32, Geom.C_color)
    return GeomVertexFormat.register_format(GeomVertexFormat(arr))


class Canvas:
    """Immediate-mode 2D drawing in pixels (y down) under pixel2d.

    Primitives collect NumPy arrays of segments (x0, y0, x1, y1) and triangles (x0, y0, x1, y1, x2, y2), each
    with one colour; `end` writes them into one Geom node in a single copy. Text comes from a pool of
    TextNodes.
    """

    def __init__(self, parent: NodePath, font: Any, sort: int = 50) -> None:
        """Create the canvas under parent (drawn in render bin order sort), writing text in font."""
        self.root = parent.attach_new_node("canvas")
        self.root.set_transparency(TransparencyAttrib.M_alpha)
        self.root.set_bin("fixed", sort)
        self.root.set_depth_test(False)
        self.root.set_depth_write(False)
        self.font = font
        self.fmt = _vertex_format()
        self.geom_np: NodePath | None = None
        self.texts: list[NodePath] = []
        self.used = 0
        self.lines: list[tuple[np.ndarray, RGBA]] = []
        self.tris: list[tuple[np.ndarray, RGBA]] = []

    # drawing primitives
    def segments(self, seg: np.ndarray, c: RGBA) -> None:
        """Line segments, an (n, 4) array of x0, y0, x1, y1."""
        if len(seg):
            self.lines.append((np.asarray(seg, dtype=np.float64).reshape(-1, 4), c))

    def line(self, x0: float, y0: float, x1: float, y1: float, c: RGBA) -> None:
        """Draw a line segment."""
        self.segments(np.array([[x0, y0, x1, y1]]), c)

    def polyline(self, xs: np.ndarray, ys: np.ndarray, c: RGBA, dashed: bool = False) -> None:
        """Draw connected segments through the points (NaN breaks the line).

        dashed draws three segments in six.
        """
        seg = np.column_stack((xs[:-1], ys[:-1], xs[1:], ys[1:]))
        keep = np.isfinite(seg).all(axis=1)
        if dashed:
            keep &= (np.arange(len(seg)) // 3) % 2 == 0
        self.segments(seg[keep], c)

    def dashed(
        self, x0: float, y0: float, x1: float, y1: float, c: RGBA, on: float = 5, off: float = 4
    ) -> None:
        """Draw a dashed segment (on/off lengths in pixels)."""
        d = float(np.hypot(x1 - x0, y1 - y0))
        if d < 1e-6:
            return
        t0 = np.arange(0, d, on + off)
        t1 = np.minimum(d, t0 + on)
        ux, uy = (x1 - x0) / d, (y1 - y0) / d
        self.segments(np.column_stack((x0 + ux * t0, y0 + uy * t0, x0 + ux * t1, y0 + uy * t1)), c)

    def stroke(
        self, xs: np.ndarray, ys: np.ndarray, c: RGBA, width: float = 1.5, closed: bool = False
    ) -> None:
        """Draw connected segments through the points, width px wide (above 1.6 px as filled quads)."""
        xs, ys = np.asarray(xs, dtype=np.float64), np.asarray(ys, dtype=np.float64)
        if closed:
            xs, ys = np.append(xs, xs[0]), np.append(ys, ys[0])
        if width <= 1.6:
            self.polyline(xs, ys, c)
            return
        dx, dy = np.diff(xs), np.diff(ys)
        d = np.maximum(np.hypot(dx, dy), 1e-9)
        nx, ny = -dy / d * width / 2, dx / d * width / 2  # half-width normal of each segment
        x0, y0, x1, y1 = xs[:-1], ys[:-1], xs[1:], ys[1:]
        a = np.column_stack((x0 + nx, y0 + ny, x1 + nx, y1 + ny, x1 - nx, y1 - ny))
        b = np.column_stack((x0 + nx, y0 + ny, x1 - nx, y1 - ny, x0 - nx, y0 - ny))
        self.tris.append((np.vstack((a, b)), c))

    def arc(
        self, cx: float, cy: float, r: float, a0: float, a1: float, c: RGBA, width: float = 1.5, n: int = 0
    ) -> None:
        """Draw a circular arc from angle a0 to a1 (rad, clockwise on screen as y is down), width px wide."""
        n = n or max(4, int(abs(a1 - a0) / (2 * np.pi) * 64))
        a = np.linspace(a0, a1, n + 1)
        self.stroke(cx + r * np.cos(a), cy + r * np.sin(a), c, width)

    def rect(self, x: float, y: float, w: float, h: float, c: RGBA) -> None:
        """Draw a rectangle outline."""
        self.segments(
            np.array(
                [[x, y, x + w, y], [x + w, y, x + w, y + h], [x + w, y + h, x, y + h], [x, y + h, x, y]]
            ),
            c,
        )

    def fill_rect(self, x: float, y: float, w: float, h: float, c: RGBA) -> None:
        """Draw a filled rectangle."""
        self.tris.append((np.array([[x, y, x + w, y, x + w, y + h], [x, y, x + w, y + h, x, y + h]]), c))

    def circles(self, cx: np.ndarray, cy: np.ndarray, r: np.ndarray, c: RGBA, n: int = 48) -> None:
        """Circle outlines, vectorized over centres and radii."""
        a = np.linspace(0, 2 * np.pi, n + 1)
        ca, sa = np.cos(a), np.sin(a)
        cx, cy, r = (np.atleast_1d(np.asarray(v, dtype=np.float64))[:, None] for v in (cx, cy, r))
        xs, ys = cx + r * ca, cy + r * sa
        self.segments(np.stack((xs[:, :-1], ys[:, :-1], xs[:, 1:], ys[:, 1:]), axis=-1).reshape(-1, 4), c)

    def circle(self, cx: float, cy: float, r: float, c: RGBA, n: int = 48) -> None:
        """Draw a circle outline."""
        self.circles(np.array([cx]), np.array([cy]), np.array([r]), c, n)

    def fill_circle(self, cx: float, cy: float, r: float, c: RGBA, n: int = 64) -> None:
        """Draw a filled disc."""
        a = np.linspace(0, 2 * np.pi, n + 1)
        x, y = cx + r * np.cos(a), cy + r * np.sin(a)
        self.tris.append((np.column_stack((np.full(n, cx), np.full(n, cy), x[:-1], y[:-1], x[1:], y[1:])), c))

    def poly(self, pts: list[tuple[float, float]], c: RGBA, fill: bool) -> None:
        """Draw a closed polygon (fan-filled if fill; fine for the convex-ish ship arrows)."""
        p = np.array(pts, dtype=np.float64)
        if fill:
            self.tris.append((np.column_stack((np.repeat(p[:1], len(p) - 2, axis=0), p[1:-1], p[2:])), c))
        else:
            self.segments(np.column_stack((p, np.roll(p, -1, axis=0))), c)

    def text(self, s: str, x: float, y: float, c: RGBA, size: float = 11, align: str = "left") -> None:
        """Text with its vertical middle at y."""
        if self.used == len(self.texts):
            tn = TextNode(f"sys{self.used}")
            tn.set_font(self.font)
            self.texts.append(self.root.attach_new_node(tn))
        np_ = self.texts[self.used]
        self.used += 1
        tn = np_.node()
        key = (s, c, align)
        if np_.get_python_tag("key") != key:  # re-laying-out text is the expensive part
            np_.set_python_tag("key", key)
            tn.set_text(s)
            tn.set_text_color(c)
            tn.set_align(
                {"left": TextNode.A_left, "right": TextNode.A_right, "center": TextNode.A_center}[align]
            )
        np_.set_scale(size * 1.05)
        np_.set_pos(x, 0, -y - size * 0.4)
        np_.show()

    # frame
    def begin(self) -> None:
        """Start a frame: forget last frame's drawing."""
        self.lines.clear()
        self.tris.clear()
        self.used = 0

    def _geom(self, parts: list[tuple[np.ndarray, RGBA]], per: int, prim: Any) -> Geom:
        """Return a Geom of `per`-vertex primitives from (array, colour) parts: rows x, 0, −y, r, g, b, a."""
        xy = np.concatenate([a for a, _ in parts]).reshape(-1, 2)
        col = np.repeat(
            np.array([c for _, c in parts], dtype=np.float32), [len(a) * per for a, _ in parts], axis=0
        )
        rows = np.empty((len(xy), 7), dtype=np.float32)
        rows[:, 0] = xy[:, 0]
        rows[:, 1] = 0
        rows[:, 2] = -xy[:, 1]
        rows[:, 3:] = col
        vd = GeomVertexData("canvas", self.fmt, Geom.UH_stream)
        vd.unclean_set_num_rows(len(rows))
        memoryview(vd.modify_array(0)).cast("B").cast("f")[:] = rows.ravel()
        p = prim(Geom.UH_stream)
        p.add_next_vertices(len(rows))
        g = Geom(vd)
        g.add_primitive(p)
        return g

    def end(self) -> None:
        """Build this frame's geometry (triangles first so lines draw over them)."""
        if self.geom_np is not None:
            self.geom_np.remove_node()
            self.geom_np = None
        for t in self.texts[self.used :]:
            t.hide()
        if not self.lines and not self.tris:
            return
        node = GeomNode("systems-geom")
        if self.tris:
            node.add_geom(self._geom(self.tris, 3, GeomTriangles))
        if self.lines:
            node.add_geom(self._geom(self.lines, 2, GeomLines))
        self.geom_np = self.root.attach_new_node(node)
        self.geom_np.set_render_mode_thickness(1.5)
        for t in self.texts:
            t.reparent_to(self.root)  # keep text above the geometry


# ---------------------------------------------------------------------- sampling
class Systems:
    """Scope buffers, sampled after each simulation step; view state; drawing."""

    def __init__(self, game: Any) -> None:
        """Create empty scopes for game, with no view shown."""
        self.game = game
        self.scope = Ring(SCOPE_KEYS, 600)  # 10 s at 60 Hz
        self.swarm = Ring(SWARM_KEYS, 300)  # 6 Hz samples → 50 s
        self.view: str | None = None  # None | 'control' | 'swarm'
        self._obs: tuple[Any, np.ndarray] | None = None  # asteroid positions and radii (they never move)

    def cycle_scope(self) -> None:
        """F3: off → control loop → swarm → off (cosmetic, not recorded)."""
        self.view = "control" if self.view is None else "swarm" if self.view == "control" else None

    def clear(self) -> None:
        """Start a new run: empty the buffers."""
        self.scope.clear()
        self.swarm.clear()

    def after_step(self) -> None:
        """Sample the player's control loop (every tick) and the swarms' order parameters (every 10th)."""
        g = self.game
        p = g.player
        if p is not None and p.alive:
            f, c, fp = p.flight, p.controls, p.flight.p
            self.scope.push(
                {
                    "pc": c.pitch * fp.pitch_rate,
                    "pa": f.angular_velocity.x,
                    "rc": c.roll * fp.roll_rate,
                    "ra": -f.angular_velocity.z,
                    "vc": c.throttle * fp.max_speed * (fp.boost_multiplier if f.boosting else 1)
                    if f.assist
                    else np.nan,
                    "va": f.speed,
                    "g": f.g_load,
                    "strain": p.pilot.strain if p.pilot is not None else 0,
                    "tsat": float(f.saturated.torque),
                    "lsat": float(f.saturated.lateral or f.g_limited),
                }
            )
        if g.world.tick % 10 == 0:
            blue = [s for s in g.world.ships if s.alive and s.kind == "drone"]
            red = [s for s in g.world.ships if s.alive and s.kind == "locust"]
            b, r = order_parameters(blue), order_parameters(red)
            row: dict[str, float] = {"nb": len(blue), "nr": len(red)}
            for pre, op in (("b", b), ("r", r)):
                for k, name in (("P", "polarization"), ("M", "milling"), ("R", "dispersion"), ("N", "nnd")):
                    row[pre + k] = op[name] if op is not None else np.nan
            self.swarm.push(row)

    # ------------------------------------------------------------------ tactical map data
    def tac_map(self) -> dict[str, Any]:
        """Every ship and missile relative to the player, heading up, auto-ranged to a round scale."""
        g = self.game
        p, w = g.player, g.world
        far = 300.0
        for s in w.ships:
            if s.alive and s is not p:
                far = max(far, s.position.distance_to(p.position))
        rng = next((r for r in (500, 750, 1000, 1500, 2000, 3000, 4000, 6000) if r >= far * 1.15), 6000)
        a, b = Vec3(), Vec3()

        def loc(pos: Vec3) -> dict[str, float]:
            """Return pos in the player's body frame as a dict."""
            p.to_local(a, pos)
            return {"x": a.x, "y": a.y, "z": a.z}

        def heading(s: Any) -> float:
            """Return ship s's heading on the map (rad, 0 = the player's nose, clockwise)."""
            p.to_local(a, b.copy(s.position).add_scaled_vector(s.forward(Vec3()), 10))
            o = p.to_local(Vec3(), s.position)
            return atan2(a.x - o.x, -(a.z - o.z))

        sq = g.squad
        items: list[dict[str, Any]] = [
            {"x": 0, "y": 0, "z": 0, "kind": "player", "team": "blue", "heading": 0}
        ]
        links, radio = [], []
        if sq is not None and sq.net.p["range"] != float("inf"):
            nodes = [p, *sq.alive]
            for i in range(len(nodes)):
                for j in range(i + 1, len(nodes)):
                    if sq.net.in_range(nodes[i], nodes[j]):
                        radio.append((loc(nodes[i].position), loc(nodes[j].position)))
        tgt = g.targeting.target if g.targeting is not None else None
        for s in w.ships:
            if s is p or not s.alive:
                continue
            ls = loc(s.position)
            items.append(
                {
                    **ls,
                    "kind": s.kind,
                    "team": s.team,
                    "heading": heading(s),
                    "selected": s is tgt,
                    "stale": bool(s.belief is not None and sq is not None and s.belief.version != sq.version),
                }
            )
            t = getattr(s.controller, "target", None)
            if t is not None and t.alive and (s.controller.mode == "combat" if s.kind == "drone" else True):
                links.append((ls, loc(t.position), s.team))
        for m in w.projectiles.missiles:
            items.append({**loc(m.pos), "kind": "missile", "team": m.team, "heading": 0})
        slots = (
            [loc(sq.slot_for(d, Vec3())) for d in sq.alive] if sq is not None and not sq.assignments else []
        )
        obstacles = np.empty((0, 3))
        if w.obstacles:
            if self._obs is None or self._obs[0] is not w.obstacles or len(self._obs[1]) != len(w.obstacles):
                self._obs = (
                    w.obstacles,
                    np.array([[o.position.x, o.position.y, o.position.z, o.radius] for o in w.obstacles]),
                )
            ob = self._obs[1]
            q = p.quaternion  # into the player's frame: rotate (pos − p) by the conjugate quaternion
            rel = ob[:, :3] - np.array([p.position.x, p.position.y, p.position.z])
            u = -np.array([q.x, q.y, q.z])
            t = 2 * np.cross(u, rel)
            lr = rel + q.w * t + np.cross(u, t)
            near = np.hypot(lr[:, 0], lr[:, 2]) < rng + ob[:, 3]
            obstacles = np.column_stack((lr[near, 0], lr[near, 2], ob[near, 3]))
        st = sq.status() if sq is not None else None
        return {
            "range": rng,
            "items": items,
            "links": links,
            "radio": radio,
            "slots": slots,
            "obstacles": obstacles,
            "order": st["label"] if st else None,
            "formation": st["formation"] if st and st["order"] == "formUp" else None,
            "comms": st["comms"] if st else None,
        }

    # ------------------------------------------------------------------ drawing
    def draw(self, cv: Canvas, w: float, h: float) -> None:
        """Draw whichever overlays are on (map: Game.views['map'], scope: self.view)."""
        g = self.game
        p = g.player
        cv.begin()
        if p is not None and p.alive:
            if self.view == "control":
                fp = p.flight.p
                tol = p.pilot.p["tolerance"] if p.pilot is not None else 9
                draw_scope(
                    cv,
                    w - 376,
                    54,
                    360,
                    self.scope,
                    fp.pitch_rate,
                    fp.roll_rate,
                    fp.max_speed * fp.boost_multiplier,
                    tol,
                )
            elif self.view == "swarm":
                draw_swarm_scope(cv, w - 376, 54, 360, self.swarm)
            if g.views.get("map"):
                draw_tac_map(cv, w / 2, h * 0.42, min(w, h) * 0.3, self.tac_map())
        cv.end()


def _fmt_distance(m: float) -> str:
    """Return a distance for map labels (units.fmtDistance: metres under 1 km, else km)."""
    return f"{m / 1000:.{1 if m >= 10000 else 2}f} km" if abs(m) >= 1000 else f"{round(m)} m"


def _trace(
    cv: Canvas,
    y: np.ndarray,
    x: float,
    top: float,
    w: float,
    h: float,
    lo: float,
    hi: float,
    c: RGBA,
    dashed: bool = False,
) -> None:
    """Plot a series in the box, scaled from [lo, hi]; newest sample on the right."""
    n = len(y)
    if n < 2:
        return
    v = np.clip(y, lo, hi)
    cv.polyline(x + np.arange(n) / (n - 1) * w, top + h - (v - lo) / (hi - lo) * h, c, dashed)


def _shade(cv: Canvas, flags: np.ndarray, x: float, top: float, w: float, h: float, c: RGBA) -> None:
    """Shade the time spans where flags are set (merged into runs)."""
    n = len(flags)
    if n < 2:
        return
    on = np.nan_to_num(flags) > 0
    edges = np.flatnonzero(np.diff(np.concatenate(([False], on, [False])).astype(int)))
    for s, e in zip(edges[0::2], edges[1::2]):
        cv.fill_rect(x + s / (n - 1) * w, top, max(1.0, (e - s) / (n - 1) * w), h, c)


def _panel(cv: Canvas, x: float, y: float, w: float, rows: int) -> tuple[float, float]:
    """Background box for a scope with `rows` charts; return (height, row height)."""
    row_h, pad = 62, 18
    panel_h = rows * (row_h + pad) + 14
    cv.fill_rect(x, y, w, panel_h, (2 / 255, 10 / 255, 16 / 255, 0.78))
    cv.rect(x, y, w, panel_h, css("#79c9ff", 0.5))
    return panel_h, row_h


def draw_scope(
    cv: Canvas,
    x: float,
    y: float,
    w: float,
    buf: Ring,
    pitch_rate: float,
    roll_rate: float,
    vmax: float,
    tol: float,
) -> None:
    """Draw the control-loop strip charts.

    Commanded vs actual pitch rate, roll rate and speed; G and strain; saturation.
    """
    rows = [
        ("PITCH RATE  cmd ┄  actual ─  (rad/s)", -pitch_rate, pitch_rate, ("pc", "pa"), "tsat", None),
        ("ROLL RATE  cmd ┄  actual ─  (rad/s)", -roll_rate, roll_rate, ("rc", "ra"), "tsat", None),
        ("SPEED  cmd ┄  actual ─  (m/s)", 0, vmax, ("vc", "va"), "lsat", None),
        ("LOAD (g) ─  strain ━ (0–1)  tolerance ┄", 0, 10, ("g", "strain"), None, tol),
    ]
    panel_h, row_h = _panel(cv, x, y, w, len(rows))
    for i, (title, lo, hi, (k0, k1), sat, tl) in enumerate(rows):
        ry, rx, rw = y + 10 + i * 80 + 14, x + 10, w - 20
        cv.text(title, rx, ry - 8, C["blue"])
        cv.rect(rx, ry, rw, row_h, C["grid"])
        if lo < 0:
            cv.line(rx, ry + row_h / 2, rx + rw, ry + row_h / 2, C["grid"])
        if sat:
            _shade(cv, buf.col(sat), rx, ry, rw, row_h, css("#ff5040", 0.18))
        if tl is not None:
            ty = ry + row_h - tl / hi * row_h
            cv.dashed(rx, ty, rx + rw, ty, C["amber"], 3, 3)
        if k1 == "strain":
            _trace(cv, buf.col("g"), rx, ry, rw, row_h, lo, hi, C["main"])
            _trace(cv, buf.col("strain") * 10, rx, ry, rw, row_h, lo, hi, C["red"])
            last = buf.col("g")
        else:
            _trace(cv, buf.col(k0), rx, ry, rw, row_h, lo, hi, C["amber"], dashed=True)
            _trace(cv, buf.col(k1), rx, ry, rw, row_h, lo, hi, C["main"])
            last = buf.col(k1)
        if len(last):
            cv.text(f"{last[-1]:.2f}", rx + rw, ry - 8, C["main"], align="right")
    cv.text("10 s · red = actuator/G-limit saturation · F3 next", x + 10, y + panel_h - 8, C["dim"])


def draw_swarm_scope(cv: Canvas, x: float, y: float, w: float, buf: Ring) -> None:
    """Order parameters of the wing (green) and the locust swarm (red)."""
    rows = [
        ("POLARIZATION |Σv̂|/N   wing ─  locusts ─", "bP", "rP", 0, 1),
        ("MILLING |Σ r̂×v̂|/N   wing ─  locusts ─", "bM", "rM", 0, 1),
        ("DISPERSION (RMS radius, m)", "bR", "rR", 0, 800),
        ("MEAN NEAREST-NEIGHBOUR DIST (m)", "bN", "rN", 0, 200),
    ]
    panel_h, row_h = _panel(cv, x, y, w, len(rows))
    for i, (title, kb, kr, lo, hi) in enumerate(rows):
        ry, rx, rw = y + 10 + i * 80 + 14, x + 10, w - 20
        cv.text(title, rx, ry - 8, C["blue"])
        cv.rect(rx, ry, rw, row_h, C["grid"])
        for k, col, dx in ((kb, C["main"], 46), (kr, C["red"], 0)):
            v = buf.col(k)
            n = len(v)
            if n:
                xs = rx + np.arange(n) / max(1, n - 1) * rw
                cv.polyline(xs, ry + row_h - (np.minimum(hi, v) - lo) / (hi - lo) * row_h, col)
                last = v[-1]
                cv.text(
                    "—" if not np.isfinite(last) else f"{last:.0f}" if hi > 1 else f"{last:.2f}",
                    rx + rw - dx,
                    ry - 8,
                    col,
                    align="right",
                )
    nb, nr = buf.col("nb"), buf.col("nr")
    cv.text(
        f"50 s · wing n={int(nb[-1]) if len(nb) else 0}"
        f" · locusts n={int(nr[-1]) if len(nr) else 0} · F3 next",
        x + 10,
        y + panel_h - 8,
        C["dim"],
    )


def draw_tac_map(cv: Canvas, cx: float, cy: float, radius: float, d: dict[str, Any]) -> None:
    """Draw the heading-up top-down map in the player's frame.

    Rings, asteroids, radio links, engagement network, formation slots and every ship and missile with an
    elevation stalk.
    """
    cv.fill_circle(cx, cy, radius + 8, (2 / 255, 10 / 255, 16 / 255, 0.82))
    s = radius / d["range"]

    def to_map(o: dict[str, float]) -> tuple[float, float]:
        """Return the map pixel of a player-relative position (x right, z behind is down)."""
        return cx + o["x"] * s, cy + o["z"] * s  # local +z is behind → down on the map

    def inside(px: float, py: float) -> bool:
        """Return True if pixel (px, py) is on the map disc (8 px margin)."""
        return (px - cx) ** 2 + (py - cy) ** 2 <= (radius + 8) ** 2

    for f in (0.25, 0.5, 0.75, 1):
        cv.circle(cx, cy, radius * f, C["grid"])
        cv.text(_fmt_distance(d["range"] * f), cx + 4, cy - radius * f + 8, C["dim"])
    cv.line(cx - radius, cy, cx + radius, cy, C["grid"])
    cv.line(cx, cy - radius, cx, cy + radius, C["grid"])
    if len(d["obstacles"]):
        ob = np.asarray(d["obstacles"], dtype=np.float64)
        px, py = cx + ob[:, 0] * s, cy + ob[:, 1] * s
        ok = (px - cx) ** 2 + (py - cy) ** 2 <= (radius + 8) ** 2
        cv.circles(
            px[ok], py[ok], np.maximum(1.5, ob[ok, 2] * s), (160 / 255, 140 / 255, 120 / 255, 0.22), 16
        )
    for a, b in d["radio"]:
        cv.line(*to_map(a), *to_map(b), css("#79c9ff", 0.18))
    for a, b, team in d["links"]:
        if team == "blue":
            cv.dashed(*to_map(a), *to_map(b), css("#7dffc4", 0.55), 5, 4)
        else:
            cv.dashed(*to_map(a), *to_map(b), css("#ff5040", 0.35), 2, 4)
    for sl in d["slots"]:
        cv.circle(*to_map(sl), 3, css("#7dffc4", 0.4), 12)
    for it in d["items"]:
        px, py = to_map(it)
        if not inside(px, py):
            continue
        col = (
            C["amber"]
            if it["kind"] == "missile" or it.get("stale")
            else C["main"]
            if it["team"] == "blue"
            else C["red"]
        )
        z = {"player": 9, "drone": 5, "missile": 3}.get(it["kind"], 7)
        ch, sh = np.cos(it["heading"]), np.sin(it["heading"])
        pts = [
            (px + ch * u - sh * v, py + sh * u + ch * v)
            for u, v in ((0, -z), (z * 0.7, z * 0.8), (0, z * 0.4), (-z * 0.7, z * 0.8))
        ]
        if it["kind"] == "drone":
            cv.poly(pts, col, fill=False)
        else:
            cv.poly([pts[0], pts[1], pts[2]], col, fill=True)
            cv.poly([pts[0], pts[2], pts[3]], col, fill=True)
        e = max(-1.0, min(1.0, it["y"] / 800)) * 14
        if abs(e) > 1.5:
            cv.line(px, py, px, py - e, (*col[:3], 0.5))
        if it.get("selected"):
            cv.rect(px - 10, py - 10, 20, 20, C["amber"])
    title = "TACTICAL — heading up"
    if d["order"]:
        title += f" — WING: {d['order']}" + (f" ({d['formation']})" if d["formation"] else "")
    if d["comms"] and d["comms"] != "ideal":
        title += f" — C2: {d['comms']}"
    cv.text(title, cx, cy - radius - 18, C["blue"], 12, "center")
    cv.text(
        "green dashes: drone → target · red dots: raider → target · blue: radio links · amber drone: stale "
        "orders",
        cx,
        cy + radius + 22,
        C["dim"],
        11,
        "center",
    )
