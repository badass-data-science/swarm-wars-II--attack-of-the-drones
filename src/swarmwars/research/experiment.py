"""Headless experiment runner, the Swarm Lab (port of src/research/Experiment.js).

Runs complete engagements with no rendering: an AI proxy flies the crewed leader, a drone squad follows an
order or automation level, and raiders (and locust swarms) attack. ``create_trial(opts)`` takes the
JavaScript's option names (camelCase, as in Swarm Lab queries) and returns a Trial; ``Trial.result()`` gives
the same per-trial metrics, in the same key order, as ``createTrial(...).result()``, so ``js_json`` of it is
byte-identical to the JavaScript's JSON.

Also here, as in the JavaScript: SWEEPABLE (the parameters the lab can sweep), the simulated operators, and
the statistics helpers (Wilson interval, McNemar exact test, paired t-intervals).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import Any

import numpy as np
from scipy import stats

from ..ai.fighter_ai import FighterAI
from ..combat.weapons import LaserCannons
from ..config import CONFIG
from ..core import npmath
from ..core.jsnum import js_round, to_fixed
from ..core.vec import Vec3
from ..core.world import World
from ..entities.ship import Ship
from ..flight.flight_model import Controls
from ..game.factory import create_drone, create_locust, create_raider
from ..swarm.flock import Flock
from ..swarm.metrics import order_parameters
from ..swarm.squad import Squad
from ..world.environment import shared_obstacles
from .replay import ReplayController, controls_row
from .version import sim_version

_v = Vec3()
INF = npmath.INF


def _centroid(out: Vec3, ships: list[Ship]) -> Vec3:
    """Set out to the mean position of ships (at least one) and return it.

    NumPy sums the N × 3 positions down axis 0, adding the rows in order as the hand-written loop did, and the
    sum is scaled by 1/N as before, so the result is bit-identical to it.
    """
    total = np.array([(s.position.x, s.position.y, s.position.z) for s in ships]).sum(axis=0)
    return out.set(*(total * (1 / len(ships))).tolist())


def _fx(x: float, digits: int) -> float:
    """Return ``+x.toFixed(digits)``."""
    return float(to_fixed(x, digits))


def _comms_over(o: dict[str, Any], **set_: Any) -> None:
    """Merge comms overrides as the loss/latency/range sweeps do.

    Relay is on; other fields keep their defaults unless set.
    """
    co = dict(o.get("commsOver") or {})
    base = {
        k: co[k] if co.get(k) is not None else dflt
        for k, dflt in (("range", 1200), ("latency", 0.6), ("loss", 0.15))
    }
    out = {**co}
    for k, v in set_.items():
        out[k] = v
    out["relay"] = True
    for k in ("range", "latency", "loss"):
        if k not in set_:
            out[k] = base[k]
    o["commsOver"] = out


def _pick(options: list[Any], v: float) -> Any:
    """Return JavaScript's ``options[v] || null`` for a numeric index v."""
    if v == int(v) and 0 <= v < len(options):
        return options[int(v)] or None
    return None


def _split(o: dict[str, Any], threat: dict[str, Any] | None = None) -> None:
    """Turn on the threat-aware split (helper for the split sweeps)."""
    o["screenSplit"] = True
    o["screenSplitMin"] = 0
    o["screenSplitRule"] = "threat"
    if threat is not None:
        o["splitThreat"] = threat


def _split_rule(o: dict[str, Any], v: float) -> None:
    """Set the screen-split options in o for a `splitRule` sweep value.

    0 single, 1 always split, 2 gate 4/disk, 3 threat-aware, 4 urgency, 5 map rule, 6 latched.
    """
    o["screenSplit"] = v >= 1
    o["screenSplitMin"] = 4 if v == 2 else 0
    o["screenSplitRule"] = "threat" if v >= 3 else "proportional"
    if v == 4:
        o["splitThreat"] = {"minShare": 0, "minN": 1, "overlap": INF, "horizon": INF, "newContact": 0}
    if v == 5:
        o["splitThreat"] = {"minGroups": 3, "minDrones": 8}
    if v == 6:
        o["splitThreat"] = {"minGroups": 3, "minDrones": 8, "latch": True}


def _split_field(field: str) -> Callable[[dict[str, Any], float], None]:
    """Return an apply function that sets splitThreat[field] to v (0 if v ≤ 0).

    It turns on the threat-aware split first, unless a split is on.
    """

    def apply(o: dict[str, Any], v: float) -> None:
        """Turn on the threat-aware split if no split is on, then set splitThreat[field] (0 if v ≤ 0)."""
        if not o.get("screenSplit"):
            o["screenSplit"] = True
            o["screenSplitMin"] = 0
            o["screenSplitRule"] = "threat"
        o["splitThreat"] = {**(o.get("splitThreat") or {}), field: v if v > 0 else 0}

    return apply


def _set(key: str, f: Callable[[float], Any] = lambda v: v) -> Callable[[dict[str, Any], float], None]:
    """Return an apply function setting o[key] = f(v)."""

    def apply(o: dict[str, Any], v: float) -> None:
        """Set option `key` to f(v)."""
        o[key] = f(v)

    return apply


def _merge(
    key: str, field: str, f: Callable[[float], Any] = lambda v: v
) -> Callable[[dict[str, Any], float], None]:
    """Return an apply function setting o[key] = {...o[key], field: f(v)}."""

    def apply(o: dict[str, Any], v: float) -> None:
        """Set `field` of the dict option `key` to f(v), keeping its other fields."""
        o[key] = {**(o.get(key) or {}), field: f(v)}

    return apply


