"""Collective-motion order parameters (port of src/swarm/metrics.js; cf. Vicsek 1995, Couzin et al. 2002).

polarization P = |Σ v̂_i| / N                 (1 = aligned, 0 = disordered)
milling      M = |Σ r̂_i × v̂_i| / N           (1 = coherent rotation/vortex)
dispersion   R = sqrt(mean |r_i|²)  [m]       (r_i relative to the centroid)
nnd          mean nearest-neighbour distance [m]
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from ..entities.ship import Ship


def order_parameters(ships: Sequence[Ship]) -> dict[str, Any] | None:
    """Return {n, polarization, milling, dispersion, nnd, centroid} for a group of ships, or None below 2.

    Computed on arrays over the group (NumPy): positions and velocities are N × 3, and nearest neighbours
    come from the N × N matrix of squared distances. A ship at rest has no heading and one at the centroid
    no radial direction: their unit vectors stay zero (divided by 1, as the JavaScript's ``|v| || 1``).
    """
    n = len(ships)
    if n < 2:
        return None
    pos = np.array([(s.position.x, s.position.y, s.position.z) for s in ships], dtype=float)
    vel = np.array([(s.velocity.x, s.velocity.y, s.velocity.z) for s in ships], dtype=float)
    centroid = pos.mean(axis=0)
    speed = np.linalg.norm(vel, axis=1)
    heading = vel / np.where(speed > 0, speed, 1.0)[:, None]
    rel = pos - centroid
    radius = np.linalg.norm(rel, axis=1)
    radius = np.where(radius > 0, radius, 1.0)  # |r| || 1, also in the dispersion, as the JavaScript's
    radial = rel / radius[:, None]
    d2 = np.sum((pos[:, None, :] - pos[None, :, :]) ** 2, axis=-1)
    np.fill_diagonal(d2, np.inf)  # a ship is not its own neighbour
    return {
        "n": n,
        "polarization": float(np.linalg.norm(heading.sum(axis=0))) / n,
        "milling": float(np.linalg.norm(np.cross(radial, heading).sum(axis=0))) / n,
        "dispersion": float(np.sqrt(np.mean(radius**2))),
        "nnd": float(np.mean(np.sqrt(d2.min(axis=1)))),
        "centroid": [float(x) for x in centroid],
    }
