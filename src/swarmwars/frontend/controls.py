"""Controller and keyboard input for the front end (the browser's input/InputManager.js and bindings.js).

`DeviceInput` has the shape the simulation's PlayerController reads (axes, throttle_moved, is_down) and also
reports which actions were pressed this frame (`just_pressed`), which the app turns into `Game.act` calls.

Profiles follow the browser's layouts by physical position (twin-stick, console fighter style): left stick
pitch/roll (pull back = nose up), bumpers rudder, triggers throttle, face buttons weapons and targeting, L3
afterburner, R3 flight assist, back = tactical map, start = pause, D-pad = wing orders.

Panda3D reports the Logitech Dual Action (046d:c216) as a flight stick with misleading axis names; its axes
and buttons are read by index here, buttons 1–12 as printed on the pad. Panda3D only learns an axis's position
from its first event, so each axis is ignored until it has moved. It also names the Dual Action's right-stick
X axis (index 2) "throttle" and reports it 0..1, resting at 0.5; it is read here centred, as the stick it is.
"""

from __future__ import annotations

from typing import Any

from panda3d.core import ButtonHandle, InputDevice, KeyboardButton

from swarmwars.frontend import labels

# Actions turned into Game.act on the frame they are pressed (pause and camera are the app's own).
ACTIONS = (
    "toggleMap",
    "targetNearest",
    "targetNext",
    "toggleAssist",
    "cyclePolicy",
    "skipLesson",
    "squadAttack",
    "squadDefend",
    "squadFormUp",
    "squadRecall",
    "pause",
    "camera",
    "diagnostics",
    "toggleScope",
    "restart",
)
HELD = ("fire", "missile", "boost", "throttleUp", "throttleDown", "throttleCut", "yawLeft", "yawRight")


def apply_deadzone(v: float, dz: float) -> float:
    """Return v with a deadzone dz removed and the rest rescaled to −1..1 (axisMath.applyDeadzone)."""
    a = abs(v)
    if a <= dz:
        return 0.0
    return (1 if v > 0 else -1) * min(1.0, (a - dz) / (1 - dz))


def shape_axis(raw: float, invert: bool = False, deadzone: float = 0.08, expo: float = 0.25) -> float:
    """Return a stick axis shaped like the browser's: invert, deadzone, then linear/cubic expo blend."""
    v = -raw if invert else raw
    v = apply_deadzone(v, deadzone)
    v = v * (1 - expo) + v * v * v * expo
    return max(-1.0, min(1.0, v))


def shape_throttle(raw: float, invert: bool = False, deadzone: float = 0.03) -> float:
    """Return a throttle lever or slider (raw −1..1) as throttle 0..1 (axisMath.shapeThrottle).

    The lever's travel is mapped to 0..1, with a deadzone of `deadzone` (of the travel) at each end, so that
    idle and full throttle are reached before the lever's mechanical stops.
    """
    v = -raw if invert else raw
    v = (v + 1) / 2
    if v <= deadzone:
        return 0.0
    if v >= 1 - deadzone:
        return 1.0
    return (v - deadzone) / (1 - 2 * deadzone)


def _key(name: str) -> ButtonHandle:
    """Return a keyboard button handle by name ('w', 'space', 'arrow_up', …)."""
    special = {
        "space": KeyboardButton.space(),
        "tab": KeyboardButton.tab(),
        "shift": KeyboardButton.shift(),
        "escape": KeyboardButton.escape(),
        "enter": KeyboardButton.enter(),
        "arrow_up": KeyboardButton.up(),
        "arrow_down": KeyboardButton.down(),
        "arrow_left": KeyboardButton.left(),
        "arrow_right": KeyboardButton.right(),
        "f1": KeyboardButton.f1(),
        "f2": KeyboardButton.f2(),
        "f3": KeyboardButton.f3(),
    }
    return special.get(name) or KeyboardButton.ascii_key(name)


