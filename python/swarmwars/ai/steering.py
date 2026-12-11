"""Steering helpers: turn "fly toward this point" into stick controls (port of src/ai/steering.js).

Shared by the raider AI and the swarm drones.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from ..core import jsmath
from ..core.mathutil import clamp, smoothstep
from ..core.obstacles import field_of, nearest_ahead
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
    """Return a world point to steer toward to avoid an obstacle ahead, or None if the way is clear.

    An obstacle counts if it lies ahead within lookahead m. The point is written into out, which is returned.
    """
    ship.forward(_fwd)
    p = ship.position
    i = nearest_ahead(p.x, p.y, p.z, _fwd.x, _fwd.y, _fwd.z, ship.radius, lookahead, field_of(obstacles))
    best = obstacles[i] if i >= 0 else None
    if best is None:
        return None
    # Push sideways, away from the obstacle center.
    _to_obs.copy(best.position).sub(ship.position)
    _avoid.copy(_to_obs).add_scaled_vector(_fwd, -_to_obs.dot(_fwd))
    if _avoid.length_sq() < 1e-4:
        ship.up(_avoid)
    _avoid.normalize().multiply_scalar(-(best.radius + ship.radius + 80))
    return out.copy(best.position).add(_avoid)
