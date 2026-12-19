"""Deterministic replays (port of src/research/Replay.js).

The simulation is a pure function of (seed, settings, per-tick pilot controls, discrete pilot actions), so
recording those reproduces an engagement exactly. A state hash taken at the end verifies determinism.
"""

from __future__ import annotations

from typing import Any

from ..core import npmath
from ..core.jsnum import to_fixed
from ..flight.flight_model import Controls
from .version import fnv1a

REPLAY_VERSION = 1


class Recording:
    """A replay: header, per-tick controls and actions.

    Controls per tick: [pitch, yaw, roll, throttle, boost, fire, missile]. Actions: {tick, type}.
    """

    def __init__(self, header: dict[str, Any]) -> None:
        """Create an empty recording with header (seed, settings, simulation version, …)."""
        self.version = REPLAY_VERSION
        self.header = header
        self.controls: list[list[float]] = []
        self.actions: list[dict[str, Any]] = []
        self.end_tick: int | None = None
        self.end_hash: str | None = None

    @staticmethod
    def from_json(o: dict[str, Any]) -> Recording:
        """Return a recording from its JSON object (the JavaScript file format)."""
        r = Recording(o["header"])
        r.version = o.get("version", REPLAY_VERSION)
        r.controls = o.get("controls", [])
        r.actions = o.get("actions", [])
        r.end_tick = o.get("endTick")
        r.end_hash = o.get("endHash")
        return r

    def to_json(self) -> dict[str, Any]:
        """Return the recording as the JavaScript file format (JSON.stringify(recording))."""
        return {
            "version": self.version,
            "header": self.header,
            "controls": self.controls,
            "actions": self.actions,
            "endTick": self.end_tick,
            "endHash": self.end_hash,
        }


def controls_row(c: Controls) -> list[float]:
    """Return a controls struct as a recording row."""
    return [
        c.pitch,
        c.yaw,
        c.roll,
        c.throttle,
        1 if c.boost else 0,
        1 if c.fire_primary else 0,
        1 if c.fire_secondary else 0,
    ]


class ReplayController:
    """Plays recorded controls back, one row per tick (neutral once they run out)."""

    def __init__(self, controls: list[list[float]]) -> None:
        """Create a controller that plays controls back from the first tick."""
        self.controls = controls
        self.i = 0
        self.c = Controls()
        self.boost_fuel = 100
        self.boost_max = 100
        self.throttle = 0.0

    def update(self, ship: Any = None, dt: float = 0.0) -> Controls:
        """Return the next recorded controls."""
        # Past the end of the recording the stick is centred and the triggers released; the throttle stays
        # where it was.
        r = self.controls[self.i] if self.i < len(self.controls) else None
        self.i += 1
        c = self.c
        if r is None:
            c.pitch = c.yaw = c.roll = 0
            c.boost = c.fire_primary = c.fire_secondary = False
            return c
        c.pitch, c.yaw, c.roll, c.throttle = r[0], r[1], r[2], r[3]
        c.boost, c.fire_primary, c.fire_secondary = bool(r[4]), bool(r[5]), bool(r[6])
        self.throttle = c.throttle
        return c


class RecordingController:
    """Wraps the live PlayerController and records what it outputs each tick."""

    def __init__(self, inner: Any, rec: Recording) -> None:
        """Wrap inner, appending what it outputs each tick to rec."""
        self.inner = inner
        self.rec = rec

    @property
    def throttle(self) -> float:
        """The live controller's throttle."""
        return float(self.inner.throttle)

    @throttle.setter
    def throttle(self, v: float) -> None:
        """Set the live controller's throttle."""
        self.inner.throttle = v

    @property
    def boost_fuel(self) -> float:
        """The live controller's afterburner fuel."""
        return float(self.inner.boost_fuel)

    @property
    def boost_max(self) -> float:
        """The live controller's fuel capacity."""
        return float(self.inner.boost_max)

    def update(self, ship: Any, dt: float) -> Controls:
        """Return the live controls and append them to the recording."""
        c: Controls = self.inner.update(ship, dt)
        self.rec.controls.append(controls_row(c))
        return c


def state_hash(world: Any) -> str:
    """Return the FNV-1a hash (8 hex digits) of the state that matters for determinism."""
    # Tick, the world rng's state, then per ship: kind, alive, position and attitude w (6 decimals) and hull
    # (4 decimals). Rounding with toFixed makes the hash the same in both languages.
    s = f"{world.tick}|{world.rng.state}|"
    for sh in world.ships:
        p, q = sh.position, sh.quaternion
        s += (
            f"{sh.kind}:{1 if sh.alive else 0}:{to_fixed(p.x, 6)},{to_fixed(p.y, 6)},{to_fixed(p.z, 6)},"
            f"{to_fixed(q.w, 6)},{to_fixed(sh.hull, 4)};"
        )
    return format(fnv1a(s), "08x")


def control_activity(
    controls: list[list[float]], hz: int = 60, thresh: float = 0.1
) -> dict[str, float] | None:
    """Return manual-control workload from recorded inputs (None for fewer than 2 ticks).

    RMS deflection and reversals per minute per axis, and the fraction of ticks with any stick deflection >
    0.05.
    """
    n = len(controls)
    if n < 2:
        return None
    out: dict[str, float] = {"minutes": float(to_fixed(n / hz / 60, 3))}
    # "Active": any stick axis deflected more than 0.05 on that tick.
    active = npmath.count([abs(c[0]) > 0.05 or abs(c[1]) > 0.05 or abs(c[2]) > 0.05 for c in controls])
    out["activity"] = float(to_fixed(active / n, 3))
    for name, k in (("pitch", 0), ("yaw", 1), ("roll", 2)):
        # Count reversals with hysteresis: track the current extreme `ext` in direction d (+1 rising, −1
        # falling, 0 not yet moving); a move of more than thresh back from the extreme is one reversal and
        # starts the opposite direction. Small jitter below thresh is not counted.
        rev = 0
        d = 0
        ext = controls[0][k]
        for row in controls:
            v = row[k]
            if d == 0:
                if v - ext > thresh:
                    d, ext = 1, v
                elif ext - v > thresh:
                    d, ext = -1, v
            elif d == 1:
                if v > ext:
                    ext = v
                elif ext - v > thresh:
                    rev, d, ext = rev + 1, -1, v
            else:
                if v < ext:
                    ext = v
                elif v - ext > thresh:
                    rev, d, ext = rev + 1, 1, v
        # Rates per minute of recorded time (n ticks at hz).
        rms = npmath.sqrt(npmath.mean([row[k] * row[k] for row in controls]))
        out[f"{name}Rms"] = float(to_fixed(rms, 3))
        out[f"{name}RevPerMin"] = float(to_fixed(rev / (n / hz / 60), 2))
    return out
