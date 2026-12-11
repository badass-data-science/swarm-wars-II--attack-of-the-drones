"""Ship construction shared by the game and the headless Swarm Lab (port of src/game/factory.js)."""

from __future__ import annotations

import dataclasses
from typing import Any

from ..ai.fighter_ai import FighterAI
from ..combat.weapons import FlakGun, LaserCannons
from ..config import CONFIG
from ..core.vec import Vec3
from ..core.world import World
from ..entities.ship import Ship
from ..swarm.drone_controller import DroneController
from ..swarm.flock import Flock, LocustController

_v = Vec3()
_z = Vec3(0, 0, -1)


def create_raider(
    world: World,
    *,
    position: Vec3,
    look_at: Vec3,
    skill: float,
    wave: int = 1,
    index: int = 0,
    d: dict[str, Any] | None = None,
    name: str | None = None,
) -> Ship:
    """Return an enemy raider at position facing look_at, flown by a FighterAI.

    Its random stream is raider:<wave>:<index>; d holds the difficulty multipliers (default: normal).
    """
    if d is None:
        d = CONFIG["difficulty"]["normal"]
    enemy = CONFIG["enemy"]
    ai = FighterAI(world=world, skill=skill, rng_key=f"raider:{wave}:{index}")
    flight = dataclasses.replace(enemy["flight"], max_speed=enemy["flight"].max_speed * d["enemySpeed"])
    stats = {**enemy, "flight": flight}
    ship = Ship(
        world=world,
        team="red",
        kind="raider",
        name=name or f"Raider {index + 1}",
        stats=stats,
        controller=ai,
        pilot=CONFIG["pilot"],
    )
    ship.object.position.copy(position)
    _v.copy(look_at).sub(position).normalize()
    ship.object.quaternion.set_from_unit_vectors(_z, _v)
    ship.velocity.copy(_v).multiply_scalar(90)
    lasers = LaserCannons({**enemy["lasers"], "cooldown": enemy["lasers"]["cooldown"] / d["enemyFireRate"]})
    lasers.damage_scale = (1 + 0.08 * (wave - 1)) * d["enemyDamage"]
    ship.weapons.append(lasers)
    return ship


def create_drone(world: World, *, name: str, flak: bool | None = None) -> Ship:
    """Return an uncrewed wing drone on stream drone:<name>.

    The caller adds it to a Squad and positions it.
    """
    if flak is None:
        flak = CONFIG["drone"]["flak"]["enabled"]
    d = Ship(
        world=world,
        team="blue",
        kind="drone",
        name=name,
        stats=CONFIG["drone"],
        controller=DroneController(world=world, rng_key=f"drone:{name}"),
    )
    d.weapons.append(LaserCannons(CONFIG["drone"]["lasers"]))
    if flak:
        d.weapons.append(FlakGun(CONFIG["drone"]["flak"]))
    return d


def create_locust(world: World, flock: Flock, *, position: Vec3, look_at: Vec3, index: int = 0) -> Ship:
    """Return an enemy locust micro-drone at position facing look_at, added to flock."""
    ship = Ship(
        world=world,
        team="red",
        kind="locust",
        name=f"Locust {index + 1}",
        stats=CONFIG["locust"],
        controller=LocustController(world, flock),
    )
    ship.object.position.copy(position)
    _v.copy(look_at).sub(position).normalize()
    ship.object.quaternion.set_from_unit_vectors(_z, _v)
    ship.velocity.copy(_v).multiply_scalar(100)
    flock.add(ship)
    return ship
