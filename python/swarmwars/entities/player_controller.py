"""The player's fighter controller (port of src/entities/PlayerController.js) and a minimal input state.

The browser reads a gamepad or keyboard through InputManager; here any object with the `Input` shape will do
(a front end's input layer, or `ScriptedInput` driven by a script).
"""

from __future__ import annotations

from typing import Any, Protocol

from ..core.mathutil import clamp
from ..flight.flight_model import Controls
from .ship import empty_controls


class Input(Protocol):
    """What the player controller reads each tick: stick axes, throttle and held actions.

    Stick axes pitch, yaw, roll −1..1; throttle 0..1 or None; throttleRate; whether the throttle axis moved;
    and which actions are held.
    """

    axes: dict[str, Any]
    throttle_moved: bool

    def is_down(self, action: str) -> bool:
        """Return whether the action (a bindings.js action id) is held."""
        ...


class ScriptedInput:
    """An input state set by code: `axes` and the `down` set of held actions (bindings.js action ids)."""

    def __init__(self) -> None:
        """Create a neutral input: stick centred, no throttle axis, nothing held."""
        self.axes: dict[str, Any] = {
            "pitch": 0.0,
            "yaw": 0.0,
            "roll": 0.0,
            "throttle": None,
            "throttleRate": 0.0,
        }
        self.throttle_moved = False
        self.down: dict[str, bool] = {}

    def is_down(self, action: str) -> bool:
        """Return whether the action is held."""
        return bool(self.down.get(action))

    def clear(self) -> None:
        """Centre the stick and release every button."""
        self.axes.update(pitch=0.0, yaw=0.0, roll=0.0)
        self.down.clear()


class PlayerController:
    """Turn the player's input into controls.

    Stick axes pass straight through. The throttle is absolute (throttle axis) or integrated at 0.7 per second
    (buttons or a rate axis). The afterburner burns fuel and forces full throttle.
    """

    def __init__(self, inp: Input) -> None:
        """Create a controller reading inp, at 35% throttle with a full afterburner tank."""
        self.input = inp
        self.controls = empty_controls()
        self.throttle = 0.35
        self.boost_fuel: float = 100
        self.boost_max: float = 100
        self.boost_cfg: dict[str, Any] | None = None
        self.enabled = True
        self.full_hold = 0.0  # seconds throttle-up held at 100% (→ afterburner)

    def update(self, ship: Any, dt: float) -> Controls:
        """Build this tick's controls from the input state (all neutral while disabled)."""
        i = self.input
        c = self.controls
        if not self.enabled:
            c.pitch = c.yaw = c.roll = 0
            c.fire_primary = c.fire_secondary = False
            c.boost = False
            c.throttle = self.throttle
            return c
        if i.axes.get("throttle") is not None and i.throttle_moved:
            self.throttle = i.axes["throttle"]
        rate = (
            (1 if i.is_down("throttleUp") else 0)
            - (1 if i.is_down("throttleDown") else 0)
            + (i.axes.get("throttleRate") or 0)
        )
        self.throttle = clamp(self.throttle + rate * 0.7 * dt, 0, 1)
        if i.is_down("throttleCut"):
            self.throttle = 0
        c.pitch = i.axes["pitch"]
        c.yaw = i.axes["yaw"]
        c.roll = i.axes["roll"]
        c.throttle = self.throttle
        # Holding throttle-up at 100% engages the afterburner (as in console fighter games).
        self.full_hold = self.full_hold + dt if i.is_down("throttleUp") and self.throttle >= 0.999 else 0
        bc = self.boost_cfg
        assert bc is not None
        want_boost = (i.is_down("boost") or self.full_hold > 0.25) and self.boost_fuel > 1
        if want_boost:
            self.boost_fuel = max(0, self.boost_fuel - bc["drain"] * dt)
            c.throttle = 1
        else:
            self.boost_fuel = min(self.boost_max, self.boost_fuel + bc["regen"] * dt)
        c.boost = want_boost
        c.fire_primary = i.is_down("fire")
        c.fire_secondary = i.is_down("missile")
        return c
