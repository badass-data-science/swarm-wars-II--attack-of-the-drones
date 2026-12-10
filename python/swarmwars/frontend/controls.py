"""Controller and keyboard input for the front end (the browser's input/InputManager.js and bindings.js).

`DeviceInput` has the shape the simulation's PlayerController reads (axes, throttle_moved, is_down) and also
reports which actions were pressed this frame (`just_pressed`), which the app turns into `Game.act` calls.

Profiles follow the browser's layouts by physical position (twin-stick, console fighter style): left stick
pitch/roll (pull back = nose up), bumpers rudder, triggers throttle, face buttons weapons and targeting, L3
afterburner, R3 flight assist, back = tactical map, start = pause, D-pad = wing orders.

Panda3D reports the Logitech Dual Action (046d:c216) as a flight stick with misleading axis names; its axes and
buttons are read by index here, buttons 1–12 as printed on the pad. Panda3D only learns an axis's position from
its first event, so each axis is ignored until it has moved.
"""

from __future__ import annotations

from typing import Any

from panda3d.core import ButtonHandle, InputDevice, KeyboardButton

# Actions turned into Game.act on the frame they are pressed (pause and camera are the app's own).
ACTIONS = ('toggleMap', 'targetNearest', 'targetNext', 'toggleAssist', 'cyclePolicy', 'skipLesson',
           'squadAttack', 'squadDefend', 'squadFormUp', 'squadRecall', 'pause', 'camera', 'diagnostics', 'toggleScope', 'restart')
HELD = ('fire', 'missile', 'boost', 'throttleUp', 'throttleDown', 'throttleCut', 'yawLeft', 'yawRight')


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


def _key(name: str) -> ButtonHandle:
    """Return a keyboard button handle by name ('w', 'space', 'arrow_up', …)."""
    special = {'space': KeyboardButton.space(), 'tab': KeyboardButton.tab(), 'shift': KeyboardButton.shift(),
               'escape': KeyboardButton.escape(), 'enter': KeyboardButton.enter(),
               'arrow_up': KeyboardButton.up(), 'arrow_down': KeyboardButton.down(),
               'arrow_left': KeyboardButton.left(), 'arrow_right': KeyboardButton.right(),
               'f1': KeyboardButton.f1(), 'f2': KeyboardButton.f2(), 'f3': KeyboardButton.f3()}
    return special.get(name) or KeyboardButton.ascii_key(name)


# Keyboard (input/bindings.js KEYBOARD, plus the trial's camera, diagnostics and restart keys).
KEYBOARD: dict[str, list[str]] = {
    'fire': ['space'], 'missile': ['f'], 'targetNearest': ['r'], 'targetNext': ['t'], 'boost': ['shift', 'tab'],
    'toggleAssist': ['v'], 'throttleUp': ['w'], 'throttleDown': ['s'], 'throttleCut': ['x'], 'pause': ['escape', 'p'],
    'toggleMap': ['m'], 'cyclePolicy': ['c'], 'yawLeft': ['a'], 'yawRight': ['d'], 'skipLesson': ['n'],
    'squadAttack': ['1'], 'squadDefend': ['2'], 'squadFormUp': ['3'], 'squadRecall': ['4'],
    'pitchUp': ['arrow_down'], 'pitchDown': ['arrow_up'], 'rollLeft': ['arrow_left', 'q'], 'rollRight': ['arrow_right', 'e'],
    'camera': ['f1'], 'diagnostics': ['f2'], 'toggleScope': ['f3'], 'restart': ['enter'],
}

