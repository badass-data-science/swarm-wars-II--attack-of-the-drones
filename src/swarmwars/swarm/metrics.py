"""Collective-motion order parameters (port of src/swarm/metrics.js; cf. Vicsek 1995, Couzin et al. 2002).

polarization P = |Σ v̂_i| / N                 (1 = aligned, 0 = disordered)
milling      M = |Σ r̂_i × v̂_i| / N           (1 = coherent rotation/vortex)
dispersion   R = sqrt(mean |r_i|²)  [m]       (r_i relative to the centroid)
nnd          mean nearest-neighbour distance [m]
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..core import jsmath

if TYPE_CHECKING:
    from ..entities.ship import Ship


def order_parameters(ships: Sequence[Ship]) -> dict[str, Any] | None:
    """Return {n, polarization, milling, dispersion, nnd, centroid} for a group of ships, or None below 2."""
    n = len(ships)
    if n < 2:
        return None
    cx = cy = cz = 0.0
    for s in ships:
        cx += s.position.x
        cy += s.position.y
        cz += s.position.z
    cx /= n
    cy /= n
    cz /= n
    px = py = pz = mx = my = mz = r2 = nnd = 0.0
    for s in ships:
        v = s.velocity
        vl = v.length() or 1
        ux = v.x / vl
        uy = v.y / vl
        uz = v.z / vl
        px += ux
        py += uy
        pz += uz
        rx = s.position.x - cx
        ry = s.position.y - cy
        rz = s.position.z - cz
        rl = jsmath.hypot(rx, ry, rz) or 1
        r2 += rl * rl
        ax = rx / rl
        ay = ry / rl
        az = rz / rl
        mx += ay * uz - az * uy
        my += az * ux - ax * uz
        mz += ax * uy - ay * ux
        best = math.inf
        for o in ships:
            if o is s:
                continue
            d = s.position.distance_to_squared(o.position)
            if d < best:
                best = d
        nnd += math.sqrt(best)
    return {
        "n": n,
        "polarization": jsmath.hypot(px, py, pz) / n,
        "milling": jsmath.hypot(mx, my, mz) / n,
        "dispersion": math.sqrt(r2 / n),
        "nnd": nnd / n,
        "centroid": [cx, cy, cz],
    }
