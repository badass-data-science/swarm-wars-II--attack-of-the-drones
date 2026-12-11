"""Ship-mounted weapons (port of src/combat/Weapons.js).

Weapons read ship.controls and spawn projectiles via the world. Configuration dicts keep the CONFIG camelCase
keys.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..core.vec import Vec3
from .ballistics import lead_point

if TYPE_CHECKING:
    from ..entities.ship import Ship

# Scratch vectors reused on every call, as the JavaScript's module-level temporaries (no allocation per shot).
# Never hold on to one across calls: spawn_* copies what it keeps.
_hp = Vec3()
_conv = Vec3()
_dir = Vec3()
_vel = Vec3()
_lp = Vec3()
_la = Vec3()
_lb = Vec3()


class LaserCannons:
    """Alternating laser hardpoints converging `convergence` m ahead.

    Each shot costs energy; energy regenerates (at 35% of the rate while the trigger is held) and the guns
    fire only when cooled down and charged.
    """

    def __init__(self, cfg: dict[str, Any]) -> None:
        """Arm the cannons from a laser config (hardpoints, energyMax, …), at full energy."""
        self.cfg = cfg
        self.hardpoints = [Vec3(x, y, z) for x, y, z in cfg["hardpoints"]]
        self.energy: float = cfg["energyMax"]
        self.cooldown = 0.0
        self.next = 0
        self.damage_scale = 1.0

    def step(self, ship: Ship, dt: float) -> None:
        """Cool down, recharge, and fire when the trigger is held and the gun is ready."""
        c = self.cfg
        self.cooldown -= dt
        # Recharge: full rate with the trigger released, 35% while firing, so sustained fire runs the energy
        # down.
        if not ship.controls.fire_primary:
            self.energy = min(c["energyMax"], self.energy + c["energyRegen"] * dt)
        else:
            self.energy = min(c["energyMax"], self.energy + c["energyRegen"] * 0.35 * dt)
        if ship.controls.fire_primary and self.cooldown <= 0 and self.energy >= c["energyCost"]:
            self.fire(ship)

    def fire(self, ship: Ship) -> None:
        """Fire the next hardpoint toward the convergence point, inheriting the ship's velocity."""
        c = self.cfg
        # Alternate hardpoints round-robin (left, right, …).
        hp = self.hardpoints[self.next]
        self.next = (self.next + 1) % len(self.hardpoints)
        # World positions of the hardpoint and of the convergence point `convergence` m ahead on the nose
        # (local −Z).
        _hp.copy(hp).apply_quaternion(ship.quaternion).add(ship.position)
        _conv.set(0, 0, -c["convergence"]).apply_quaternion(ship.quaternion).add(ship.position)
        _dir.copy(_conv).sub(_hp).normalize()
        # The bolt inherits the ship's velocity plus its muzzle speed along the aim direction.
        _vel.copy(ship.velocity).add_scaled_vector(_dir, c["speed"])
        ship.world.projectiles.spawn_bolt(
            position=_hp,
            velocity=_vel,
            owner=ship,
            team=ship.team,
            damage=c["damage"] * self.damage_scale,
            life=c["life"],
            color=c["color"],
        )
        self.energy -= c["energyCost"]
        self.cooldown = c["cooldown"]
        ship.world.events.emit("laserFired", {"ship": ship, "position": _hp.clone()})


class MissileRack:
    """Homing missile rack. Firing requires a locked target supplied by the controller (``lock_target``)."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        """Load the rack from a missile config (count, cooldown, …); no target locked."""
        self.cfg = cfg
        self.count: int = cfg["count"]
        self.cooldown = 0.0
        self.lock_target: Ship | None = None  # set by targeting logic when lock is complete

    def rearm(self) -> None:
        """Refill the rack."""
        self.count = self.cfg["count"]

    def step(self, ship: Ship, dt: float) -> None:
        """Fire a missile at the locked target when the secondary trigger is held."""
        self.cooldown -= dt
        if ship.controls.fire_secondary and self.cooldown <= 0:
            events = ship.world.events
            # Out of missiles or no lock: report it (for the HUD and voice) and wait a moment before trying
            # again.
            if self.count <= 0:
                events.emit("missileEmpty", {"ship": ship})
                self.cooldown = 0.4
                return
            if self.lock_target is None or not self.lock_target.alive:
                events.emit("missileNoLock", {"ship": ship})
                self.cooldown = 0.3
                return
            self.count -= 1
            self.cooldown = self.cfg["cooldown"]
            # Launch point 2 m below and 2 m ahead of the ship's centre (body frame: +Y up, −Z forward).
            _hp.set(0, -2, -2).apply_quaternion(ship.quaternion).add(ship.position)
            ship.world.projectiles.spawn_missile(
                position=_hp, owner=ship, team=ship.team, target=self.lock_target
            )
            events.emit("missileFired", {"ship": ship, "target": self.lock_target})


class FlakGun:
    """Turreted proximity-fused flak (point defense).

    Fires at the controller's target when ship.controls.fire_secondary is set: the shell leads the target
    (intercept solution) within a ±coneRad turret cone and detonates within `fuse` metres of any hostile, or
    at the predicted intercept time.
    """

    def __init__(self, cfg: dict[str, Any]) -> None:
        """Mount the gun from a flak config (range, rate, …), ready to fire."""
        self.cfg = cfg
        self.cooldown = 0.0

    def step(self, ship: Ship, dt: float) -> None:
        """Cool down, then fire one shell if the target has a firing solution inside range and cone."""
        c = self.cfg
        self.cooldown -= dt
        # The flak gun has no targeting of its own: it fires at the controller's current target.
        t = getattr(ship.controller, "target", None) if ship.controller is not None else None
        if not ship.controls.fire_secondary or self.cooldown > 0 or t is None or not t.alive:
            return
        # Intercept point of a shell launched at c["speed"] relative to the ship; None means it can never
        # catch the target.
        if (
            lead_point(_lp, ship.position, ship.velocity, t.position, t.velocity, c["speed"], _la, _lb)
            is None
        ):
            return
        direction = _la.copy(_lp).sub(ship.position)
        dist = direction.length()
        if dist > c["range"]:
            return
        direction.divide_scalar(dist)
        # The turret traverses only ±coneRad around the nose.
        if ship.forward(_lb).angle_to(direction) > c["coneRad"]:
            return
        vel = _lb.copy(ship.velocity).add_scaled_vector(direction, c["speed"])
        # Time fuse: the predicted flight time to the intercept plus 0.15 s; the proximity fuse usually fires
        # first.
        time_fuse = dist / c["speed"] + 0.15
        ship.world.projectiles.spawn_flak(
            position=ship.position,
            velocity=vel,
            owner=ship,
            team=ship.team,
            life=time_fuse,
            fuse=c["fuse"],
            blast=c["blast"],
            damage=c["damage"],
        )
        self.cooldown = c["cooldown"]
        ship.world.events.emit("flakFired", {"ship": ship})
