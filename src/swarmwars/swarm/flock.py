"""Enemy "Locust" swarm of uncrewed kamikaze micro-drones (port of src/swarm/Flock.js).

Reynolds boids (separation, alignment, cohesion) plus pursuit-with-lead, PN terminal guidance and obstacle
avoidance.

Desired velocity for each agent i::

    v_des = w_p·pursuit + w_s·Σ sep + w_a·(v̄_nbr − v_i) + w_c·(x̄_nbr − x_i)

Steering then flies toward x_i + v_des·τ with throttle |v_des|/v_max, using the same rigid-body flight
model and rate controller as every other ship.

Two ways to evaluate the boids sums (the flock parameter ``snapshot``):

- ``False`` (sequential, as the JavaScript): each locust loops over the others when its controller runs.
  World.step runs each ship's controller and then its flight step, so a locust reads the positions and
  velocities that earlier locusts in the ship list already advanced this tick: the update is sequential and
  depends on the ship order.
- ``True`` (synchronous): the first locust controller of a tick takes a snapshot of every member's position
  and velocity and computes all the boids sums at once from it, as N × N arrays with NumPy
  (``boids_terms``). Every locust then reads the same start-of-tick state (a synchronous update, independent
  of the ship order), and the cost of the O(N²) neighbour search moves from Python into NumPy. Members that
  die later in the tick still count as neighbours for the rest of that tick, as they were alive in the
  snapshot.

The default is ``CONFIG["boids"]["flockSnapshot"]``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import numpy as np

from ..ai.steering import avoid_obstacles, steer_toward
from ..combat.guidance import pn_accel
from ..config import CONFIG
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
            # Synchronous boids from one start-of-tick snapshot (module docstring).
            "snapshot": CONFIG["boids"]["flockSnapshot"],
            **(params or {}),
        }
        self._snap_tick = -1
        self._snap: dict[int, int] = {}  # id(member) -> row of the snapshot arrays
        self._snap_rows: list[list[float]] = []  # per row: separation, Σ velocity, Σ position (3 each), count
        self._snap_state: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None = None

    def add(self, ship: Ship) -> None:
        """Add a member."""
        self.members.append(ship)
        ship.flock = self

    @property
    def alive(self) -> list[Ship]:
        """Return the living members."""
        return [m for m in self.members if m.alive]

    def snapshot_terms(self, ship: Ship) -> tuple[list[float], list[float], list[float], int]:
        """Return ship's boids sums (separation, neighbour velocity sum, neighbour position sum, count).

        Computed for every living member at once from this tick's snapshot, taken on the first call of a
        tick, and kept as Python floats (one list per member) so each locust reads its row cheaply. A ship
        missing from the snapshot (added or revived during the tick) gets its own row against the snapshot.
        """
        if self._snap_tick != self.world.tick:
            self._snap_tick = self.world.tick
            # Dead members are never neighbours and run no controller: leave them out of the arrays.
            members = [m for m in self.members if m.alive]
            self._snap = {id(m): i for i, m in enumerate(members)}
            pos = np.array([(m.position.x, m.position.y, m.position.z) for m in members], dtype=float)
            vel = np.array([(m.velocity.x, m.velocity.y, m.velocity.z) for m in members], dtype=float)
            pos, vel = pos.reshape(-1, 3), vel.reshape(-1, 3)  # N × 3, also for N = 0
            alive = np.ones(len(members), dtype=bool)
            v_max = np.array([m.flight.p.max_speed for m in members], dtype=float)
            self._snap_state = (pos, vel, alive, v_max)
            sep, ali, coh, n = boids_terms(
                pos, vel, alive, v_max, self.p["neighborRadius"], self.p["sepRadius"]
            )
            self._snap_rows = np.hstack([sep, ali, coh, n[:, None]]).tolist()
        assert self._snap_state is not None
        row = self._snap.get(id(ship))
        if row is not None:
            r = self._snap_rows[row]
            return r[0:3], r[3:6], r[6:9], int(r[9])
        pos, vel, alive, _ = self._snap_state
        own = np.array([[ship.position.x, ship.position.y, ship.position.z]])
        sep1, ali1, coh1, n1 = boids_terms(
            np.vstack([own, pos]),
            np.vstack([[[ship.velocity.x, ship.velocity.y, ship.velocity.z]], vel]),
            np.concatenate([[True], alive]),
            np.full(len(alive) + 1, ship.flight.p.max_speed),
            self.p["neighborRadius"],
            self.p["sepRadius"],
            rows=1,
        )
        return sep1[0].tolist(), ali1[0].tolist(), coh1[0].tolist(), int(n1[0])


def boids_terms(
    pos: np.ndarray,
    vel: np.ndarray,
    alive: np.ndarray,
    v_max: np.ndarray,
    neighbor_radius: float,
    sep_radius: float,
    rows: int | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return the boids sums of agents 0..rows−1 (all agents by default) against every living agent.

    pos, vel: N × 3 positions (m) and velocities (m/s); alive: N booleans; v_max: N top speeds (m/s) of the
    agents the sums are for. Neighbour j of agent i: alive, j ≠ i, 1e-3 m ≤ |x_i − x_j| ≤ neighbor_radius.
    Returns (sep, ali, coh, n): rows × 3 arrays of Σ_j w_ij (x_i − x_j), with
    w_ij = ((r_s − d)/r_s)·(v_max,i/d) for d < r_s (the separation push, rising from 0 at r_s to v_max at
    contact), of Σ_j v_j and of Σ_j x_j, and the neighbour counts: the terms of LocustController._boids_loop,
    summed by NumPy.
    """
    m = len(pos) if rows is None else rows
    diff = pos[:m, None, :] - pos[None, :, :]  # x_i − x_j, rows × N × 3
    dist = np.sqrt(np.einsum("ijk,ijk->ij", diff, diff))
    nbr = (dist <= neighbor_radius) & (dist >= 1e-3) & alive[None, :]
    nbr[np.arange(m), np.arange(m)] = False
    close = nbr & (dist < sep_radius)
    safe = np.where(close, dist, 1.0)
    w = np.where(close, ((sep_radius - safe) / sep_radius) * (v_max[:m, None] / safe), 0.0)
    sep = np.einsum("ij,ijk->ik", w, diff)
    # einsum, not the @ operator: matrix products go to OpenBLAS, whose AVX-512 kernels differ in the last bit
    # from its others, so a seed would play a different battle from one CPU to another.
    nf = nbr.astype(float)
    return sep, np.einsum("ij,jk->ik", nf, vel), np.einsum("ij,jk->ik", nf, pos), nbr.sum(axis=1)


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

    def _boids_loop(self, ship: Ship, v_max: float, p: dict[str, Any]) -> int:
        """Accumulate ship's boids sums into _sep, _ali and _coh, one neighbour at a time; return the count.

        The sequential update (snapshot off): members earlier in the ship list have already moved this tick.
        """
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
        return n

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
        if p["snapshot"]:
            sep, ali, coh, n = self.flock.snapshot_terms(ship)
            _sep.set(*sep)
            _ali.set(*ali)
            _coh.set(*coh)
        else:
            n = self._boids_loop(ship, v_max, p)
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
