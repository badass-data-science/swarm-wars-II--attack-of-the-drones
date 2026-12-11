"""Simulation ↔ Panda3D coordinates.

The simulation (like the browser's Three.js) has +Y up and −Z forward; Panda3D has +Z up and +Y forward, both
right-handed with +X right. The change of basis is a +90° rotation about X: (x, y, z) → (x, −z, y). A rotation
(quaternion w, x, y, z) is conjugated by it, which rotates its axis the same way: (w, x, −z, y).
"""

from __future__ import annotations

from typing import Any


def pos(v: Any) -> tuple[float, float, float]:
    """Return a simulation point or direction (Vec3) in Panda3D coordinates."""
    return (v.x, -v.z, v.y)


def quat(q: Any) -> tuple[float, float, float, float]:
    """Return a simulation attitude (Quat) as Panda3D quaternion components (r, i, j, k)."""
    return (q.w, q.x, -q.z, q.y)
