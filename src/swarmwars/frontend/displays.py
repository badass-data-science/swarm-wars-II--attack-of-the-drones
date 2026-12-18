"""The cockpit's instrument screens (the browser's cockpit/displays.js).

SYSTEMS (shield, hull, laser capacitor, afterburner fuel, missiles, flight assist, wing, speed), TARGET (the
selected target's silhouette turned to its relative heading, range, closing speed, shield, hull and missile
lock) and RADAR (a top-down scope of ships, missiles and large asteroids in the ship's frame, with elevation
stalks). Each is drawn on a 2D canvas at an offset into a strip that the cockpit shows as a texture.

`screen_state` gathers what they show from the game; the draw functions only draw. Read-only.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from ..core import npmath
from ..core.npmath import atan2
from ..core.units import fmt_distance, fmt_speed
from ..core.vec import Vec3
from .systems import RGBA, Canvas, css, ratio

GREEN, CYAN, AMBER, RED = css("#6dffb0"), css("#7fd8ff"), css("#ffbf4d"), css("#ff4b3a")
DIM = css("#78c8ff", 0.25)
TEXT = css("#cfe9ff")
W, H = 320, 224  # one screen's canvas size in pixels (the browser's)
RANGE = 4000.0  # radar range (m)


def _pct(v: float) -> str:
    """Return a fraction as a whole percentage."""
    return f"{round(v * 100)}%"


def _level(f: float) -> RGBA:
    """Return green, amber or red for a level above half, above a quarter, or below."""
    return GREEN if f > 0.5 else AMBER if f > 0.25 else RED


def _frame(cv: Canvas, x: float, y: float, title: str, col: RGBA) -> None:
    """Draw a screen's background, scanlines, border and title."""
    cv.fill_rect(x, y, W, H, css("#04080c"))
    for yy in range(0, H, 3):
        cv.fill_rect(x, y + yy, W, 1, (1, 1, 1, 0.025))
    cv.stroke(
        np.array([x + 4, x + W - 4, x + W - 4, x + 4]),
        np.array([y + 4, y + 4, y + H - 4, y + H - 4]),
        col,
        2,
        True,
    )
    cv.text(title, x + 12, y + 18, col, 15)


def _bar(
    cv: Canvas, x: float, y: float, w: float, h: float, frac: float, col: RGBA, label: str, value: str = ""
) -> None:
    """Draw a labelled level bar (label above left, value above right)."""
    cv.rect(x, y, w, h, DIM)
    cv.fill_rect(x + 2, y + 2, max(0.0, (w - 4) * min(1.0, frac)), h - 4, col)
    cv.text(label, x, y - 9, TEXT, 13)
    if value:
        cv.text(value, x + w, y - 9, TEXT, 13, "right")


