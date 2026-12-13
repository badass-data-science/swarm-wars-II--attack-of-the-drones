"""Small math helpers shared by simulation and rendering code (port of src/core/math.js)."""

from __future__ import annotations

import math
from typing import Protocol

from . import jsmath


class XYZ(Protocol):
    """Anything with x, y, z attributes (a Vec3 or a plain object)."""

    x: float
    y: float
    z: float


def clamp(v: float, lo: float, hi: float) -> float:
    """Return v limited to [lo, hi] (``Math.min(hi, Math.max(lo, v))``)."""
    return min(hi, max(lo, v))


def lerp(a: float, b: float, t: float) -> float:
    """Return a + (b − a)·t."""
    return a + (b - a) * t


def damp_factor(lam: float, dt: float) -> float:
    """Return the frame-rate independent exponential smoothing factor 1 − e^(−λ·dt)."""
    return 1 - jsmath.exp(-lam * dt)


def smoothstep(e0: float, e1: float, x: float) -> float:
    """Return the cubic Hermite step from 0 at e0 to 1 at e1."""
    t = clamp((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def segment_sphere(p0: XYZ, p1: XYZ, c: XYZ, r: float) -> float:
    """Return the parametric t in [0, 1] where segment p0→p1 first touches the sphere (c, r).

    0 if the segment starts inside the sphere, −1 if it never touches it.
    """
    dx = p1.x - p0.x
    dy = p1.y - p0.y
    dz = p1.z - p0.z
    fx = p0.x - c.x
    fy = p0.y - c.y
    fz = p0.z - c.z
    cc = fx * fx + fy * fy + fz * fz - r * r
    if cc <= 0:
        return 0  # segment starts inside the sphere
    a = dx * dx + dy * dy + dz * dz
    if a == 0:
        return -1
    b = 2 * (fx * dx + fy * dy + fz * dz)
    disc = b * b - 4 * a * cc
    if disc < 0:
        return -1
    t = (-b - math.sqrt(disc)) / (2 * a)
    return t if 0 <= t <= 1 else -1
