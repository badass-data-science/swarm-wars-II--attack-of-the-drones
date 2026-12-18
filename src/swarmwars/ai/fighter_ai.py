"""Dogfighting brain for AI-controlled fighters (port of src/ai/FighterAI.js).

Reused by the swarm drones: target selection is overridable (``select_target``) and everything else uses the
shared steering helpers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..combat.ballistics import lead_point
from ..core import npmath
from ..core.vec import Vec3
from ..flight.flight_model import Controls
from .steering import avoid_obstacles, steer_toward

if TYPE_CHECKING:
    from ..core.world import World
    from ..entities.ship import Ship

_aim = Vec3()
_a = Vec3()
_b = Vec3()
_avoid = Vec3()
_fwd = Vec3()


def limit_g(ship: Ship, c: Controls) -> None:
    """G-aware stick limiting for AI pilots of crewed ships.

    Centripetal acceleration a ≈ ω·v, so the commanded pitch rate is capped at ω_max = a_budget / v. The
    budget sits below the pilot's tolerance and shrinks as strain accumulates; negative G gets its own,
    smaller budget. Hard turns also pull the throttle back toward corner speed (tighter turn radius r = v²/a
    at the same G).
    """
    pl = ship.pilot
    assert pl is not None
    f = ship.flight.p
    v = max(25, ship.flight.speed)
    g0 = 9.81
    pos_budget = max(1.5, pl.p["tolerance"] - 0.6 - pl.strain * 4) * g0
    neg_budget = max(0.8, pl.p["negTolerance"] - 0.5 - pl.redout * 2) * g0
    k_up = min(1, pos_budget / v / f.pitch_rate)
    k_down = min(1, neg_budget / v / f.pitch_rate)
    c.pitch = min(c.pitch, k_up) if c.pitch > 0 else max(c.pitch, -k_down)
    # Lateral (yaw) G is weighted 0.6 in the strain model.
    k_yaw = min(1, pos_budget / 0.6 / v / f.yaw_rate)
    c.yaw = max(-k_yaw, min(k_yaw, c.yaw))
    if k_up < 0.6 and abs(c.roll) > 0.3:
        c.throttle = min(c.throttle, 0.6)


class Jink:
    """Evasive stick inputs and the time until the next change."""

    __slots__ = ("pitch", "roll", "timer")

    def __init__(self) -> None:
        """Start level: no stick input, a new jink due at once."""
        self.pitch = 0.0
        self.roll = 0.0
        self.timer = 0.0


class FighterAI:
    """Dogfight state machine of an AI pilot: attack, breakoff and evade.

    skill 0..1 sets aim error, fire discipline and evasion. rng_key names this pilot's random stream
    (world.stream); without one the world's rng is shared.
    """

    def __init__(self, *, world: World, skill: float = 0.5, rng_key: str | None = None) -> None:
        """Create a pilot in the attack state.

        world: the world it flies in. skill 0..1: higher means smaller aim error, tighter fire discipline and
        sharper evasion. rng_key: name of this pilot's own random stream (world.stream); None shares
        world.rng.
        """
        self.world = world
        self.rng = world.stream(rng_key) if rng_key else world.rng
        self.skill = skill
        self.controls = Controls()
        self.state = "attack"
        self.state_time = 0.0
        self.target: Ship | None = None
        self.retarget = 0.0
        self.break_point = Vec3()
        self.aim_error = Vec3()
        self.aim_error_timer = 0.0
        self.jink = Jink()

    def select_target(self, ship: Ship) -> Ship | None:
        """Return the target to engage. Default: nearest living hostile (override for drones and squads)."""
        best = None
        best_d = npmath.INF
        for s in self.world.ships:
            if not s.alive or s.team == ship.team:
                continue
            d = s.position.distance_to_squared(ship.position)
            if d < best_d:
                best_d = d
                best = s
        return best

    def set_state(self, s: str) -> None:
        """Enter state s and restart its clock."""
        self.state = s
        self.state_time = 0

    def on_damaged(self, ship: Ship, source: Ship | None = None) -> None:
        """When hit, sometimes start evading (more often for lower skill)."""
        if self.state != "evade" and self.rng.next() < 0.35 + 0.3 * (1 - self.skill):
            self.set_state("evade")

    def update(self, ship: Ship, dt: float) -> Controls:
        """Return this tick's controls from the current state and its transitions."""
        c = self.controls
        c.fire_primary = False
        c.fire_secondary = False
        c.boost = False
        self.state_time += dt
        self.retarget -= dt
        # Re-pick the target every 2–4 s (or when it dies), so raiders switch to closer threats.
        if self.target is None or not self.target.alive or self.retarget <= 0:
            self.target = self.select_target(ship)
            self.retarget = 2 + self.rng.next() * 2
        t = self.target

        if t is None:  # idle patrol
            c.throttle = 0.3
            c.pitch = c.yaw = c.roll = 0
            return c

        dist = ship.distance_to(t)

        if self.state == "attack":
            # Aim at the intercept point for this ship's bolts (650 m/s if it has no laser config), else at
            # the target itself.
            bolt_speed = (
                ship.weapons[0].cfg["speed"]
                if ship.weapons and getattr(ship.weapons[0], "cfg", None)
                else 650
            )
            lead = lead_point(_aim, ship.position, ship.velocity, t.position, t.velocity, bolt_speed, _a, _b)
            if lead is None:
                lead = _aim.copy(t.position)
            # Slowly wandering aim error, smaller for skilled pilots.
            self.aim_error_timer -= dt
            if self.aim_error_timer <= 0:
                self.rng.unit_vector(self.aim_error).multiply_scalar((1 - self.skill) * 18 + 4)
                self.aim_error_timer = 0.6 + self.rng.next()
            lead.add(self.aim_error)
            ang = steer_toward(ship, lead, c)
            # Close fast from afar, slow down when near so as not to overshoot; afterburner beyond 1600 m.
            c.throttle = 1 if dist > 900 else (0.55 if dist < 300 else 0.8)
            c.boost = dist > 1600
            # Fire discipline: shoot only when the nose is within fire_cone (rad) of the aim point and within
            # gun range.
            fire_cone = 0.05 + (1 - self.skill) * 0.04
            c.fire_primary = ang < fire_cone and dist < 950
            # Break off before a collision, or after 9–13 s of attack, to set up a new pass.
            if dist < 140 or self.state_time > 9 + self.rng.next() * 4:
                self._plan_break(ship)
                self.set_state("breakoff")
        elif self.state == "breakoff":
            steer_toward(ship, self.break_point, c)
            c.throttle = 1
            c.boost = True
            # The 0.02 s jitter keeps the rng draw order of the JavaScript (it draws here every tick).
            if self.state_time > 2.5 + self.rng.next() * 0.02:
                self.set_state("attack")
        elif self.state == "evade":
            # Evade: random pitch and roll jinks held for 0.35–0.75 s, full throttle and afterburner.
            self.jink.timer -= dt
            if self.jink.timer <= 0:
                self.jink.pitch = self.rng.range(0.4, 1) * self.rng.sign()
                self.jink.roll = self.rng.range(0.3, 1) * self.rng.sign()
                self.jink.timer = 0.35 + self.rng.next() * 0.4
            c.pitch = self.jink.pitch
            c.roll = self.jink.roll
            c.yaw = 0
            c.throttle = 1
            c.boost = True
            if self.state_time > 1.4 + self.rng.next() * 0.1:
                self.set_state("attack")

        # Crewed ships keep their pilot below G-LOC (the G limiter scales the stick back).
        if ship.pilot is not None:
            limit_g(ship, c)

        # Obstacle avoidance overrides steering.
        # Look-ahead distance grows with speed: 1.6 s of travel plus 40 m.
        look = ship.flight.speed * 1.6 + 40
        if avoid_obstacles(ship, self.world.obstacles, look, _avoid) is not None:
            steer_toward(ship, _avoid, c, 3)
            c.fire_primary = False
        return c

    def _plan_break(self, ship: Ship) -> None:
        """Pick a random break-turn direction perpendicular to the nose."""
        ship.forward(_fwd)
        self.rng.unit_vector(_a)
        # Remove the forward component of a random unit vector: a direction perpendicular to the nose.
        _a.add_scaled_vector(_fwd, -_a.dot(_fwd)).normalize()
        self.break_point.copy(ship.position).add_scaled_vector(_fwd, 500).add_scaled_vector(_a, 600)