# Keyboard (input/bindings.js KEYBOARD, plus the trial's camera, diagnostics and restart keys).
KEYBOARD: dict[str, list[str]] = {
    "fire": ["space"],
    "missile": ["f"],
    "targetNearest": ["r"],
    "targetNext": ["t"],
    "boost": ["shift", "tab"],
    "toggleAssist": ["v"],
    "throttleUp": ["w"],
    "throttleDown": ["s"],
    "throttleCut": ["x"],
    "pause": ["escape", "p"],
    "toggleMap": ["m"],
    "cyclePolicy": ["c"],
    "yawLeft": ["a"],
    "yawRight": ["d"],
    "skipLesson": ["n"],
    "squadAttack": ["1"],
    "squadDefend": ["2"],
    "squadFormUp": ["3"],
    "squadRecall": ["4"],
    "pitchUp": ["arrow_down"],
    "pitchDown": ["arrow_up"],
    "rollLeft": ["arrow_left", "q"],
    "rollRight": ["arrow_right", "e"],
    "camera": ["f1"],
    "diagnostics": ["f2"],
    "toggleScope": ["f3"],
    "restart": ["enter"],
}

# Logitech Dual Action by raw index (bindings.js dualActionRawDefaults): button i is printed "i + 1".
DUAL_ACTION_BUTTONS: dict[str, int] = {
    "targetNearest": 0,
    "fire": 1,
    "missile": 2,
    "targetNext": 3,
    "yawLeft": 4,
    "yawRight": 5,
    "throttleDown": 6,
    "throttleUp": 7,
    "toggleMap": 8,
    "pause": 9,
    "boost": 10,
    "toggleAssist": 11,
}
DUAL_ACTION_HAT = {
    "squadAttack": "hat_up",
    "squadDefend": "hat_down",
    "squadFormUp": "hat_left",
    "squadRecall": "hat_right",
}
# Labels: a Dual Action or standard gamepad is named through labels.py (the port of input/labels.js) in the
# browser's model of it. The Dual Action as the browser sees it without a standard mapping: button i is raw
# button i, and the hat is axes 4 (←/→) and 5 (↑/↓).
_DA_HAT = {"hat_up": (5, -1), "hat_down": (5, 1), "hat_left": (4, -1), "hat_right": (4, 1)}
_DA_GP = {"id": "046d-c216-Logitech Dual Action", "mapping": ""}
# A standard gamepad: Panda3D's semantic button names → the browser's standard-mapping indices; its analogue
# triggers are buttons 6 and 7 there.
_STD_INDEX = {
    n: i
    for i, n in enumerate(
        "face_a face_b face_x face_y lshoulder rshoulder ltrigger rtrigger back start lstick rstick"
        " dpad_up dpad_down dpad_left dpad_right guide".split()
    )
}
_STD_AXES = {"left_x": 0, "left_y": 1, "right_x": 2, "right_y": 3}
_STD_TRIGGERS = {"left_trigger": 6, "right_trigger": 7}
_STD_GP = {"id": "Panda3D gamepad", "mapping": "standard"}
# A flight stick keeps Panda3D's own names (trigger, hat_up, …): the browser numbers a stick's raw buttons.
_HAT_NAMES = {
    "hat_up": "D-pad up",
    "hat_down": "D-pad down",
    "hat_left": "D-pad left",
    "hat_right": "D-pad right",
}

# A standard gamepad (Panda3D's semantic names).
GAMEPAD_BUTTONS: dict[str, str] = {
    "fire": "face_a",
    "missile": "face_b",
    "targetNearest": "face_x",
    "targetNext": "face_y",
    "yawLeft": "lshoulder",
    "yawRight": "rshoulder",
    "toggleMap": "back",
    "pause": "start",
    "boost": "lstick",
    "toggleAssist": "rstick",
    "squadAttack": "dpad_up",
    "squadDefend": "dpad_down",
    "squadFormUp": "dpad_left",
    "squadRecall": "dpad_right",
}


def is_dual_action(dev: Any) -> bool:
    """Return whether this is the Logitech Dual Action (USB 046d:c216)."""
    return bool(dev is not None and dev.vendor_id == 0x046D and dev.product_id == 0xC216)


