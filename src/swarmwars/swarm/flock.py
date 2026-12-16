"""Enemy "Locust" swarm of uncrewed kamikaze micro-drones (port of src/swarm/Flock.js).

Reynolds boids (separation, alignment, cohesion) plus pursuit-with-lead, PN terminal guidance and obstacle
avoidance.

Desired velocity for each agent i::

    v_des = w_p·pursuit + w_s·Σ sep + w_a·(v̄_nbr − v_i) + w_c·(x̄_nbr − x_i)

Steering then flies toward x_i + v_des·τ with throttle |v_des|/v_max, using the same rigid-body flight
model and rate controller as every other ship.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..ai.steering import avoid_obstacles, steer_toward
from ..combat.guidance import pn_accel
from ..core import npmath
from ..core.mathutil import clamp
from ..core.vec import Vec3
from ..flight.flight_model import Controls

if TYPE_CHECKING:
    from ..core.world import World
    from ..entities.ship import Ship

_a = Vec3()
_des = Vec3()
_sep = Vec3()
_ali = Vec3()
_coh = Vec3()
_d = Vec3()
_pt = Vec3()
_avoid = Vec3()


class Flock:
    """A locust swarm: its members and the boids / guidance parameters (keys as in the JavaScript)."""

    def __init__(self, world: World, params: dict[str, Any] | None = None) -> None:
        """Create an empty swarm in world; params override the boids and guidance defaults."""
        self.world = world
        self.members: list[Ship] = []
        self.p: dict[str, Any] = {
            "neighborRadius": 90,
            "sepRadius": 22,
            "wPursuit": 1.0,
            "wSep": 1.6,
            "wAli": 0.5,
            "wCoh": 0.35,
            "blastDamage": 18,
            "blastRadius": 8,
            "terminalRange": 450,
            "navGain": 4,
            **(params or {}),
        }

    def add(self, ship: Ship) -> None:
        """Add a member."""
        self.members.append(ship)
        ship.flock = self

    @property
    def alive(self) -> list[Ship]:
        """Return the living members."""
        return [m for m in self.members if m.alive]


class LocustController:
    """Kamikaze brain of a locust.

    Pick a target (crewed ships preferred), pursue with lead, switch to PN inside terminalRange, flock with
    the neighbours, detonate on contact.
    """

    def __init__(self, world: World, flock: Flock) -> None:
        """Create the brain of one locust of flock, swarming with no target yet."""
        self.world = world
        self.flock = flock
        self.c = Controls()
        self.target: Ship | None = None
        self.retarget = 0.0
        self.state = "swarm"
        self.via: Callable[[], Vec3] | None = None  # optional mid-course waypoint (a feint, FINDINGS §31)
        self.prey_drones = (
            False  # attack the screen (FINDINGS §33): target the nearest drone instead of the pilot
        )

    def _pick_target(self, ship: Ship) -> Ship | None:
        """Return the nearest hostile, drones counted 1.6× farther (or drones only with prey_drones)."""
        best = None
        bd = npmath.INF
        drones = self.prey_drones and any(
            s.alive and s.team != ship.team and s.kind == "drone" for s in self.world.ships
        )
        for s in self.world.ships:
            if not s.alive or s.team == ship.team:
                continue
            if drones and s.kind != "drone":
                continue  # drones only, while any are left
            # Prefer crewed ships (the "high-value" target): distance penalty for drones.
            d = s.position.distance_to(ship.position) * (1.6 if s.kind == "drone" else 1)
            if d < bd:
                bd = d
                best = s
        return best

    def update(self, ship: Ship, dt: float) -> Controls:
        """Return this tick's controls (and detonate on proximity)."""
        c = self.c
        p = self.flock.p
        self.retarget -= dt
        if self.target is None or not self.target.alive or self.retarget <= 0:
            self.target = self._pick_target(ship)
            # Re-evaluate the target every 1.5 s, so a locust switches to a closer or higher-value ship.
            self.retarget = 1.5
        t = self.target
        v_max = ship.flight.p.max_speed
        # _des accumulates the desired velocity (m/s): pursuit, then separation, alignment and cohesion.
        _des.set(0, 0, 0)

        if t is not None:
            # Kamikaze: detonate on proximity.
            dist = ship.position.distance_to(t.position)
            if dist < ship.radius + t.radius + p["blastRadius"]:
                t.apply_damage(p["blastDamage"], ship, ship.position)
                ship.destroy(None)
                self.world.events.emit("locustDetonated", {"ship": ship, "target": t})
                return c
            via = self.via() if self.via is not None else None
            if via is not None and ship.position.distance_to(via) < 250:
                self.via = None  # waypoint reached: resume the attack
            if via is not None and self.via is not None:
                # Feint: fly to the waypoint first.
                _pt.copy(via).sub(ship.position).normalize().multiply_scalar(v_max * p["wPursuit"])
            elif dist > p["terminalRange"]:
                # Mid-course: lead pursuit (time-to-go ≈ dist / own top speed).
                tgo = min(3, dist / max(60, v_max))
                _pt.copy(t.position).add_scaled_vector(t.velocity, tgo).sub(
                    ship.position
                ).normalize().multiply_scalar(v_max * p["wPursuit"])
            else:
                # Terminal: proportional navigation toward a collision course.
                self.state = "terminal"
                pn_accel(_a, ship.position, ship.velocity, t.position, t.velocity, p["navGain"])
                _pt.copy(t.position).sub(ship.position).normalize().multiply_scalar(v_max).add_scaled_vector(
                    _a, 0.8
                )
            _des.add(_pt)

        # Boids terms over neighbours.
        _sep.set(0, 0, 0)
        _ali.set(0, 0, 0)
        _coh.set(0, 0, 0)
        n = 0
        for o in self.flock.members:
            if o is ship or not o.alive:
                continue
            _d.copy(ship.position).sub(o.position)
            d = _d.length()
            if d > p["neighborRadius"] or d < 1e-3:
                continue
            n += 1
            # Separation: push away from neighbours inside sepRadius, rising linearly from 0 at the edge to
            # v_max at contact (_d / d is the unit vector away).
            if d < p["sepRadius"]:
                _sep.add_scaled_vector(_d, ((p["sepRadius"] - d) / p["sepRadius"]) * (v_max / d))
            _ali.add(o.velocity)
            _coh.add(o.position)
        _des.add_scaled_vector(_sep, p["wSep"])
        if n:
            # Alignment: match the neighbours' mean velocity. Cohesion: steer toward their centroid.
            _ali.divide_scalar(n).sub(ship.velocity).multiply_scalar(p["wAli"])
            _coh.divide_scalar(n).sub(ship.position).multiply_scalar(p["wCoh"])
            _des.add(_ali).add(_coh)

        # Steer toward the point the desired velocity would reach in 1 s; throttle follows the desired speed
        # (40% to full).
        _pt.copy(ship.position).add_scaled_vector(_des, 1.0)
        steer_toward(ship, _pt, c, 3)
        c.throttle = clamp(_des.length() / v_max, 0.4, 1)
        c.boost = t is not None and (ship.position.distance_to(t.position) > 700 or self.state == "terminal")
        c.fire_primary = False
        if avoid_obstacles(ship, self.world.obstacles, ship.flight.speed * 1.2 + 30, _avoid) is not None:
            steer_toward(ship, _avoid, c, 3)
        return c
