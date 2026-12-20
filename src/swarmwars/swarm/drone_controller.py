"""Brain of an uncrewed wing drone (port of src/swarm/DroneController.js).

Combat behaviour is inherited from FighterAI; formation keeping is a PD-style position/speed controller on the
assigned slot, plus boids-like separation from neighbours. Every drone's controls then pass through the safety
layer around the leader.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..ai.fighter_ai import FighterAI
from ..ai.steering import avoid_obstacles, steer_toward
from ..core import npmath
from ..core.mathutil import clamp
from ..core.vec import Quat, Vec3
from ..flight.flight_model import Controls

if TYPE_CHECKING:
    from ..core.world import World
    from ..entities.ship import Ship

_slot = Vec3()
_aim = Vec3()
_fwd = Vec3()
_sep = Vec3()
_d = Vec3()
_up = Vec3()
_qi = Quat()
_avoid = Vec3()
_r = Vec3()
_v = Vec3()
_m = Vec3()
_f = Vec3()
_t = Vec3()


class DroneController(FighterAI):
    """Brain of a wing drone: station-keeping, combat and the safety layer.

    Formation or screen station-keeping when unassigned, FighterAI combat on the squad's assigned target, and
    the safety layer around the crewed leader.
    """

    def __init__(self, *, world: World, skill: float = 0.8, rng_key: str | None = None) -> None:
        """Create a drone brain in formation mode; arguments as for FighterAI."""
        super().__init__(world=world, skill=skill, rng_key=rng_key)
        self.mode = "formation"
        self.safety_active = False  # safety layer overriding the mission this tick
        self.safety_overrides = 0  # rising edges
        self.hold_fires = 0  # ticks a shot was withheld because the leader was near the line of fire

    def select_target(self, ship: Ship) -> Ship | None:
        """Return the squad's assignment for this drone (FighterAI's nearest hostile without a squad)."""
        return ship.squad.target_for(ship) if ship.squad is not None else super().select_target(ship)

    def on_damaged(self, ship: Ship, source: Ship | None = None) -> None:
        """Evade on being hit, but only while dogfighting.

        Not while holding a formation slot or screening.
        """
        if self.mode == "combat":
            super().on_damaged(ship, source)

    def update(self, ship: Ship, dt: float) -> Controls:
        """Return this tick's controls: the mission (formation or combat), then the safety layer."""
        c = self._mission(ship, dt)
        return self._safety(ship, c) if ship.squad is not None else c

    def _safety(self, ship: Ship, c: Controls) -> Controls:
        """Safety layer around the crewed leader, applied after the mission controller in every mode.

        With r, v the drone's position and velocity relative to the leader and R the keep-out radius:

        * barrier: h = |r|² − R²; the drone must satisfy ḣ + αh = 2 r·v + α(|r|² − R²) ≥ 0 (a control barrier
          function; the condition is linear in v)
        * look-ahead: straight-line closest approach t* = −r·v/|v|² (clamped to the horizon); predicted miss
          m = r + v t*; threat if |m| < R while closing

        On a threat the drone dodges along m̂ (sideways is the cheapest escape for a 20 g airframe; braking
        head-on needs v²/2a), blended with r̂ inside the bubble. It also withholds fire when the leader is
        close to the line of fire.
        """
        sq = ship.squad
        s_ = sq.safety
        lead = sq.leader
        if not s_ or not s_["enabled"] or lead is None or not lead.alive:
            self.safety_active = False
            return c
        _r.copy(ship.position).sub(lead.position)
        _v.copy(ship.velocity).sub(lead.velocity)
        radius = s_["radius"]
        rr = _r.length_sq()
        rv = _r.dot(_v)
        vv = _v.length_sq()
        h = rr - radius * radius
        # Control-barrier condition ḣ + αh with ḣ = 2 r·v; it is negative when the drone closes on the bubble
        # faster than α allows.
        barrier = 2 * rv + s_["alpha"] * h
        # Time of closest approach on the current relative velocity, limited to the look-ahead horizon (0 if
        # not moving relative to the leader).
        t_star = clamp(-rv / vv, 0, s_["horizon"]) if vv > 1e-6 else 0
        _m.copy(_r).add_scaled_vector(_v, t_star)
        threat = barrier < 0 or (rv < 0 and _m.length() < radius)
        if threat:
            if _m.length_sq() < 1:  # dead head-on: dodge toward the drone's own "up", made perpendicular to v
                _m.set(0, 1, 0).apply_quaternion(ship.quaternion)
                if vv > 1e-6:
                    _m.add_scaled_vector(_v, -_m.dot(_v) / vv)
            _m.normalize()
            # Already inside the bubble: also push straight outward.
            if h < 0:
                _m.add(_t.copy(_r).normalize()).normalize()
            # Steer toward a point 200 m along the escape direction, at full throttle, afterburner off.
            steer_toward(ship, _t.copy(ship.position).add_scaled_vector(_m, 200), c, 3)
            c.throttle = 1
            c.boost = False
            # Count rising edges only: one override per threat episode.
            if not self.safety_active:
                self.safety_overrides += 1
                self.world.events.emit("wingSafety", {"ship": ship, "distance": npmath.sqrt(rr)})
        self.safety_active = threat
        if s_["holdFire"]:

            def clear(direction: Vec3, max_along: float, width: float) -> bool:
                """Return True unless the leader is ahead along direction within max_along and width."""
                _t.copy(lead.position).sub(ship.position)
                along = _t.dot(direction)
                return not (
                    0 < along < max_along and _t.add_scaled_vector(direction, -along).length() < width
                )

            if c.fire_primary and not clear(ship.forward(_f), 1000, s_["laserClear"]):
                c.fire_primary = False
                self.hold_fires += 1
            if c.fire_secondary and self.target is not None and self.target.alive:
                _f.copy(self.target.position).sub(ship.position)
                d_t = _f.length()
                if d_t > 1e-3 and not clear(_f.divide_scalar(d_t), d_t + 20, s_["flakClear"]):
                    c.fire_secondary = False
                    self.hold_fires += 1
        return c

    def _mission(self, ship: Ship, dt: float) -> Controls:
        """Fight the assigned target when the squad gives one, else fly the formation or screen slot."""
        sq = ship.squad
        assigned = sq.target_for(ship) if sq is not None else None
        if assigned is not None:
            if self.mode != "combat":
                self.mode = "combat"
                self.set_state("attack")
            if self.target is not assigned:
                self.target = assigned
                self.retarget = 0.5
            c = super().update(ship, dt)
            # Point defense: request flak against small fast targets in reach.
            c.fire_secondary = (
                assigned.kind == "locust" and ship.position.distance_to_squared(assigned.position) < 650 * 650
            )
            # Recalled drones and drones still re-tasking (order-switch dead time) hold fire.
            if sq.order_of(ship) == "recall" or sq.is_retasking(ship):
                c.fire_primary = c.fire_secondary = False
            return c
        self.mode = "formation"
        self.target = None
        return self._formation(ship, dt)

    def _formation(self, ship: Ship, dt: float) -> Controls:
        """Keep station on the drone's slot.

        PD control on position, boids-style separation from the other drones.
        """
        c = self.controls
        sq = ship.squad
        leader = sq.leader
        c.fire_primary = False
        c.fire_secondary = False
        c.boost = False
        sq.slot_for(ship, _slot)
        # Lead the slot by the leader's velocity (feed-forward).
        _slot.add_scaled_vector(leader.velocity, 0.35)

        # Separation from neighbouring drones (boids rule 1): synchronous and vectorized from the squad's
        # start-of-tick snapshot, or sequential (the drones earlier in the ship list have already moved).
        if sq.separation_snapshot:
            _sep.set(*sq.separation_terms(ship, 28))
        else:
            _sep.set(0, 0, 0)
            for o in sq.drones:
                if o is ship or not o.alive:
                    continue
                _d.copy(ship.position).sub(o.position)
                dist = _d.length()
                if 1e-3 < dist < 28:
                    _sep.add_scaled_vector(_d, (28 - dist) / dist)
        # Keep a smaller bubble (22 m) around the leader, pushed twice as hard.
        _d.copy(ship.position).sub(leader.position)
        dl = _d.length()
        if 1e-3 < dl < 22:
            _sep.add_scaled_vector(_d, (22 - dl) * 2 / dl)
        _slot.add_scaled_vector(_sep, 3)

        err = _d.copy(_slot).sub(ship.position)  # aliases _d, as in the JavaScript
        dist = err.length()
        sq.facing_for(ship, _fwd)
        screening = sq.order_of(ship) == "screen"
        leader_speed = max(0, leader.velocity.dot(_fwd))
        v_max = ship.flight.p.max_speed

        if dist > 160:
            # Rejoin: fly straight to the slot.
            steer_toward(ship, _slot, c)
            c.throttle = 1
            c.boost = dist > 500
        else:
            # Station-keeping: point along the leader's heading, offset toward the slot.
            _aim.copy(_slot).add_scaled_vector(_fwd, 220)
            ang = steer_toward(ship, _aim, c, 2.6)
            # PD speed control along the leader's forward axis.
            along = err.dot(_fwd)
            closing = _d.copy(ship.velocity).sub(leader.velocity).dot(_fwd)
            # Commanded speed: the leader's, plus 0.9·(slot error ahead) − 0.4·(closing speed). P on position,
            # D on relative velocity, both along the leader's heading.
            v_cmd = leader_speed + 0.9 * along - 0.4 * closing
            c.throttle = clamp(v_cmd / v_max, 0, 1)
            # Match the leader's roll when settled (tidy formations).
            if ang < 0.25 and not screening:
                _up.set(0, 1, 0).apply_quaternion(leader.quaternion).apply_quaternion(
                    _qi.copy(ship.quaternion).invert()
                )
                c.roll = clamp(npmath.atan2(_up.x, _up.y) * 1.5, -1, 1)

        look = ship.flight.speed * 1.5 + 40
        if avoid_obstacles(ship, self.world.obstacles, look, _avoid) is not None:
            steer_toward(ship, _avoid, c, 3)
        return c