# Logitech Dual Action by raw index (bindings.js dualActionRawDefaults): button i is printed "i + 1".
DUAL_ACTION_BUTTONS: dict[str, int] = {
    'targetNearest': 0, 'fire': 1, 'missile': 2, 'targetNext': 3, 'yawLeft': 4, 'yawRight': 5,
    'throttleDown': 6, 'throttleUp': 7, 'toggleMap': 8, 'pause': 9, 'boost': 10, 'toggleAssist': 11,
}
DUAL_ACTION_HAT = {'squadAttack': 'hat_up', 'squadDefend': 'hat_down', 'squadFormUp': 'hat_left', 'squadRecall': 'hat_right'}
_PAD_NAMES = {4: 'left bumper (5)', 5: 'right bumper (6)', 6: 'left trigger (7)', 7: 'right trigger (8)'}
_HAT_NAMES = {'hat_up': 'D-pad up', 'hat_down': 'D-pad down', 'hat_left': 'D-pad left', 'hat_right': 'D-pad right'}

# A standard gamepad (Panda3D's semantic names).
GAMEPAD_BUTTONS: dict[str, str] = {
    'fire': 'face_a', 'missile': 'face_b', 'targetNearest': 'face_x', 'targetNext': 'face_y',
    'yawLeft': 'lshoulder', 'yawRight': 'rshoulder', 'toggleMap': 'back', 'pause': 'start', 'boost': 'lstick',
    'toggleAssist': 'rstick', 'squadAttack': 'dpad_up', 'squadDefend': 'dpad_down', 'squadFormUp': 'dpad_left',
    'squadRecall': 'dpad_right',
}


def is_dual_action(dev: Any) -> bool:
    """Is this the Logitech Dual Action (USB 046d:c216)?"""
    return bool(dev is not None and dev.vendor_id == 0x046D and dev.product_id == 0xC216)