SWEEPABLE: dict[str, dict[str, Any]] = {
    "loss": {"label": "packet loss (0–1)", "apply": lambda o, v: _comms_over(o, loss=v)},
    "latency": {"label": "latency per hop (s)", "apply": lambda o, v: _comms_over(o, latency=v)},
    "range": {"label": "radio range (m)", "apply": lambda o, v: _comms_over(o, range=v)},
    "droneG": {"label": "drone G-limit (g)", "apply": _set("droneGLimit")},
    "drones": {"label": "drone count", "apply": _set("drones")},
    "raiderSkill": {"label": "raider skill (0–1)", "apply": _set("raiderSkill")},
    "locusts": {"label": "locust swarm size", "apply": _set("locusts")},
    "opLatency": {"label": "operator response latency, median (s)", "apply": _set("opLatency")},
    "opAccept": {"label": "operator approval probability", "apply": _set("opAccept")},
    "flak": {"label": "drone flak (0 = off, 1 = on)", "apply": _set("flak", bool)},
    "screenRange": {"label": "screen range from leader (m)", "apply": _set("screenRange")},
    "screenSpacing": {"label": "screen disk spacing (m)", "apply": _set("screenSpacing")},
    "screenHold": {"label": "two-stage screen: hold range (m)", "apply": _set("screenHold")},
    "screenContractAfter": {
        "label": "two-stage screen: contract after (s)",
        "apply": _set("screenContractAfter"),
    },
    "swarmAxes": {"label": "swarm attack axes (groups)", "apply": _set("swarmAxes")},
    "swarmSpread": {"label": "swarm axes azimuth spread (deg)", "apply": _set("swarmSpread")},
    "swarmRange": {
        "label": "swarm launch point z = −value (m; default 1500); distance from the leader ≈ value + 800",
        "apply": _set("swarmRange"),
    },
    "swarmStagger": {"label": "swarm group arrival stagger (s)", "apply": _set("swarmStagger")},
    "screenSplit": {"label": "split screen across threat axes (0/1)", "apply": _set("screenSplit", bool)},
    "splitRule": {
        "label": "split rule: 0 single, 1 always split, 2 gate 4/disk, 3 threat-aware, 4 urgency allocation "
        "only, 5 map rule, 6 map rule latched",
        "apply": _split_rule,
    },
    "splitFilter": {
        "label": (
            "threat-aware split filters as a bitmask: +1 size, +2 horizon, +4 overlap; 0 = urgency, 7 = "
            "threat-aware"
        ),
        "apply": lambda o, v: _split(
            o,
            {
                "minShare": 0.2 if int(v) & 1 else 0,
                "minN": 4 if int(v) & 1 else 1,
                "horizon": 15 if int(v) & 2 else INF,
                "overlap": 6 if int(v) & 4 else INF,
                "newContact": 0,
            },
        ),
    },
    "splitHorizon": {
        "label": "urgency split, cover only groups due within H s (≥ 1000 = no limit)",
        "apply": lambda o, v: _split(
            o,
            {
                "minShare": 0,
                "minN": 1,
                "overlap": INF,
                "newContact": 0,
                **(o.get("splitThreat") or {}),
                "horizon": INF if v >= 1000 else v,
            },
        ),
    },
    "splitOverlap": {
        "label": "urgency split, cover only groups due within W s of the first (≥ 1000 = no limit)",
        "apply": lambda o, v: _split(
            o,
            {
                "minShare": 0,
                "minN": 1,
                "horizon": INF,
                "newContact": 0,
                **(o.get("splitThreat") or {}),
                "overlap": INF if v >= 1000 else v,
            },
        ),
    },
    "splitLate": {
        "label": "late release: a later group also gets a disk once within L s of arriving (0 = off)",
        "apply": lambda o, v: _split(
            o,
            {
                "minShare": 0,
                "minN": 1,
                "horizon": INF,
                "overlap": INF,
                "newContact": 0,
                **(o.get("splitThreat") or {}),
                "late": v if v > 0 else -INF,
            },
        ),
    },
    "splitNewContact": {
        "label": (
            "new contact: a group appearing > G s after the first contact gets a disk"
            " (0 = off; with no split set, any value also turns on the threat-aware split)"
        ),
        "apply": _split_field("newContact"),
    },
    "splitNewAxis": {
        "label": (
            "new axis: a cluster > θ° from every cluster at the first split is a new contact"
            " (0 = off; with no split set, any value also turns on the threat-aware split)"
        ),
        "apply": _split_field("newAxis"),
    },
    "contactRange": {
        "label": "new-contact timing: range within which locusts count as seen (m)",
        "apply": _set("contactRange"),
    },
    "screenPolicy": {
        "label": "fixed screen policy: 1 urgency, 2 threat-aware, 3 single (0 = none)",
        "apply": _set("screenPolicy", lambda v: _pick([None, "urgency", "threat", "single"], v)),
    },
    "switchOperator": {
        "label": "simulated mid-fight policy switcher: 0 none, 1 new wave, 2 damage ≥ 60, 3 erratic",
        "apply": _set("switchOperator"),
    },
    "trackRange": {
        "label": "wing sensor range for the threat axis and split clustering (m)",
        "apply": _set("trackRange"),
    },
    "sensorDelay": {
        "label": "split-screen sensor: mean detection delay per locust (s)",
        "apply": _set("sensorDelay"),
    },
    "splitMinN": {
        "label": "urgency split, cover only groups of ≥ N locusts",
        "apply": lambda o, v: _split(
            o, {"minShare": 0, "minN": v, "overlap": INF, "horizon": INF, "newContact": 0}
        ),
    },
    "droneValue": {
        "label": "value-of-drones split: λ = pilot damage points per drone",
        "apply": lambda o, v: o.update(
            screenSplit=True, screenSplitMin=0, screenSplitRule="value", droneValue=v
        ),
    },
    "valueBands": {
        "label": "value-of-drones selector bands: 3 or 4",
        "apply": _merge("droneValueModel", "breaks", lambda v: [6.5, 20.5, 36.5] if v >= 4 else [6.5, 21]),
    },
    "droneValueThreshold": {
        "label": "value-of-drones per-group threshold rule (ablation): λ",
        "apply": lambda o, v: o.update(
            screenSplit=True, screenSplitMin=0, screenSplitRule="valueThreshold", droneValue=v
        ),
    },
    "trackPeriod": {
        "label": "automation sensor: track scan period (s; 0 = perfect)",
        "apply": _set("trackPeriod"),
    },
    "trackNoise": {
        "label": "automation sensor: track position noise per axis (m)",
        "apply": _set("trackNoise"),
    },
    "openingHoldMode": {"label": "opening hold mode 0–4", "apply": _set("openingHoldMode")},
    "defendTriggerExtra": {
        "label": "tempo counter: from defend, screen a swarm this many m earlier",
        "apply": _set("defendTriggerExtra"),
    },
    "forwardEscort": {
        "label": "forward escort: share of defending drones on screen stations",
        "apply": _set("forwardEscort"),
    },
    "maxAxes": {"label": "split screen: most bearing clusters", "apply": _set("maxAxes")},
    "screenReserve": {
        "label": "split screen: drones kept out of a split as a reserve",
        "apply": _set("screenReserve"),
    },
    "splitEarlyAt": {
        "label": "early-split feint (feintMode 3): waypoint fraction",
        "apply": _set("splitEarlyAt"),
    },
    "swarmExit": {
        "label": "swarm-trigger hysteresis H (m; default 300; 0 = off)",
        "apply": _set("swarmExit"),
    },
    "openingHoldRange": {"label": "opening hold mode 3: raider range (m)", "apply": _set("openingHoldRange")},
    "openingHold": {"label": "opening hold (s; default 6; 0 = off)", "apply": _set("openingHold")},
    "feintMode": {
        "label": "feint: 0 weakest disk, 1 gap, 2 attack the screen, 3 split early",
        "apply": _set("feintMode"),
    },
    "feint": {
        "label": "orienting enemy: re-route this many s after the split forms (< 0 = off)",
        "apply": _set("feint"),
    },
    "splitCommit": {"label": "split commitment (0/1)", "apply": _set("splitCommit", bool)},
    "swarmSideShare": {"label": "share of locusts in the last (side) group", "apply": _set("swarmSideShare")},
    "swarmMainShare": {"label": "share of locusts in the main group", "apply": _set("swarmMainShare")},
    "splitGate": {
        "label": "split gate: −1 single screen, 0 always split, N min drones per disk",
        "apply": lambda o, v: o.update(screenSplit=v >= 0, screenSplitMin=max(0, v)),
    },
    "safety": {"label": "drone safety layer around leader (0/1)", "apply": _merge("safety", "enabled", bool)},
    "safetyRadius": {"label": "safety keep-out radius (m)", "apply": _merge("safety", "radius")},
    "holdFire": {
        "label": "hold fire when leader near line of fire (0/1)",
        "apply": _merge("safety", "holdFire", bool),
    },
    "overrideHold": {"label": "override hold (s)", "apply": _set("overrideHold")},
    "retaskDelay": {"label": "re-tasking delay τ (s)", "apply": _set("retaskDelay")},
    "adaptiveHold": {"label": "adaptive override hold (0/1)", "apply": _set("adaptiveHold", bool)},
    "retaskLead": {"label": "dead-time compensation lead (m/s; default 230)", "apply": _set("retaskLead")},
    "overrideOperator": {
        "label": "simulated override operator: 0 none, 1 panicky, 2 random, 3 anticipatory",
        "apply": _set(
            "overrideOperator", lambda v: _pick(["none", "panic", "random", "anticipate"], v) or "none"
        ),
    },
    "startOrder": {
        "label": "adaptive wing's starting order: 0 defend, 1 form up",
        "apply": _set("startOrder"),
    },
    "raiderDelay": {"label": "raiders arrive this many s after the start", "apply": _set("raiderDelay")},
    "swarmDelay": {"label": "swarm arrives this many s after the start", "apply": _set("swarmDelay")},
    "shipCollisions": {"label": "ship–ship collisions (0/1)", "apply": _set("shipCollisions", bool)},
    "flockSnapshot": {
        "label": "locust boids from one start-of-tick snapshot, vectorized (0/1; default 1; 0 = sequential)",
        "apply": _set("flockSnapshot", bool),
    },
    "boidsSnapshot": {
        "label": "both flockSnapshot and wingSnapshot (0/1)",
        "apply": lambda o, v: o.update(flockSnapshot=bool(v), wingSnapshot=bool(v)),
    },
    "wingSnapshot": {
        "label": "drone formation separation from a start-of-tick snapshot, vectorized (0/1; default 1)",
        "apply": _set("wingSnapshot", bool),
    },
}