# ---------------------------------------------------------------------- bindings Bindable actions
# (input/bindings.js AXIS_ACTIONS, BUTTON_ACTIONS), with the direction asked for when capturing an axis:
# moving it that way reads +1.
AXIS_ACTIONS: list[tuple[str, str, str]] = [
    ("pitch", "Pitch", "pull the stick BACK (nose up)"),
    ("roll", "Roll", "push the stick RIGHT"),
    ("yaw", "Yaw (twist / rudder)", "twist the stick RIGHT (nose right)"),
    ("throttle", "Throttle lever", "push the throttle FORWARD (full)"),
    ("throttleRate", "Throttle up/down axis", "push the stick UP (throttle up)"),
    ("lookX", "Head look left/right", "push the stick RIGHT"),
    ("lookY", "Head look up/down", "pull the stick BACK"),
]
BUTTON_ACTIONS: list[tuple[str, str]] = [
    ("fire", "Guns"),
    ("missile", "Missile"),
    ("targetNearest", "Target nearest"),
    ("targetNext", "Target next"),
    ("yawLeft", "Rudder left"),
    ("yawRight", "Rudder right"),
    ("throttleDown", "Throttle down"),
    ("throttleUp", "Throttle up"),
    ("throttleCut", "Throttle cut"),
    ("boost", "Afterburner"),
    ("toggleAssist", "Flight assist on/off"),
    ("toggleMap", "Tactical map"),
    ("toggleScope", "Systems scope"),
    ("pause", "Pause / menu"),
    ("cyclePolicy", "Cycle split policy"),
    ("squadAttack", "Wing: attack"),
    ("squadDefend", "Wing: defend"),
    ("squadFormUp", "Wing: form up"),
    ("squadRecall", "Wing: recall"),
]
STICK = {"deadzone": 0.08, "expo": 0.25}
LOOK = {"deadzone": 0.15, "expo": 0.0}
# Shaping for the throttle axes when captured (InputManager.setBinding): a lever keeps 3% deadzones at its
# ends; a centred throttle-rate stick gets a wide deadzone and a linear response.
THROTTLE = {"deadzone": 0.03}
THROTTLE_RATE = {"deadzone": 0.2, "expo": 0.0}
# Panda3D reports these axes 0..1 (not centred); the browser's raw axes, which the shaping expects, are −1..1.
_UNIPOLAR = ("throttle", "left_trigger", "right_trigger", "accelerator", "brake")

# Generic flight stick / HOTAS buttons by raw index (bindings.js joystickDefaults).
STICK_BUTTONS: dict[str, int] = {
    "fire": 0,
    "missile": 1,
    "targetNearest": 2,
    "targetNext": 3,
    "boost": 4,
    "toggleAssist": 5,
    "squadAttack": 6,
    "squadDefend": 7,
    "squadFormUp": 8,
    "pause": 9,
    "squadRecall": 10,
    "toggleMap": 11,
    "cyclePolicy": 12,
}

Binding = dict[str, Any]  # axis: {axis, invert, deadzone, expo}; action: {button} or {axis, dir}


def profile_key(dev: Any) -> str:
    """Return the key bindings are stored under for a controller."""
    return "dualAction" if is_dual_action(dev) else f"{dev.vendor_id:04x}:{dev.product_id:04x}:{dev.name}"


def default_bindings(dev: Any) -> dict[str, dict[str, Binding | None]]:
    """Return the default bindings for a controller (bindings.js profiles; buttons resolved to indices)."""
    if is_dual_action(dev):
        hats = {h: _button_index(dev, n) for h, n in DUAL_ACTION_HAT.items()}
        return {
            "axes": {
                "pitch": {"axis": 1, "invert": False, **STICK},
                "roll": {"axis": 0, "invert": False, **STICK},
                "lookX": {"axis": 2, "invert": False, **LOOK},
                "lookY": {"axis": 3, "invert": False, **LOOK},
            },
            "buttons": {
                **{a: {"button": i} for a, i in DUAL_ACTION_BUTTONS.items()},
                **{a: {"button": i} for a, i in hats.items() if i is not None},
            },
        }

    def ax(name: str, invert: bool, shape: dict[str, float]) -> Binding | None:
        """Return an axis binding for the device's axis `name` (None if it has no such axis)."""
        i = _axis_index(dev, name)
        return None if i is None else {"axis": i, "invert": invert, **shape}

    if dev.device_class == InputDevice.DeviceClass.flight_stick:
        # Flight-sim layout (bindings.js joystickDefaults): stick X/Y roll and pitch (pull back = nose up),
        # twist (or rudder pedals) yaw, the lever absolute throttle; buttons by raw index.
        return {
            "axes": {
                "pitch": ax("y", True, {**STICK, "deadzone": 0.05}),
                "roll": ax("x", False, {**STICK, "deadzone": 0.05}),
                "yaw": ax("yaw", False, {**STICK, "deadzone": 0.1})
                or ax("rudder", False, {**STICK, "deadzone": 0.1}),
                "throttle": ax("throttle", False, THROTTLE),
                "throttleRate": None,
                "lookX": None,
                "lookY": None,
            },
            "buttons": {a: {"button": i} if i < len(dev.buttons) else None for a, i in STICK_BUTTONS.items()},
        }

    buttons: dict[str, Binding | None] = {}
    for a, n in GAMEPAD_BUTTONS.items():
        i = _button_index(dev, n)
        buttons[a] = None if i is None else {"button": i}
    for a, n in (("throttleDown", "left_trigger"), ("throttleUp", "right_trigger")):
        i = _axis_index(dev, n)
        buttons[a] = None if i is None else {"axis": i, "dir": 1}
    # Panda3D reads stick Y as + up: pulling back is −1, so pitch and look-up/down are inverted.
    return {
        "axes": {
            "pitch": ax("left_y", True, STICK),
            "roll": ax("left_x", False, STICK),
            "lookX": ax("right_x", False, LOOK),
            "lookY": ax("right_y", True, LOOK),
        },
        "buttons": buttons,
    }


