"""Steering helpers: turn "fly toward this point" into stick controls (port of src/ai/steering.js).
Shared by the raider AI and the swarm drones."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Sequence

from ..core import jsmath
from ..core.mathutil import clamp, smoothstep
from ..core.vec import Vec3
from ..flight.flight_model import Controls

if TYPE_CHECKING:
    from ..core.world import Obstacle
    from ..entities.ship import Ship

_local = Vec3()
_to_obs = Vec3()
_fwd = Vec3()
_avoid = Vec3()


def steer_toward(ship: Ship, point: Vec3, controls: Controls, gain: float = 2.2) -> float:
    """Write pitch/yaw/roll into controls to turn ship toward point; return the nose-to-point angle (rad)."""
    ship.to_local(_local, point)
    length = _local.length()
    if length < 1e-3:
        controls.pitch = controls.yaw = controls.roll = 0
        return 0
    _local.divide_scalar(length)
    fwd = -_local.z
    angle = jsmath.acos(clamp(fwd, -1, 1))
    pitch_err = jsmath.atan2(_local.y, fwd)
    yaw_err = jsmath.atan2(_local.x, fwd)
    controls.pitch = clamp(pitch_err * gain, -1, 1)
    controls.yaw = clamp(yaw_err * gain, -1, 1)
    # Bank-to-turn: roll so the target sits "above" the nose, then pull up.
    roll_err = jsmath.atan2(_local.x, _local.y)
    bank_weight = smoothstep(0.12, 0.6, angle)
    controls.roll = clamp(roll_err * 1.6, -1, 1) * bank_weight if abs(roll_err) < 2.3 else 0
    return angle


def angle_to(ship: Ship, point: Vec3) -> float:
    """Return the angle between the ship's nose and a world point (rad)."""
    ship.to_local(_local, point)
    length = _local.length()
    if length < 1e-3:
        return 0
    return jsmath.acos(clamp(-_local.z / length, -1, 1))


def avoid_obstacles(ship: Ship, obstacles: Sequence[Obstacle], lookahead: float, out: Vec3) -> Vec3 | None:
    """If an obstacle lies ahead within lookahead m, write a world point to steer toward to avoid it into out and
    return it, else None."""
    ship.forward(_fwd)
    best = None
    best_along = math.inf
    # Scalar form of: to = o.position − ship.position; along = to·fwd; lateral² = |to|² − along² (same operations).
    p = ship.position
    px, py, pz = p.x, p.y, p.z
    fx, fy, fz = _fwd.x, _fwd.y, _fwd.z
    sr = ship.radius
    for o in obstacles:
        op = o.position
        tx = op.x - px
        ty = op.y - py
        tz = op.z - pz
        along = tx * fx + ty * fy + tz * fz
        if along < 0 or along > lookahead + o.radius:
            continue
        lateral2 = (tx * tx + ty * ty + tz * tz) - along * along
        clear = o.radius + sr + 25
        if lateral2 < clear * clear and along < best_along:
            best = o
            best_along = along
    if best is None:
        return None
    # Push sideways, away from the obstacle center.
    _to_obs.copy(best.position).sub(ship.position)
    _avoid.copy(_to_obs).add_scaled_vector(_fwd, -_to_obs.dot(_fwd))
    if _avoid.length_sq() < 1e-4:
        ship.up(_avoid)
    _avoid.normalize().multiply_scalar(-(best.radius + ship.radius + 80))
    return out.copy(best.position).add(_avoid)