class OverrideOperator:
    """Simulated operator who overrides an adaptive wing (management by exception).

    Each override is a squad command; the automation then stays suppressed for overrideHold s. Reaction
    latency lognormal (median `latency` s, σ = 0.5), own stream. Types: panic ("cover me": Defend when the
    leader is hit), random (a uniformly random command at Poisson rate `rate`), anticipate (Screen once ≥ 4
    locusts are within `early` m; Attack once none is within early + 400 m while screening).
    """

    def __init__(
        self,
        world: World,
        squad: Squad,
        leader: Ship,
        *,
        type: str,
        latency: float = 1.5,
        rate: float = 1 / 15,
        early: float = 2600,
        arms: dict[int, Any] | None = None,
    ) -> None:
        """Create the operator for the wing squad led by leader.

        type: 'panic', 'random' or 'anticipate'. latency: median reaction time (s). rate: random overrides per
        second. early: range (m) at which the anticipating operator screens. arms: counterfactual arms by
        override index ({k: 'suppress' or hold s}).
        """
        self.world, self.squad, self.leader, self.type = world, squad, leader, type
        self.latency, self.rate, self.early = latency, rate, early
        self.rng = world.stream("overrideOperator")
        self.pending: dict[str, Any] | None = None
        self.hit = False
        self.overrides = 0
        # Counterfactual arms for trust calibration: {k: 'suppress' | hold s} for the episode starting at
        # attempt k.
        self.arms = arms or {}
        self.attempts = 0
        self.suppressed = 0
        self.log: list[dict[str, Any]] = []
        self.episode: dict[str, Any] | None = None
        self.next_random = self._exp()

        def on_damaged(p: dict[str, Any]) -> None:
            """Note that the leader was hit (the panic operator reacts on its next step)."""
            if p["ship"] is leader:
                self.hit = True

        world.events.on("shipDamaged", on_damaged)

    def _exp(self) -> float:
        """Return an exponential interval at the random-override rate."""
        return -npmath.log(max(1e-12, self.rng.next())) / self.rate

    def _lat(self) -> float:
        """Return a lognormal reaction latency."""
        u1 = max(1e-12, self.rng.next())
        u2 = self.rng.next()
        return self.latency * npmath.exp(
            0.5 * npmath.sqrt(-2 * npmath.log(u1)) * npmath.cos(2 * npmath.PI * u2)
        )

    def _press(self, cmds: list[str]) -> None:
        """Issue an override (unless its counterfactual arm suppresses it) and log it."""
        k = self.attempts
        self.attempts += 1
        sq, lp, t, key = self.squad, self.leader.position, self.world.time, "+".join(cmds)
        # An arm applies to the whole override episode: override k and any repeat of the same order within 20
        # s.
        ep = self.episode
        if ep is not None and ep["key"] == key and t < ep["until"]:
            arm = ep["arm"]
        else:
            arm = self.arms.get(k)
            self.episode = {"key": key, "until": t + 20, "arm": arm} if arm is not None else None
        near = len(
            [
                h
                for h in self.world.hostiles_of("blue")
                if h.kind == "locust" and h.position.distance_to(lp) < 2500
            ]
        )
        self.log.append(
            {
                "k": k,
                "tick": self.world.tick,
                "t": _fx(self.world.time, 2),
                "cmds": cmds,
                "orderBefore": sq.order,
                "locustsNear": near,
                "hullBefore": _fx(self.leader.hull, 1),
                "arm": arm,
            }
        )
        if arm == "suppress":
            self.suppressed += 1
            return
        for c in cmds:
            sq.command(c, None)
        self.log[-1]["orderAfter"] = sq.order
        if isinstance(arm, int | float) and not isinstance(arm, bool):
            sq.override_timer = arm
        self.overrides += 1

    def step(self) -> None:
        """React to the situation (one tick)."""
        t, sq = self.world.time, self.squad
        if not self.leader.alive:
            return
        p = self.pending
        if p is not None:
            if t >= p["at"]:
                self.pending = None
                if p["when"]():
                    self._press(p["cmds"]())
            return
        if self.type == "panic":
            if self.hit and sq.order != "defend":
                self.pending = {
                    "at": t + self._lat(),
                    "when": lambda: sq.order != "defend",
                    "cmds": lambda: ["squadDefend"],
                }
            self.hit = False
        elif self.type == "random":
            if t >= self.next_random:
                c = ["squadAttack", "squadDefend", "squadFormUp", "squadRecall"][
                    npmath.floor(self.rng.next() * 4)
                ]
                self._press([c])
                self.next_random = t + self._exp()
        elif self.type == "anticipate":
            lp = self.leader.position
            loc = [h for h in self.world.hostiles_of("blue") if h.kind == "locust"]
            near = len([h for h in loc if h.position.distance_to(lp) < self.early])
            if near >= 4 and sq.order != "screen":
                self.pending = {
                    "at": t + self._lat(),
                    "when": lambda: sq.order != "screen",
                    "cmds": lambda: ["squadDefend"]
                    if sq.order == "defend"
                    else ["squadDefend", "squadDefend"],
                }
            elif (
                sq.order == "screen"
                and not any(h.position.distance_to(lp) < self.early + 400 for h in loc)
                and self.world.hostiles_of("blue")
            ):
                self.pending = {
                    "at": t + self._lat(),
                    "when": lambda: sq.order == "screen",
                    "cmds": lambda: ["squadAttack"],
                }


class ScriptedOperator:
    """Replays recorded operator orders open-loop: each entry {tick, cmds} is issued at that tick.

    `hold` (s) replaces the hold of every replayed order; None keeps the squad's own.
    """

    def __init__(
        self, world: World, squad: Squad, script: list[dict[str, Any]], hold: float | None = None
    ) -> None:
        """Create the operator from a script of {tick, cmds}; hold (s) overrides each order's hold."""
        self.world, self.squad, self.script, self.hold = world, squad, script, hold
        self.i = 0
        self.overrides = 0
        self.log: list[dict[str, Any]] = []

    def step(self) -> None:
        """Issue the orders due this tick."""
        tk, sq = self.world.tick, self.squad
        while self.i < len(self.script) and self.script[self.i]["tick"] <= tk:
            e = self.script[self.i]
            self.i += 1
            if e["tick"] < tk:
                continue
            for c in e["cmds"]:
                sq.command(c, None)
            if self.hold is not None:
                sq.override_timer = self.hold
            self.overrides += 1
            self.log.append({"k": self.overrides - 1, "tick": tk, "cmds": e["cmds"]})


class PolicySwitcher:
    """Simulated pilot who switches the screen policy mid-fight (FINDINGS §30).

    Modes: 1 new wave → urgency; 2 pilot damage ≥ 60 → urgency; 3 erratic (random other policy at exponential
    intervals, mean 15 s).
    """

    def __init__(self, world: World, squad: Squad, damage_taken: Callable[[], float], kind: int) -> None:
        """Create the switcher; damage_taken returns the leader's damage so far; kind is the rule (1–3)."""
        self.world, self.squad, self.damage_taken, self.kind = world, squad, damage_taken, kind
        self.seen: set[Ship] = set()
        self.rng = world.stream("switcher")
        self.next = self._interval()

    def _interval(self) -> float:
        """Return an exponential interval, mean 15 s."""
        return -15 * npmath.log(1 - self.rng.next())

    def step(self) -> None:
        """Switch policy if this tick calls for it."""
        sq, t = self.squad, self.world.time
        if self.kind == 1:
            fresh = False
            for s in self.world.ships:
                if s.kind == "locust" and s not in self.seen:
                    self.seen.add(s)
                    if t > 1:
                        fresh = True
            if fresh:
                sq.set_screen_policy("urgency")
        elif self.kind == 2:
            if self.damage_taken() >= 60:
                sq.set_screen_policy("urgency")
        elif self.kind == 3 and t >= self.next:
            others = [p for p in ("urgency", "threat", "single") if p != sq.screen_policy]
            sq.set_screen_policy(others[npmath.floor(self.rng.next() * len(others))])
            self.next = t + self._interval()


