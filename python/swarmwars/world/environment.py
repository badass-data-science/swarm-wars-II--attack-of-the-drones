"""The asteroid field as the simulation sees it.

Port of Environment.buildAsteroids in src/world/Environment.js.

Only positions and radii matter to the simulation; the meshes, materials and spin are cosmetic. The RNG draws
are repeated in the JavaScript's order (including the ones for rotation and spin), so the field is identical.
"""

from __future__ import annotations

from ..core.rng import Rng
from ..core.vec import Vec3
from ..core.world import Obstacle

ASTEROID_SEED = 0xA57E01D  # the game's field (Experiment.js obstacles())


def build_asteroids(
    rng: Rng, count: int = 170, center: Vec3 | None = None, spread: float = 2200
) -> list[Obstacle]:
    """Return the asteroid obstacles drawn from rng, as buildAsteroids places them.

    Each obstacle keeps the asteroid's position and a collision radius of 0.92·r.
    """
    center = Vec3(0, 0, -600) if center is None else center
    spawn = Vec3(0, 0, 800)
    variants, mats = 8, 3
    out: list[Obstacle] = []
    for _ in range(count):
        pos = (
            Vec3(rng.range(-1, 1), rng.range(-0.35, 0.35), rng.range(-1, 1))
            .multiply_scalar(spread)
            .add(center)
        )
        if pos.distance_to(spawn) < 450:  # keep the spawn area clear
            continue
        big = rng.next() < 0.08
        r = rng.range(80, 160) if big else rng.range(6, 45)
        rng.randint(0, variants - 1)  # mesh variant
        rng.randint(0, mats - 1)  # material
        for _ in range(3):
            rng.range(0, 6.28)  # rotation
        for _ in range(3):
            rng.range(-1, 1)  # spin
        out.append(Obstacle(pos, r * 0.92))
    return out


_shared: list[Obstacle] | None = None


def shared_obstacles() -> list[Obstacle]:
    """Return the game's asteroid field (built once; every trial shares the list, as the JavaScript does)."""
    global _shared
    if _shared is None:
        _shared = build_asteroids(Rng(ASTEROID_SEED))
    return _shared
