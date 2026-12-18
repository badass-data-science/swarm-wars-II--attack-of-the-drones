"""Player target selection and missile lock-on (port of src/entities/Targeting.js)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..ai.steering import angle_to
from ..core import npmath

if TYPE_CHECKING:
    from ..core.world import World
    from .ship import Ship


class Targeting:
    """The player's target and missile lock.

    Lock progress builds while the target stays within lockCone of the nose and inside lockRange (full after
    lockTime s) and drains 1.5× faster when it leaves.
    """

    def __init__(self, cfg: dict[str, Any]) -> None:
        """Create targeting from the missile config (lock time, cone, range); no target."""
        self.cfg = cfg
        self.target: Ship | None = None
        self.lock = 0.0  # 0..1 progress
        self.locked = False

    def candidates(self, world: World, ship: Ship) -> list[Ship]:
        """Return hostiles sorted by distance (the order cycle() steps through)."""
        return sorted(world.hostiles_of(ship.team), key=lambda s: s.distance_to(ship))

    def nearest_to_crosshair(self, world: World, ship: Ship) -> None:
        """Target the hostile closest to the nose.

        Closeness is the angle off the nose, with a small distance tie-break: 20 km counts as 1 rad.
        """
        best = None
        best_score = npmath.INF
        for s in world.hostiles_of(ship.team):
            score = angle_to(ship, s.position) + ship.distance_to(s) / 20000
            if score < best_score:
                best_score = score
                best = s
        self.set_target(best)

    def cycle(self, world: World, ship: Ship) -> None:
        """Target the next hostile by distance, wrapping around."""
        lst = self.candidates(world, ship)
        if not lst:
            self.set_target(None)
            return
        i = lst.index(self.target) if self.target in lst else -1
        self.set_target(lst[(i + 1) % len(lst)])

    def set_target(self, t: Ship | None) -> None:
        """Change target; a new target restarts the lock."""
        if t is not self.target:
            self.target = t
            self.lock = 0.0
            self.locked = False

    def step(self, world: World, ship: Ship, dt: float) -> Ship | None:
        """Update the lock progress; return the target once locked, else None.

        Re-targets if the target died.
        """
        if self.target is not None and not self.target.alive:
            self.set_target(None)
            # Auto-select the next hostile closest to the nose.
            if world.hostiles_of(ship.team):
                self.nearest_to_crosshair(world, ship)
        t = self.target
        was_locked = self.locked
        if t is not None:
            in_cone = (
                angle_to(ship, t.position) < self.cfg["lockCone"]
                and ship.distance_to(t) < self.cfg["lockRange"]
            )
            if in_cone:
                self.lock = min(1, self.lock + dt / self.cfg["lockTime"])
            else:
                self.lock = max(0, self.lock - dt * 1.5)
        else:
            self.lock = 0.0
        self.locked = self.lock >= 1
        if self.locked and not was_locked:
            world.events.emit("missileLocked", {"ship": ship, "target": t})
        return t if self.locked else None
