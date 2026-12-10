"""Pooled laser bolts, homing missiles and flak shells with swept-sphere collision
(port of src/combat/Projectiles.js, without the meshes).

The bolt pool keeps the JavaScript's fixed size and round-robin cursor: the order in which bolts
are tested against ships depends on pool slots, so the pool is part of the simulation state.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Sequence

from ..config import CONFIG
from ..core.mathutil import segment_sphere
from ..core.vec import Vec3
from .guidance import pn_accel

if TYPE_CHECKING:
    from ..core.world import World
    from ..entities.ship import Ship
    from ..core.world import Obstacle

MAX_BOLTS = 400


@dataclass(eq=False)
class Bolt:
    """A laser bolt slot in the pool."""

    pos: Vec3 = field(default_factory=Vec3)
    vel: Vec3 = field(default_factory=Vec3)
    active: bool = False
    life: float = 0.0
    owner: Ship | None = None
    team: str = ''
    damage: float = 0.0
    color: int = 0xFFFFFF


@dataclass(eq=False)
class Flak:
    """A flak shell in flight."""

    pos: Vec3
    vel: Vec3
    owner: Ship
    team: str
    life: float
    fuse: float
    blast: float
    damage: float


@dataclass(eq=False)
class Missile:
    """A homing missile in flight."""

    pos: Vec3
    vel: Vec3
    owner: Ship
    team: str
    target: Ship | None
    life: float
    trail: float = 0.0
    dir: Vec3 = field(default_factory=Vec3)  # unit heading (a renderer orients the missile along it)


class ProjectileSystem:
    """All projectiles in flight: a fixed pool of MAX_BOLTS laser bolts (reused round-robin), homing missiles
    and flak shells. ``step(dt)`` moves each one and tests it against ships and obstacles with a swept sphere
    (the segment travelled this tick against each target's radius), so fast bolts cannot tunnel through."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.bolts = [Bolt() for _ in range(MAX_BOLTS)]
        self.missiles: list[Missile] = []
        self.flak: list[Flak] = []
        self._bolt_cursor = 0
        self._prev = Vec3()
        self._hit = Vec3()
        self._acc = Vec3()
        self._dir = Vec3()
        self._desired = Vec3()

    def spawn_bolt(self, *, position: Vec3, velocity: Vec3, owner: Ship, team: str, damage: float, life: float,
                   color: int = 0xFFFFFF) -> None:
        """Fire a laser bolt: takes the next free pool slot (silently dropped if all 400 are in flight)."""
        b = None
        for i in range(MAX_BOLTS):
            c = self.bolts[(self._bolt_cursor + i) % MAX_BOLTS]
            if not c.active:
                b = c
                self._bolt_cursor = (self._bolt_cursor + i + 1) % MAX_BOLTS
                break
        if b is None:
            return
        b.active = True
        b.pos.copy(position)
        b.vel.copy(velocity)
        b.life = life
        b.owner = owner
        b.team = team
        b.damage = damage
        b.color = color

    def spawn_flak(self, *, position: Vec3, velocity: Vec3, owner: Ship, team: str, life: float, fuse: float,
                   blast: float, damage: float, **_cfg: Any) -> None:
        """Fire a flak shell; it bursts within `fuse` m of a hostile or when its `life` (s) runs out."""
        self.flak.append(Flak(position.clone(), velocity.clone(), owner, team, life, fuse, blast, damage))

    def _detonate_flak(self, f: Flak) -> None:
        """Flak burst: damage to every hostile within `blast` m of its surface, falling linearly to 0 at the edge."""
        world = self.world
        for s in world.ships:
            if not s.alive or s.team == f.team:
                continue
            d = s.position.distance_to(f.pos) - s.radius
            if d < f.blast:
                s.apply_damage(f.damage * (1 - max(0, d) / f.blast), f.owner, f.pos)
        world.events.emit('flakBurst', {'position': f.pos.clone(), 'owner': f.owner})

    def spawn_missile(self, *, position: Vec3, owner: Ship, team: str, target: Ship | None) -> None:
        """Launch a homing missile at target: ejected below and ahead of the owner with the owner's velocity."""
        vel = owner.velocity.clone().add(Vec3(0, -8, -40).apply_quaternion(owner.quaternion))
        self.missiles.append(Missile(position.clone(), vel, owner, team, target, CONFIG['missile']['life']))

    def step(self, dt: float) -> None:
        """Advance all projectiles by dt s. Bolts fly straight and hit the first ship (then obstacle) their path
        crosses. Flak: proximity fuse against hostiles, else the time fuse. Missiles: proportional navigation plus
        a small pursuit bias, lateral acceleration limited to turnRate·speed, proximity fuse CONFIG missile.fuse."""
        world = self.world
        prev = self._prev
        hit_pt = self._hit
        for b in self.bolts:
            if not b.active:
                continue
            b.life -= dt
            if b.life <= 0:
                b.active = False
                continue
            prev.copy(b.pos)
            b.pos.add_scaled_vector(b.vel, dt)
            hit = False
            for s in world.ships:
                if not s.alive or s.team == b.team:
                    continue
                t = segment_sphere(prev, b.pos, s.position, s.radius)
                if t >= 0:
                    hit_pt.copy(prev).lerp(b.pos, t)
                    s.apply_damage(b.damage, b.owner, hit_pt)
                    world.events.emit('boltHit', {'bolt': b, 'ship': s, 'point': hit_pt.clone(), 'shieldHit': s.shield > 0})
                    hit = True
                    break
            if not hit:
                ob = _first_sphere_hit(prev, b.pos, world.obstacles)
                if ob is not None:
                    o, t = ob
                    hit_pt.copy(prev).lerp(b.pos, t)
                    world.events.emit('boltHitObstacle', {'bolt': b, 'obstacle': o, 'point': hit_pt.clone()})
                    hit = True
            if hit:
                b.active = False

        # Flak shells: proximity fuse against any hostile, else time fuse.
        for i in range(len(self.flak) - 1, -1, -1):
            f = self.flak[i]
            prev.copy(f.pos)
            f.pos.add_scaled_vector(f.vel, dt)
            f.life -= dt
            boom = f.life <= 0
            if not boom:
                for s in world.ships:
                    if not s.alive or s.team == f.team:
                        continue
                    if segment_sphere(prev, f.pos, s.position, s.radius + f.fuse) >= 0:
                        boom = True
                        break
            if boom:
                self._detonate_flak(f)
                del self.flak[i]

        m = CONFIG['missile']
        acc = self._acc
        dir_ = self._dir
        desired = self._desired
        for i in range(len(self.missiles) - 1, -1, -1):
            ms = self.missiles[i]
            ms.life -= dt
            tgt = ms.target if ms.target is not None and ms.target.alive else None
            # Proportional navigation with a lateral-acceleration limit (turnRate·speed).
            speed = min(m['speed'] + ms.owner.flight.p.max_speed, ms.vel.length() + m['accel'] * dt)
            if tgt is not None:
                pn_accel(acc, ms.pos, ms.vel, tgt.position, tgt.velocity, m['navGain'])
                # Small pursuit bias helps at launch when closing speed is still low.
                desired.copy(tgt.position).sub(ms.pos).normalize().multiply_scalar(m['pursuitBias'] * speed)
                acc.add(desired.sub(dir_.copy(ms.vel).normalize().multiply_scalar(dir_.dot(desired))))
                a_max = m['turnRate'] * speed
                if acc.length_sq() > a_max * a_max:
                    acc.set_length(a_max)
                ms.vel.add_scaled_vector(acc, dt)
            dir_.copy(ms.vel).normalize()
            ms.dir.copy(dir_)
            ms.vel.copy(dir_).multiply_scalar(speed)
            prev.copy(ms.pos)
            ms.pos.add_scaled_vector(ms.vel, dt)
            ms.trail += dt
            if ms.trail > 0.016:
                ms.trail = 0
                world.events.emit('missileTrail', {'position': ms.pos})

            detonate = ms.life <= 0
            victim = None
            for s in world.ships:
                if not s.alive or s.team == ms.team:
                    continue
                if segment_sphere(prev, ms.pos, s.position, s.radius + m['fuse']) >= 0:
                    detonate = True
                    victim = s
                    break
            if not detonate:
                for o in world.obstacles:
                    if segment_sphere(prev, ms.pos, o.position, o.radius) >= 0:
                        detonate = True
                        break
            if detonate:
                if victim is not None:
                    victim.apply_damage(m['damage'], ms.owner, ms.pos)
                world.events.emit('missileDetonated', {'position': ms.pos.clone(), 'victim': victim})
                del self.missiles[i]

    def clear(self) -> None:
        """Remove every projectile (new scenario)."""
        self._bolt_cursor = 0  # pool order affects collision order → reset for determinism
        for b in self.bolts:
            b.active = False
        self.missiles.clear()
        self.flak.clear()

    def incoming_for(self, ship: Ship) -> list[Missile]:
        """Return the missiles currently homing on ship (for warnings)."""
        return [m for m in self.missiles if m.target is ship]

    def active_bolts(self) -> list[Bolt]:
        """Return the bolts in flight."""
        return [b for b in self.bolts if b.active]


def _first_sphere_hit(p0: Vec3, p1: Vec3, obstacles: Sequence[Obstacle]) -> tuple[Obstacle, float] | None:
    """Return (obstacle, t) for the first obstacle in list order that segment p0→p1 touches, else None:
    segment_sphere inlined over the list (same operations; the segment's squared length is the same each time)."""
    x0, y0, z0 = p0.x, p0.y, p0.z
    dx = p1.x - x0
    dy = p1.y - y0
    dz = p1.z - z0
    a = dx * dx + dy * dy + dz * dz
    for o in obstacles:
        c = o.position
        r = o.radius
        fx = x0 - c.x
        fy = y0 - c.y
        fz = z0 - c.z
        cc = fx * fx + fy * fy + fz * fz - r * r
        if cc <= 0:
            return o, 0  # segment starts inside the sphere
        if a == 0:
            continue
        b = 2 * (fx * dx + fy * dy + fz * dz)
        disc = b * b - 4 * a * cc
        if disc < 0:
            continue
        t = (-b - math.sqrt(disc)) / (2 * a)
        if 0 <= t <= 1:
            return o, t
    return None