def screen_state(game: Any) -> dict[str, Any] | None:
    """Return what the screens show for the game's player (None without a live player)."""
    p = game.player
    if p is None or not p.alive:
        return None
    w = game.world
    pc = game.player_controller
    tg = game.targeting
    tgt = tg.target if tg is not None and tg.target is not None and tg.target.alive else None
    target = None
    if tgt is not None:
        d = Vec3().copy(tgt.position).sub(p.position).normalize()
        closing = -Vec3().copy(tgt.velocity).sub(p.velocity).dot(d)
        nose = p.to_local(Vec3(), Vec3().copy(tgt.position).add_scaled_vector(tgt.forward(Vec3()), 10))
        tl = p.to_local(Vec3(), tgt.position)
        target = {
            "name": tgt.name,
            "distance": tgt.distance_to(p),
            "closing": closing,
            "heading": atan2(nose.x - tl.x, -(nose.z - tl.z)),
            "hull": max(0.0, ratio(tgt.hull, tgt.max_hull)),
            "shield": ratio(tgt.shield, tgt.max_shield),
        }
    blips: list[tuple[float, float, float, str, bool]] = []  # x, y, z (ship frame), kind/team, selected
    a = Vec3()
    for o in w.ships:
        if o is p or not o.alive:
            continue
        p.to_local(a, o.position)
        if a.length() < RANGE:
            blips.append((a.x, a.y, a.z, "blue" if o.team == "blue" else "red", o is tgt))
    for m in w.projectiles.missiles:
        p.to_local(a, m.pos)
        if a.length() < RANGE:
            blips.append((a.x, a.y, a.z, "missile", False))
    big = [o for o in w.obstacles if o.radius >= 60]
    if big:  # asteroids into the ship's frame in one go: rotate (pos − p) by the conjugate quaternion
        q = p.quaternion
        rel = np.array([[o.position.x, o.position.y, o.position.z] for o in big]) - np.array(
            [p.position.x, p.position.y, p.position.z]
        )
        u = -np.array([q.x, q.y, q.z])
        t = 2 * np.cross(u, rel)
        lr = rel + q.w * t + np.cross(u, t)
        for x, y, z in lr[np.linalg.norm(lr, axis=1) < RANGE]:
            blips.append((float(x), float(y), float(z), "obstacle", False))
    sq = game.squad.status() if game.squad is not None else None
    return {
        "time": w.time,
        "shield": ratio(p.shield, p.max_shield),
        "hull": max(0.0, ratio(p.hull, p.max_hull)),
        "energy": ratio(p.lasers.energy, p.lasers.cfg["energyMax"]),
        "boost": ratio(pc.boost_fuel, pc.boost_max),
        "missiles": p.missiles.count,
        "missiles_max": p.missiles.cfg["count"],
        "assist": p.flight.assist,
        "speed": p.flight.speed,
        "squad": sq,
        "target": target,
        "hostiles": len(w.hostiles_of(p.team)),
        "lock": tg.lock if tg is not None else 0.0,
        "locked": bool(tg is not None and tg.locked),
        "blips": blips,
    }


def draw_status(cv: Canvas, x: float, y: float, s: dict[str, Any]) -> None:
    """SYSTEMS screen: shield, hull, laser capacitor and boost bars, missiles, assist, wing and speed."""
    _frame(cv, x, y, "SYSTEMS", GREEN)
    _bar(
        cv,
        x + 14,
        y + 52,
        W - 28,
        16,
        s["shield"],
        CYAN if s["shield"] > 0.01 else RED,
        "SHIELD",
        _pct(s["shield"]),
    )
    _bar(cv, x + 14, y + 90, W - 28, 16, s["hull"], _level(s["hull"]), "HULL", _pct(s["hull"]))
    _bar(cv, x + 14, y + 128, W - 28, 12, s["energy"], css("#99ccff"), "LASER CAP", _pct(s["energy"]))
    _bar(cv, x + 14, y + 160, W - 28, 12, s["boost"], AMBER, "BOOST", _pct(s["boost"]))
    cv.text("MSL", x + 14, y + 187, TEXT, 13)
    for i in range(s["missiles_max"]):
        cv.fill_rect(x + 50 + i * 22, y + 182, 16, 10, AMBER if i < s["missiles"] else css("#ffbf4d", 0.15))
    cv.text(
        "ASSIST ON" if s["assist"] else "ASSIST OFF - DRIFT",
        x + 14,
        y + 207,
        GREEN if s["assist"] else AMBER,
        13,
    )
    if s["squad"]:
        cv.text(f"WING {s['squad']['alive']}/{s['squad']['total']}", x + W - 14, y + 187, CYAN, 13, "right")
    cv.text(fmt_speed(s["speed"]), x + W - 14, y + 207, TEXT, 13, "right")
    if s["hull"] < 0.3 and (s["time"] * 3) % 1 < 0.5:
        cv.text("HULL CRITICAL", x + W - 150, y + 18, RED, 16)