def _axis_index(dev: Any, name: str) -> int | None:
    """Return the index of the axis with this Panda3D name."""
    return next((i for i, a in enumerate(dev.axes) if a.axis.name == name), None)


def _button_index(dev: Any, name: str) -> int | None:
    """Return the index of the button with this Panda3D handle name."""
    return next((i for i, b in enumerate(dev.buttons) if str(b.handle) == name), None)


class DeviceInput:
    """Keyboard plus at most one controller, polled once per frame.

    Controller bindings come from `store` (profile key → bindings, saved by the app) or the defaults.
    """

    def __init__(
        self,
        base: Any,
        invert_pitch: bool = False,
        store: dict[str, Any] | None = None,
        on_change: Any = None,
    ) -> None:
        """Create the input over Panda3D's base; restore saved bindings from store.

        invert_pitch flips the stick's pitch axis. on_change is called when the bindings change (to save
        them).
        """
        self.base = base
        self.invert_pitch = invert_pitch
        self.store = store if store is not None else {}
        self.on_change = on_change or (lambda: None)
        self.device: Any = None
        self.bindings: dict[str, dict[str, Binding | None]] = {"axes": {}, "buttons": {}}
        self.axes: dict[str, Any] = {
            "pitch": 0.0,
            "yaw": 0.0,
            "roll": 0.0,
            "throttle": None,
            "throttleRate": 0.0,
            "lookX": 0.0,
            "lookY": 0.0,
        }
        self.throttle_moved = False
        self._last_throttle_raw: float | None = None  # lever position at its last move (InputManager)
        self.down: dict[str, bool] = {}
        self._prev: dict[str, bool] = {}
        self._armed: set[int] = set()
        self._rest: dict[int, float] = {}
        self._capture: dict[str, Any] | None = None
        self._keys = {a: [_key(k) for k in ks] for a, ks in KEYBOARD.items()}
        for dev in base.devices.get_devices():
            self.attach(dev)
        base.accept("connect-device", self.attach)
        base.accept("disconnect-device", self.detach)

    # ------------------------------------------------------------------ devices
    def attach(self, dev: Any) -> None:
        """Use a newly connected controller (gamepads and the Dual Action; the first one wins)."""
        if self.device is not None:
            return
        if not (
            is_dual_action(dev)
            or dev.device_class in (InputDevice.DeviceClass.gamepad, InputDevice.DeviceClass.flight_stick)
        ):
            return
        self.device = dev
        self.base.attach_input_device(dev)
        self._armed.clear()
        self._rest = {i: a.value for i, a in enumerate(dev.axes)}
        self._last_throttle_raw = None
        saved = self.store.get(profile_key(dev))
        self.bindings = saved if saved else default_bindings(dev)

    def detach(self, dev: Any) -> None:
        """Forget a disconnected controller."""
        if dev is self.device:
            self.base.detach_input_device(dev)
            self.device = None
            self.bindings = {"axes": {}, "buttons": {}}
            self._capture = None

    @property
    def status(self) -> str:
        """One line naming the controller in use."""
        d = self.device
        if d is None:
            return "no controller (keyboard)"
        custom = " · custom bindings" if profile_key(d) in self.store else ""
        return f'{d.name} ({"Dual Action profile" if is_dual_action(d) else d.device_class.name}{custom})'

    # ------------------------------------------------------------------ binding changes
    def set_binding(self, group: str, action: str, binding: Binding | None) -> None:
        """Bind (or clear, with None) an action and save the controller's bindings."""
        if self.device is None:
            return
        self.bindings[group][action] = binding
        if action == "throttle":
            self._last_throttle_raw = None
        self.store[profile_key(self.device)] = self.bindings
        self.on_change()

    def reset_bindings(self) -> None:
        """Back to the defaults for this controller."""
        if self.device is None:
            return
        self.store.pop(profile_key(self.device), None)
        self.bindings = default_bindings(self.device)
        self.on_change()

    def start_capture(self, group: str, action: str, done: Any) -> None:
        """Wait for the next button press or axis movement, then bind it and call done(binding or None).

        Group 'buttons': a button, or an axis pushed past half (triggers on some pads are axes). Group 'axes':
        axis movement, whose direction sets the inversion.
        """
        d = self.device
        if d is None:
            done(None)
            return
        self._capture = {
            "group": group,
            "action": action,
            "done": done,
            "axes0": self._capture_values(d),
            "buttons0": [b.pressed for b in d.buttons],
            "t": 0,
        }

    def cancel_capture(self) -> None:
        """Stop waiting for a control."""
        self._capture = None

    @property
    def capturing(self) -> bool:
        """Return whether a capture is in progress."""
        return self._capture is not None

    def _poll_capture(self) -> None:
        """Bind the first control moved since the capture began."""
        c, d = self._capture, self.device
        if c is None or d is None:
            return
        c["t"] += 1
        if c["t"] < 3:  # let the press that opened the capture go by
            c["axes0"] = self._capture_values(d)
            c["buttons0"] = [b.pressed for b in d.buttons]
            return
        found: Binding | None = None
        old = self.bindings[c["group"]].get(c["action"]) or {}
        for i, b in enumerate(d.buttons):
            if b.pressed and not c["buttons0"][i] and c["group"] == "buttons":
                found = {"button": i}
                break
        if found is None:
            for i, v in enumerate(self._capture_values(d)):
                dv = v - c["axes0"][i]
                if abs(dv) > 0.5:
                    self._armed.add(i)
                    if c["group"] == "axes":
                        defaults = {"throttle": THROTTLE, "throttleRate": THROTTLE_RATE}.get(
                            c["action"], LOOK if c["action"].startswith("look") else STICK
                        )
                        shape = {k: old.get(k, v) for k, v in defaults.items()}
                        found = {"axis": i, "invert": dv < 0, **shape}
                    else:
                        found = {"axis": i, "dir": 1 if dv > 0 else -1}
                    break
        if found is not None:
            self._capture = None
            self.set_binding(c["group"], c["action"], found)
            c["done"](found)

    # ------------------------------------------------------------------ reading
    def _axis(self, i: int) -> float:
        """Return raw axis i of the controller, 0 until it has first moved."""
        d = self.device
        if d is None or i >= len(d.axes):
            return 0.0
        v = d.axes[i].value
        if i not in self._armed:
            if abs(v - self._rest.get(i, v)) < 1e-6:
                return 0.0
            self._armed.add(i)
        return float(v)

    @staticmethod
    def _unipolar(d: Any, i: int, lever: bool) -> bool:
        """Return whether Panda3D reports axis i of d as 0..1 where the browser saw −1..1.

        Panda3D gives triggers and throttles as 0..1. Read as a throttle lever (lever), such an axis is
        centred on any device. Every axis of the Dual Action is a centred stick, so there it is centred
        however it is read; it names its right stick X "throttle". Elsewhere a stick or button read stays
        0..1, so an analogue trigger rests at 0 (the browser's trigger buttons were 0..1).
        """
        if i >= len(d.axes) or d.axes[i].axis.name not in _UNIPOLAR:
            return False
        return lever or is_dual_action(d)

    def _centred(self, i: int, lever: bool = False) -> float:
        """Return axis i on the browser's −1..1 scale (0 until it has first moved; see _unipolar)."""
        d = self.device
        v = self._axis(i)
        if d is None or i not in self._armed:  # unmoved: 0, not the −1 that 0..1 → −1..1 would give
            return 0.0
        return 2 * v - 1 if self._unipolar(d, i, lever) else v

    def _capture_values(self, d: Any) -> list[float]:
        """Return every axis of d as a stick or button read sees it, to spot the one moved during capture."""
        return [
            2 * a.value - 1 if self._unipolar(d, i, lever=False) else a.value for i, a in enumerate(d.axes)
        ]

    def _read_throttle(self) -> None:
        """Read the bound throttle lever into axes['throttle'] and throttle_moved (InputManager.update).

        The lever sets the throttle only on frames it moved by more than 0.004 (of −1..1) since it last did,
        so the throttle buttons still work while the lever rests. Until Panda3D has reported the lever's
        position (its first move), there is no reading.
        """
        b = self.bindings["axes"].get("throttle")
        d = self.device
        if b and d is not None and b["axis"] < len(d.axes):
            self._axis(b["axis"])  # arms the axis once it has moved from where it was at attach
        if not b or d is None or b["axis"] not in self._armed:
            self.axes["throttle"] = None
            self.throttle_moved = False
            return
        raw = self._centred(b["axis"], lever=True)
        last = self._last_throttle_raw
        self.throttle_moved = last is None or abs(raw - last) > 0.004
        if self.throttle_moved:
            self._last_throttle_raw = raw
        self.axes["throttle"] = shape_throttle(raw, bool(b.get("invert")), b.get("deadzone", 0.03))

    def _read_axis(self, b: Binding | None) -> float:
        """Return a bound stick axis, shaped (deadzone, expo, inversion)."""
        if not b:
            return 0.0
        return shape_axis(
            self._centred(b["axis"]),
            invert=bool(b.get("invert")),
            deadzone=b.get("deadzone", 0.08),
            expo=b.get("expo", 0.25),
        )

    def _read_button(self, b: Binding | None) -> bool:
        """Return whether a bound button is held (or a bound axis pushed past half in its direction)."""
        d = self.device
        if not b or d is None:
            return False
        if "button" in b:
            return b["button"] < len(d.buttons) and bool(d.buttons[b["button"]].pressed)
        return self._centred(b["axis"]) * b.get("dir", 1) > 0.5

    def _key_down(self, action: str) -> bool:
        """Return whether any key bound to the action is held."""
        mw = getattr(self.base, "mouseWatcherNode", None)
        if mw is None:  # offscreen: no keyboard
            return False
        return any(mw.is_button_down(k) for k in self._keys.get(action, []))

    def escape_down(self) -> bool:
        """Return whether the Escape key is held (it cancels a capture)."""
        mw = getattr(self.base, "mouseWatcherNode", None)
        return bool(mw is not None and mw.is_button_down(KeyboardButton.escape()))

    def poll(self) -> None:
        """Read the keyboard and controller into axes and held actions; remember last frame's for edges."""
        self._prev = dict(self.down)
        down: dict[str, bool] = {a: self._key_down(a) for a in (*HELD, *ACTIONS)}
        if self._capture is not None:
            self._poll_capture()
            self.down = down  # the controller drives nothing while a control is being captured
            self.axes.update(throttle=None, throttleRate=0.0)
            self.throttle_moved = False
            return
        b = self.bindings
        ax = b["axes"]
        pitch = self._read_axis(ax.get("pitch"))
        if self.invert_pitch:
            pitch = -pitch
        roll = self._read_axis(ax.get("roll"))
        for action, bind in b["buttons"].items():
            if action in down and self._read_button(bind):
                down[action] = True
        kp = (1.0 if self._key_down("pitchUp") else 0.0) - (1.0 if self._key_down("pitchDown") else 0.0)
        kr = (1.0 if self._key_down("rollRight") else 0.0) - (1.0 if self._key_down("rollLeft") else 0.0)
        self.axes["pitch"] = max(-1.0, min(1.0, pitch + kp))
        self.axes["roll"] = max(-1.0, min(1.0, roll + kr))
        # Stick twist (or rudder pedals) plus the rudder buttons and keys, as the browser sums them.
        yaw = self._read_axis(ax.get("yaw"))
        self.axes["yaw"] = max(
            -1.0, min(1.0, yaw + (1.0 if down["yawRight"] else 0.0) - (1.0 if down["yawLeft"] else 0.0))
        )
        self.axes["throttleRate"] = self._read_axis(ax.get("throttleRate"))
        self._read_throttle()
        self.axes["lookX"] = self._read_axis(ax.get("lookX"))
        self.axes["lookY"] = self._read_axis(ax.get("lookY"))
        self.down = down

    def is_down(self, action: str) -> bool:
        """Return whether the action is held (PlayerController's view)."""
        return bool(self.down.get(action))

    def pressed_now(self, action: str) -> bool:
        """Return whether the action (held kinds too, e.g. throttleUp) was pressed this frame."""
        return bool(self.down.get(action)) and not self._prev.get(action)

    def just_pressed(self) -> list[str]:
        """Return the actions pressed this frame, in ACTIONS order."""
        return [a for a in ACTIONS if self.down.get(a) and not self._prev.get(a)]

    # ------------------------------------------------------------------ labels
    def binding_label(self, b: Binding | None, long: bool = True) -> str:
        """Name a binding as printed on the connected controller ('—' when unbound).

        A Dual Action or standard gamepad is named as the browser names it (labels.py, input/labels.js).
        """
        d = self.device
        if not b or d is None:
            return "—"
        js = self._browser_model(d, b)
        if js is not None:
            return labels.binding_label(js[0], js[1], long=long) or "—"
        if "button" in b:
            i = b["button"]
            name = str(d.buttons[i].handle) if i < len(d.buttons) else ""
            if name in _HAT_NAMES:
                return _HAT_NAMES[name]
            return (
                name.replace("_", " ")
                if name and not name.startswith(("joystick", "button"))
                else f"button {i + 1}"
            )
        name = d.axes[b["axis"]].axis.name if b["axis"] < len(d.axes) else ""
        sign = "" if "dir" not in b else " +" if b["dir"] > 0 else " −"
        base = (
            f"axis {b['axis'] + 1}" if name in ("none", "") else name.replace("_", " ")
        )  # 1-based, as labels.js
        return base + sign + (" (inverted)" if b.get("invert") and long else "")

    @staticmethod
    def _browser_model(d: Any, b: Binding) -> tuple[dict[str, Any], dict[str, Any]] | None:
        """Return (gamepad, binding) in the browser's model for labels.py, or None for a flight stick."""
        dual = is_dual_action(d)
        if not dual and d.device_class != InputDevice.DeviceClass.gamepad:
            return None
        if "button" in b:
            i = b["button"]
            name = str(d.buttons[i].handle) if i < len(d.buttons) else ""
            if dual:
                if name in _DA_HAT:
                    return _DA_GP, {"kind": "axis", "index": _DA_HAT[name][0], "dir": _DA_HAT[name][1]}
                return _DA_GP, {"kind": "button", "index": i}
            return (_STD_GP, {"kind": "button", "index": _STD_INDEX[name]}) if name in _STD_INDEX else None
        i = b["axis"]
        if dual:
            return _DA_GP, ({"kind": "axis", "index": i, "dir": b["dir"]} if "dir" in b else {"index": i})
        name = d.axes[i].axis.name if i < len(d.axes) else ""
        if "dir" in b and name in _STD_TRIGGERS:
            return _STD_GP, {"kind": "button", "index": _STD_TRIGGERS[name]}
        if name in _STD_AXES:
            ax = _STD_AXES[name]
            return _STD_GP, ({"kind": "axis", "index": ax, "dir": b["dir"]} if "dir" in b else {"index": ax})
        return None

    def label(self, action: str, long: bool = True) -> str | None:
        """Return the control bound to an action, as printed on the connected controller.

        None for the keyboard or an unbound action.
        """
        if self.device is None:
            return None
        b = self.bindings["buttons"].get(action)
        return self.binding_label(b, long) if b else None

    def diagnostics(self) -> str:
        """Return the raw controller state (axes and held buttons) for the F2 overlay."""
        d = self.device
        if d is None:
            return "no controller"
        axes = "  ".join(f'{i}:{a.value:+.2f}{"" if i in self._armed else "?"}' for i, a in enumerate(d.axes))
        held = [str(b.handle) for b in d.buttons if b.pressed]
        return (
            f'{self.status}\naxes {axes}\nbuttons {" ".join(held) or "-"}\n'
            f'pitch {self.axes["pitch"]:+.2f} roll {self.axes["roll"]:+.2f} yaw {self.axes["yaw"]:+.0f}'
        )
