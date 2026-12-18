"""Head-up display drawn on the 2D canvas over the 3D view (the browser's hud/Hud.js).

The gun reticle (the laser convergence boresight, offset by head look) with the shield arc on its left and
the hull arc on its right, hit and kill markers, the flight-path marker, contact markers, the target's
brackets with its hull and shield bars, the missile-lock diamond and the lead pip, arrows at the screen
edge toward off-screen points, the Flight School waypoint and lesson panel, the flight data (speed tape with
throttle, G load and acceleration on the left; laser capacitor, afterburner fuel and missiles on the right),
the pilot's G-strain meter, the score bar, the out-of-bounds and missile warnings and the wing panel.

Read-only: it reads the game's state and the world's events, and feeds nothing back into the simulation.
Sizes scale with the window as in the browser (k = min(width, height) / 900).
"""

from __future__ import annotations

import textwrap
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np

from ..combat.ballistics import lead_point
from ..config import CONFIG
from ..core import npmath
from ..core.units import fmt_accel, fmt_distance, fmt_g
from ..core.vec import Vec3
from .systems import RGBA, Canvas, css, ratio

C: dict[str, RGBA] = {
    "main": css("#7dffc4"),
    "dim": css("#7dffc4", 0.35),
    "red": css("#ff5040"),
    "amber": css("#ffc04d"),
    "blue": css("#79c9ff"),
    "white": css("#e8fff5"),
    "wp": css("#33ddff"),
}


@dataclass
class Proj:
    """A world point on the screen: pixel position (y down), whether it is behind the camera.

    nx, ny give its direction from the view axis (+x right, +y up), for arrows toward off-screen points.
    """

    x: float
    y: float
    behind: bool
    nx: float
    ny: float


Project = Callable[[Vec3], Proj]


