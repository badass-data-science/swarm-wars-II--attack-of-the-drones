"""Guidance laws shared by missiles and kamikaze drones (port of src/combat/guidance.js).

True proportional navigation (PN)::

    r = x_t − x_m,  v = v_t − v_m
    Ω   = (r × v) / |r|²          line-of-sight (LOS) rotation rate
    V_c = −(r · v) / |r|          closing speed
    a   = N · V_c · (Ω × r̂)       commanded lateral acceleration, N ≈ 3–5

PN drives the LOS rate to zero, i.e. a collision course: the textbook law for homing interceptors.
"""

from __future__ import annotations

from ..core import npmath
from ..core.vec import Vec3


def pn_accel(out: Vec3, self_pos: Vec3, self_vel: Vec3, tgt_pos: Vec3, tgt_vel: Vec3, n: float = 4) -> Vec3:
    """Write the PN lateral acceleration command into out and return it (zero when on top of the target)."""
    rx = tgt_pos.x - self_pos.x
    ry = tgt_pos.y - self_pos.y
    rz = tgt_pos.z - self_pos.z
    vx = tgt_vel.x - self_vel.x
    vy = tgt_vel.y - self_vel.y
    vz = tgt_vel.z - self_vel.z
    r2 = rx * rx + ry * ry + rz * rz
    if r2 < 1e-6:
        return out.set(0, 0, 0)
    r = npmath.sqrt(r2)
    # Ω = r × v / |r|²
    ox = (ry * vz - rz * vy) / r2
    oy = (rz * vx - rx * vz) / r2
    oz = (rx * vy - ry * vx) / r2
    vc = -(rx * vx + ry * vy + rz * vz) / r
    ux = rx / r
    uy = ry / r
    uz = rz / r
    # Ω × r̂
    k = n * max(vc, 0)
    return out.set(k * (oy * uz - oz * uy), k * (oz * ux - ox * uz), k * (ox * uy - oy * ux))