def draw_target(cv: Canvas, x: float, y: float, s: dict[str, Any]) -> None:
    """TARGET screen: silhouette at the target's relative heading, range, closing speed, bars, lock."""
    _frame(cv, x, y, "TARGET", AMBER)
    t = s["target"]
    if t is None:
        cv.text("NO TARGET", x + W / 2, y + H / 2, DIM, 16, "center")
        n = s["hostiles"]
        cv.text(f"{n} HOSTILE{'' if n == 1 else 'S'} IN AREA", x + W / 2, y + H / 2 + 22, DIM, 12, "center")
        return
    cx, cy = x + 70, y + 120
    cv.circle(cx, cy, 48, DIM, 48)
    outline = np.array(
        [(0, -30), (8, 4), (30, 10), (26, 18), (6, 16), (0, 22), (-6, 16), (-26, 18), (-30, 10), (-8, 4)],
        dtype=float,
    )
    ca, sa = npmath.cos(t["heading"]), npmath.sin(t["heading"])
    cv.stroke(
        cx + outline[:, 0] * ca - outline[:, 1] * sa,
        cy + outline[:, 0] * sa + outline[:, 1] * ca,
        RED,
        2,
        True,
    )
    cv.text(t["name"].upper(), x + 136, y + 51, AMBER, 14)
    cv.text(f"RNG {fmt_distance(t['distance'])}", x + 136, y + 73, TEXT, 13)
    cv.text(f"CLS {'+' if t['closing'] >= 0 else ''}{round(t['closing'])} m/s", x + 136, y + 91, TEXT, 13)
    _bar(cv, x + 136, y + 120, W - 152, 10, t["shield"], CYAN, "SHD")
    _bar(cv, x + 136, y + 152, W - 152, 10, t["hull"], _level(t["hull"]), "HUL")
    if s["locked"]:
        cv.text("MISSILE LOCK", x + 136, y + 187, RED, 14)
    elif s["lock"] > 0:
        cv.text(f"LOCKING {_pct(s['lock'])}", x + 136, y + 187, AMBER, 14)
    else:
        cv.text("NO LOCK", x + 136, y + 187, DIM, 14)


def draw_radar(cv: Canvas, x: float, y: float, s: dict[str, Any]) -> None:
    """RADAR screen: top-down (nose up), range compressed by a square root; stalks show elevation."""
    _frame(cv, x, y, "RADAR", CYAN)
    cx, cy, rr = x + W / 2, y + H / 2 + 10, min(W, H) / 2 - 24
    a = np.linspace(0, 2 * npmath.PI, 65)
    for f in (1, 0.66, 0.33):
        cv.polyline(cx + rr * f * np.cos(a), cy + rr * f * 0.8 * np.sin(a), DIM)
    cv.line(cx - rr, cy, cx + rr, cy, DIM)
    cv.line(cx, cy - rr * 0.8, cx, cy + rr * 0.8, DIM)
    sw = (s["time"] * 1.8) % (2 * npmath.PI)
    cv.line(cx, cy, cx + npmath.cos(sw) * rr, cy + npmath.sin(sw) * rr * 0.8, css("#7fd8ff", 0.35))
    cv.text(fmt_distance(RANGE), x + W - 60, y + 18, DIM, 11)
    cols = {"obstacle": css("#a08c78", 0.5), "blue": GREEN, "missile": AMBER, "red": RED}
    for bx, by, bz, kind, selected in s["blips"]:
        k = npmath.sqrt(min(1.0, npmath.hypot(bx, bz) / RANGE))  # spread out the near contacts
        ang = npmath.atan2(bx, -bz)
        px, py = cx + npmath.sin(ang) * k * rr, cy - npmath.cos(ang) * k * rr * 0.8
        elev = max(-1.0, min(1.0, by / 600)) * 18
        col = cols[kind]
        cv.line(px, py, px, py - elev, col)
        sz = 5 if selected else 3
        if by >= 0:
            cv.fill_rect(px - sz, py - elev - sz, sz * 2, sz * 2, col)
        else:
            cv.fill_circle(px, py - elev, sz, col, 12)
        if selected:
            cv.rect(px - 8, py - elev - 8, 16, 16, AMBER)
    cv.poly([(cx, cy - 7), (cx + 5, cy + 5), (cx - 5, cy + 5)], GREEN, True)
