"""Command-and-control (C2) radio model for the drone wing (port of src/swarm/Comms.js).

Orders are versioned messages. The leader (operator) transmits; each transmission to a node within
`range` is delivered after `latency` seconds unless lost (probability `loss`, drawn from the 'comms'
stream, so deterministic). With `relay`, a node that adopts a newer version rebroadcasts it once
(multi-hop mesh flooding). The leader re-transmits its current order every `heartbeat` seconds so
lost messages are eventually repaired.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ..core import npmath

if TYPE_CHECKING:
    from ..core.world import World
    from ..entities.ship import Ship

COMMS_MODES: dict[str, dict[str, Any]] = {
    "ideal": {"label": "Ideal", "range": npmath.INF, "latency": 0, "loss": 0, "relay": False, "heartbeat": 2},
    "degraded": {
        "label": "Degraded",
        "range": 1200,
        "latency": 0.6,
        "loss": 0.15,
        "relay": True,
        "heartbeat": 2,
    },
    "contested": {
        "label": "Contested (jammed)",
        "range": 700,
        "latency": 1.0,
        "loss": 0.35,
        "relay": True,
        "heartbeat": 2,
    },
}


@dataclass(eq=False)
class InFlight:
    """A message on its way to a node."""

    to: Ship
    at: float
    msg: Any


class CommsNet:
    """The wing's radio network: broadcast, delivery with latency and loss, mesh relay, heartbeat."""

    def __init__(self, world: World, mode: str = "ideal") -> None:
        """Create the network for world in a comms mode (see set_mode), on its own random stream."""
        self.world = world
        self.rng = world.stream("comms")  # own stream: loss draws don't perturb the rest of the sim
        self.mode = mode
        self.p: dict[str, Any] = {}
        self.set_mode(mode)
        self.inflight: list[InFlight] = []
        self.sent = 0
        self.lost = 0
        self.delivered = 0
        self._hb = 0.0

    def set_mode(self, mode: str) -> None:
        """Switch to a named mode (unknown names give 'ideal' parameters)."""
        self.mode = mode
        self.p = dict(COMMS_MODES.get(mode, COMMS_MODES["ideal"]))

    def configure(self, over: dict[str, Any] | None) -> None:
        """Override individual parameters; the mode becomes 'custom'.

        Parameters: range, latency, loss, relay, heartbeat.
        """
        if over:
            self.p.update(over)
            self.mode = "custom"

    def in_range(self, a: Ship, b: Ship) -> bool:
        """Return True if b is within radio range of a."""
        r = self.p["range"]
        return r == npmath.INF or a.position.distance_to_squared(b.position) <= r * r

    def broadcast(self, frm: Ship, nodes: Sequence[Ship], msg: Any) -> None:
        """Transmit msg from node frm to all nodes in range."""
        for n in nodes:
            if n is frm or not n.alive or not self.in_range(frm, n):
                continue
            self.sent += 1
            # Draw only when loss > 0: in ideal comms the 'comms' stream is never consumed, as in the
            # JavaScript, so runs stay identical.
            if self.p["loss"] > 0 and self.rng.next() < self.p["loss"]:
                self.lost += 1
                continue
            # Zero latency delivers at once, recursively: with relay, a message floods the whole mesh within
            # this tick.
            if self.p["latency"] == 0:
                self._deliver(n, msg, nodes)
            else:
                self.inflight.append(InFlight(n, self.world.time + self.p["latency"], msg))

    def _deliver(self, node: Ship, msg: Any, nodes: Sequence[Ship]) -> None:
        """Deliver msg to node; a newer version replaces its belief and is relayed (mesh mode)."""
        self.delivered += 1
        # Old or already-known versions are ignored; this is what stops relay floods from echoing forever.
        if msg.version <= node.belief.version:
            return
        node.belief = msg
        if self.p["relay"]:
            self.broadcast(node, nodes, msg)

    def step(self, dt: float, leader: Ship, nodes: Sequence[Ship], current_msg: Any) -> None:
        """Deliver messages that are due, then send the heartbeat when it is time."""
        t = self.world.time
        if self.inflight:
            # Split the queue into due and pending messages, each in sending order (delivery order matters for
            # determinism).
            due = [m for m in self.inflight if m.at <= t]
            self.inflight = [m for m in self.inflight if m.at > t]
            for m in due:
                # A message to a node destroyed in transit is dropped.
                if m.to.alive:
                    self._deliver(m.to, m.msg, nodes)
        # Heartbeat: the timer starts at 0, so the leader also transmits on the first tick.
        self._hb -= dt
        if self._hb <= 0:
            self._hb = self.p["heartbeat"]
            self.broadcast(leader, nodes, current_msg)