class FeintPlanner:
    """An orienting enemy (FINDINGS §31–33) that re-routes one locust group once.

    Locust group `group`, `delay` s after the wing's split screen has formed, re-routes through the weakest
    other disk (mode 0), the gap between disks (1), attacks the screen (2), or (mode 3) splits early, half via
    a bisector waypoint, at once. It decides once.
    """

    def __init__(
        self,
        world: World,
        squad: Squad,
        leader: Ship,
        group: int,
        delay: float,
        mode: float = 0,
        early_at: float = 0.6,
    ) -> None:
        """Create the planner for locust group `group`; delay, mode and early_at as in the class docstring."""
        self.world, self.squad, self.leader, self.group, self.delay = world, squad, leader, group, delay
        self.mode, self.early_at = mode, early_at
        self.retag: Callable[[Ship], None] | None = None  # diagnostic hook for the early-split half
        self.since: float | None = None
        self.fired_at: float | None = None
        self._via = Vec3()

    def _set_via(self, ships: list[Ship], u: Vec3, r: float) -> None:
        """Route ships via leader + u·r (recomputed when read, as the JavaScript closure)."""

        def via() -> Vec3:
            """Return the waypoint r m from the leader along u, following the leader as it moves."""
            return self._via.copy(self.leader.position).add_scaled_vector(u, r)

        for s in ships:
            if s.controller is not None:
                s.controller.via = via

    def step(self) -> None:
        """Decide (once) when the conditions are met."""
        if self.fired_at is not None:
            return
        sq, t = self.squad, self.world.time
        if self.mode == 3:
            self._split_early(t)
            return
        if len(sq.screen_axes) >= 2:
            if self.since is None:
                self.since = t
        else:
            self.since = None
        if self.since is None or t - self.since < self.delay:
            return
        mine = [s for s in self.world.ships if s.alive and s.swarm_group == self.group]
        if not mine:
            return
        c = _centroid(Vec3(), mine).sub(self.leader.position).normalize()  # the group's own bearing
        if self.mode == 2:
            for s in mine:
                if s.controller is not None:
                    s.controller.prey_drones = True
                    s.controller.retarget = 0
            self.fired_at = _fx(t, 2)
            return
        if self.mode == 1:
            axes = [u.clone().normalize() for u in sq.screen_axes]
            best = None
            best_min = -INF
            for i in range(len(axes)):
                for j in range(i + 1, len(axes)):
                    b = axes[i].clone().add(axes[j])
                    if b.length_sq() < 0.01:
                        continue
                    b.normalize()
                    min_angle = min(npmath.acos(max(-1, min(1, u.dot(b)))) for u in axes)
                    if min_angle > best_min:
                        best_min = min_angle
                        best = b
            if best is None:
                return
            self._set_via(mine, best, sq.screen_range_now() + 100)
            self.fired_at = _fx(t, 2)
            return
        counts = [0] * len(sq.screen_axes)
        for g in sq._screen_group.values():
            if g.k >= 0:  # (the JavaScript counts reserve drones under key −1, which no disk reads)
                counts[g.k] += 1
        k = -1
        for i, u in enumerate(sq.screen_axes):
            if u.clone().normalize().dot(c) > 0.7:
                continue  # not its own disk
            if k < 0 or counts[i] < counts[k]:
                k = i
        if k < 0:
            return
        self._set_via(mine, sq.screen_axes[k].clone().normalize(), sq.screen_range_now() + 300)
        self.fired_at = _fx(t, 2)

    def _split_early(self, t: float) -> None:
        """Split the group early (mode 3): every second locust re-routes via a bisector waypoint.

        The bisector is between its bearing and the nearest other group's, at early_at of its distance from
        the pilot.
        """
        lp = self.leader.position

        def centroid(g: int) -> tuple[list[Ship], Vec3] | None:
            """Return group g's living locusts and their centroid, or None if none are left."""
            m = [s for s in self.world.ships if s.alive and s.swarm_group == g]
            return (m, _centroid(Vec3(), m)) if m else None

        own = centroid(self.group)
        if own is None:
            return
        u = own[1].clone().sub(lp).normalize()
        r = self.early_at * own[1].distance_to(lp)
        best: Vec3 | None = None
        for g in range(self.group):
            o = centroid(g)
            if o is None:
                continue
            v = o[1].clone().sub(lp).normalize()
            if best is None or v.dot(u) > best.dot(u):
                best = v
        if best is None:
            return
        b = u.clone().add(best)
        if b.length_sq() < 0.01:
            return
        b.normalize()
        half = [s for i, s in enumerate(own[0]) if i % 2 and s.controller is not None]
        self._set_via(half, b, r)
        if self.retag is not None:
            for s in half:
                self.retag(s)
        self.fired_at = _fx(t, 2)


class LeaderRecorder:
    """Records what the leader's controller outputs each tick (same format as replay recordings)."""

    def __init__(self, inner: Any) -> None:
        """Wrap the leader's controller inner, recording its controls every tick."""
        self.inner = inner
        self.controls: list[list[float]] = []

    @property
    def target(self) -> Any:
        """The inner controller's target."""
        return self.inner.target

    @property
    def state(self) -> Any:
        """The inner controller's state."""
        return self.inner.state

    def on_damaged(self, ship: Ship, source: Ship | None = None) -> None:
        """Pass damage on to the inner controller."""
        if hasattr(self.inner, "on_damaged"):
            self.inner.on_damaged(ship, source)

    def update(self, ship: Ship, dt: float) -> Controls:
        """Return the inner controller's controls, recording them."""
        c: Controls = self.inner.update(ship, dt)
        self.controls.append(controls_row(c))
        return c


class SimOperator:
    """Simulated operator for consent/veto: answers each proposal after a lognormal latency.

    Latency median `latency` s, σ = 0.5; approves with probability `accept`, else vetoes. Draws from its own
    stream.
    """

    FAMILY = {
        "attack": "squadAttack",
        "defend": "squadDefend",
        "screen": "squadDefend",
        "formUp": "squadFormUp",
        "recall": "squadRecall",
    }

    def __init__(self, world: World, squad: Squad, *, latency: float = 2.5, accept: float = 0.8) -> None:
        """Create the operator: median latency (s) and acceptance probability, on its own stream."""
        self.world, self.squad, self.latency, self.accept = world, squad, latency, accept
        self.rng = world.stream("operator")
        self.pending: dict[str, Any] | None = None

    def step(self) -> None:
        """Answer the pending proposal when its latency has passed."""
        sq, pr, t = self.squad, self.squad.proposal, self.world.time
        if pr is None:
            self.pending = None
            return
        if self.pending is None or self.pending["pr"] is not pr:
            u1 = max(1e-12, self.rng.next())
            u2 = self.rng.next()
            z = npmath.sqrt(-2 * npmath.log(u1)) * npmath.cos(2 * npmath.PI * u2)
            self.pending = {
                "pr": pr,
                "at": t + self.latency * npmath.exp(0.5 * z),
                "ok": self.rng.next() < self.accept,
            }
        if t < self.pending["at"]:
            return
        if self.pending["ok"]:
            sq.command(self.FAMILY[pr.order], pr.focus)
        else:
            sq.veto_proposal()
        self.pending = None


# Trial options and defaults (createTrial's parameters, JavaScript names).
DEFAULTS: dict[str, Any] = {
    "seed": 1,
    "drones": 0,
    "order": "defend",
    "formation": "wedge",
    "raiders": 6,
    "locusts": 0,
    "comms": "ideal",
    "commsOver": None,
    "droneGLimit": None,
    "opLatency": 2.5,
    "opAccept": 0.8,
    "flak": None,
    "raiderSkill": 0.6,
    "leaderSkill": 0.6,
    "screenRange": None,
    "screenSpacing": None,
    "screenHold": None,
    "screenContractAfter": None,
    "swarmAxes": 1,
    "swarmSpread": 360,
    "swarmStagger": 0,
    "screenSplit": False,
    "screenSplitMin": 0,
    "screenSplitRule": "proportional",
    "splitThreat": None,
    "droneValue": None,
    "droneValueModel": None,
    "splitCommit": None,
    "swarmMainShare": 0,
    "swarmSideShare": 0,
    "swarmRange": None,
    "contactRange": None,
    "trackRange": None,
    "sensorDelay": None,
    "screenPolicy": None,
    "switchOperator": 0,
    "screenAt": None,
    "delayDecision": None,
    "openingHold": None,
    "openingHoldMode": None,
    "openingHoldRange": None,
    "swarmExit": None,
    "defendTriggerExtra": 0,
    "forwardEscort": 0,
    "maxAxes": None,
    "screenReserve": 0,
    "splitEarlyAt": 0.6,
    "trackPeriod": 0,
    "trackNoise": 0,
    "feint": None,
    "feintMode": 0,
    "overrideHold": None,
    "retaskDelay": None,
    "retaskLead": None,
    "adaptiveHold": None,
    "overrideOperator": "none",
    "overrideArms": None,
    "recordLeader": False,
    "leaderControls": None,
    "scriptedCommands": None,
    "scriptedHold": None,
    "swarmDelay": 0,
    "raiderDelay": 0,
    "startOrder": 0,
    "safety": None,
    "shipCollisions": None,
    "flockSnapshot": None,
    "wingSnapshot": None,
    "maxTime": 180,
    "withAsteroids": True,
}

_SQUAD_ATTR = {"screenSplitMin": "screen_split_min", "screenSplitRule": "screen_split_rule"}


@dataclasses.dataclass
class _Pending:
    """A spawn due at simulated time `at`."""

    at: float
    spawn: Callable[[], Any]


