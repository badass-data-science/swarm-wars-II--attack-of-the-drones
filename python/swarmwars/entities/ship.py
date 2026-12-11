"""A Ship: a body (flight model, health, weapons) plus a controller (port of src/entities/Ship.js).

The controller produces controls each tick. The player, raiders, wing drones and locusts are all Ships with
different controllers. Controllers implement ``update(ship, dt) -> Controls`` and may implement
``on_damaged``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from ..core.vec import Body, Quat, Vec3
from ..flight.flight_model import Controls, FlightModel
from ..flight.pilot import Pilot

if TYPE_CHECKING:
    from ..core.world import World

_next_id = 1
_v = Vec3()
_q = Quat()


def empty_controls() -> Controls:
    """Return controls with every input neutral (see AGENTS.md for the sign conventions)."""
    return Controls()


class Controller(Protocol):
    """Anything that flies a ship."""

    def update(self, ship: Ship, dt: float) -> Controls | None:
        """Return this tick's controls (None keeps the previous ones)."""
        ...


class Weapon(Protocol):
    """A ship-mounted weapon."""

    def step(self, ship: Ship, dt: float) -> None:
        """Advance one tick (cool down, recharge, maybe fire)."""
        ...


class Ship:
    """Any craft in the world: the player, raiders, wing drones and locusts.

    Health is a regenerating shield over a hull (the shield regenerates after shieldRegenDelay s without
    damage); a crewed ship has a Pilot.
    """

    def __init__(
        self,
        *,
        world: World,
        team: str,
        kind: str,
        stats: dict[str, Any],
        name: str | None = None,
        controller: Any = None,
        pilot: dict[str, Any] | None = None,
    ) -> None:
        """Create a ship in world from its stats (flight specs, health, weapons) and give it a new id.

        team: 'blue' or 'red'. kind: 'player', 'leader', 'raider', 'drone', 'locust' or 'target'. controller
        flies it (None: no controls); pilot: G-tolerance parameters of a crewed ship (None: uncrewed).
        """
        global _next_id
        self.id = _next_id
        _next_id += 1
        self.world = world
        self.team = team  # 'blue' (player, Swarm Lab leader, wing drones) | 'red' (raiders, locusts)
        self.kind = kind  # 'player' | 'leader' | 'raider' | 'drone' | 'locust' | 'target' (Flight School)
        self.name = name or f"{kind}-{self.id}"
        self.object = Body()
        self.flight = FlightModel(stats["flight"])
        # Aliases of the body's and flight model's vectors (never rebound; plain attributes for speed):
        self.position: Vec3 = self.object.position  # world position (m)
        self.quaternion: Quat = self.object.quaternion  # attitude (body to world)
        self.velocity: Vec3 = self.flight.velocity  # world velocity (m/s)
        self.radius: float = stats["radius"]
        self.max_shield: float = stats["shield"]
        self.shield: float = stats["shield"]
        self.max_hull: float = stats["hull"]
        self.hull: float = stats["hull"]
        self.shield_regen: float = stats["shieldRegen"]
        self.shield_regen_delay: float = stats["shieldRegenDelay"]
        self.since_damage = 99.0
        self.controller = controller
        self.controls = empty_controls()
        self.weapons: list[Any] = []
        self.alive = True
        self.last_attacker: Ship | None = None
        # Crewed ships carry a Pilot (G-tolerance). Uncrewed drones: None.
        self.pilot = Pilot(pilot) if pilot is not None else None
        # Set by the swarm code: a wing drone's Squad, its belief of the order and its task; a locust's Flock.
        self.squad: Any = None
        self.belief: Any = None
        self.task: Any = None
        self.flock: Any = None
        self.swarm_group: int | None = (
            None  # Swarm Lab diagnostic tag (locust group); never read by the simulation
        )

    def __repr__(self) -> str:
        """Return the ship's name, team and whether it is alive (for debugging)."""
        return f"Ship({self.name!r}, {self.team}, alive={self.alive})"

    def forward(self, out: Vec3) -> Vec3:
        """Write the nose direction (local −Z in world coordinates) into out and return it."""
        return out.set(0, 0, -1).apply_quaternion(self.object.quaternion)

    def up(self, out: Vec3) -> Vec3:
        """Write the canopy direction (local +Y in world coordinates) into out and return it."""
        return out.set(0, 1, 0).apply_quaternion(self.object.quaternion)

    def to_local(self, out: Vec3, world_point: Vec3) -> Vec3:
        """Write world_point in this ship's local frame into out and return it."""
        return (
            out.copy(world_point)
            .sub(self.object.position)
            .apply_quaternion(_q.copy(self.object.quaternion).invert())
        )

    def step(self, dt: float) -> None:
        """Advance the ship one simulation step.

        In order: controller → (G-LOC override) → flight model → pilot strain → weapons → shield.
        """
        if not self.alive:
            return
        if self.controller is not None:
            self.controls = self.controller.update(self, dt) or self.controls
        if self.pilot is not None and not self.pilot.conscious:
            # G-LOC: unconscious pilot, hands off the stick. Flight computer holds throttle.
            c = self.controls
            c.pitch = c.yaw = c.roll = 0
            c.fire_primary = c.fire_secondary = False
            c.boost = False
        self.flight.step(self.object, self.controls, dt)
        if self.pilot is not None and self.pilot.step(self.flight.force, self.flight.p.mass, dt) == "gloc":
            self.world.events.emit("pilotGLOC", {"ship": self})
        for w in self.weapons:
            w.step(self, dt)
        self.since_damage += dt
        if self.since_damage > self.shield_regen_delay and self.shield < self.max_shield:
            self.shield = min(self.max_shield, self.shield + self.shield_regen * dt)

    def apply_damage(self, amount: float, source: Ship | None, point: Vec3 | None) -> None:
        """Take damage: the shield absorbs first, the rest hits the hull.

        The ship is destroyed at hull ≤ 0. Emits shipDamaged.
        """
        # Hits on a ship already destroyed this tick (several bolts or a blast) are ignored.
        if not self.alive:
            return
        # Restart the shield's regeneration delay (shield_regen_delay s without damage).
        self.since_damage = 0
        self.last_attacker = source or None
        total = amount
        shield_hit = False
        # The shield soaks up damage first; only the remainder reaches the hull.
        if self.shield > 0:
            absorbed = min(self.shield, amount)
            self.shield -= absorbed
            amount -= absorbed
            shield_hit = True
        self.hull -= amount
        self.world.events.emit(
            "shipDamaged",
            {
                "ship": self,
                "amount": total,
                "hullDamage": amount,
                "shieldHit": shield_hit,
                "source": source,
                "point": point.clone() if point is not None else None,
            },
        )
        # Let the controller react (an AI pilot may start evading) before a possible destruction.
        on_damaged = getattr(self.controller, "on_damaged", None)
        if on_damaged is not None:
            on_damaged(self, source)
        if self.hull <= 0:
            self.destroy(source)

    def destroy(self, source: Ship | None) -> None:
        """Mark the ship dead (once) and emit shipDestroyed with the source credited for the kill."""
        if not self.alive:
            return
        self.alive = False
        self.hull = 0
        self.world.events.emit("shipDestroyed", {"ship": self, "source": source})

    def distance_to(self, other: Ship) -> float:
        """Return the distance to another ship (m)."""
        return _v.copy(other.position).sub(self.position).length()
