"""The player's drone wing (port of src/swarm/Squad.js).

The operator's intent (order, formation, focus), each drone's *belief* of that intent (delivered over the C2
network, see comms.py), formation geometry, the adaptive automation, and target assignment.

Orders
  attack : focus the designated target (else nearest hostile to the pilot); continue to the next target
           until none remain.
  defend : engage threats near the pilot (< defendRadius) or targeting the pilot, distributed round-robin.
           No threat → formation.
  formUp : formation flight on the pilot; repeating the order cycles shape.
  recall : tight escort, weapons hold.
  screen : interpose — a disk of drones on the threat axis (leader→threat centroid) at screenRange, facing
           the threat; engage hostiles that come within reach of the screen (head-on shots).

Levels of automation (after Sheridan & Verplank 1978; Parasuraman et al. 2000):
  manual   (LOA 1–4) drones execute only the operator's orders.
  consent  (LOA 5)   the squad proposes an order; it executes only if the operator approves (presses that
                     order). Expires in consentWindow s.
  veto     (LOA 6)   the squad announces an order and executes it after vetoWindow s unless the operator
                     issues any order.
  adaptive (LOA 7+)  the squad selects and executes orders itself; an operator order takes precedence for
                     overrideHold s.

Attribute names are snake_case versions of the JavaScript ones (``screen_range`` for ``screenRange``); the
Swarm Lab's parameter keys keep the JavaScript spelling. Ordering details that affect results are kept:
dicts iterate in insertion order like JavaScript Maps, sorts are stable like V8's, and ties resolve as in
the JavaScript reductions.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np

from ..config import CONFIG
from ..core import npmath
from ..core.jsnum import to_fixed
from ..core.vec import Vec3
from .comms import CommsNet

if TYPE_CHECKING:
    from ..core.world import World
    from ..entities.ship import Ship

_u = Vec3()
_a = Vec3()
_b = Vec3()
_c = Vec3()
GOLDEN = npmath.PI * (3 - npmath.sqrt(5))
SQRT1_2 = 0.7071067811865476  # Math.SQRT1_2

ORDERS: dict[str, dict[str, Any]] = {
    "attack": {"label": "ATTACK MY TARGET", "combat": True},
    "defend": {"label": "DEFEND ME", "combat": True},
    "formUp": {"label": "FORM UP", "combat": False},
    "recall": {"label": "RECALL — WEAPONS HOLD", "combat": False},
    "screen": {"label": "SCREEN — INTERPOSE", "combat": True},
}
FORMATIONS = ["wedge", "line", "column", "ring"]
AUTONOMY = ["manual", "consent", "veto", "adaptive"]
AUTONOMY_LABEL = {
    "manual": "Manual",
    "consent": "Consent (proposes, you approve)",
    "veto": "Veto (acts unless you object)",
    "adaptive": "Adaptive (acts on its own)",
}
FAMILY = {
    "squadAttack": ["attack"],
    "squadDefend": ["defend", "screen"],
    "squadFormUp": ["formUp"],
    "squadRecall": ["recall"],
}


@dataclass(eq=False)
class Message:
    """A versioned order message (the operator's intent, or a drone's belief of it). Compared by identity."""

    version: int
    order: str
    formation: str
    focus: Ship | None


@dataclass(eq=False)
class Task:
    """What a drone is executing under a re-tasking delay: its current belief and a pending change."""

    belief: Message
    until: float
    pending: Message | None


@dataclass(eq=False)
class Proposal:
    """An order the automation proposes (consent) or announces (veto)."""

    order: str
    focus: Ship | None
    t0: float
    deadline: float


@dataclass(eq=False)
class Group:
    """A drone's place in a split screen: disk index k (−1 = reserve) and index j within that disk."""

    k: int
    j: int


@dataclass(eq=False)
class Reverted:
    """An operator order the automation replaced, and when."""

    order: str
    t: float


class Track:
    """A hostile as the automation's picture holds it: last scanned position and velocity, extrapolated."""

    def __init__(self, ref: Ship, t: float) -> None:
        """Start a track of hostile ref, first scanned at time t s."""
        self.ref = ref
        self.kind = ref.kind
        self.t = t
        self.p = Vec3()
        self.v = Vec3()
        self.position = Vec3()
        self.velocity = Vec3()
        self.controller = ref.controller

    @property
    def alive(self) -> bool:
        """Whether the tracked ship is alive."""
        return self.ref.alive


@dataclass(eq=False)
class Cluster:
    """A bearing cluster of locusts for the split screen."""

    u: Vec3
    n: int
    n_new: int
    min_d: float
    closing: float
    covered: bool = False
    az: float = 0.0
    tau: float = 0.0
    wt: float = 0.0


@dataclass(eq=False)
class _Item:
    """One detected locust for clustering."""

    u: Vec3
    w: float
    d: float
    closing: float
    h: Any
    seen: float = 0.0
    is_new: int = 0


@dataclass
class ProposalStats:
    """Consent/veto bookkeeping: how the wing's automation proposals were resolved, and how fast.

    Exported in run results under the browser's camelCase keys (autoExecuted for auto_executed).
    """

    proposed: int = 0
    accepted: int = 0
    vetoed: int = 0
    auto_executed: int = 0
    expired: int = 0
    latencies: list[float] = field(default_factory=list)


def _index(seq: Sequence[Any], x: Any) -> int:
    """Return JavaScript's indexOf (identity), −1 if absent."""
    for i, y in enumerate(seq):
        if y is x:
            return i
    return -1


