"""Vectorized (NumPy) tests against the asteroid field, bit-identical to the scalar loops they replace.

Every ship and projectile is tested against every asteroid each tick, which dominates a trial's run time in
pure Python. These functions do one ship or projectile against the whole field (or all ships against it) as
array arithmetic. They give exactly the scalar results: NumPy's elementwise ``+ − × ÷``, ``sqrt`` and
comparisons are IEEE 754 operations like JavaScript's, each expression below keeps the JavaScript's operation
order (``a*b + c*d + e*f`` is evaluated left to right, as ``(a*b + c*d) + e*f``), NumPy never fuses
multiply-adds, and where the loop picks the first match in list order so do these (``argmax`` of a mask,
``argmin`` returns the first minimum). No reductions (sums) are used, since NumPy sums in a different order.

The field is cached per obstacle list (by identity and length): asteroids do not move in the simulation.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from .vec import Vec3
    from .world import Obstacle

# float64 arrays (numpy.typing.NDArray[np.float64]); Any so that `uvx mypy`, which runs without NumPy, passes.
F64 = Any


class Field:
    """An obstacle list as arrays: centre coordinates ox, oy, oz and radii r (float64)."""

    __slots__ = ("obstacles", "n", "ox", "oy", "oz", "r")

    def __init__(self, obstacles: Sequence[Obstacle]) -> None:
        """Copy the obstacles' centres and radii into float64 arrays (kept in list order)."""
        self.obstacles = obstacles
        self.n = len(obstacles)
        self.ox: F64 = np.array([o.position.x for o in obstacles], dtype=np.float64)
        self.oy: F64 = np.array([o.position.y for o in obstacles], dtype=np.float64)
        self.oz: F64 = np.array([o.position.z for o in obstacles], dtype=np.float64)
        self.r: F64 = np.array([o.radius for o in obstacles], dtype=np.float64)


_cache: dict[int, Field] = {}


def field_of(obstacles: Sequence[Obstacle]) -> Field | None:
    """Return the arrays for an obstacle list (None if it is empty); rebuilt if the list's length changed."""
    if not obstacles:
        return None
    f = _cache.get(id(obstacles))
    if f is None or f.obstacles is not obstacles or f.n != len(obstacles):
        f = Field(obstacles)
        _cache[id(obstacles)] = f  # (the Field keeps the list alive, so its id is not reused)
    return f


def first_sphere_hit(p0: Vec3, p1: Vec3, f: Field | None) -> tuple[int, float] | None:
    """Return (index, t) of the first obstacle in list order that segment p0→p1 touches, else None.

    "Touches" means segment_sphere ≥ 0; this is the elementwise form of mathutil.segment_sphere.
    """
    if f is None:
        return None
    x0, y0, z0 = p0.x, p0.y, p0.z
    dx = p1.x - x0
    dy = p1.y - y0
    dz = p1.z - z0
    a = dx * dx + dy * dy + dz * dz
    fx = x0 - f.ox
    fy = y0 - f.oy
    fz = z0 - f.oz
    cc = fx * fx + fy * fy + fz * fz - f.r * f.r
    inside = cc <= 0
    if a == 0:
        hit = inside
        t = np.zeros(f.n)
    else:
        b = 2 * (fx * dx + fy * dy + fz * dz)
        disc = b * b - 4 * a * cc
        with np.errstate(invalid="ignore"):
            t = (-b - np.sqrt(disc)) / (2 * a)
        hit = inside | ((disc >= 0) & (t >= 0) & (t <= 1))
    if not hit.any():
        return None
    i = int(hit.argmax())
    return i, (0.0 if inside[i] else float(t[i]))


def first_sphere_hits(x0: F64, y0: F64, z0: F64, x1: F64, y1: F64, z1: F64, f: Field) -> tuple[Any, Any]:
    """Return (index, t) arrays of the first obstacle hit by each of many segments.

    Batch form of first_sphere_hit for segments given as arrays of start and end coordinates; index is −1
    where a segment touches no obstacle.
    """
    dx = x1 - x0
    dy = y1 - y0
    dz = z1 - z0
    a = (dx * dx + dy * dy + dz * dz)[:, None]
    fx = x0[:, None] - f.ox[None, :]
    fy = y0[:, None] - f.oy[None, :]
    fz = z0[:, None] - f.oz[None, :]
    cc = fx * fx + fy * fy + fz * fz - (f.r * f.r)[None, :]
    inside = cc <= 0
    b = 2 * (fx * dx[:, None] + fy * dy[:, None] + fz * dz[:, None])
    disc = b * b - 4 * a * cc
    with np.errstate(invalid="ignore", divide="ignore"):
        t = (-b - np.sqrt(disc)) / (2 * a)
    hit = inside | ((a != 0) & (disc >= 0) & (t >= 0) & (t <= 1))
    first = hit.argmax(axis=1)
    rows = np.arange(len(x0))
    idx = np.where(hit[rows, first], first, -1)
    tt = np.where(inside[rows, first], 0.0, t[rows, first])
    return idx, tt


def nearest_ahead(
    px: float,
    py: float,
    pz: float,
    fx: float,
    fy: float,
    fz: float,
    sr: float,
    lookahead: float,
    f: Field | None,
) -> int:
    """Return the index of the obstacle avoid_obstacles steers around, or −1.

    That is the nearest along the heading among the obstacles ahead within lookahead + r and laterally within
    r + sr + 25.
    """
    if f is None:
        return -1
    tx = f.ox - px
    ty = f.oy - py
    tz = f.oz - pz
    along = tx * fx + ty * fy + tz * fz
    lateral2 = (tx * tx + ty * ty + tz * tz) - along * along
    clear = f.r + sr + 25
    ok = (along >= 0) & (along <= lookahead + f.r) & (lateral2 < clear * clear)
    if not ok.any():
        return -1
    return int(np.where(ok, along, math.inf).argmin())  # first minimum, as the loop's strict `along < best`


def contacts(sx: F64, sy: F64, sz: F64, sr: F64, f: Field | None) -> Any:
    """Return a ships × obstacles boolean mask of contact.

    Contact: squared distance < (r + ship radius)², for ship centres and radii given as arrays, in the
    asteroid-contact test's arithmetic.
    """
    assert f is not None
    dx = sx[:, None] - f.ox[None, :]
    dy = sy[:, None] - f.oy[None, :]
    dz = sz[:, None] - f.oz[None, :]
    min_d = f.r[None, :] + sr[:, None]
    d2 = dx * dx + dy * dy + dz * dz
    return d2 < min_d * min_d
