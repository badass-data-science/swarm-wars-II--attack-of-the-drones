"""The simulation world: ships, obstacles, projectiles, events, seeded RNG (port of src/core/World.js).

There is no scene: the JavaScript World also adds each ship's 3D object to a Three.js scene,
which the Python port leaves to a renderer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np

from ..config import CONFIG
from . import npmath
from .events import Events
from .obstacles import contacts, field_of
from .rng import Rng, stream_seed
from .vec import Vec3

if TYPE_CHECKING:
    from ..entities.ship import Ship


@dataclass(eq=False)
class Obstacle:
    """A spherical obstacle (asteroid)."""

    position: Vec3 = field(default_factory=Vec3)
    radius: float = 1.0


class World:
    """The simulated world: ships, obstacles, projectiles, the event bus and the seeded random numbers.

    ``rng`` serves scenario draws and ``stream(key)`` per-agent streams. ``step(dt)`` is one simulation tick.
    """

    def __init__(self, seed: int | float = 1) -> None:
        """Create an empty world whose rng and keyed streams derive from seed."""
        from ..combat.projectiles import ProjectileSystem

        self.events = Events()
        self.rng = Rng(seed)
        self.ships: list[Ship] = []
        self.obstacles: list[Obstacle] = []
        self.time = 0.0
        self.tick = 0
        self.projectiles = ProjectileSystem(self)
        self.ship_collisions: bool = CONFIG["collisions"]["ships"]  # ship–ship contact (locusts excluded)

    def stream(self, key: str) -> Rng:
        """Return an independent keyed RNG stream (common random numbers).

        Each subsystem or agent draws from its own stream, so changing one factor does not perturb the random
        sequence seen by everything else.
        """
        # The stream's seed hashes the world seed with the key, so it depends on nothing else drawn in the
        # run.
        return Rng(stream_seed(self.rng.initial_seed, key))

    def add_ship(self, ship: Ship) -> Ship:
        """Add a ship and emit shipSpawned; returns the ship."""
        self.ships.append(ship)
        self.events.emit("shipSpawned", {"ship": ship})
        return ship

    def remove_ship(self, ship: Ship) -> None:
        """Remove a ship."""
        if ship in self.ships:
            self.ships.remove(ship)

    def ships_of_team(self, team: str) -> list[Ship]:
        """Return the living ships of a team."""
        return [s for s in self.ships if s.alive and s.team == team]

    def hostiles_of(self, team: str) -> list[Ship]:
        """Return the living ships of every other team."""
        return [s for s in self.ships if s.alive and s.team != team]

    def step(self, dt: float) -> None:
        """Advance the world one tick.

        Every ship, then projectiles, then ship–obstacle and (if enabled) ship–ship collisions.
        """
        self.time += dt
        self.tick += 1
        for s in self.ships:  # live list, as in JavaScript (a ship added during the loop also steps)
            s.step(dt)
        self.projectiles.step(dt)
        self._collide_obstacles()
        if self.ship_collisions:
            self._collide_ships()

    def _collide_ships(self) -> None:
        """Ship–ship contact between spheres.

        Overlap is removed in proportion to the other ship's mass; the normal relative velocity gets a
        perfectly inelastic impulse (momentum conserved); each ship takes damage linear in the closing speed
        above a threshold, the same law as obstacle hits. Locusts are skipped (they detonate by proximity in
        Flock).
        """
        ships = self.ships
        c = CONFIG["collisions"]
        n = len(ships)
        for i in range(n):
            a = ships[i]
            if not a.alive or a.kind == "locust":
                continue
            for j in range(i + 1, n):
                b = ships[j]
                if not b.alive or b.kind == "locust":
                    continue
                pa, pb = a.position, b.position
                dx = pa.x - pb.x
                dy = pa.y - pb.y
                dz = pa.z - pb.z
                min_d = a.radius + b.radius
                d2 = dx * dx + dy * dy + dz * dz
                if d2 >= min_d * min_d:
                    continue
                # Coincident centres: any normal works; 1e-6 avoids a division by zero.
                d = npmath.sqrt(d2) or 1e-6
                nx = dx / d
                ny = dy / d
                nz = dz / d
                ma = a.flight.p.mass
                mb = b.flight.p.mass
                # Each ship moves in proportion to the other's mass: the heavier ship is pushed less.
                wa = mb / (ma + mb)
                wb = ma / (ma + mb)
                pen = min_d - d
                pa.x += nx * pen * wa
                pa.y += ny * pen * wa
                pa.z += nz * pen * wa
                pb.x -= nx * pen * wb
                pb.y -= ny * pen * wb
                pb.z -= nz * pen * wb
                va, vb = a.velocity, b.velocity
                vn = (va.x - vb.x) * nx + (va.y - vb.y) * ny + (va.z - vb.z) * nz
                if vn >= 0:
                    continue  # already separating
                # Inelastic: remove the normal relative velocity, split by mass.
                va.x -= vn * nx * wa
                va.y -= vn * ny * wa
                va.z -= vn * nz * wa
                vb.x += vn * nx * wb
                vb.y += vn * ny * wb
                vb.z += vn * nz * wb
                speed = -vn
                dmg = max(0, speed - c["threshold"]) * c["damagePerMps"]
                self.events.emit("shipsCollided", {"a": a, "b": b, "speed": speed})
                if dmg > 0:
                    a.apply_damage(dmg, b, a.position)
                    if b.alive:
                        b.apply_damage(dmg, a, b.position)

    def _collide_obstacles(self) -> None:
        """Resolve asteroid contact: push the ship out, bounce it and damage it.

        The ship is pushed out to the surface; its normal velocity is reversed at 0.6 restitution and then its
        speed halved; damage is 0.6 per m/s of impact speed above 15 m/s.
        """
        f = field_of(self.obstacles)
        if f is None or not self.ships:
            return
        ships = self.ships
        n = len(ships)
        sx = np.fromiter((x.position.x for x in ships), np.float64, n)
        sy = np.fromiter((x.position.y for x in ships), np.float64, n)
        sz = np.fromiter((x.position.z for x in ships), np.float64, n)
        sr = np.fromiter((x.radius for x in ships), np.float64, n)
        # Cheap vectorised test of every ship against every asteroid first; only ships in contact take the
        # exact scalar path.
        touching = contacts(sx, sy, sz, sr, f).any(axis=1)
        for k in np.flatnonzero(touching):  # rare: the exact scalar loop, in ship order, for ships in contact
            s = ships[int(k)]
            if s.alive:
                self._collide_obstacles_scalar(s)

    def _collide_obstacles_scalar(self, s: Ship) -> None:
        """Asteroid contact for one ship, obstacle by obstacle (a push moves the ship before later tests)."""
        p = s.position
        px, py, pz = p.x, p.y, p.z  # (refreshed after a push, which later obstacles see)
        sr = s.radius
        for o in self.obstacles:
            op = o.position
            dx = px - op.x
            dy = py - op.y
            dz = pz - op.z
            min_d = o.radius + sr
            d2 = dx * dx + dy * dy + dz * dz
            if d2 >= min_d * min_d:
                continue
            d = npmath.sqrt(d2) or 1
            nx = dx / d
            ny = dy / d
            nz = dz / d
            p.set(op.x + nx * min_d, op.y + ny * min_d, op.z + nz * min_d)
            px, py, pz = p.x, p.y, p.z
            v = s.velocity
            vn = v.x * nx + v.y * ny + v.z * nz
            if vn < 0:
                v.x -= 1.6 * vn * nx
                v.y -= 1.6 * vn * ny
                v.z -= 1.6 * vn * nz
                v.multiply_scalar(0.5)
                dmg = max(0, -vn - 15) * 0.6
                self.events.emit("shipCollided", {"ship": s, "obstacle": o, "speed": -vn})
                if dmg > 0:
                    s.apply_damage(dmg, None, s.position)

    def clear_ships(self) -> None:
        """Remove every ship and projectile (new scenario)."""
        for s in list(self.ships):
            self.remove_ship(s)
        self.projectiles.clear()