class Squad:
    """The drone wing under one leader: intent, beliefs, automation, geometry and target assignment."""

    def __init__(
        self, world: World, leader: Ship, *, defend_radius: float = 1400, comms: str = "ideal"
    ) -> None:
        """Create a wing with no drones yet under leader.

        defend_radius: the defend order's radius around the leader (m). comms: the radio mode (see
        comms.CommsNet).
        """
        self.world = world
        self.leader = leader
        self.drones: list[Ship] = []
        # Formation separation from one start-of-tick snapshot, vectorized (separation_terms); False: each
        # drone loops over the others as the ship loop has left them (DroneController._formation).
        self.separation_snapshot: bool = CONFIG["boids"]["wingSnapshot"]
        self._sep_tick = -1
        self._sep_rows: dict[int, list[float]] = {}  # id(drone) -> its separation sum
        # Operator intent (what the leader has ordered).
        self.order = "defend"
        self.formation = "wedge"
        self.focus: Ship | None = None
        self.version = 0
        self.spacing = 32
        self.defend_radius = defend_radius
        self.assignments: dict[Ship, Ship] = {}  # drone -> target
        self.command_count = 0
        self.autonomy = "manual"
        self.override_hold: float = CONFIG["retask"][
            "overrideHold"
        ]  # s an operator order suppresses the automation
        self.override_timer = 0.0
        # Adaptive hold (see _hold_evidence): current hold, the operator's standing order, a pending
        # reversion.
        self.hold_adapt: dict[str, Any] = dict(CONFIG["holdAdapt"])
        self.hold_now: float = self.override_hold
        self._op_order: str | None = None
        self._reverted: Reverted | None = None  # after the automation replaced the operator's order
        self.hold_stats: dict[str, float] = {"insist": 0, "noise": 0, "min": npmath.INF, "max": -npmath.INF}
        # Order-switching cost: re-tasking dead time per drone and order change (see task_of).
        self.retask_delay: float = CONFIG["retask"]["delay"]
        self.retasks = 0  # drone re-tasking events
        self.swarm_trigger = 1800  # m: the adaptive policy screens against ≥ 4 locusts within this range
        # Value-of-tempo experiments (FINDINGS §31): move the automation's first swarm-response decision to
        # this simulated time (s): not before it, and at it even if the trigger has not fired. None = off.
        self.screen_at: float | None = None
        # Decision-criticality experiments (FINDINGS §32): hold the k-th automation decision (1-based) until
        # this time (s); the automation then decides afresh. None = off. {'k': int, 'until': float}
        self.delay_decision: dict[str, float] | None = None
        self._map_latched = False
        # Opening hold (FINDINGS §33–35): the adaptive automation's first decision, if it is an attack order,
        # waits this many s after it was first recommended (a screen order is never held). 0 = off. Default 6
        # s, mode 1 (only while no locust is in the picture within trackRange) since FINDINGS §34. Mode 2:
        # also every attack order that follows a form-up. Mode 3: as 2, only with a raider within
        # opening_hold_range. Mode 4: as 2, escorting (defend) while the hold runs.
        self.opening_hold: float = 6
        self._opening_t0: float | None = None
        self.opening_hold_mode = 1
        # m: swarm-trigger hysteresis (see _recommend). 300 by default since FINDINGS §38. 0 = off.
        self.swarm_exit: float = 300
        self.opening_hold_range: float = 1000  # m: mode 3 holds only while a raider is within this range
        # Tempo counters (FINDINGS §34), off by default. defend_trigger_extra: from defend, screen a swarm
        # this many m earlier (chatters between defend and screen, FINDINGS §36). forward_escort f: while the
        # wing defends and ≥ 4 locusts are within trackRange, the first ⌈f·N⌉ drones take screen stations on
        # the threat axis.
        self.defend_trigger_extra: float = 0
        self.forward_escort: float = 0
        self._forward: dict[Ship, int] = {}
        self.forward_updates = 0
        # Split-screen counters (FINDINGS §34): at most max_axes bearing clusters (None: 4 for the
        # threat-aware and value rules, 3 otherwise); screen_reserve R drones stay out of a split on a disk
        # reserve_range m out.
        self.max_axes: int | None = None
        self.screen_reserve = 0
        self.reserve_range: float = 200
        self.retask_lead_speed: float = CONFIG["retask"]["leadSpeed"]  # m/s; 0 = no dead-time compensation
        self.order_changes = 0  # published changes of the wing's order
        self._last_published = self.order
        self.auto_decisions = 0
        self.pilot_target: Ship | None = None
        # Consent / veto proposals and trust metrics.
        self.proposal: Proposal | None = None
        self.veto_window: float = 5
        self.consent_window: float = 10
        self.proposal_stats = ProposalStats()
        self.order_time: dict[str, float] = {"attack": 0, "defend": 0, "formUp": 0, "recall": 0, "screen": 0}
        self.screen_range: float = 500  # m, disk centre distance from the leader along the threat axis
        # Two-stage screen (optional): deploy at screen_range, then after screen_contract_after s ramp
        # linearly over screen_contract_time s to screen_hold (None = single stage).
        self.screen_hold: float | None = None
        self.screen_contract_after: float = 8
        self.screen_contract_time: float = 3
        self._screen_since: float | None = None
        self.screen_spacing: float = (
            34  # m, sunflower-disk spacing constant (slot i at radius spacing·√(i+½))
        )
        # Split screen (optional): cluster incoming locusts by bearing, one disk per axis.
        self.screen_split = False
        self.screen_split_min = (
            0  # gated split: split only if every disk gets ≥ this many drones (0 = always)
        )
        self.screen_split_rule = "proportional"  # | 'threat' | 'value' | 'valueThreshold'
        self.split_threat: dict[str, Any] = {
            "horizon": 15,
            "overlap": 6,
            "minShare": 0.2,
            "minN": 4,
            "minPerDisk": 3,
            "newContact": 4,
            "newAxis": 45,
        }
        # Value-of-drones rules. λ = pilot damage points one drone is worth (CONFIG droneValue).
        self.drone_value: float = CONFIG["droneValue"]["lambda"]
        self.drone_value_model: dict[str, Any] = dict(CONFIG["droneValue"])
        # Operator's chosen split policy ('urgency' | 'threat' | 'narrow' | 'single'); overrides λ (study
        # mode).
        self.screen_policy: str | None = None
        self.policy_log: list[dict[str, Any]] = []
        # Commitment: a group that already has a disk keeps it (None = rule default).
        self.split_commit: bool | None = None
        # Drone safety layer around the leader (see DroneController._safety); per-squad copy.
        self.safety: dict[str, Any] = dict(CONFIG["safety"])
        self.near_misses = 0
        self._near: dict[Ship, None] = {}
        self.screen_axes: list[
            Vec3
        ] = []  # unit vectors, one per cluster (empty = single disk on threat_axis)
        self._first_seen: dict[Any, float] = {}
        self._contact_t0: float | None = None
        self._known_axes: list[Vec3] | None = None
        self.new_axis_updates = 0
        self.new_axis_range: float = 1000
        self.contact_range: float = 2500
        self.track_range: float = 2500
        # Optional track picture (FINDINGS §31): scan every track_period s with Gaussian noise track_noise m.
        self.track_period: float = 0
        self.track_noise: float = 0
        self._tracks: dict[Ship, Track] = {}
        self._next_scan = 0.0
        self._track_rng = world.stream("tracks")
        self._picture_tick = -1
        self._picture_list: list[Any] | None = None
        # Optional sensor model for the split screen (FINDINGS §25).
        self.sensor_delay: float = 0
        self._sensor: dict[Any, dict[str, float]] = {}
        self._sensor_rng = world.stream("sensor")
        self._screen_group: dict[Ship, Group] = {}
        # Adaptive policy's response to a close swarm (chosen on evidence, RESEARCH_NOTES §4).
        self.swarm_response = "screen"
        self.threat_axis = Vec3(0, 0, -1)
        self._assign_timer = 0.0
        self.net = CommsNet(world, comms)

    @property
    def alive(self) -> list[Ship]:
        """Return the living drones."""
        return [d for d in self.drones if d.alive]

    @property
    def message(self) -> Message:
        """Return a new message carrying the current intent."""
        return Message(self.version, self.order, self.formation, self.focus)

    def separation_terms(self, ship: Ship, radius: float = 28) -> list[float]:
        """Return a drone's formation separation sum Σ_j (x_i − x_j)·(r − d_ij)/d_ij over drones within r m.

        Computed for every living drone at once from this tick's snapshot (taken on the first call of a tick)
        with NumPy: neighbours are the other living drones with 1e-3 m < d_ij < radius, as in the sequential
        loop of DroneController._formation. A drone missing from the snapshot gets a zero push this tick.
        """
        if self._sep_tick != self.world.tick:
            self._sep_tick = self.world.tick
            live = [d for d in self.drones if d.alive]
            pos = np.array([(d.position.x, d.position.y, d.position.z) for d in live], dtype=float).reshape(
                -1, 3
            )
            diff = pos[:, None, :] - pos[None, :, :]  # x_i − x_j
            dist = np.sqrt(np.einsum("ijk,ijk->ij", diff, diff))
            near = (dist > 1e-3) & (dist < radius)  # excludes i = j (d = 0)
            w = np.where(near, (radius - dist) / np.where(near, dist, 1.0), 0.0)
            sums = np.einsum("ij,ijk->ik", w, diff).tolist()
            self._sep_rows = {id(d): sums[i] for i, d in enumerate(live)}
        return self._sep_rows.get(id(ship), [0.0, 0.0, 0.0])

    def add(self, drone: Ship) -> None:
        """Add a drone; freshly deployed drones are briefed."""
        self.drones.append(drone)
        drone.squad = self
        drone.belief = self.message

    def _publish(self) -> None:
        """Publish the current intent over the C2 network."""
        if self.order != self._last_published:
            self.order_changes += 1
            self._last_published = self.order
        self.version += 1
        self._assign_timer = 0
        self.net.broadcast(self.leader, self.drones, self.message)

    def set_order(self, order: str) -> None:
        """Force a specific order (experiments, setup), briefed to all."""
        self.order = order
        self.version += 1
        for d in self.drones:
            d.belief = self.message

    def command(self, cmd: str, pilot_target: Ship | None = None) -> str | None:
        """Apply an operator command; return the acknowledgement.

        Commands: 'squadAttack' | 'squadDefend' | 'squadFormUp' | 'squadRecall'. With a pending proposal,
        pressing its order family approves it; anything else vetoes it.
        """
        self.command_count += 1
        # Every command starts (or restarts) the override hold, during which the adaptive automation does not
        # countermand the operator.
        self.override_timer = self.hold_now if self.hold_adapt["enabled"] else self.override_hold
        ack = None
        pr = self.proposal
        # A pending proposal (consent / veto): an order in the proposal's family approves it, any other order
        # vetoes it and is then applied as a manual command.
        if pr is not None:
            latency = self.world.time - pr.t0
            if cmd in FAMILY and pr.order in FAMILY[cmd]:
                self._resolve_proposal("accepted", latency)
                self._apply(pr.order, pr.focus)
                self._publish()
                self.world.events.emit(
                    "squadCommand",
                    {
                        "command": self.order,
                        "formation": self.formation,
                        "target": self.focus,
                        "approved": True,
                    },
                )
                return f"APPROVED: {ORDERS[pr.order]['label']}"
            self._resolve_proposal("vetoed", latency)
        if cmd == "squadAttack":
            self.order = "attack"
            # Attack focuses the pilot's current target if it is alive; otherwise each drone engages its
            # nearest hostile.
            self.focus = pilot_target if pilot_target is not None and pilot_target.alive else None
            ack = (
                f"ATTACKING {self.focus.name.upper()}"
                if self.focus is not None
                else "ENGAGING NEAREST HOSTILE"
            )
        elif cmd == "squadDefend":
            # Pressing Defend again toggles between escort-defend and screen.
            if self.order == "defend":
                self.order = "screen"
                ack = "SCREENING — INTERPOSING ON THREAT AXIS"
            else:
                self.order = "defend"
                ack = "DEFENDING YOU"
        elif cmd == "squadFormUp":
            # Pressing Form Up while already formed up cycles the formation shape.
            if self.order == "formUp":
                self.formation = FORMATIONS[(FORMATIONS.index(self.formation) + 1) % len(FORMATIONS)]
            self.order = "formUp"
            ack = f"FORMING {self.formation.upper()}"
        elif cmd == "squadRecall":
            self.order = "recall"
            ack = "REGROUPING — WEAPONS HOLD"
        if self.hold_adapt["enabled"]:
            self._hold_command()
        # Publish the new intent as a versioned message over the radio net (drones act on their belief of it).
        self._publish()
        self.world.events.emit(
            "squadCommand", {"command": self.order, "formation": self.formation, "target": self.focus}
        )
        return ack

    def slot_offset(
        self, i: int, n: int, out: Vec3, formation: str | None = None, order: str | None = None
    ) -> Vec3:
        """Write into out the formation slot offset of the i-th of n drones and return it.

        The offset is in the leader-local frame.
        """
        formation = self.formation if formation is None else formation
        order = self.order if order is None else order
        # Recall pulls the slots in to 70% of the spacing (a tight escort).
        s = self.spacing * (0.7 if order == "recall" else 1)
        if formation == "line":
            k = i // 2 + 1
            side = 1 if i % 2 else -1
            return out.set(side * k * s * 1.2, 0, 6)
        if formation == "column":
            return out.set(0, -4, (i + 1) * s * 1.1)
        if formation == "ring":
            a = (i / n) * npmath.PI * 2
            return out.set(npmath.cos(a) * s * 1.6, npmath.sin(a) * s * 1.6, 10)
        # wedge (V)
        k = i // 2 + 1
        side = 1 if i % 2 else -1
        return out.set(side * k * s, -3 * k, k * s * 0.9)

    def _threat_split(
        self, cl: list[Cluster], drones: list[Ship], n_locusts: int, t_: dict[str, Any] | None = None
    ) -> None:
        """Threat-aware split.

        For each bearing cluster k: size n_k, nearest range r_k, mean closing speed v̄_k, time to arrival τ_k
        = r_k / max(v̄_k, 30 m/s), urgency w_k = n_k / max(τ_k, 1 s). A cluster is a significant threat if n_k
        ≥ max(minN, minShare · N_locusts) and τ_k ≤ horizon. Split only across significant clusters that
        arrive together (τ_k − τ_min ≤ overlap); later waves and small decoy groups are left to the single
        screen's tracking. With late, a later wave still gets its own disk once τ_k ≤ late. With newContact, a
        group that appeared mid-fight gets a disk as soon as it is seen. With commit, a cluster that already
        had a disk passes the filters. Each disk gets minPerDisk drones, the rest ∝ urgency (largest
        remainder); if the wing can't cover every disk, the least urgent cluster is dropped. Fewer than two
        clusters → single screen.
        """
        threat = self.split_threat if t_ is None else t_
        n_drones = len(drones)
        for c in cl:
            # Time to arrival τ_k = r_k / max(mean closing speed, 30 m/s); urgency w_k = n_k / max(τ_k, 1 s).
            c.tau = c.min_d / max(30, c.closing / c.n)
            c.wt = c.n / max(1, c.tau)

        # Clusters that pass the filters regardless: already covered (commit), or mostly new contacts
        # (newContact / newAxis).
        def kept(c: Cluster) -> bool:
            """Return True if cluster c passes the filters regardless of them.

            That is, it already had a disk (commit) or is mostly new contacts (newContact / newAxis).
            """
            return bool(
                (threat.get("commit") and c.covered)
                or (
                    ((threat.get("newContact") or 0) > 0 or (threat.get("newAxis") or 0) > 0)
                    and 2 * c.n_new >= c.n
                )
            )

        # Map rule (minGroups, minDrones): split only against at least minGroups significant groups and with
        # at least minDrones drones; once split, the latch keeps the split while groups are depleted.
        min_groups = threat.get("minGroups")
        min_drones = threat.get("minDrones")
        if (
            (min_groups is not None and min_groups > 2) or (min_drones is not None and min_drones > 0)
        ) and not (threat.get("latch") and self._map_latched):
            sig = len([c for c in cl if c.n >= max(threat["minN"], threat["minShare"] * n_locusts)])
            if sig < (min_groups or 2) or n_drones < (min_drones or 0):
                self.screen_axes = []
                return
            if threat.get("latch"):
                self._map_latched = True
        # Size and horizon filters: a significant group (n_k ≥ max(minN, minShare·N)) due within the horizon.
        use = [
            c
            for c in cl
            if kept(c)
            or (c.n >= max(threat["minN"], threat["minShare"] * n_locusts) and c.tau <= threat["horizon"])
        ]
        if use:
            # Overlap filter: keep only groups arriving within `overlap` s of the first (or within `late` s,
            # or kept).
            t0 = min(c.tau for c in use)
            late = threat.get("late")
            late = -npmath.INF if late is None else late
            use = [c for c in use if kept(c) or c.tau - t0 <= threat["overlap"] or c.tau <= late]
        # Too few drones for minPerDisk on every disk: drop the least urgent cluster (the first in list order
        # on ties).
        while len(use) >= 2 and n_drones < threat["minPerDisk"] * len(use):
            weakest = use[0]
            for b in use[1:]:
                if b.wt < weakest.wt:
                    weakest = b
            use = [c for c in use if c is not weakest]
        if len(use) < 2:
            self.screen_axes = []
            return
        # Allocation: minPerDisk drones per disk, the spare drones in proportion to urgency by largest
        # remainder (Hamilton's method); remainder ties go to the earlier cluster, as the JavaScript's stable
        # sort.
        spare = n_drones - threat["minPerDisk"] * len(use)
        w_total = npmath.total([c.wt for c in use])
        share = [spare * c.wt / w_total for c in use]
        q = [threat["minPerDisk"] + npmath.floor(x) for x in share]
        extra = n_drones - npmath.int_sum(q)
        by_rem = sorted(range(len(use)), key=lambda k: -(share[k] - npmath.floor(share[k])))
        t = 0
        while extra > 0:
            q[by_rem[t % len(by_rem)]] += 1
            extra -= 1
            t += 1
        # Hand out disk slots in drone order: the first q[0] drones to disk 0, the next q[1] to disk 1, and so
        # on.
        self.screen_axes = [c.u for c in use]
        k = j = 0
        for d in drones:
            while j >= q[k]:
                k += 1
                j = 0
            self._screen_group[d] = Group(k, j)
            j += 1

    def set_screen_policy(self, policy_id: str) -> bool:
        """Switch the fixed screen policy mid-fight ('urgency' | 'threat' | 'single'; FINDINGS §30).

        Logged in policy_log; returns False for an unknown or unchanged id.
        """
        if policy_id not in ("urgency", "threat", "single") or policy_id == self.screen_policy:
            return False
        self.policy_log.append(
            {"t": float(to_fixed(self.world.time, 2)), "from": self.screen_policy, "to": policy_id}
        )
        self.screen_policy = policy_id
        return True

    def value_policy(self) -> str:
        """Value-of-drones policy selector: 'urgency' | 'threat' | 'narrow' | 'single' for the current λ."""
        if self.screen_policy:
            return self.screen_policy
        breaks = self.drone_value_model["breaks"]
        b1, b2 = breaks[0], breaks[1]
        b3 = breaks[2] if len(breaks) > 2 and breaks[2] is not None else b2
        lam = max(0, self.drone_value)
        return "urgency" if lam < b1 else "threat" if lam < b2 else "narrow" if lam < b3 else "single"

    def _value_threshold(self) -> float:
        """Return the smallest group worth a disk, n* = (λ·c0 − a0)/(a − λ·c1), at least 1.

        ∞ if a ≤ λ·c1.
        """
        m = self.drone_value_model
        a0 = m.get("a0")
        a0 = 0 if a0 is None else a0
        a, c0, c1 = m["a"], m["c0"], m["c1"]
        lam = max(0, self.drone_value)
        if a <= lam * c1:
            return npmath.INF
        return max(1, (lam * c0 - a0) / (a - lam * c1))

    def _track_near_misses(self) -> None:
        """Count drones entering the near-miss radius of the leader (hysteresis 20%)."""
        lead = self.leader
        radius = self.safety["nearMiss"]
        if lead is None or not lead.alive:
            return
        for d in self.drones:
            if not d.alive:
                self._near.pop(d, None)
                continue
            dist = d.position.distance_to(lead.position)
            if dist < radius and d not in self._near:
                self._near[d] = None
                self.near_misses += 1
                self.world.events.emit(
                    "wingNearMiss",
                    {"ship": d, "distance": dist, "speed": d.velocity.distance_to(lead.velocity)},
                )
            elif dist > radius * 1.2:
                self._near.pop(d, None)

    def screen_range_now(self) -> float:
        """Return the current screen range (m).

        screen_range, or the two-stage schedule when screen_hold is set.
        """
        if self.screen_hold is None or self._screen_since is None:
            return self.screen_range
        f = min(
            1,
            max(
                0,
                (self.world.time - self._screen_since - self.screen_contract_after)
                / self.screen_contract_time,
            ),
        )
        return self.screen_range + (self.screen_hold - self.screen_range) * f

    def slot_for(self, drone: Ship, out: Vec3) -> Vec3:
        """Write the world-space slot of a drone into out (using the formation that drone believes in)."""
        alive = self.alive
        i: int = _index(alive, drone)
        b = self.task_of(drone)
        if self._screening(drone, b):
            # Sunflower disk perpendicular to the threat axis (or this drone's split-screen axis), centred
            # screen_range out; a reserve drone (k = −1) at reserve_range; a forward-escort drone by its
            # index.
            g = self._screen_group.get(drone)
            u = self.screen_axes[g.k] if g is not None and g.k >= 0 else self.threat_axis
            if g is not None:
                i = g.j
            elif b.order != "screen":
                i = self._forward[drone]
            rng = self.reserve_range if g is not None and g.k < 0 else self.screen_range_now()
            _a.set(0, 1, 0).cross(u)
            if _a.length_sq() < 1e-6:
                _a.set(1, 0, 0).cross(u)
            _a.normalize()
            _b.cross_vectors(u, _a)
            r = self.screen_spacing * npmath.sqrt(max(0, i) + 0.5)
            th = max(0, i) * GOLDEN
            return (
                out.copy(self.leader.position)
                .add_scaled_vector(u, rng)
                .add_scaled_vector(_a, r * npmath.cos(th))
                .add_scaled_vector(_b, r * npmath.sin(th))
            )
        self.slot_offset(max(0, i), len(alive), out, b.formation, b.order)
        return out.apply_quaternion(self.leader.quaternion).add(self.leader.position)

    def target_for(self, drone: Ship) -> Ship | None:
        """Return the drone's assigned target, or None."""
        return self.assignments.get(drone)

    def facing_for(self, drone: Ship, out: Vec3) -> Vec3:
        """Write the direction a station-keeping drone should face (leader heading, or the screen axis)."""
        if not self._screening(drone):
            return self.leader.forward(out)
        g = self._screen_group.get(drone)
        return out.copy(self.screen_axes[g.k] if g is not None and g.k >= 0 else self.threat_axis)

    def order_of(self, drone: Ship) -> str:
        """Return the order the drone acts on ('screen' for a forward-escort drone)."""
        return "screen" if self._screening(drone) else self.task_of(drone).order

    def task_of(self, drone: Ship) -> Message:
        """Return the order message a drone is actually executing.

        With a re-tasking delay τ, a drone whose believed order changes keeps its previous task for τ s and
        cannot fire meanwhile (is_retasking); a further change restarts the clock. A new focus within the same
        order costs nothing. τ = 0: the belief itself.
        """
        if not self.retask_delay > 0:
            return drone.belief or self.message
        return (drone.task.belief if drone.task is not None else None) or drone.belief or self.message

    def is_retasking(self, drone: Ship) -> bool:
        """Return True while a drone's order change is still in its dead time."""
        return self.retask_delay > 0 and drone.task is not None and drone.task.until > self.world.time

    def _update_tasks(self) -> None:
        """Advance every drone's re-tasking state."""
        t = self.world.time
        for d in self.drones:
            if not d.alive:
                continue
            b = d.belief or self.message
            if d.task is None:
                d.task = Task(b, -npmath.INF, None)
                continue
            task = d.task
            target = task.pending or task.belief
            if b is not target and b.version != target.version:
                if b.order == task.belief.order and task.pending is None:
                    task.belief = b  # same task, new details: no cost
                elif b.order == task.belief.order:  # switched back before it took effect
                    task.belief = b
                    task.pending = None
                    task.until = -npmath.INF
                elif task.pending is not None and b.order == task.pending.order:
                    task.pending = b  # same new task, new details: clock runs on
                else:
                    task.pending = b
                    task.until = t + self.retask_delay
                    self.retasks += 1
            if task.pending is not None and t >= task.until:
                task.belief = task.pending
                task.pending = None

    @property
    def synced(self) -> int:
        """Return the number of drones whose belief matches the current intent."""
        return len([d for d in self.alive if d.belief is not None and d.belief.version == self.version])

    def _picture(self, hostiles: list[Ship]) -> list[Any]:
        """Return the automation's picture of the hostiles (cached per tick).

        The true ships (track_period 0), or one persistent track per scanned hostile, extrapolated at constant
        velocity from its last scan.
        """
        # track_period 0: the automation sees the true ships (perfect sensing).
        if not self.track_period > 0:
            return hostiles
        w = self.world
        t = w.time
        if self._picture_tick == w.tick:
            return self._picture_list or []
        # Scan: refresh every hostile within track_range, with Gaussian position noise σ = track_noise (m) per
        # axis.
        if t >= self._next_scan:
            lead = self.leader.position
            sig = self.track_noise
            rng = self._track_rng

            # Box–Muller transform on the tracker's own stream (two uniform draws per normal deviate, in the
            # JavaScript's order).
            def gauss() -> float:
                """Return a standard normal deviate (Box–Muller) from the tracker's stream."""
                return npmath.sqrt(-2 * npmath.log(1 - rng.next())) * npmath.cos(2 * npmath.PI * rng.next())

            for h in hostiles:
                if h.position.distance_to(lead) > self.track_range:
                    continue
                tr = self._tracks.get(h)
                if tr is None:
                    tr = Track(h, t)
                    self._tracks[h] = tr
                tr.t = t
                tr.p.copy(h.position)
                tr.v.copy(h.velocity)
                if sig > 0:
                    tr.p.x += sig * gauss()
                    tr.p.y += sig * gauss()
                    tr.p.z += sig * gauss()
            self._next_scan = t + self.track_period
        # Between scans each track is dead-reckoned at its last scanned velocity; tracks of destroyed hostiles
        # are dropped.
        lst: list[Any] = []
        for h, tr in list(self._tracks.items()):
            if not h.alive:
                del self._tracks[h]
                continue
            tr.position.copy(tr.p).add_scaled_vector(tr.v, t - tr.t)
            tr.velocity.copy(tr.v)
            lst.append(tr)
        self._picture_tick = w.tick
        self._picture_list = lst
        return lst

    def _update_threat_axis(self, hostiles: list[Any]) -> None:
        """Steer the threat axis halfway toward the hostiles' bearing.

        The bearing of the hostiles in range, weighted by inverse distance.
        """
        lead = self.leader.position
        _u.set(0, 0, 0)
        w = 0.0
        for h in hostiles:
            d = h.position.distance_to(lead)
            if d > self.track_range or d < 1:
                continue
            k = (1 if h.kind == "locust" else 0.5) / d  # nearer threats weigh more
            _u.add_scaled_vector(_a.copy(h.position).sub(lead).divide_scalar(d), k)
            w += k
        if w > 0 and _u.length_sq() > 1e-8:
            self.threat_axis.lerp(_u.normalize(), 0.5).normalize()
        else:
            self.leader.forward(self.threat_axis)

    def _detected(self, h: Any, d: float) -> bool:
        """Return whether locust h at range d is detected (the split screen's sensor model).

        Detection comes sensor_delay·Exp(1) after it first comes within contact_range; instant with
        sensor_delay 0.
        """
        if not self.sensor_delay > 0:
            return True
        s = self._sensor.get(h)
        if s is None:
            if d > self.contact_range:
                return False
            s = {
                "since": self.world.time,
                "delay": -self.sensor_delay * npmath.log(1 - self._sensor_rng.next()),
            }
            self._sensor[h] = s
        return self.world.time - s["since"] >= s["delay"]

    @property
    def axes_cap(self) -> int:
        """Return the most bearing clusters for the split screen.

        max_axes, or 4 (threat-aware and value rules), else 3.
        """
        if self.max_axes is not None:
            return self.max_axes
        return 4 if self.screen_split_rule in ("threat", "value") else 3

    def _update_screen_split(self, hostiles: list[Any]) -> None:
        """Split screen: cluster locust bearings, smooth axes against the previous ones, allocate drones."""
        self._screen_group.clear()
        if not self.screen_split or self.order != "screen":
            self.screen_axes = []
            return
        lead = self.leader.position
        items: list[_Item] = []
        for h in hostiles:
            if h.kind != "locust":
                continue
            d = h.position.distance_to(lead)
            if d > self.track_range or d < 1 or not self._detected(h, d):
                continue
            u = h.position.clone().sub(lead).divide_scalar(d)
            items.append(_Item(u, 1 / d, d, -h.velocity.clone().sub(self.leader.velocity).dot(u), h))
        # Contacts for new-contact timing: locusts within contact_range.
        n_contacts = 0
        min_seen = npmath.INF
        for h in hostiles:
            if h.kind != "locust":
                continue
            d = h.position.distance_to(lead)
            if d > self.contact_range or d < 1 or not self._detected(h, d):
                continue
            if h not in self._first_seen:
                self._first_seen[h] = self.world.time
            n_contacts += 1
            min_seen = min(min_seen, self._first_seen[h])
        for it in items:
            seen = self._first_seen.get(it.h)
            it.seen = self.world.time if seen is None else seen
        for key in list(self._first_seen):
            if not key.alive:
                del self._first_seen[key]
        for key in list(self._sensor):
            if not key.alive:
                del self._sensor[key]
        if not n_contacts:
            self._contact_t0 = None
            self._map_latched = False
            self._known_axes = None
        elif self._contact_t0 is None:
            self._contact_t0 = min_seen
        # A locust is a new contact if it was first seen more than newContact s after the fight's first
        # contact.
        grace = self.split_threat["newContact"]
        t0 = 0.0 if self._contact_t0 is None else self._contact_t0  # JavaScript: null + grace = grace
        for it in items:
            it.is_new = 1 if grace > 0 and it.seen > t0 + grace else 0
        items.sort(key=lambda it: -it.w)
        cl: list[Cluster] = []
        for it in items:
            best = None
            bc = -2.0
            for c in cl:
                cd = c.u.dot(it.u) / c.u.length()
                if cd > bc:
                    bc = cd
                    best = c
            if best is not None and (bc > SQRT1_2 or len(cl) >= self.axes_cap):
                best.u.add_scaled_vector(it.u, it.w)
                best.n += 1
                best.n_new += it.is_new
                best.min_d = min(best.min_d, it.d)
                best.closing += it.closing
            else:
                cl.append(Cluster(it.u.clone().multiply_scalar(it.w), 1, it.is_new, it.d, it.closing))
        # A screen reserve sits out of the split: the last R drones, if at least 2 others remain.
        all_ = self.alive
        r_ = self.screen_reserve if self.screen_reserve > 0 and len(all_) >= self.screen_reserve + 2 else 0
        drones = all_[: len(all_) - r_] if r_ else all_
        if len(cl) < 2 or len(drones) < 2:
            self.screen_axes = []
            return
        prev = self.screen_axes
        for c in cl:
            c.u.normalize()
            p = None
            bd = 0.5
            for a in prev:
                dd = a.dot(c.u)
                if dd > bd:
                    bd = dd
                    p = a
            if p is not None:
                c.u.copy(p).lerp(c.u, 0.5).normalize()
            c.covered = p is not None  # matches an axis that had a disk at the last update
            c.az = npmath.atan2(c.u.x, -c.u.z)  # stable ordering so drones keep their disk
        # New axis: a later cluster more than newAxis° from every cluster at the fight's first split, still
        # inbound
        # (nearest locust beyond new_axis_range), is a new contact (all its locusts count as new).
        if self.split_threat["newAxis"] > 0:
            if self._known_axes is None:
                self._known_axes = [c.u.clone() for c in cl]
            else:
                cos_a = npmath.cos(self.split_threat["newAxis"] * npmath.PI / 180)
                any_new = False
                for c in cl:
                    if c.min_d > self.new_axis_range and all(a.dot(c.u) < cos_a for a in self._known_axes):
                        c.n_new = c.n
                        any_new = True
                if any_new:
                    self.new_axis_updates += 1
        cl.sort(key=lambda c: c.az)
        commit_default_false = self.split_commit if self.split_commit is not None else False
        if self.screen_split_rule == "threat":
            self._threat_split(cl, drones, len(items), {**self.split_threat, "commit": commit_default_false})
            return
        if self.screen_split_rule == "value":
            policy = self.value_policy()
            if policy == "single":
                self.screen_axes = []
                return
            # urgency: every group; narrow: only groups arriving within narrowOverlap s of the first (timing
            # only;
            # FINDINGS §21); threat: the threat-aware filters.
            if policy == "urgency":
                threat = {
                    **self.split_threat,
                    "minShare": 0,
                    "minN": 1,
                    "overlap": npmath.INF,
                    "horizon": npmath.INF,
                }
            elif policy == "narrow":
                no = self.drone_value_model.get("narrowOverlap")
                threat = {
                    **self.split_threat,
                    "minShare": 0,
                    "minN": 1,
                    "horizon": npmath.INF,
                    "overlap": 2 if no is None else no,
                }
            else:
                threat = self.split_threat
            self._threat_split(cl, drones, len(items), {**threat, "commit": commit_default_false})
            return
        if self.screen_split_rule == "valueThreshold":
            self._threat_split(
                cl,
                drones,
                len(items),
                {
                    **self.split_threat,
                    "minShare": 0,
                    "minN": self._value_threshold(),
                    "overlap": npmath.INF,
                    "horizon": npmath.INF,
                    "newContact": 0,
                    "newAxis": 0,
                    "commit": self.split_commit if self.split_commit is not None else True,
                },
            )
            return
        # Largest-remainder allocation proportional to cluster size, at least one drone each.
        n_drones = len(drones)
        tot = npmath.int_sum([c.n for c in cl])
        q = [max(1, npmath.floor(n_drones * c.n / tot)) for c in cl]
        extra = n_drones - npmath.int_sum(q)
        order = sorted(
            range(len(cl)), key=lambda k: -(n_drones * cl[k].n / tot - npmath.floor(n_drones * cl[k].n / tot))
        )
        t = 0
        while extra > 0:
            q[order[t % len(order)]] += 1
            extra -= 1
            t += 1
        while extra < 0:
            k = q.index(max(q))
            q[k] -= 1
            extra += 1
        if min(q) < self.screen_split_min:  # gate: too thin to split, keep one screen
            self.screen_axes = []
            return
        self.screen_axes = [c.u for c in cl]
        k = j = 0
        for d in drones:
            while j >= q[k]:
                k += 1
                j = 0
            self._screen_group[d] = Group(k, j)
            j += 1

    def _assign_reserve(self) -> None:
        """Assign the screen reserve.

        While the screen is split, drones left out of the split hold the reserve disk (k = −1).
        """
        if not self.screen_reserve > 0 or len(self.screen_axes) < 2:
            return
        j = 0
        for d in self.alive:
            if d not in self._screen_group:
                self._screen_group[d] = Group(-1, j)
                j += 1

    def veto_proposal(self) -> None:
        """Explicit veto of a pending proposal (counts as an operator command)."""
        if self.proposal is None:
            return
        self.command_count += 1
        self.override_timer = self.override_hold
        self._resolve_proposal("vetoed", self.world.time - self.proposal.t0)

    def _apply(self, order: str, focus: Ship | None) -> None:
        """Set the order (and the focus, for an attack)."""
        self.order = order
        if order == "attack":
            self.focus = focus

    def _resolve_proposal(self, how: str, latency: float | None = None) -> None:
        """Close the pending proposal as accepted, vetoed, auto (executed) or expired."""
        pr = self.proposal
        if pr is None:
            return
        self.proposal = None
        st = self.proposal_stats
        # Count the outcome on the field of the same name (how == "auto" counts as auto_executed).
        name = "auto_executed" if how == "auto" else how
        setattr(st, name, getattr(st, name) + 1)
        if latency is not None and how in ("accepted", "vetoed"):
            st.latencies.append(latency)
        self.world.events.emit("squadProposalResolved", {"command": pr.order, "how": how, "latency": latency})

    def _recommend(self) -> dict[str, Any] | None:
        """Return the adaptive policy's recommendation {order, focus}.

        None if it matches the current order.
        """
        lead = self.leader.position
        hostiles = self._picture(self.world.hostiles_of(self.leader.team))
        # Dead-time compensation: with re-tasking delay τ, start screening a swarm leadSpeed·τ earlier.
        trigger = (
            self.swarm_trigger
            + self.retask_lead_speed * max(0, self.retask_delay)
            + (self.defend_trigger_extra if self.order == "defend" else 0)
        )
        swarm = len([h for h in hostiles if h.kind == "locust" and h.position.distance_to(lead) < trigger])
        raiders = [h for h in hostiles if h.kind != "locust"]
        focus = None
        # Shifted first swarm decision (screen_at): suppress it before the set time, force it at that time.
        shifted = self.screen_at is not None
        # (0.01 s tolerance: screen_at is given to 0.01 s, less than one 1/60 s step)
        early = (
            shifted
            and self.world.time >= self.screen_at - 0.01  # type: ignore[operator]
            and any(h.kind == "locust" for h in hostiles)
        )
        # Hysteresis (swarm_exit H > 0): once screening, keep screening while any locust is within trigger +
        # H.
        stay = (
            self.swarm_exit > 0
            and self.order == self.swarm_response
            and any(
                h.kind == "locust" and h.position.distance_to(lead) < trigger + self.swarm_exit
                for h in hostiles
            )
        )
        swarm_now = early if shifted else (swarm >= 4 or stay)
        if not hostiles:
            order = "formUp"
        elif swarm_now:
            order = self.swarm_response
        elif self.pilot_target is not None and self.pilot_target.alive and self.pilot_target.kind != "locust":
            order = "attack"
            focus = self.pilot_target
        elif raiders and len(raiders) <= len(self.alive):
            order = "attack"
        else:
            order = "defend"
        if order != self.order or (focus is not None and focus is not self.focus):
            return {"order": order, "focus": focus}
        return None

    def _raider_within(self, r: float) -> bool:
        """Return True if the automation's picture holds a raider within r m of the leader.

        A raider is any non-locust hostile.
        """
        lead = self.leader.position
        return any(
            h.kind != "locust" and h.position.distance_to(lead) < r
            for h in self._picture(self.world.hostiles_of(self.leader.team))
        )

    def _swarm_in_sight(self, n: int = 1) -> bool:
        """Return True if the automation's picture holds at least n locusts near the leader.

        Near: within track_range.
        """
        lead = self.leader.position
        pic = self._picture(self.world.hostiles_of(self.leader.team))
        return (
            len([h for h in pic if h.kind == "locust" and h.position.distance_to(lead) < self.track_range])
            >= n
        )

    def _update_forward(self) -> None:
        """Return which defending drones hold forward-escort screen stations now.

        A map drone → index (only with forward_escort > 0).
        """
        self._forward.clear()
        if not self.forward_escort > 0 or self.order != "defend" or not self._swarm_in_sight(4):
            return
        a = self.alive
        n = npmath.ceil(self.forward_escort * len(a))
        for j, d in enumerate(a[:n]):
            self._forward[d] = j
        self.forward_updates += 1  # diagnostic: 0.5 s updates with a forward escort out

    def _screening(self, drone: Ship, b: Message | None = None) -> bool:
        """Return whether a drone acts as a screen.

        Screen order, or a forward-escort drone whose task is defend.
        """
        if b is None:
            b = self.task_of(drone)
        return b.order == "screen" or (drone in self._forward and b.order == "defend")

    def _automate(self) -> None:
        """Run the automation at the configured level."""
        now = self.world.time
        pr = self.proposal
        if pr is not None:
            if self.autonomy == "veto" and now >= pr.deadline:
                self._resolve_proposal("auto")
                self._apply(pr.order, pr.focus)
                self.auto_decisions += 1
                self._publish()
                self.world.events.emit(
                    "squadAuto", {"command": pr.order, "formation": self.formation, "target": pr.focus}
                )
            elif self.autonomy == "consent" and now >= pr.deadline:
                self._resolve_proposal("expired")
            return
        if self.override_timer > 0:
            return
        rec = self._recommend()
        if rec is None:
            return
        if self.autonomy == "adaptive":
            # Opening hold: its clock starts when an attack is first recommended, even while decision 1 is
            # held.
            escorting = (
                self.opening_hold_mode == 4 and self._opening_t0 is not None and self.order == "defend"
            )
            fresh = not self.auto_decisions or (
                self.opening_hold_mode >= 2 and (self.order == "formUp" or escorting)
            )
            merged = self.opening_hold_mode != 3 or self._raider_within(self.opening_hold_range)
            opening = (
                self.opening_hold > 0
                and fresh
                and merged
                and rec["order"] == "attack"
                and not (self.opening_hold_mode >= 1 and self._swarm_in_sight())
            )
            if opening and self._opening_t0 is None:
                self._opening_t0 = now
            dd = self.delay_decision
            if dd and self.auto_decisions + 1 == dd["k"] and now < dd["until"] - 0.01:
                return  # decision k held back
            if opening and now < self._opening_t0 + self.opening_hold - 0.01:  # type: ignore[operator]
                if self.opening_hold_mode == 4 and self.order == "formUp":  # mode 4: escort meanwhile
                    self._apply("defend", None)
                    self.auto_decisions += 1
                    self._publish()
                    self.world.events.emit(
                        "squadAuto", {"command": "defend", "formation": self.formation, "target": None}
                    )
                return
            if (
                self.hold_adapt["enabled"]
                and self._op_order
                and self.order == self._op_order
                and rec["order"] != self.order
            ):
                self._reverted = Reverted(self.order, self.world.time)
            if rec["order"] != self.order:
                self._op_order = None
            if rec["order"] == self.swarm_response:
                self.screen_at = None  # only the first swarm decision is shifted
            self._opening_t0 = None  # a later opening (mode 2) starts its own clock
            self._apply(rec["order"], rec["focus"])
            self.auto_decisions += 1
            self._publish()
            self.world.events.emit(
                "squadAuto", {"command": rec["order"], "formation": self.formation, "target": rec["focus"]}
            )
        else:
            window = self.veto_window if self.autonomy == "veto" else self.consent_window
            self.proposal = Proposal(rec["order"], rec["focus"], now, now + window)
            self.proposal_stats.proposed += 1
            self.world.events.emit(
                "squadProposal", {"command": rec["order"], "target": rec["focus"], "mode": self.autonomy}
            )

    def _hold_command(self) -> None:
        """Adaptive override hold.

        Re-issuing an order the automation reverted, within `window` s, means the operator insists: the hold
        is multiplied by `factor`. Not re-issuing it divides it (_hold_evidence; dwell-time model,
        RESEARCH_NOTES §2.12).
        """
        a = self.hold_adapt
        r = self._reverted
        # Insist = the reverted order is re-issued within the window; other orders in between are not
        # evidence.
        if r is not None and self.world.time - r.t <= a["window"] and self.order == r.order:
            self._hold_evidence(True)
        self._op_order = self.order
        self.override_timer = self.hold_now

    def _hold_evidence(self, insist: bool) -> None:
        """Lengthen (insist) or shorten the adaptive hold within its bounds."""
        a = self.hold_adapt
        self.hold_now = (
            min(a["max"], self.hold_now * a["factor"])
            if insist
            else max(a["min"], self.hold_now / a["factor"])
        )
        self.hold_stats["insist" if insist else "noise"] += 1
        self.hold_stats["min"] = min(self.hold_stats["min"], self.hold_now)
        self.hold_stats["max"] = max(self.hold_stats["max"], self.hold_now)
        self._reverted = None

    def step(self, dt: float) -> None:
        """Advance the wing one tick.

        Every tick: comms, re-tasking, near misses. Every 0.5 s: the automation, threat axis, split screen and
        target assignment.
        """
        if self._reverted is not None and self.world.time - self._reverted.t > self.hold_adapt["window"]:
            self._hold_evidence(False)
        # Every tick: bookkeeping, the radio net, re-tasking dead time and near-miss counting.
        self.order_time[self.order] += dt
        if self.order != "screen":
            self._screen_since = None
        elif self._screen_since is None:
            self._screen_since = self.world.time
        self.override_timer = max(0, self.override_timer - dt)
        self.net.step(dt, self.leader, self.drones, self.message)
        if self.retask_delay > 0:
            self._update_tasks()
        self._track_near_misses()
        # The decision layer (automation, threat axis, split screen, target assignment) runs at 2 Hz.
        self._assign_timer -= dt
        if self._assign_timer > 0:
            return
        self._assign_timer = 0.5
        if self.autonomy != "manual":
            self._automate()
        self.assignments.clear()
        if not self.leader.alive:
            return
        hostiles = self.world.hostiles_of(self.leader.team)
        picture = self._picture(hostiles)  # tracks (optional) for the automation's situation picture
        self._update_threat_axis(picture)
        self._update_screen_split(picture)
        self._assign_reserve()
        self._update_forward()
        drones = self.alive
        if not hostiles or not drones:
            return
        lead = self.leader.position

        def nearest_to_leader() -> Ship:
            """Return the hostile nearest the leader (ties: the later one, as the JavaScript's reduce)."""
            # Ties go to the later hostile (`not a < b`), as the JavaScript's reduce does.
            best = hostiles[0]
            for b in hostiles[1:]:
                if not best.position.distance_to_squared(lead) < b.position.distance_to_squared(lead):
                    best = b
            return best

        threats: list[Ship] | None = None
        defenders = 0
        # Each drone fights according to the order it believes in (its task), which can lag the operator's
        # intent over a degraded radio.
        for d in drones:
            b = self.task_of(d)
            if b.order == "attack":
                if b.focus is not None and b.focus.alive:
                    f = b.focus
                # The squad's focus only counts for drones that hold the current order version.
                elif self.focus is not None and self.focus.alive and b.version == self.version:
                    f = self.focus
                else:
                    f = nearest_to_leader()
                self.assignments[d] = f
            elif self._screening(d, b):
                # Engage the nearest threat that has come within reach of this drone's screen slot.
                slot = self.slot_for(d, _c)
                best = None
                bd: float = 420 * 420
                for h in hostiles:
                    if h.position.distance_to(lead) > 1100:
                        continue
                    dd = h.position.distance_to_squared(slot)
                    taken = npmath.count([x is h for x in self.assignments.values()])
                    # Spread the screen: each drone already assigned to a hostile adds 80% to its squared
                    # distance for the next drone.
                    score = dd * (1 + taken * 0.8)
                    if dd < 420 * 420 and score < bd:
                        bd = score
                        best = h
                if best is not None:
                    self.assignments[d] = best
            elif b.order == "defend":
                # Defend: hostiles near the leader (within defend_radius) or targeting it, nearest first,
                # shared round-robin among the defenders.
                if threats is None:
                    threats = sorted(
                        (
                            h
                            for h in hostiles
                            if h.position.distance_to(lead) < self.defend_radius
                            or (
                                h.controller is not None
                                and getattr(h.controller, "target", None) is self.leader
                            )
                        ),
                        key=lambda h: h.position.distance_to_squared(lead),
                    )
                if threats:
                    self.assignments[d] = threats[defenders % len(threats)]
                    defenders += 1
        if self.order == "attack" and self.focus is not None and not self.focus.alive:
            self.focus = None

    def status(self) -> dict[str, Any]:
        """Return a summary for displays."""
        pr = self.proposal
        return {
            "alive": len(self.alive),
            "total": len(self.drones),
            "order": self.order,
            "label": ORDERS[self.order]["label"],
            "formation": self.formation,
            "engaged": len(self.assignments),
            "autonomy": self.autonomy,
            "override": self.override_timer,
            "synced": self.synced,
            "comms": self.net.mode,
            "inflight": len(self.net.inflight),
            "proposal": {
                "order": pr.order,
                "label": ORDERS[pr.order]["label"],
                "remaining": max(0, pr.deadline - self.world.time),
            }
            if pr is not None
            else None,
        }
