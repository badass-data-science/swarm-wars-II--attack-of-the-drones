// Unifies USB joystick / gamepad (Gamepad API), keyboard and mouse into
// abstract actions. Call update() once per rendered frame.
import { AXIS_ACTIONS, BUTTON_ACTIONS, KEYBOARD, loadBindings, saveBindings, clearBindings, defaultBindings, profileName } from './bindings.js';
import { shapeAxis, shapeThrottle, readButtonBinding } from './axisMath.js';
import { clamp } from '../core/math.js';

const SETTINGS_KEY = 'starfighter.settings';

export class InputManager {
  constructor(element) {
    this.element = element;
    this.keys = new Set();
    this.mouse = { x: 0, y: 0, left: false, right: false, active: false };
    this.settings = { mouseSensitivity: 1, invertMousePitch: false, mouseEnabled: true };
    try { Object.assign(this.settings, JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}')); } catch { /* ignore */ }

    this.gamepad = null;
    this.preferredGamepadId = null;
    this.bindings = null;
    this.bindingsFor = null;

    this.axes = { pitch: 0, roll: 0, yaw: 0, throttle: null, throttleRate: 0, lookX: 0, lookY: 0 };
    this.throttleMoved = false;
    this._lastThrottleRaw = null;

    this.down = {};
    this.prev = {};
    for (const a of BUTTON_ACTIONS) { this.down[a.id] = false; this.prev[a.id] = false; }

    this._capture = null;
    this.onGamepadChange = null;

    window.addEventListener('keydown', (e) => {
      if (e.target && (/** @type {HTMLElement} */ (e.target).tagName === 'INPUT' || /** @type {HTMLElement} */ (e.target).tagName === 'SELECT')) return;
      this.keys.add(e.code);
      if (['Space', 'Tab', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'F3'].includes(e.code)) e.preventDefault();
    });
    window.addEventListener('keyup', (e) => this.keys.delete(e.code));
    window.addEventListener('blur', () => { this.keys.clear(); this.mouse.left = this.mouse.right = false; });

    element.addEventListener('mousedown', (e) => {
      if (e.button === 0) this.mouse.left = true;
      if (e.button === 2) this.mouse.right = true;
    });
    window.addEventListener('mouseup', (e) => {
      if (e.button === 0) this.mouse.left = false;
      if (e.button === 2) this.mouse.right = false;
    });
    element.addEventListener('contextmenu', (e) => e.preventDefault());
    document.addEventListener('mousemove', (e) => {
      if (document.pointerLockElement !== this.element || !this.settings.mouseEnabled) return;
      const s = 0.0025 * this.settings.mouseSensitivity;
      this.mouse.x += e.movementX * s;
      this.mouse.y += e.movementY * s * (this.settings.invertMousePitch ? -1 : 1);
      const len = Math.hypot(this.mouse.x, this.mouse.y);
      if (len > 1) { this.mouse.x /= len; this.mouse.y /= len; }
      this.mouse.active = true;
    });
    document.addEventListener('pointerlockchange', () => {
      if (document.pointerLockElement !== this.element) { this.mouse.x = 0; this.mouse.y = 0; this.mouse.active = false; }
    });

    window.addEventListener('gamepadconnected', (e) => this.onGamepadChange && this.onGamepadChange('connected', e.gamepad));
    window.addEventListener('gamepaddisconnected', (e) => this.onGamepadChange && this.onGamepadChange('disconnected', e.gamepad));
  }

  saveSettings() {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(this.settings)); } catch { /* ignore */ }
  }

  requestPointerLock() {
    if (!this.settings.mouseEnabled) return;
    try { const p = this.element.requestPointerLock(); if (p && p.catch) p.catch(() => {}); } catch { /* ignore */ }
  }
  releasePointerLock() { if (document.pointerLockElement) document.exitPointerLock(); }
  centerMouse() { this.mouse.x = 0; this.mouse.y = 0; }

  /** Connected gamepads (the browser lists one only after a button press). */
  listGamepads() {
    const pads = navigator.getGamepads ? navigator.getGamepads() : [];
    return Array.from(pads).filter(Boolean);
  }

  /** The gamepad to use: the preferred one if connected, else the first flight stick, else the first pad. */
  _pickGamepad() {
    const pads = this.listGamepads();
    if (!pads.length) return null;
    if (this.preferredGamepadId) {
      const p = pads.find((g) => g.id === this.preferredGamepadId);
      if (p) return p;
    }
    // Prefer non-standard (flight sticks) over standard gamepads.
    return pads.find((g) => g.mapping !== 'standard') || pads[0];
  }

  /**
   * Poll once per frame: pick the gamepad, load its bindings when it changes, then combine gamepad axes,
   * keyboard and mouse into this.axes (pitch, roll, yaw, throttle, look) and button states into this.down.
   */
  update() {
    const gp = this._pickGamepad();
    this.gamepad = gp;
    if (gp && gp.id !== this.bindingsFor) {
      this.bindings = loadBindings(gp);
      this.bindingsFor = gp.id;
      this._lastThrottleRaw = null;
    }
    if (!gp) { this.bindingsFor = null; this.bindings = null; }

    if (this._capture) this._pollCapture(gp);

    const k = (name) => (KEYBOARD[name] || []).some((c) => this.keys.has(c));
    const b = this.bindings;

    // Axes
    let pitch = 0, roll = 0, yaw = 0;
    if (gp && b && !this._capture) {
      const read = (bind) => (bind ? shapeAxis(gp.axes[bind.index], bind) : 0);
      pitch = read(b.axes.pitch);
      roll = read(b.axes.roll);
      yaw = read(b.axes.yaw);
      this.axes.throttleRate = read(b.axes.throttleRate);
      this.axes.lookX = read(b.axes.lookX);
      this.axes.lookY = read(b.axes.lookY);
      const tb = b.axes.throttle;
      if (tb && Number.isFinite(gp.axes[tb.index])) {
        const raw = gp.axes[tb.index];
        this.throttleMoved = this._lastThrottleRaw === null || Math.abs(raw - this._lastThrottleRaw) > 0.004;
        if (this.throttleMoved) this._lastThrottleRaw = raw;
        this.axes.throttle = shapeThrottle(raw, tb);
      } else {
        this.axes.throttle = null; this.throttleMoved = false;
      }
    } else {
      this.axes.throttle = null; this.throttleMoved = false; this.axes.throttleRate = 0; this.axes.lookX = 0; this.axes.lookY = 0;
    }
    pitch += (k('pitchUp') ? 1 : 0) - (k('pitchDown') ? 1 : 0);
    const padBtn = (id) => (gp && b && !this._capture ? readButtonBinding(gp, b.buttons[id]) : 0);
    yaw += Math.max(k('yawRight') ? 1 : 0, padBtn('yawRight')) - Math.max(k('yawLeft') ? 1 : 0, padBtn('yawLeft'));
    roll += (k('rollRight') ? 1 : 0) - (k('rollLeft') ? 1 : 0);
    if (this.mouse.active) {
      const dz = 0.04;
      const m = (v) => (Math.abs(v) < dz ? 0 : (v - Math.sign(v) * dz) / (1 - dz));
      yaw += m(this.mouse.x);
      pitch += -m(this.mouse.y); // mouse up (negative y) = nose up
    }
    this.axes.pitch = clamp(pitch, -1, 1);
    this.axes.roll = clamp(roll, -1, 1);
    this.axes.yaw = clamp(yaw, -1, 1);

    // Buttons
    for (const a of BUTTON_ACTIONS) {
      this.prev[a.id] = this.down[a.id];
      let v = k(a.id);
      if (!v && gp && b && !this._capture) v = readButtonBinding(gp, b.buttons[a.id]) > 0.5;
      this.down[a.id] = v;
    }
    if (this.mouse.active || document.pointerLockElement === this.element) {
      if (this.mouse.left) this.down.fire = true;
      if (this.mouse.right) this.down.missile = true;
    }
  }

  get profile() { return profileName(this.gamepad); }

  /** Whether action id is held this frame / was pressed this frame (not the previous one). */
  isDown(id) { return !!this.down[id]; }
  justPressed(id) { return !!this.down[id] && !this.prev[id]; }

  /** Any "confirm"-style input this frame (used for menus). */
  anyConfirm() {
    return this.justPressed('fire') || this.keys.has('Enter');
  }

  // ---- Binding capture (used by the controls screen) ----
  /** Start binding capture: the next axis moved (kind 'axis') or button pressed (kind 'button') is passed to callback. */
  startCapture(kind, callback) {
    const gp = this._pickGamepad();
    if (!gp) { callback(null); return; }
    this._capture = {
      kind, callback, frames: 0,
      baseAxes: Array.from(gp.axes),
      baseButtons: gp.buttons.map((x) => x.pressed),
    };
  }
  cancelCapture() { this._capture = null; }

  /** One capture step: after 3 settling frames, report the first button pressed or axis moved by more than 0.5. */
  _pollCapture(gp) {
    const c = this._capture;
    if (!gp) return;
    if (++c.frames < 3) { c.baseAxes = Array.from(gp.axes); return; }
    // Buttons
    for (let i = 0; i < gp.buttons.length; i++) {
      if (gp.buttons[i].pressed && !c.baseButtons[i]) {
        if (c.kind === 'button') { this._finishCapture({ kind: 'button', index: i }); return; }
      }
    }
    for (let i = 0; i < gp.axes.length; i++) {
      const d = gp.axes[i] - (c.baseAxes[i] || 0);
      if (Math.abs(d) > 0.5) {
        if (c.kind === 'axis') {
          this._finishCapture({ index: i, invert: false, deadzone: 0.06, expo: 0.25 });
        } else {
          this._finishCapture({ kind: 'axis', index: i, dir: Math.sign(gp.axes[i]) || 1 });
        }
        return;
      }
    }
  }

  _finishCapture(binding) {
    const cb = this._capture.callback;
    this._capture = null;
    cb(binding);
  }

  /** Bind an action to a captured axis or button (throttle axes get their own defaults) and save it. */
  setBinding(group, actionId, binding) {
    if (!this.gamepad || !this.bindings) return;
    if (group === 'axes' && binding && actionId === 'throttle') binding = { index: binding.index, invert: false, deadzone: 0.03 };
    if (group === 'axes' && binding && actionId === 'throttleRate') binding = { index: binding.index, invert: true, deadzone: 0.2, expo: 0 };
    this.bindings[group][actionId] = binding;
    saveBindings(this.gamepad.id, this.bindings);
  }
  persistBindings() { if (this.gamepad && this.bindings) saveBindings(this.gamepad.id, this.bindings); }
  resetBindings() {
    if (!this.gamepad) return;
    clearBindings(this.gamepad.id);
    this.bindings = defaultBindings(this.gamepad);
  }
}

export { AXIS_ACTIONS, BUTTON_ACTIONS };