class Hud:
    """The 2D head-up display for a game's player (drawn each frame by the app)."""

    def __init__(self, game: Any) -> None:
        """Create the HUD for game and listen for the player's hits and kills (for the reticle markers)."""
        self.game = game
        self.hit_marker = 0.0  # 1 on a hit by the player's guns, fading in 1/3 s
        self.kill_marker = 0.0  # 1 on a kill by the player or the wing, fading in 2/3 s
        ev = game.world.events
        ev.on("boltHit", self._on_bolt_hit)
        ev.on("shipDestroyed", self._on_destroyed)

    def _on_bolt_hit(self, e: dict[str, Any]) -> None:
        """Flash the hit marker when the player's bolt hits."""
        if e["bolt"].owner is self.game.player:
            self.hit_marker = 1.0

    def _on_destroyed(self, e: dict[str, Any]) -> None:
        """Flash the kill marker when the player or the wing destroys a hostile (as the browser's Game)."""
        s, src, p = e["ship"], e.get("source"), self.game.player
        if s is p or s.kind == "drone":
            return
        if src is not None and (src is p or src.team == "blue"):
            self.kill_marker = 1.0

    # ------------------------------------------------------------------ frame
    def draw(
        self, cv: Canvas, w: float, h: float, project: Project, dt: float, hints: dict[str, str | None]
    ) -> None:
        """Draw the HUD for one frame onto cv (the caller begins and ends the canvas frame).

        w, h: window size (px); project: world point → screen; hints: control names for the panels
        ('squad', 'skip').
        """
        g = self.game
        p = g.player
        if p is None or not p.alive:
            return
        k = min(w, h) / 900
        fs = 13 * max(1.0, k)
        self.hit_marker = max(0.0, self.hit_marker - dt * 3)
        self.kill_marker = max(0.0, self.kill_marker - dt * 1.5)
        tgt = g.targeting.target if g.targeting is not None else None
        tgt = tgt if tgt is not None and tgt.alive else None
        boresight = project(
            Vec3()
            .copy(p.position)
            .add_scaled_vector(p.forward(Vec3()), CONFIG["player"]["lasers"]["convergence"])
        )
        self._contacts(cv, w, h, project, tgt, k)
        self._reticle(cv, p, boresight, project, k)
        if tgt is not None:
            self._target(cv, w, h, project, p, tgt, boresight, k, fs)
        self._flight_data(cv, w / 2, h / 2, p, k, fs)
        self._top_bar(cv, w, h, p, fs)
        info = g.scenario.hud_info() if g.scenario is not None and g.scenario.kind == "school" else None
        if info:
            if info.get("waypoint") is not None:
                self._waypoint(cv, w, h, project, p, info["waypoint"], k, fs)
            self._lesson(cv, w, info, k, fs, hints.get("skip"))
        if p.pilot is not None:
            self._pilot(cv, w, h, p.pilot, k, fs)
        if g.squad is not None:
            self._squad(cv, h, g.squad.status(), k, fs, hints.get("squad"))

    # ------------------------------------------------------------------ elements
    def _reticle(self, cv: Canvas, p: Any, b: Proj, project: Project, k: float) -> None:
        """Gun reticle at the boresight with shield (left) and hull (right) arcs, hit/kill markers, FPM."""
        if b.behind:
            return
        x, y = b.x, b.y
        rr = 22 * k
        for i in range(4):  # a ring broken into four arcs
            a0 = i * npmath.PI / 2 + 0.3
            cv.arc(x, y, rr, a0, a0 + npmath.PI / 2 - 0.6, C["main"])
        cv.segments(
            np.array(
                [
                    [x - 6 * k, y, x - 2 * k, y],
                    [x + 2 * k, y, x + 6 * k, y],
                    [x, y + 2 * k, x, y + 6 * k],
                ]
            ),
            C["main"],
        )
        hull = max(0.0, ratio(p.hull, p.max_hull))
        for frac, left, col in (
            (ratio(p.shield, p.max_shield), True, C["blue"]),
            (hull, False, C["main"] if hull > 0.3 else C["red"]),
        ):
            r2, span = 34 * k, 1.2
            base = npmath.PI if left else 0.0
            cv.arc(x, y, r2, base - span / 2, base + span / 2, (1, 1, 1, 0.12), 3 * k)
            if frac > 0:
                cv.arc(x, y, r2, base + span / 2 - span * min(1.0, frac), base + span / 2, col, 3 * k)
        if self.hit_marker > 0 or self.kill_marker > 0:
            base_c = C["red"] if self.kill_marker > 0 else C["white"]
            col = (*base_c[:3], max(self.hit_marker, self.kill_marker))
            a, bb = 10 * k, 18 * k
            cv.segments(
                np.array(
                    [
                        [x + sx * a, y + sy * a, x + sx * bb, y + sy * bb]
                        for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1))
                    ]
                ),
                col,
            )
        f = p.flight
        if f.speed > 5:  # flight-path marker: where the ship is actually going
            v = project(Vec3().copy(p.position).add_scaled_vector(Vec3().copy(p.velocity).normalize(), 1000))
            if not v.behind:
                col = C["dim"] if f.assist else C["amber"]
                cv.circle(v.x, v.y, 6 * k, col, 24)
                cv.segments(
                    np.array(
                        [
                            [v.x - 13 * k, v.y, v.x - 6 * k, v.y],
                            [v.x + 6 * k, v.y, v.x + 13 * k, v.y],
                            [v.x, v.y - 6 * k, v.x, v.y - 11 * k],
                        ]
                    ),
                    col,
                )

    def _contacts(self, cv: Canvas, w: float, h: float, project: Project, tgt: Any, k: float) -> None:
        """Markers for the ships on screen (drones as chevrons, filled when engaged) and incoming missiles."""
        g = self.game
        p = g.player
        for o in g.world.ships:
            if o is p or not o.alive or o is tgt:
                continue
            s = project(o.position)
            if s.behind or not (0 <= s.x <= w and 0 <= s.y <= h):
                continue
            if o.kind == "drone":
                r = 5 * k
                pts = [(s.x - r, s.y - r * 0.4), (s.x, s.y + r * 0.6), (s.x + r, s.y - r * 0.4)]
                if getattr(o.controller, "mode", None) == "combat":
                    cv.poly(pts, C["main"], True)
                else:
                    cv.stroke(np.array([q[0] for q in pts]), np.array([q[1] for q in pts]), C["main"])
                continue
            r = max(5.0, min(18.0, 3000 / max(1.0, o.distance_to(p)))) * k
            cv.stroke(
                np.array([s.x, s.x + r, s.x, s.x - r]),
                np.array([s.y - r, s.y, s.y + r, s.y]),
                C["main"] if o.team == "blue" else C["red"],
                closed=True,
            )
        for m in g.world.projectiles.incoming_for(p):
            s = project(m.pos)
            if not s.behind:
                cv.circle(s.x, s.y, 6 * k, C["amber"], 24)

    def _target(
        self,
        cv: Canvas,
        w: float,
        h: float,
        project: Project,
        p: Any,
        t: Any,
        bore: Proj,
        k: float,
        fs: float,
    ) -> None:
        """Target brackets, range and name, hull/shield bars, lock diamond, lead pip (or an edge arrow)."""
        g = self.game
        dist = t.distance_to(p)
        s = project(t.position)
        on = not s.behind and 0 < s.x < w and 0 < s.y < h
        if on:
            r = max(16.0, min(70.0, 9000 / max(1.0, dist))) * k
            ll = r * 0.45
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                cv.stroke(
                    np.array([s.x + sx * r, s.x + sx * r, s.x + sx * (r - ll)]),
                    np.array([s.y + sy * (r - ll), s.y + sy * r, s.y + sy * r]),
                    C["amber"],
                    2,
                )
            cv.text(fmt_distance(dist), s.x + r + 6, s.y - r + 6, C["amber"], fs)
            cv.text(t.name, s.x + r + 6, s.y - r + 22 * k, C["amber"], fs)
            cv.fill_rect(s.x - r, s.y + r + 5, r * 2, 3, css("#ffc04d", 0.25))
            cv.fill_rect(s.x - r, s.y + r + 5, r * 2 * max(0.0, ratio(t.hull, t.max_hull)), 3, C["amber"])
            cv.fill_rect(s.x - r, s.y + r + 10, r * 2 * max(0.0, ratio(t.shield, t.max_shield)), 2, C["blue"])
            tg = g.targeting
            if tg.lock > 0:  # a diamond that closes in, turning red and solid when locked
                lr = r * (2.2 - 1.2 * tg.lock)
                a = npmath.PI / 4 + (0.0 if tg.locked else g.world.time * 3)
                hs = lr * 0.705
                corners = np.array([[-hs, -hs], [hs, -hs], [hs, hs], [-hs, hs]])
                ca, sa = npmath.cos(a), npmath.sin(a)
                xs = s.x + corners[:, 0] * ca - corners[:, 1] * sa
                ys = s.y + corners[:, 0] * sa + corners[:, 1] * ca
                cv.stroke(xs, ys, C["red"] if tg.locked else C["amber"], 3 if tg.locked else 1.5, closed=True)
                if tg.locked:
                    cv.text("LOCK", s.x, s.y - r - 14 * k, C["red"], fs, "center")
        else:
            self._edge_arrow(cv, w, h, s, C["amber"], fmt_distance(dist), k, fs)
        lp = lead_point(
            Vec3(),
            p.position,
            p.velocity,
            t.position,
            t.velocity,
            CONFIG["player"]["lasers"]["speed"],
            Vec3(),
            Vec3(),
        )
        if lp is not None and dist < 2500:
            ld = project(lp)
            if not ld.behind:
                near = not bore.behind and npmath.hypot(ld.x - bore.x, ld.y - bore.y) < 20 * k
                col = C["red"] if near else C["amber"]
                cv.arc(ld.x, ld.y, 7 * k, 0, 2 * npmath.PI, col, 2.5 if near else 1.5)
                cv.circle(ld.x, ld.y, 1.5, col, 8)
                if on:
                    cv.line(s.x, s.y, ld.x, ld.y, css("#ffc04d", 0.25))

    def _edge_arrow(
        self, cv: Canvas, w: float, h: float, s: Proj, col: RGBA, label: str, k: float, fs: float
    ) -> None:
        """Arrow near the screen edge pointing toward an off-screen point, with a label."""
        dx, dy = s.nx, -s.ny
        if abs(dx) < 1e-3 and abs(dy) < 1e-3:
            dy = 1.0
        a = npmath.atan2(dy, dx)
        rr = min(w, h) * 0.36
        x, y = w / 2 + npmath.cos(a) * rr, h / 2 + npmath.sin(a) * rr
        ca, sa = npmath.cos(a), npmath.sin(a)
        pts = [
            (x + px * ca - py * sa, y + px * sa + py * ca)
            for px, py in ((16 * k, 0), (-6 * k, -10 * k), (-6 * k, 10 * k))
        ]
        cv.poly(pts, col, True)
        cv.text(label, x - ca * 28 * k, y - sa * 28 * k, col, fs, "center")

    def _waypoint(
        self, cv: Canvas, w: float, h: float, project: Project, p: Any, wp: Vec3, k: float, fs: float
    ) -> None:
        """Flight School waypoint: a diamond with its range (an edge arrow when off screen)."""
        s = project(wp)
        dist = p.position.distance_to(wp)
        if s.behind or not (0 < s.x < w and 0 < s.y < h):
            self._edge_arrow(cv, w, h, s, C["wp"], fmt_distance(dist), k, fs)
            return
        r = 12 * k
        cv.stroke(
            np.array([s.x, s.x + r, s.x, s.x - r]), np.array([s.y - r, s.y, s.y + r, s.y]), C["wp"], 2, True
        )
        cv.text(fmt_distance(dist), s.x, s.y + r + 12 * k, C["wp"], fs, "center")

    def _lesson(
        self, cv: Canvas, w: float, info: dict[str, Any], k: float, fs: float, skip: str | None
    ) -> None:
        """Flight School lesson panel (top left): title, instructions and a progress bar."""
        lh = fs * 1.35
        width = min(w * 0.3, 440 * max(1.0, k))
        x, y = 16.0, 56.0
        chars = max(10, int((width - 24) / (fs * 0.62)))
        lines: list[str] = []
        for ln in info["lines"]:
            lines += textwrap.wrap(ln, chars) or [""]
            lines.append("")
        if lines:
            lines.pop()
        ph = lh * (len(lines) + 2.2) + 14
        cv.fill_rect(x, y, width, ph, (2 / 255, 10 / 255, 16 / 255, 0.72))
        cv.rect(x, y, width, ph, css("#79c9ff", 0.6))
        cv.text(
            f"LESSON {info['index']}/{info['total']}: {info['title'].upper()}",
            x + 12,
            y + lh * 0.9,
            C["blue"],
            fs,
        )
        for i, ln in enumerate(lines):
            cv.text(ln, x + 12, y + lh * (i + 2.1), C["white"], fs)
        by = y + ph - 12
        cv.fill_rect(x + 12, by, width - 24, 5, css("#79c9ff", 0.2))
        cv.fill_rect(
            x + 12, by, (width - 24) * info["progress"], 5, C["main"] if info.get("done") else C["blue"]
        )
        if skip:
            cv.text(
                f"{skip}: skip", x + width - 10, y + lh * 0.9, css("#e8fff5", 0.5), 11 * max(1.0, k), "right"
            )

    def _squad(self, cv: Canvas, h: float, q: dict[str, Any], k: float, fs: float, hint: str | None) -> None:
        """Wing panel (left of the view): drones alive, the order, autonomy, a pending proposal, comms."""
        x, y = 16.0, h * 0.52
        cv.fill_rect(
            x - 8,
            y - 14,
            330 * k,
            (96 if q["comms"] != "ideal" else 78) * k,
            (2 / 255, 10 / 255, 16 / 255, 0.55),
        )
        cv.text(f"WING {q['alive']}/{q['total']}", x, y, C["main"], fs)
        for i in range(q["total"]):
            cv.fill_rect(
                x + 80 * k + i * 9 * k, y - 4, 6 * k, 8, C["main"] if i < q["alive"] else css("#ff5040", 0.5)
            )
        order = q["order"]
        col = {"attack": C["red"], "recall": C["amber"], "screen": C["blue"]}.get(order, C["main"])
        cv.text(q["label"] + (f" ({q['formation']})" if order == "formUp" else ""), x, y + 18 * k, col, fs)
        auto = q["autonomy"]
        if auto == "manual":
            mode = "  MANUAL"
        elif q["override"] > 0:
            mode = f"  {auto.upper()} in {npmath.ceil(q['override'])}s"
        else:
            mode = f"  {auto.upper()}"
        cv.text(f"engaged {q['engaged']}{mode}", x, y + 36 * k, C["dim"], fs)
        pr = q["proposal"]
        if pr:
            key = {"attack": "↑", "defend": "↓", "screen": "↓", "formUp": "←", "recall": "→"}.get(
                pr["order"], ""
            )
            if auto == "veto":
                text = f"WING WILL {pr['label']} in {pr['remaining']:.0f}s — any order vetoes"
            else:
                text = f"WING REQUESTS {pr['label']} — press {key} to approve ({pr['remaining']:.0f}s)"
            bs = 14 * max(1.0, k)
            tw = len(text) * bs * 0.62
            blink = (time.monotonic() / 0.4) % 2 < 1
            cv.fill_rect(x - 8, y - 46 * k, tw + 16, 24 * k, (40 / 255, 24 / 255, 0, 0.85))
            cv.stroke(
                np.array([x - 8, x + tw + 8, x + tw + 8, x - 8]),
                np.array([y - 46 * k, y - 46 * k, y - 22 * k, y - 22 * k]),
                C["amber"] if blink else css("#ffc04d", 0.4),
                2,
                closed=True,
            )
            cv.text(text, x, y - 34 * k, C["amber"], bs)
        if q["comms"] != "ideal":
            inflight = f"  {q['inflight']} in flight" if q["inflight"] else ""
            cv.text(
                f"C2 {q['comms'].upper()}  sync {q['synced']}/{q['alive']}{inflight}",
                x,
                y + 72 * k,
                C["amber"] if q["synced"] < q["alive"] else C["dim"],
                fs,
            )
        cv.text(hint or "keys 1 atk · 2 def (×2 screen) · 3 form · 4 recall", x, y + 54 * k, C["dim"], fs)

    def _pilot(self, cv: Canvas, w: float, h: float, pl: Any, k: float, fs: float) -> None:
        """Draw the pilot's G-strain meter under the speed tape (and the redout bar under negative G)."""
        x, y, bw = w / 2 - 290 * k, h / 2 + 80 * k, 60 * k
        cv.fill_rect(x, y, bw, 4, C["dim"])
        f = min(1.0, pl.strain)
        cv.fill_rect(x, y, bw * f, 4, C["main"] if f < 0.35 else C["amber"] if f < 0.7 else C["red"])
        cv.text(
            "G-STRAIN" if pl.conscious else "G-LOC",
            x,
            y + 14 * k,
            C["main"] if pl.conscious else C["red"],
            fs,
        )
        if pl.redout > 0.05:
            cv.fill_rect(x, y + 22 * k, bw * min(1.0, pl.redout), 3, C["red"])

    def _flight_data(self, cv: Canvas, cx: float, cy: float, p: Any, k: float, fs: float) -> None:
        """Speed tape with throttle (left); laser capacitor, afterburner fuel and missiles (right); G load."""
        g = self.game
        f = p.flight
        pc = g.player_controller
        x0, x1, top, th = cx - 260 * k, cx + 260 * k, cy - 150 * k, 180 * k
        throttle = p.controls.throttle
        cv.rect(x0 - 8 * k, top, 8 * k, th, C["dim"])
        cv.fill_rect(
            x0 - 8 * k,
            top + th - throttle * th,
            8 * k,
            throttle * th,
            C["amber"] if f.boosting else C["main"],
        )
        sp = min(1.0, ratio(f.speed, f.p.max_speed * f.p.boost_multiplier))
        ys = top + th - sp * th
        cv.line(x0 - 14 * k, ys, x0 + 2 * k, ys, C["white"])
        cv.text(f"{round(f.speed)}", x0 - 18 * k, ys, C["main"], fs, "right")
        cv.text("SPD m/s", x0 - 18 * k, top - 12 * k, C["main"], fs, "right")
        cv.text(f"THR {round(throttle * 100)}%", x0, top + th + 16 * k, C["main"], fs, "right")
        cv.text(
            f"{fmt_g(f.g_load)}  {fmt_accel(f.g_load * 9.81)}", x0, top + th + 34 * k, C["main"], fs, "right"
        )
        energy = ratio(p.lasers.energy, p.lasers.cfg["energyMax"])
        fuel = ratio(pc.boost_fuel, pc.boost_max)
        cv.rect(x1, top, 8 * k, th, C["dim"])
        cv.fill_rect(x1, top + th - energy * th, 8 * k, energy * th, C["blue"] if energy > 0.2 else C["red"])
        cv.rect(x1 + 14 * k, top, 8 * k, th, C["dim"])
        cv.fill_rect(x1 + 14 * k, top + th - fuel * th, 8 * k, fuel * th, C["amber"])
        cv.text("CAP BST", x1 - 4 * k, top - 12 * k, C["main"], fs)
        cv.text(f"MSL {p.missiles.count}", x1, top + th + 16 * k, C["main"], fs)
        if not f.assist:
            cv.text("FA OFF", x1, top + th + 34 * k, C["amber"], fs)
        if f.saturated.lateral:
            cv.text("SLIP", x1, top + th + 52 * k, C["amber"], fs)

    def _top_bar(self, cv: Canvas, w: float, h: float, p: Any, fs: float) -> None:
        """Score, wave, kills and hostiles (top left); the out-of-bounds and missile warnings."""
        g = self.game
        hostiles = len(g.world.hostiles_of(p.team))
        cv.text(f"SCORE {g.stats['score']}", 16, 20, C["main"], fs)
        cv.text(
            f"WAVE {g.waves.wave}   KILLS {g.stats['kills']}   HOSTILES {hostiles}", 16, 38, C["main"], fs
        )
        t = g.world.time
        b = g.bounds_status(p)
        if b["out"]:
            cv.text(
                f"LEAVING {(b.get('label') or 'combat area').upper()} - TURN BACK",
                w / 2,
                h * 0.25,
                C["red"] if (t * 2) % 1 < 0.5 else C["amber"],
                fs,
                "center",
            )
        n = len(g.world.projectiles.incoming_for(p))
        if n > 0:
            cv.text(
                f"MISSILE WARNING x{n}",
                w / 2,
                h * 0.25 + 20,
                C["red"] if (t * 4) % 1 < 0.5 else C["amber"],
                fs,
                "center",
            )


def control_hints(label: Callable[[str], str | None]) -> dict[str, str | None]:
    """Return the panels' control hints, naming controls as printed on the device (Game.controlHints).

    label(action) gives the bound control's short name, or None for the keyboard or an unbound action.
    """
    sq = [label(a) for a in ("squadAttack", "squadDefend", "squadFormUp", "squadRecall")]
    if all(s and s.startswith("D-pad") for s in sq):
        squad = "D-pad ↑atk ↓def(×2 screen) ←form →recall · keys 1-4"
    elif all(sq):
        squad = f"{' / '.join(s or '' for s in sq)}: atk / def(×2 screen) / form / recall"
    else:
        squad = "keys 1 atk · 2 def (×2 screen) · 3 form · 4 recall"
    skip = label("skipLesson")
    return {"squad": squad, "skip": f"N/{skip}" if skip else "N"}