class DeviceInput:
    """Keyboard plus at most one controller, polled once per frame."""

    def __init__(self, base: Any, invert_pitch: bool = False) -> None:
        self.base = base
        self.invert_pitch = invert_pitch
        self.device: Any = None
        self.axes: dict[str, Any] = {'pitch': 0.0, 'yaw': 0.0, 'roll': 0.0, 'throttle': None, 'throttleRate': 0.0,
                                     'lookX': 0.0, 'lookY': 0.0}
        self.throttle_moved = False
        self.down: dict[str, bool] = {}
        self._prev: dict[str, bool] = {}
        self._armed: set[int] = set()
        self._rest: dict[int, float] = {}
        self._keys = {a: [_key(k) for k in ks] for a, ks in KEYBOARD.items()}
        for dev in base.devices.get_devices():
            self.attach(dev)
        base.accept('connect-device', self.attach)
        base.accept('disconnect-device', self.detach)

    # ------------------------------------------------------------------ devices
    def attach(self, dev: Any) -> None:
        """Use a newly connected controller (gamepads and the Dual Action; the first one wins)."""
        if self.device is not None:
            return
        if not (is_dual_action(dev) or dev.device_class in (InputDevice.DeviceClass.gamepad, InputDevice.DeviceClass.flight_stick)):
            return
        self.device = dev
        self.base.attach_input_device(dev)
        self._armed.clear()
        self._rest = {i: a.value for i, a in enumerate(dev.axes)}

    def detach(self, dev: Any) -> None:
        """Forget a disconnected controller."""
        if dev is self.device:
            self.base.detach_input_device(dev)
            self.device = None

    @property
    def status(self) -> str:
        """One line naming the controller in use."""
        d = self.device
        if d is None:
            return 'no controller (keyboard)'
        return f'{d.name} ({"Dual Action profile" if is_dual_action(d) else d.device_class.name})'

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

    def _button(self, name: str) -> bool:
        """Is the controller button with this handle name (e.g. 'face_a', 'hat_up') held?"""
        d = self.device
        if d is None:
            return False
        h = d.find_button(name)
        return bool(h.pressed) if h is not None and h.known else False

    def _key_down(self, action: str) -> bool:
        """Is any key bound to the action held?"""
        mw = getattr(self.base, 'mouseWatcherNode', None)
        if mw is None:  # offscreen: no keyboard
            return False
        return any(mw.is_button_down(k) for k in self._keys.get(action, []))

    def poll(self) -> None:
        """Read the keyboard and controller into axes and held actions; remember last frame's for edges."""
        self._prev = dict(self.down)
        down: dict[str, bool] = {a: self._key_down(a) for a in (*HELD, *ACTIONS)}
        d = self.device
        pitch = roll = look_x = look_y = 0.0
        if d is not None and is_dual_action(d):
            roll = shape_axis(self._axis(0))
            pitch = shape_axis(self._axis(1), invert=self.invert_pitch)
            look_x = shape_axis(self._axis(2), deadzone=0.15, expo=0)
            look_y = shape_axis(self._axis(3), deadzone=0.15, expo=0)
            for action, i in DUAL_ACTION_BUTTONS.items():
                if i < len(d.buttons) and d.buttons[i].pressed:
                    down[action] = True
            for action, hat in DUAL_ACTION_HAT.items():
                down[action] = down[action] or self._button(hat)
        elif d is not None:
            roll = shape_axis(self._axis_named('left_x'))
            pitch = shape_axis(-self._axis_named('left_y'), invert=self.invert_pitch)  # Panda3D: stick up is +
            look_x = shape_axis(self._axis_named('right_x'), deadzone=0.15, expo=0)
            look_y = shape_axis(-self._axis_named('right_y'), deadzone=0.15, expo=0)
            for action, name in GAMEPAD_BUTTONS.items():
                down[action] = down[action] or self._button(name)
            down['throttleDown'] = down['throttleDown'] or self._axis_named('left_trigger') > 0.5
            down['throttleUp'] = down['throttleUp'] or self._axis_named('right_trigger') > 0.5
        kp = (1.0 if self._key_down('pitchUp') else 0.0) - (1.0 if self._key_down('pitchDown') else 0.0)
        kr = (1.0 if self._key_down('rollRight') else 0.0) - (1.0 if self._key_down('rollLeft') else 0.0)
        self.axes['pitch'] = max(-1.0, min(1.0, pitch + kp))
        self.axes['roll'] = max(-1.0, min(1.0, roll + kr))
        self.axes['yaw'] = (1.0 if down['yawRight'] else 0.0) - (1.0 if down['yawLeft'] else 0.0)
        self.axes['lookX'] = look_x
        self.axes['lookY'] = look_y
        self.down = down

    def _axis_named(self, name: str) -> float:
        """Return a semantic axis of a standard gamepad (0 until it has moved)."""
        d = self.device
        if d is None:
            return 0.0
        for i, a in enumerate(d.axes):
            if a.axis.name == name:
                return self._axis(i)
        return 0.0

    def is_down(self, action: str) -> bool:
        """Is the action held (PlayerController's view)?"""
        return bool(self.down.get(action))

    def just_pressed(self) -> list[str]:
        """Return the actions pressed this frame, in ACTIONS order."""
        return [a for a in ACTIONS if self.down.get(a) and not self._prev.get(a)]

    # ------------------------------------------------------------------ labels
    def label(self, action: str, long: bool = True) -> str | None:
        """Return the control bound to an action as printed on the connected controller (None: keyboard)."""
        d = self.device
        if d is None:
            return None
        if is_dual_action(d):
            if action in DUAL_ACTION_BUTTONS:
                i = DUAL_ACTION_BUTTONS[action]
                return _PAD_NAMES.get(i, f'button {i + 1}') if long else f'button {i + 1}'
            if action in DUAL_ACTION_HAT:
                return _HAT_NAMES[DUAL_ACTION_HAT[action]]
            return None
        name = GAMEPAD_BUTTONS.get(action)
        return name.replace('_', ' ') if name else None

    def diagnostics(self) -> str:
        """Return the raw controller state (axes and held buttons) for the F2 overlay."""
        d = self.device
        if d is None:
            return 'no controller'
        axes = '  '.join(f'{i}:{a.value:+.2f}{"" if i in self._armed else "?"}' for i, a in enumerate(d.axes))
        held = [str(b.handle) for b in d.buttons if b.pressed]
        return f'{self.status}\naxes {axes}\nbuttons {" ".join(held) or "-"}\n' \
               f'pitch {self.axes["pitch"]:+.2f} roll {self.axes["roll"]:+.2f} yaw {self.axes["yaw"]:+.0f}'