class Trial:
    """One headless engagement. Step it with step(n) until it returns True, then read result()."""

    def __init__(self, opts: dict[str, Any], world: World | None = None) -> None:
        """Set up a trial from options (DEFAULTS keys).

        `world`: a host world to reuse (the front end spectating in 3D, as createTrial's world option): its
        ships are cleared and its clock and random stream restarted.
        """
        # A misspelt option would silently fall back to its default and change the experiment: refuse it.
        unknown = set(opts) - set(DEFAULTS)
        if unknown:
            raise TypeError(f"unknown trial options: {sorted(unknown)}")
        o = {**DEFAULTS, **opts}
        self.o = o
        # None means "the game's setting" for these two.
        if o["flak"] is None:
            o["flak"] = CONFIG["drone"]["flak"]["enabled"]
        if o["shipCollisions"] is None:
            o["shipCollisions"] = CONFIG["collisions"]["ships"]
        # None means CONFIG["boids"] (the game's setting) for the boids update order.
        for key in ("flockSnapshot", "wingSnapshot"):
            if o[key] is None:
                o[key] = CONFIG["boids"][key]
        seed = o["seed"]
        # Reusing a host world (spectating): reset it to the state a fresh World(seed) would have.
        if world is not None:
            world.clear_ships()
            world.rng.seed(seed)
            world.time = 0.0
            world.tick = 0
            if not o["withAsteroids"]:
                world.obstacles = []
        else:
            world = World(seed)
            # The asteroid field is built once per process and shared: it never changes between trials.
            world.obstacles = shared_obstacles() if o["withAsteroids"] else []
        rng = world.rng
        self.world = world
        self.max_time = o["maxTime"]

        # Leader: the AI pilot, optionally recorded, or an open-loop replay of recorded controls.
        leader_ctl: Any = (
            ReplayController(o["leaderControls"])
            if o["leaderControls"] is not None
            else FighterAI(world=world, skill=o["leaderSkill"], rng_key="leader")
        )
        if o["recordLeader"] and o["leaderControls"] is None:
            leader_ctl = LeaderRecorder(leader_ctl)
        self.leader_ctl = leader_ctl
        leader = Ship(
            world=world,
            team="blue",
            kind="leader",
            name="Leader",
            stats=CONFIG["player"],
            controller=leader_ctl,
            pilot=CONFIG["pilot"],
        )
        # The leader starts 800 m behind the origin, flying at 60 m/s toward −Z (into the fight).
        leader.object.position.set(0, 0, 800)
        leader.velocity.set(0, 0, -60)
        leader.weapons.append(LaserCannons(CONFIG["player"]["lasers"]))
        world.add_ship(leader)
        self.leader = leader

        squad = Squad(world, leader, comms=o["comms"])
        squad.separation_snapshot = bool(o["wingSnapshot"])
        self.squad = squad
        if o["commsOver"]:
            squad.net.configure(o["commsOver"])
        order = o["order"]
        # Order names select the automation level: auto / autoScreen are the adaptive policy (answering a
        # swarm by defending or by screening), consent / veto propose orders to a simulated operator, anything
        # else is a fixed manual order.
        if order in ("auto", "autoScreen"):
            squad.autonomy = "adaptive"
            squad.order = "formUp" if o["startOrder"] == 1 else "defend"
            squad.swarm_response = "defend" if order == "auto" else "screen"
        elif order in ("consent", "veto"):
            squad.autonomy = order
            squad.order = "defend"
        else:
            squad.order = order
        self.operator = (
            SimOperator(world, squad, latency=o["opLatency"], accept=o["opAccept"])
            if order in ("consent", "veto")
            else None
        )
        self.overrider: OverrideOperator | ScriptedOperator | None = None
        # At most one simulated human who overrides the wing: a fixed script of commands, or a rule-based
        # override operator.
        if o["scriptedCommands"] is not None:
            self.overrider = ScriptedOperator(world, squad, o["scriptedCommands"], o["scriptedHold"])
        elif o["overrideOperator"] and o["overrideOperator"] != "none":
            self.overrider = OverrideOperator(
                world, squad, leader, type=o["overrideOperator"], arms=o["overrideArms"]
            )
        # Squad settings from the options; a None option keeps the squad's default.
        squad.formation = o["formation"]
        for key, attr in (
            ("screenRange", "screen_range"),
            ("screenSpacing", "screen_spacing"),
            ("screenHold", "screen_hold"),
            ("screenContractAfter", "screen_contract_after"),
        ):
            if o[key] is not None:
                setattr(squad, attr, o[key])
        squad.screen_split = o["screenSplit"]
        squad.screen_split_min = o["screenSplitMin"]
        squad.screen_split_rule = o["screenSplitRule"]
        if o["splitThreat"]:
            squad.split_threat.update(o["splitThreat"])
        if o["contactRange"]:
            squad.contact_range = o["contactRange"]
        if o["trackRange"]:
            squad.track_range = o["trackRange"]
        if o["sensorDelay"]:
            squad.sensor_delay = o["sensorDelay"]
        if o["screenPolicy"]:
            squad.screen_split = True
            squad.screen_split_rule = "value"
            squad.screen_policy = o["screenPolicy"]
        if o["screenAt"] is not None:
            squad.screen_at = o["screenAt"]
        if o["delayDecision"]:
            squad.delay_decision = o["delayDecision"]
        for key, attr in (
            ("openingHold", "opening_hold"),
            ("openingHoldMode", "opening_hold_mode"),
            ("openingHoldRange", "opening_hold_range"),
            ("swarmExit", "swarm_exit"),
        ):
            if o[key] is not None:
                setattr(squad, attr, o[key])
        squad.defend_trigger_extra = o["defendTriggerExtra"]
        squad.forward_escort = o["forwardEscort"]
        if o["maxAxes"] is not None:
            squad.max_axes = o["maxAxes"]
        squad.screen_reserve = o["screenReserve"]
        if o["trackPeriod"] > 0:
            squad.track_period = o["trackPeriod"]
            squad.track_noise = o["trackNoise"] or 0
        locusts, swarm_axes = o["locusts"], o["swarmAxes"]
        self.feinter = (
            FeintPlanner(
                world,
                squad,
                leader,
                int(js_round(swarm_axes)) - 1,
                o["feint"],
                o["feintMode"],
                o["splitEarlyAt"],
            )
            if o["feint"] is not None and o["feint"] >= 0 and locusts and swarm_axes > 1
            else None
        )
        self.switcher = (
            PolicySwitcher(world, squad, lambda: self.m["leaderDamage"], o["switchOperator"])
            if o["screenPolicy"] and o["switchOperator"]
            else None
        )
        if o["droneValue"] is not None:
            squad.drone_value = o["droneValue"]
        if o["droneValueModel"]:
            squad.drone_value_model.update(o["droneValueModel"])
        if o["splitCommit"] is not None:
            squad.split_commit = o["splitCommit"]
        if o["overrideHold"] is not None:
            squad.override_hold = o["overrideHold"]
            squad.hold_now = o["overrideHold"]
        if o["adaptiveHold"] is not None:
            squad.hold_adapt["enabled"] = o["adaptiveHold"]
        if o["retaskDelay"] is not None:
            squad.retask_delay = o["retaskDelay"]
        if o["retaskLead"] is not None:
            squad.retask_lead_speed = o["retaskLead"]
        if o["safety"]:
            squad.safety.update(o["safety"])
        world.ship_collisions = bool(o["shipCollisions"])
        # Optional uncrewed G limit for the drones; their side-thruster force follows it: mass × min(150 m/s²,
        # g_lim·9.81).
        g_lim = o["droneGLimit"]
        for i in range(
            npmath.ceil(o["drones"])
        ):  # (counts may come from a sweep as floats: i < n, as in JavaScript)
            d = create_drone(world, name=f"D{i + 1}", flak=o["flak"])
            if g_lim:
                p = d.flight.p
                d.flight.p = dataclasses.replace(p, g_limit=g_lim, rcs_thrust=p.mass * min(150, g_lim * 9.81))
            squad.add(d)
            # Each drone starts in its formation slot, matching the leader's velocity.
            squad.slot_for(d, d.object.position)
            d.velocity.copy(leader.velocity)
            world.add_ship(d)

        # Raiders: a cluster around a random centre near z = −1800 m (about 2600 m ahead of the leader), each
        # 60–350 m from it. The draws come from world.rng in a fixed order, so every cell of an experiment
        # sees the same raiders for the same seed.
        center = Vec3(rng.range(-600, 600), rng.range(-300, 300), -1800)
        pending_raiders: list[_Pending] = []
        raider_delay, raider_skill = o["raiderDelay"], o["raiderSkill"]
        for i in range(npmath.ceil(o["raiders"])):
            pos = rng.unit_vector(_v).multiply_scalar(rng.range(60, 350)).add(center).clone()
            # A delayed raider spawns at the same offset from wherever the leader is when it is due.
            if raider_delay > 0:
                rel = pos.clone().sub(leader.position)

                # Default arguments bind this iteration's values (a closure would see the loop's last ones).
                def spawn_raider(rel: Vec3 = rel, i: int = i) -> Any:
                    """Spawn delayed raider i at its offset rel from the leader's position at that moment."""
                    return world.add_ship(
                        create_raider(
                            world,
                            position=rel.clone().add(leader.position),
                            look_at=leader.position,
                            skill=raider_skill,
                            index=i,
                        )
                    )

                pending_raiders.append(_Pending(raider_delay, spawn_raider))
            else:
                world.add_ship(
                    create_raider(world, position=pos, look_at=leader.position, skill=raider_skill, index=i)
                )

        # Locust swarm: locust i joins group k (i mod K, or a main/side group); group k's centre is the
        # single-swarm centre rotated about the leader by azimuth k·Δ and launches k·stagger s late. RNG draws
        # identical for any K.
        self.pending: list[_Pending] = []
        self._on_tagged: Callable[[Ship], None] | None = None
        if locusts:
            flock = Flock(world, {"snapshot": bool(o["flockSnapshot"])})
            lc = Vec3(rng.range(-800, 800), rng.range(-300, 300), -(o["swarmRange"] or 1500))
            n_axes = max(1, int(js_round(swarm_axes)))
            spread, stagger = o["swarmSpread"], o["swarmStagger"]
            # Azimuth step between groups: a full circle split evenly (spread ≥ 360°), else spread degrees
            # across the groups, centred on the single-swarm bearing.
            d_az = (
                0
                if n_axes == 1
                else (2 * npmath.PI / n_axes if spread >= 360 else (spread * npmath.PI / 180) / (n_axes - 1))
            )
            az0 = 0 if spread >= 360 else -d_az * (n_axes - 1) / 2
            rel0 = lc.clone().sub(leader.position)
            y_axis = Vec3(0, 1, 0)
            main_share, side_share, swarm_delay = o["swarmMainShare"], o["swarmSideShare"], o["swarmDelay"]
            for i in range(npmath.ceil(locusts)):
                # Group sizes: a main group of main_share of the locusts (the rest shared by the others), or a
                # side group of side_share, or an even split i mod K.
                n_main = int(js_round(main_share * locusts)) if main_share > 0 and n_axes > 1 else 0
                n_side = (
                    int(js_round(side_share * locusts)) if not n_main and side_share > 0 and n_axes > 1 else 0
                )
                if n_main:
                    k = 0 if i < n_main else 1 + ((i - n_main) % (n_axes - 1))
                elif n_side:
                    k = n_axes - 1 if i < n_side else (i - n_side) % (n_axes - 1)
                else:
                    k = i % n_axes
                # Drawn for every locust whatever its group, so the random sequence is the same for any number
                # of groups.
                jitter = rng.unit_vector(_v).multiply_scalar(rng.range(10, 120)).clone()
                a = az0 + k * d_az
                rel = rel0.clone().apply_axis_angle(y_axis, a).add(jitter)

                def tag(sh: Ship, k: int = k) -> Ship:
                    """Tag a locust with its group k and register it for the group diagnostics."""
                    sh.swarm_group = k
                    if self._on_tagged is not None:
                        self._on_tagged(sh)
                    return sh

                def spawn(
                    a: float = a, rel: Vec3 = rel, jitter: Vec3 = jitter, i: int = i, tag: Any = tag
                ) -> Ship:
                    """Spawn locust i of group k (a staggered group: at its offset from the leader then)."""
                    # A group on the unrotated bearing (azimuth 0) spawns around the drawn centre itself; the
                    # others at their rotated offset from the leader, evaluated when they spawn.
                    pos = lc.clone().add(jitter) if a == 0 else rel.clone().add(leader.position)
                    return tag(
                        world.add_ship(
                            create_locust(world, flock, position=pos, look_at=leader.position, index=i)
                        )
                    )

                def spawn_late(rel: Vec3 = rel, i: int = i, tag: Any = tag) -> Ship:
                    """Spawn locust i after swarmDelay, at its offset rel from the leader then."""
                    return tag(
                        world.add_ship(
                            create_locust(
                                world,
                                flock,
                                position=rel.clone().add(leader.position),
                                look_at=leader.position,
                                index=i,
                            )
                        )
                    )

                # Launch times: swarmDelay delays every group, and group k launches k·stagger s after group 0.
                if swarm_delay > 0:
                    self.pending.append(_Pending(swarm_delay + k * max(0, stagger), spawn_late))
                elif k == 0 or stagger <= 0:
                    spawn()
                else:
                    self.pending.append(_Pending(k * stagger, spawn))
            # Spawn queue in due-time order (a stable sort keeps creation order for equal times, as in
            # JavaScript).
            self.pending.sort(key=lambda p: p.at)
        if pending_raiders:
            self.pending.extend(pending_raiders)
            self.pending.sort(key=lambda p: p.at)

        self.m: dict[str, Any] = {
            "seed": seed,
            "drones": o["drones"],
            "order": order,
            "formation": o["formation"],
            "raiders": o["raiders"],
            "locusts": locusts,
            "comms": o["comms"],
            "raiderSkill": raider_skill,
            "leaderSkill": o["leaderSkill"],
            "outcome": "timeout",
            "time": 0,
            "raidersKilled": 0,
            "killsByLeader": 0,
            "killsByDrones": 0,
            "dronesLost": 0,
            "leaderDamage": 0,
            "droneDamage": 0,
            "glocs": 0,
            "maxLeaderStrain": 0,
            "shots": {"blue": 0, "red": 0},
            "hits": {"blue": 0, "red": 0},
            "firstKillTime": None,
            "leaderDroneContacts": 0,
            "maxContactSpeed": 0,
            "leaderRammed": 0,
            "wing": {"samples": 0, "polarization": 0, "milling": 0, "dispersion": 0, "nnd": 0, "alive": 0},
            "diag": {"dmgRaider": 0, "dmgOther": 0, "groups": []},
        }
        self.wing_samples: list[list[float]] = []
        """The wing's order parameters at each 1 Hz sample, in WING_FIELDS order."""
        m = self.m
        # From here on, metrics are gathered by event handlers that read the simulation without changing it
        # (no rng draws, no ship changes), so measuring cannot alter the trial.
        for s in world.ships:
            self._on_spawn(s)  # groups launched at t = 0
        self._on_tagged = self._on_spawn
        # A feint moves locusts into a new group (index K): keep the per-group counts consistent.
        if self.feinter is not None:

            def retag(s: Ship) -> None:
                """Move a locust to the feint's extra group K (the early-split half), keeping group counts."""
                assert s.swarm_group is not None
                self._grp(s.swarm_group)["n"] -= 1
                s.swarm_group = int(js_round(swarm_axes))
                g = self._grp(s.swarm_group)
                g["n"] += 1
                if g["spawnT"] is None:
                    g["spawnT"] = world.time

            self.feinter.retag = retag
        ev = world.events
        ev.on("laserFired", lambda p: m["shots"].__setitem__(p["ship"].team, m["shots"][p["ship"].team] + 1))
        ev.on("boltHit", lambda p: m["hits"].__setitem__(p["bolt"].team, m["hits"][p["bolt"].team] + 1))
        ev.on("shipDamaged", self._on_damaged)
        ev.on("pilotGLOC", lambda p: m.__setitem__("glocs", m["glocs"] + 1) if p["ship"] is leader else None)
        ev.on("shipsCollided", self._on_collided)
        self.raider_deaths: list[dict[str, Any]] = []
        ev.on("shipDestroyed", self._on_destroyed)

        # OODA phase timestamps of the automation's response to the swarm, and every automation decision.
        self.ooda: dict[str, float | None] = {
            "detect": None,
            "trigger": None,
            "order": None,
            "delivered": None,
            "onStation": None,
            "arrival": None,
        }
        self.decisions: list[dict[str, Any]] = []
        self._last_order = squad.order

        def on_auto_ooda(p: dict[str, Any]) -> None:
            """Time the OODA "order" phase: the first automation order that answers the swarm."""
            if self.ooda["order"] is None and p["command"] == squad.swarm_response:
                self.ooda["order"] = _fx(world.time, 2)

        def on_auto_decision(p: dict[str, Any]) -> None:
            """Log an automation decision (time, previous order, new order)."""
            self.decisions.append({"t": _fx(world.time, 2), "from": self._last_order, "to": p["command"]})
            self._last_order = p["command"]

        ev.on("squadAuto", on_auto_ooda)
        ev.on("squadAuto", on_auto_decision)
        self.start = leader.position.clone()
        self.first_axis: dict[int, Vec3] = {}
        self.h = 1 / CONFIG["simHz"]
        self.done = False

    # ---- metrics (event handlers; read-only with respect to the simulation)

    def _grp(self, k: int) -> dict[str, Any]:
        """Return the diagnostic record of locust group k, creating records up to k."""
        groups = self.m["diag"]["groups"]
        while len(groups) <= k:
            groups.append(
                {
                    "n": 0,
                    "spawnT": None,
                    "seenT": None,
                    "coverT": None,
                    "arriveT": None,
                    "coverSeen": None,
                    "coverArrive": None,
                    "coverSum": 0,
                    "coverN": 0,
                    "dmg": 0,
                    "hits": 0,
                    "killedDrone": 0,
                    "killedLeader": 0,
                    "expended": 0,
                    "offAxis": None,
                    "travel": None,
                }
            )
        return groups[k]

    def _on_spawn(self, ship: Ship) -> None:
        """Count a tagged locust into its group."""
        if ship.swarm_group is None:
            return
        g = self._grp(ship.swarm_group)
        g["n"] += 1
        if g["spawnT"] is None:
            g["spawnT"] = self.world.time

    def _on_damaged(self, p: dict[str, Any]) -> None:
        """Account damage to the leader (by source) and to drones."""
        m, ship, amount, source = self.m, p["ship"], p["amount"], p.get("source")
        if ship is self.leader:
            m["leaderDamage"] += amount
            if source is not None and source.swarm_group is not None:
                g = self._grp(source.swarm_group)
                g["dmg"] += amount
                g["hits"] += 1
            elif source is not None and source.kind == "raider":
                m["diag"]["dmgRaider"] += amount
            else:
                m["diag"]["dmgOther"] += amount
        elif ship.kind == "drone":
            m["droneDamage"] += amount

    def _on_collided(self, p: dict[str, Any]) -> None:
        """Count leader–drone contacts and rammings."""
        a, b, lead, m = p["a"], p["b"], self.leader, self.m
        other = b if a is lead else a if b is lead else None
        if other is None:
            return
        if other.kind == "drone":
            m["leaderDroneContacts"] += 1
            m["maxContactSpeed"] = max(m["maxContactSpeed"], p["speed"])
        else:
            m["leaderRammed"] += 1

    def _on_destroyed(self, p: dict[str, Any]) -> None:
        """Count kills and losses; note where raiders die."""
        m, ship, source, lead = self.m, p["ship"], p.get("source"), self.leader
        if ship.kind == "raider":
            self.raider_deaths.append(
                {
                    "t": _fx(self.world.time, 2),
                    "d": js_round(ship.position.distance_to(lead.position)),
                    "drone": bool(source is not None and source.kind == "drone"),
                }
            )
        if ship.team == "red":
            m["raidersKilled"] += 1
            if m["firstKillTime"] is None:
                m["firstKillTime"] = self.world.time
            if source is lead:
                m["killsByLeader"] += 1
            elif source is not None and source.kind == "drone":
                m["killsByDrones"] += 1
            if ship.swarm_group is not None:
                g = self._grp(ship.swarm_group)
                if source is lead:
                    g["killedLeader"] += 1
                elif source is not None and source.kind == "drone":
                    g["killedDrone"] += 1
                else:
                    g["expended"] += 1
        elif ship.kind == "drone":
            m["dronesLost"] += 1

    def _sample_ooda(self) -> None:
        """OODA phase timestamps (10 Hz)."""
        world, squad, ooda = self.world, self.squad, self.ooda
        t = _fx(world.time, 2)
        lp = self.leader.position
        loc = [s for s in world.ships if s.alive and s.kind == "locust"]
        if not loc:
            return
        dists = [s.position.distance_to(lp) for s in loc]
        if ooda["detect"] is None and any(x <= squad.track_range for x in dists):
            ooda["detect"] = t
        if ooda["trigger"] is None and len([x for x in dists if x < squad.swarm_trigger]) >= 4:
            ooda["trigger"] = t
        if ooda["arrival"] is None and any(x <= 300 for x in dists):
            ooda["arrival"] = t
        alive = squad.alive
        if ooda["order"] is not None and ooda["delivered"] is None and alive and squad.synced == len(alive):
            ooda["delivered"] = t
        if ooda["order"] is not None and ooda["onStation"] is None:
            scr = [d for d in alive if squad.order_of(d) == "screen"]
            near = len([d for d in scr if d.position.distance_to(squad.slot_for(d, _slot)) < 150])
            if scr and near >= 0.8 * len(scr):
                ooda["onStation"] = t

    def _sample_groups(self) -> None:
        """Per-group cover, seen and arrival diagnostics (10 Hz)."""
        groups = self.m["diag"]["groups"]
        if not groups:
            return
        squad, world, lp = self.squad, self.world, self.leader.position
        contact_r = squad.contact_range
        live = [d for d in squad.drones if d.alive]
        for k, g in enumerate(groups):
            members = [s for s in world.ships if s.alive and s.swarm_group == k]
            if not members:
                continue
            dmin = min(s.position.distance_to(lp) for s in members)
            _centroid(_c, members).sub(lp).normalize()
            cov = 0
            for d in live:
                if squad.order_of(d) == "screen" and squad.facing_for(d, _ax).dot(_c) >= SQRT1_2:
                    cov += 1
            if g["seenT"] is None and dmin <= contact_r:
                g["seenT"] = world.time
                g["coverSeen"] = cov
            if g["seenT"] is not None and g["arriveT"] is None:
                g["coverSum"] += cov
                g["coverN"] += 1
                if g["coverT"] is None and cov >= 3:
                    g["coverT"] = world.time
            if g["arriveT"] is None and dmin <= 300:
                g["arriveT"] = world.time
                g["coverArrive"] = cov
                g["travel"] = _fx(lp.distance_to(self.start), 0)
                self.first_axis[k] = _c.clone()
                if 0 in self.first_axis:
                    ang = npmath.acos(max(-1, min(1, _c.dot(self.first_axis[0])))) * 180 / npmath.PI
                    g["offAxis"] = _fx(ang, 1)

    # ---- running

    @property
    def outcome(self) -> str:
        """'win', 'loss' or 'timeout' (so far)."""
        return str(self.m["outcome"])

    def step(self, n: int) -> bool:
        """Advance up to n ticks; return True once the trial has ended."""
        world, squad, leader, m, h = self.world, self.squad, self.leader, self.m, self.h
        hz = CONFIG["simHz"]
        i = 0
        while i < n and not self.done:
            i += 1
            # The tick order below is the JavaScript createTrial's: world, scheduled spawns, simulated
            # operators, squad, clean-up, sampling, end test. Reordering any of it changes the trial.
            world.step(h)
            # Late spawns (staggered locust groups, later raiders) are kept sorted by due time.
            while self.pending and world.time >= self.pending[0].at:
                self.pending.pop(0).spawn()
            if self.operator is not None:
                self.operator.step()
            if self.overrider is not None:
                self.overrider.step()
            if self.switcher is not None:
                self.switcher.step()
            if self.feinter is not None:
                self.feinter.step()
            squad.step(h)
            # Remove the dead (a copy of the list, since removal mutates it); the leader stays so its final
            # state can be read.
            for s in list(world.ships):
                if not s.alive and s is not leader:
                    world.remove_ship(s)
            if leader.pilot is not None:
                m["maxLeaderStrain"] = max(m["maxLeaderStrain"], leader.pilot.strain)
            # Wing order parameters once per simulated second (hz ticks), kept here and summed in result().
            if world.tick % hz == 0 and squad.drones:
                op = order_parameters([d for d in squad.drones if d.alive])
                if op:
                    self.wing_samples.append([op[k] for k in WING_FIELDS])
            # Per-group and OODA diagnostics at 10 Hz.
            if world.tick % (hz // 10) == 0:
                self._sample_groups()
                self._sample_ooda()
            # End test: the leader's death is a loss; no hostiles left and none still to spawn is a win;
            # otherwise the run times out at max_time.
            if not leader.alive:
                m["outcome"] = "loss"
                self.done = True
            elif not world.hostiles_of("blue") and not self.pending:
                m["outcome"] = "win"
                self.done = True
            elif world.time >= self.max_time:
                self.done = True
        m["time"] = world.time
        return self.done

    def run(self) -> dict[str, Any]:
        """Run to the end and return result()."""
        # 1200 ticks (20 s) per chunk; step() stops early at the end.
        while not self.step(1200):
            pass
        return self.result()

    def _wing_sums(self) -> dict[str, Any]:
        """Return the wing's order parameters summed over the 1 Hz samples, with the sample count.

        The record keeps sums (analysis.py and lab.py divide by "samples" for means); NumPy adds each column.
        With no samples it is the initial record of zeros.
        """
        if not self.wing_samples:
            return dict(self.m["wing"])
        pol, mil, disp, nnd, alive = np.sum(np.asarray(self.wing_samples, dtype=float), axis=0)
        return {
            "samples": len(self.wing_samples),
            "polarization": float(pol),
            "milling": float(mil),
            "dispersion": float(disp),
            "nnd": float(nnd),
            "alive": int(alive),
        }

    def result(self) -> dict[str, Any]:
        """Return the trial's metrics: the same keys, in the same order, as the JS createTrial's."""
        squad, m, leader = self.squad, self.m, self.leader
        ps = squad.proposal_stats
        dc = [d.controller for d in squad.drones]
        ov = self.overrider
        out: dict[str, Any] = {
            **m,
            "wing": self._wing_sums(),
            "simVersion": sim_version()["id"],
            "overrides": ov.overrides if ov else 0,
            "overrideLog": ov.log if ov else [],
        }
        if self.o["recordLeader"] and isinstance(self.leader_ctl, LeaderRecorder):
            out["leaderControls"] = self.leader_ctl.controls
        out.update(
            {"commands": squad.command_count, "orderChanges": squad.order_changes, "retasks": squad.retasks}
        )
        if squad.new_axis_updates:
            out["newAxisUpdates"] = squad.new_axis_updates
        out.update(
            {
                "orderTime": dict(squad.order_time),
                "holdEnd": squad.hold_now,
                "holdInsist": squad.hold_stats["insist"],
                "holdNoise": squad.hold_stats["noise"],
                "nearMisses": squad.near_misses,
                "safetyOverrides": npmath.int_sum([c.safety_overrides or 0 for c in dc]),
                "holdFires": npmath.int_sum([c.hold_fires or 0 for c in dc]),
                "autoDecisions": squad.auto_decisions,
                "proposals": ps.proposed,
                "approved": ps.accepted,
                "vetoed": ps.vetoed,
                "autoExecuted": ps.auto_executed,
                "expired": ps.expired,
                "msgsSent": squad.net.sent,
                "msgsLost": squad.net.lost,
                "leaderHullEnd": max(0, leader.hull),
                "accuracyBlue": m["hits"]["blue"] / m["shots"]["blue"] if m["shots"]["blue"] else 0,
                "accuracyRed": m["hits"]["red"] / m["shots"]["red"] if m["shots"]["red"] else 0,
            }
        )
        if squad.policy_log:
            out["policySwitches"] = len(squad.policy_log)
        out.update(
            {
                "ooda": dict(self.ooda),
                "decisions": list(self.decisions),
                "raiderDeaths": list(self.raider_deaths),
                "forwardUpdates": squad.forward_updates,
            }
        )
        if self.feinter is not None:
            out["feintAt"] = self.feinter.fired_at
        return out


_slot = Vec3()
_c = Vec3()
_ax = Vec3()
SQRT1_2 = 0.7071067811865476  # Math.SQRT1_2


def create_trial(opts: dict[str, Any]) -> Trial:
    """Return a prepared trial for these options (createTrial's names; unknown names are an error)."""
    return Trial(opts)


def run_trial(opts: dict[str, Any]) -> dict[str, Any]:
    """Run a trial to the end and return its result (picklable, for process pools)."""
    return Trial(opts).run()


# The lab's own statistics, computed with NumPy and SciPy (until 2026-12-16 they repeated the browser lab's
# arithmetic operation for operation; docs/RESEARCH_NOTES.md, Numerics).
# ---------- statistics helpers


def mean(xs: list[float]) -> float:
    """Return the mean (NaN for no values)."""
    return float(np.mean(xs)) if len(xs) else npmath.NAN


def sd(xs: list[float]) -> float:
    """Return the sample standard deviation (n − 1 denominator; 0 for fewer than two values)."""
    # The lab reports SD 0 (not NaN) for fewer than two values, as the browser lab did.
    return float(np.std(xs, ddof=1)) if len(xs) >= 2 else 0.0


WING_FIELDS = ("polarization", "milling", "dispersion", "nnd", "n")
"""The order_parameters fields sampled for the wing record (n is summed as "alive")."""

Z95 = float(stats.norm.ppf(0.975))  # two-sided 95% normal critical value, 1.959964…


def wilson(k: int, n: int, z: float = Z95) -> list[float]:
    """Return the Wilson score interval [lo, hi] for k successes in n (95% by default; [0, 0] for n = 0).

    SciPy's ``BinomTestResult.proportion_ci(method="wilson")`` at the confidence level that z stands for.
    """
    if not n:
        return [0.0, 0.0]
    ci = stats.binomtest(k, n).proportion_ci(
        confidence_level=float(2 * stats.norm.cdf(z) - 1), method="wilson"
    )
    return [max(0.0, float(ci.low)), min(1.0, float(ci.high))]


def summarize(trials: list[dict[str, Any]]) -> dict[str, Any]:
    """Return per-cell summary statistics (win/loss rates with Wilson CIs, means and SDs)."""
    n = len(trials)
    wins = [t for t in trials if t["outcome"] == "win"]
    losses = len([t for t in trials if t["outcome"] == "loss"])
    lo, hi = wilson(len(wins), n)

    def col(key: str, default: Any = None) -> list[float]:
        """Return field `key` of every trial (missing or falsy counted as 0 when default is given)."""
        # With a default, a missing or falsy field counts as 0 (JavaScript `t[key] || 0`); without one the
        # field must exist.
        return [t.get(key) or 0 if default is not None else t[key] for t in trials]

    return {
        "n": n,
        "winRate": len(wins) / n,
        "winCI": [lo, hi],
        "lossRate": losses / n,
        "lossCI": wilson(losses, n),
        "timeToWin": mean([t["time"] for t in wins]),
        "timeToWinSd": sd([t["time"] for t in wins]),
        "dronesLost": mean(col("dronesLost")),
        "dronesLostSd": sd(col("dronesLost")),
        "leaderDamage": mean(col("leaderDamage")),
        "leaderDamageSd": sd(col("leaderDamage")),
        "droneKillShare": mean(
            [t["killsByDrones"] / t["raidersKilled"] if t["raidersKilled"] else 0 for t in trials]
        ),
        "glocs": mean(col("glocs")),
        "accBlue": mean(col("accuracyBlue")),
        "accRed": mean(col("accuracyRed")),
        "autoDecisions": mean(col("autoDecisions", 0)),
        "proposals": mean(col("proposals", 0)),
        "contacts": mean(col("leaderDroneContacts", 0)),
        "contactTrials": len([t for t in trials if (t.get("leaderDroneContacts") or 0) > 0]) / n,
        "nearMisses": mean(col("nearMisses", 0)),
        "safetyOverrides": mean(col("safetyOverrides", 0)),
        "holdFires": mean(col("holdFires", 0)),
        "rammed": mean(col("leaderRammed", 0)),
    }


def mcnemar_exact(b: int, c: int) -> float:
    """Return the two-sided exact McNemar p-value for discordant counts b and c.

    The exact binomial test of b against b + c trials at p = 1/2: 2·P(X ≤ min(b, c)), capped at 1 (SciPy's
    binomial CDF); 1 when there are no discordant pairs.
    """
    n = b + c
    if not n:
        return 1.0
    return min(1.0, 2 * float(stats.binom.cdf(min(b, c), n, 0.5)))


def t_crit(df: int) -> float:
    """Return the two-sided 95% Student t critical value for df degrees of freedom (NaN for df ≤ 0)."""
    return float(stats.t.ppf(0.975, df)) if df > 0 else npmath.NAN


def paired_diff(a: list[float], b: list[float]) -> dict[str, float]:
    """Return {n, mean, lo, hi}: the mean paired difference b − a with a 95% t-interval."""
    # Pairs whose difference is not finite (a missing value read as NaN, or ±∞) are dropped.
    d = np.asarray(b, dtype=float) - np.asarray(a, dtype=float)
    d = d[np.isfinite(d)]
    n = int(d.size)
    m, s = mean(d.tolist()), sd(d.tolist())
    h = t_crit(n - 1) * s / float(np.sqrt(n)) if n else npmath.NAN
    return {"n": n, "mean": m, "lo": m - h, "hi": m + h}


def paired_compare(base: list[dict[str, Any]], cond: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare condition B against baseline A, pairing trials by seed.

    McNemar on wins and survival, t-CIs on the differences.
    """
    by_seed = {t["seed"]: t for t in base}
    pairs = [(by_seed[t["seed"]], t) for t in cond if t["seed"] in by_seed]
    b = c = sb = sc = 0
    for x, y in pairs:
        wx, wy = x["outcome"] == "win", y["outcome"] == "win"
        b += wx and not wy
        c += wy and not wx
        vx, vy = x["outcome"] != "loss", y["outcome"] != "loss"
        sb += vx and not vy
        sc += vy and not vx

    def pd(key: str, dflt: bool = False) -> dict[str, float]:
        """Return the paired difference of field `key` (cond − base); dflt: missing fields count as 0."""
        get = (lambda t: t.get(key) or 0) if dflt else (lambda t: t[key])
        return paired_diff([get(x) for x, _ in pairs], [get(y) for _, y in pairs])

    return {
        "n": len(pairs),
        "aOnlyWins": b,
        "bOnlyWins": c,
        "pMcNemar": mcnemar_exact(b, c),
        "aOnlySurv": sb,
        "bOnlySurv": sc,
        "pSurvival": mcnemar_exact(sb, sc),
        "dTime": pd("time"),
        "dLeaderDamage": pd("leaderDamage"),
        "dContacts": pd("leaderDroneContacts", True),
        "dNearMisses": pd("nearMisses", True),
        "dDronesLost": pd("dronesLost"),
        "dWins": npmath.int_sum([int(y["outcome"] == "win") - int(x["outcome"] == "win") for x, y in pairs]),
    }


__all__ = [
    "SWEEPABLE",
    "DEFAULTS",
    "Trial",
    "create_trial",
    "run_trial",
    "summarize",
    "wilson",
    "mean",
    "sd",
    "mcnemar_exact",
    "paired_diff",
    "paired_compare",
]
