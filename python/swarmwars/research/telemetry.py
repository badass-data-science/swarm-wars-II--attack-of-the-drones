"""Simulation telemetry (port of src/research/Telemetry.js).

10 Hz snapshots of every living ship plus every event, as the JSON the browser exports (F9).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..core.jsnum import js_round, to_fixed
from ..core.world import World
from ..swarm.metrics import order_parameters

# Pilot actions (input/bindings.js BUTTON_ACTIONS ids), listed in the file for reference.
BUTTON_ACTIONS = [
    "fire",
    "missile",
    "targetNearest",
    "targetNext",
    "boost",
    "yawLeft",
    "yawRight",
    "toggleAssist",
    "throttleUp",
    "throttleDown",
    "throttleCut",
    "pause",
    "toggleMap",
    "toggleScope",
    "cyclePolicy",
    "squadAttack",
    "squadDefend",
    "squadFormUp",
    "squadRecall",
]


def _fx(x: float, d: int) -> float:
    """Return +x.toFixed(d)."""
    return float(to_fixed(x, d))


def _r(v: float) -> float:
    """Return Math.round(v * 100) / 100."""
    return js_round(v * 100) / 100


def _num(v: Any) -> bool:
    """Return whether v is a JavaScript number (`typeof v === 'number'`): an int or float, not a bool."""
    return isinstance(v, int | float) and not isinstance(v, bool)


def iso_now() -> str:
    """Return the current time as JavaScript's Date.toISOString()."""
    now = datetime.now(UTC)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


class Telemetry:
    """Records snapshots every `every_ticks` ticks and every event except the chatty ones.

    every_ticks 6 gives 10 Hz at 60 Hz.
    """

    def __init__(self, world: World, every_ticks: int = 6, max_snapshots: int = 36000) -> None:
        """Start recording world: a snapshot every every_ticks ticks, at most max_snapshots of them."""
        self.world = world
        self.every_ticks = every_ticks
        self.max_snapshots = max_snapshots
        self.enabled = True
        self.reset({})
        world.events.on("*", self._on_event)

    def reset(self, meta: dict[str, Any]) -> None:
        """Start a new record with this metadata (createdAt, seed and simHz first, as in JavaScript)."""
        self.meta: dict[str, Any] = {
            "createdAt": iso_now(),
            "seed": self.world.rng.initial_seed,
            "simHz": 60,
            **meta,
        }
        self.snapshots: list[dict[str, Any]] = []
        self.events: list[dict[str, Any]] = []

    def _on_event(self, type_: str, p: Any) -> None:
        """Record one event with the ids and rounded numbers the JavaScript keeps."""
        if not self.enabled:
            return
        # Every bolt and missile-trail tick would swamp the record; they are left out, as in the JavaScript.
        if type_ in ("missileTrail", "laserFired"):  # too chatty
            return
        w = self.world
        e: dict[str, Any] = {"t": _fx(w.time, 3), "tick": w.tick, "type": type_}
        # Ships are written by id; numbers are rounded as the JavaScript's toFixed does, so files compare as
        # text.
        if p:
            if p.get("ship") is not None:
                e["ship"] = p["ship"].id
            if p.get("source") is not None:
                e["source"] = p["source"].id
            if p.get("target") is not None:
                e["target"] = p["target"].id
            if "amount" in p:
                e["amount"] = _fx(p["amount"], 2)
            if p.get("command"):
                e["command"] = p["command"]
                if "formation" in p:
                    e["formation"] = p["formation"]
            if p.get("how"):
                e["how"] = p["how"]
            if p.get("latency") is not None:
                e["latency"] = _fx(p["latency"], 3)
            if p.get("mode"):
                e["mode"] = p["mode"]
            if p.get("a") is not None and p.get("b") is not None:
                e["a"] = p["a"].id
                e["b"] = p["b"].id
            if _num(p.get("speed")):
                e["speed"] = _fx(p["speed"], 1)
            if _num(p.get("distance")):
                e["distance"] = _fx(p["distance"], 1)
        self.events.append(e)

    def sample(self) -> None:
        """Take a snapshot on every every_ticks-th tick: swarm order parameters and every living ship."""
        w = self.world
        # Snapshots only on every every_ticks-th tick, and at most max_snapshots (an hour at 10 Hz) per run.
        if not self.enabled or w.tick % self.every_ticks != 0:
            return
        if len(self.snapshots) >= self.max_snapshots:
            return

        # Collective-motion order parameters of one kind of ship (polarization P, milling M, dispersion R,
        # nearest-neighbour distance), or None if there are none.
        def op(kind: str) -> dict[str, Any] | None:
            """Return the rounded order parameters of one kind of living ship (None if there are none)."""
            o = order_parameters([s for s in w.ships if s.alive and s.kind == kind])
            if not o:
                return None
            return {
                "n": o["n"],
                "P": _r(o["polarization"]),
                "M": _r(o["milling"]),
                "R": _r(o["dispersion"]),
                "nnd": _r(o["nnd"]),
            }

        ships = []
        for s in w.ships:
            if not s.alive:
                continue
            p, v, q, c = s.position, s.velocity, s.quaternion, s.controls
            row: dict[str, Any] = {
                "id": s.id,
                "team": s.team,
                "kind": s.kind,
                "p": [_r(p.x), _r(p.y), _r(p.z)],
                "v": [_r(v.x), _r(v.y), _r(v.z)],
                # Attitude kept to two decimals, enough for plots and much smaller files.
                "q": [_r(q.x * 100) / 100, _r(q.y * 100) / 100, _r(q.z * 100) / 100, _r(q.w * 100) / 100],
                "hull": _r(s.hull),
                "shield": _r(s.shield),
                "c": [_r(c.pitch), _r(c.yaw), _r(c.roll), _r(c.throttle), 1 if c.fire_primary else 0],
            }
            ctl = s.controller
            if ctl is None:  # JavaScript: null && … is null, written as "state": null
                row["state"] = None
            else:  # an undefined state is left out
                state = (
                    "formation" if getattr(ctl, "mode", None) == "formation" else getattr(ctl, "state", None)
                )
                if state is not None:
                    row["state"] = state
            row["g"] = _r(s.flight.g_load)
            if s.pilot is not None:
                row["strain"] = _r(s.pilot.strain)
            ships.append(row)
        self.snapshots.append(
            {
                "t": _fx(w.time, 3),
                "tick": w.tick,
                "swarm": {"drones": op("drone"), "locusts": op("locust")},
                "ships": ships,
            }
        )

    def to_json(self) -> dict[str, Any]:
        """Return the telemetry file's object: meta, action ids, snapshots, events."""
        return {
            "meta": self.meta,
            "actions": BUTTON_ACTIONS,
            "snapshots": self.snapshots,
            "events": self.events,
        }
