"""Intercept math for lead indicators and AI aiming (port of src/combat/ballistics.js)."""

from __future__ import annotations

from ..core import npmath
from ..core.vec import Vec3


def intercept_time(rel_pos: Vec3, rel_vel: Vec3, speed: float) -> float | None:
    """Return the time for a projectile of `speed` to reach a target at rel_pos moving at rel_vel, or None."""
    a = rel_vel.dot(rel_vel) - speed * speed
    b = 2 * rel_pos.dot(rel_vel)
    c = rel_pos.dot(rel_pos)
    if abs(a) < 1e-6:
        if abs(b) < 1e-6:
            return None
        t = -c / b
        return t if t > 0 else None
    disc = b * b - 4 * a * c
    if disc < 0:
        return None
    s = npmath.sqrt(disc)
    t1 = (-b - s) / (2 * a)
    t2 = (-b + s) / (2 * a)
    t = min(t1, t2)
    if t <= 0:
        t = max(t1, t2)
    return t if t > 0 else None


def lead_point(
    out: Vec3,
    shooter_pos: Vec3,
    shooter_vel: Vec3,
    target_pos: Vec3,
    target_vel: Vec3,
    speed: float,
    tmp_a: Vec3,
    tmp_b: Vec3,
) -> Vec3 | None:
    """Write into out the aim point for a projectile that inherits the shooter's velocity.

    Return out, or None if there is no firing solution.
    """
    rel_pos = tmp_a.copy(target_pos).sub(shooter_pos)
    rel_vel = tmp_b.copy(target_vel).sub(shooter_vel)
    t = intercept_time(rel_pos, rel_vel, speed)
    if t is None:
        return None
    return out.copy(target_pos).add_scaled_vector(rel_vel, t)
