"""Ship construction shared by the game and the headless Swarm Lab (port of src/game/factory.js).
create_drone and create_locust follow with the swarm modules."""

from __future__ import annotations

import dataclasses
from typing import Any

from ..ai.fighter_ai import FighterAI
from ..combat.weapons import LaserCannons
from ..config import CONFIG
from ..core.vec import Vec3
from ..core.world import World
from ..entities.ship import Ship

_v = Vec3()
_z = Vec3(0, 0, -1)


def create_raider(world: World, *, position: Vec3, look_at: Vec3, skill: float, wave: int = 1, index: int = 0,
                  d: dict[str, Any] | None = None, name: str | None = None) -> Ship:
    """Return an enemy raider at position facing look_at, flown by a FighterAI on stream raider:<wave>:<index>,
    with the difficulty multipliers d (default: normal)."""
    if d is None:
        d = CONFIG['difficulty']['normal']
    enemy = CONFIG['enemy']
    ai = FighterAI(world=world, skill=skill, rng_key=f'raider:{wave}:{index}')
    flight = dataclasses.replace(enemy['flight'], max_speed=enemy['flight'].max_speed * d['enemySpeed'])
    stats = {**enemy, 'flight': flight}
    ship = Ship(world=world, team='red', kind='raider', name=name or f'Raider {index + 1}', stats=stats, controller=ai,
                pilot=CONFIG['pilot'])
    ship.object.position.copy(position)
    _v.copy(look_at).sub(position).normalize()
    ship.object.quaternion.set_from_unit_vectors(_z, _v)
    ship.velocity.copy(_v).multiply_scalar(90)
    lasers = LaserCannons({**enemy['lasers'], 'cooldown': enemy['lasers']['cooldown'] / d['enemyFireRate']})
    lasers.damage_scale = (1 + 0.08 * (wave - 1)) * d['enemyDamage']
    ship.weapons.append(lasers)
    return ship
